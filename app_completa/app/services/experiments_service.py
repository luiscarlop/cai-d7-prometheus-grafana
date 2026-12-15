# app/services/experiments_service.py
"""
Servicio de experimentos de títulos.

Gestiona los experimentos (creación, activación, consulta y borrado) y guarda los
hechos del bandit en su transacción: cada decisión (la variante A_t que se muestra
a un lector) y su conversión (R_t = 1 cuando el lector abre el artículo desde ese
título).

Se comunica con bandit_service, el agente, mediante llamadas directas:
- para decidir, llama a choose() y usa la variante que devuelve;
- para que aprenda, después de cada commit le comunica lo que ya se ha guardado:
  la activación, cada impresión, cada conversión y el borrado de un experimento.
Se llama después del commit para que el estado en memoria nunca cuente un hecho
que se ha deshecho con un rollback.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from werkzeug.exceptions import BadRequest, Conflict, Forbidden, NotFound

from app.algorithms.experiments.logic import STRATEGIES
from app.models import db, Experiment, ExperimentDecision
from app.repositories import experiments_repo
from app.services import article_service, auth_service, bandit_service

_ALLOWED_CREATE_FIELDS = {"titles", "algorithm"}
_MIN_TITLES, _MAX_TITLES = 2, 5

# Impresiones y conversiones de cada variante: {variant_index: (N[a], R[a])}
Counts = Dict[int, Tuple[int, int]]


# -------------------------------------------------
# Gestión de experimentos (solo el autor del artículo)
# -------------------------------------------------

def create_experiment(*, article_id: int, data: Dict[str, Any], user) -> Experiment:
    _get_own_article(article_id, user)
    titles, algorithm = _validate_create_payload(data)

    if experiments_repo.get_for_article(article_id) is not None:
        raise Conflict("El artículo ya tiene un experimento; bórralo para crear otro")

    try:
        experiment = experiments_repo.create(article_id=article_id, algorithm=algorithm, titles=titles)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return experiment


def get_experiment_for_article(*, article_id: int, user) -> Optional[Tuple[Experiment, Counts]]:
    """Experimento del artículo con sus contadores, o None si no tiene."""
    _get_own_article(article_id, user)
    experiment = experiments_repo.get_for_article(article_id)
    if experiment is None:
        return None
    return experiment, experiments_repo.count_by_variant(experiment.experiment_id)


def get_experiment(*, experiment_id: int, user) -> Tuple[Experiment, Counts]:
    experiment = _get_own_experiment(experiment_id, user)
    return experiment, experiments_repo.count_by_variant(experiment_id)


def activate_experiment(*, experiment_id: int, user) -> Tuple[Experiment, Counts]:
    """Pasa el experimento a 'active'. Activar uno que ya lo está no cambia nada."""
    experiment = _get_own_experiment(experiment_id, user)

    if experiment.status != "active":
        try:
            experiments_repo.set_status(experiment, "active")
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        bandit_service.load_experiment(experiment_id)

    return experiment, experiments_repo.count_by_variant(experiment_id)


def delete_experiment(*, experiment_id: int, user) -> None:
    """Borra el experimento con sus variantes y todas sus decisiones."""
    experiment = _get_own_experiment(experiment_id, user)

    was_active = experiment.status == "active"
    try:
        experiments_repo.delete(experiment)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    # bandit_service solo tiene en memoria los experimentos activos.
    if was_active:
        bandit_service.remove_experiment(experiment_id)


# -------------------------------------------------
# Decisiones y conversiones (públicas: las usan los lectores)
# -------------------------------------------------

def decide(items: Any) -> List[Dict[str, Any]]:
    """
    Decide el título de cada artículo de la lista [{"article_id": id}, ...].
    En los artículos con experimento activo, bandit_service elige la variante y la
    decisión queda registrada como una impresión; en los demás se devuelve su título.
    """
    article_ids = _validate_decision_items(items)
    articles = [article_service.get_article(aid) for aid in article_ids]
    missing = [aid for aid, article in zip(article_ids, articles) if article is None]
    if missing:
        raise NotFound(f"Artículos no encontrados: {', '.join(map(str, missing))}")

    experiments = experiments_repo.get_active_for_articles(article_ids)
    try:
        chosen = []  # (artículo, experimento, decisión) de los artículos en experimento
        for article in articles:
            experiment = experiments.get(article.article_id)
            decision = None
            if experiment is not None:
                variant_index = bandit_service.choose(experiment.experiment_id)
                decision = experiments_repo.add_decision(experiment.experiment_id, variant_index)
            chosen.append((article, experiment, decision))
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    for _, _, decision in chosen:
        if decision is not None:
            bandit_service.record_impression(decision.experiment_id, decision.variant_index)
    return [_decision_result(article, experiment, decision) for article, experiment, decision in chosen]


def convert(decision_id: int) -> ExperimentDecision:
    """
    Registra la conversión de una decisión: R_t = 1. Es idempotente: una impresión
    tiene como máximo una conversión, así que repetirla no cambia nada.
    """
    decision = experiments_repo.get_decision(decision_id)
    if decision is None:
        raise NotFound("Decisión no encontrada")
    if decision.converted:
        return decision

    try:
        experiments_repo.mark_converted(decision)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    bandit_service.record_conversion(decision.experiment_id, decision.variant_index)
    return decision


# -------------------------------------------------
# Utilidades internas
# -------------------------------------------------

def _get_own_article(article_id: int, user):
    """El artículo debe existir y ser del usuario: solo el autor gestiona y consulta sus experimentos."""
    article = article_service.get_article_or_404(article_id)
    if not auth_service.can_edit_article(user, article):
        raise Forbidden("Solo el autor del artículo puede gestionar sus experimentos")
    return article


def _get_own_experiment(experiment_id: int, user) -> Experiment:
    """El experimento debe existir y ser de un artículo del usuario."""
    experiment = experiments_repo.get_by_id(experiment_id)
    if experiment is None:
        raise NotFound("Experimento no encontrado")
    _get_own_article(experiment.article_id, user)
    return experiment


def _decision_result(article, experiment: Optional[Experiment], decision: Optional[ExperimentDecision]) -> Dict[str, Any]:
    if decision is None:
        return {"article_id": article.article_id, "title": article.title,
                "experiment_id": None, "variant_index": None, "decision_id": None}
    return {
        "article_id": article.article_id,
        "title": experiment.variants[decision.variant_index].title,
        "experiment_id": experiment.experiment_id,
        "variant_index": decision.variant_index,
        "decision_id": decision.decision_id,
    }


def _validate_create_payload(data: Dict[str, Any]) -> Tuple[List[str], str]:
    unknown = set(data) - _ALLOWED_CREATE_FIELDS
    if unknown:
        raise BadRequest(f"Campos no permitidos: {', '.join(sorted(unknown))}")
    missing = _ALLOWED_CREATE_FIELDS - set(data)
    if missing:
        raise BadRequest(f"Faltan campos: {', '.join(sorted(missing))}")

    titles_raw = data["titles"]
    if not isinstance(titles_raw, list) or not (_MIN_TITLES <= len(titles_raw) <= _MAX_TITLES):
        raise BadRequest(f"'titles' debe ser una lista de {_MIN_TITLES} a {_MAX_TITLES} títulos")
    titles = []
    # Los errores citan el índice de la variante (0, 1, ...), como variant_index.
    for index, title in enumerate(titles_raw):
        if not isinstance(title, str) or not title.strip():
            raise BadRequest(f"El título de la variante {index} debe ser un texto no vacío")
        title = title.strip()
        if len(title) > 255:
            raise BadRequest(f"El título de la variante {index} supera 255 caracteres")
        titles.append(title)
    if len(set(titles)) != len(titles):
        raise BadRequest("Los títulos deben ser distintos")

    algorithm = data["algorithm"]
    if not isinstance(algorithm, str) or algorithm not in STRATEGIES:
        raise BadRequest(f"'algorithm' debe ser uno de: {', '.join(STRATEGIES)}")
    return titles, algorithm


def _validate_decision_items(items: Any) -> List[int]:
    if not isinstance(items, list):
        raise BadRequest("'items' debe ser una lista")
    article_ids = []
    for position, item in enumerate(items, start=1):
        if not isinstance(item, dict) or set(item) != {"article_id"}:
            raise BadRequest(f"El elemento {position} debe ser un objeto con solo 'article_id'")
        article_id = item["article_id"]
        # bool es un subtipo de int en Python: sin la segunda condición, true valdría 1.
        if not isinstance(article_id, int) or isinstance(article_id, bool):
            raise BadRequest(f"'article_id' del elemento {position} debe ser un entero")
        article_ids.append(article_id)
    if len(set(article_ids)) != len(article_ids):
        raise BadRequest("Hay artículos repetidos en 'items'")
    return article_ids
