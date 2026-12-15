# app/repositories/experiments_repo.py
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from sqlalchemy import Integer, cast, func

from app.models import db, Experiment, ExperimentVariant, ExperimentDecision

# Ninguna función hace commit: la transacción la coordina el servicio.

# -----------------------------
# Experimentos
# -----------------------------

def get_by_id(experiment_id: int) -> Optional[Experiment]:
    return db.session.get(Experiment, experiment_id)


def get_for_article(article_id: int) -> Optional[Experiment]:
    return Experiment.query.filter_by(article_id=article_id).one_or_none()


def list_active() -> List[Experiment]:
    return Experiment.query.filter_by(status="active").all()


def get_active_for_articles(article_ids: List[int]) -> Dict[int, Experiment]:
    """Devuelve {article_id: experimento} de los artículos con experimento activo."""
    experiments = (
        Experiment.query
        .filter(Experiment.article_id.in_(article_ids), Experiment.status == "active")
        .all()
    )
    return {e.article_id: e for e in experiments}


def create(article_id: int, algorithm: str, titles: List[str]) -> Experiment:
    """Crea el experimento en estado 'draft' con una variante por título."""
    experiment = Experiment(article_id=article_id, algorithm=algorithm, status="draft")
    experiment.variants = [
        ExperimentVariant(variant_index=i, title=title) for i, title in enumerate(titles)
    ]
    db.session.add(experiment)
    return experiment


def set_status(experiment: Experiment, status: str) -> Experiment:
    experiment.status = status
    return experiment


def delete(experiment: Experiment) -> None:
    """Borra el experimento con sus decisiones y sus variantes."""
    (
        db.session.query(ExperimentDecision)
        .filter(ExperimentDecision.experiment_id == experiment.experiment_id)
        .delete(synchronize_session=False)
    )
    db.session.delete(experiment)  # las variantes se borran en cascada


def delete_for_article(article_id: int) -> int:
    """Borra el experimento del artículo, si lo tiene. Devuelve cuántos se borraron (0 o 1)."""
    experiment = get_for_article(article_id)
    if experiment is None:
        return 0
    delete(experiment)
    return 1


# -----------------------------
# Registro de decisiones (A_t, R_t)
# -----------------------------

def add_decision(experiment_id: int, variant_index: int) -> ExperimentDecision:
    decision = ExperimentDecision(experiment_id=experiment_id, variant_index=variant_index)
    db.session.add(decision)
    return decision


def get_decision(decision_id: int) -> Optional[ExperimentDecision]:
    return db.session.get(ExperimentDecision, decision_id)


def mark_converted(decision: ExperimentDecision) -> ExperimentDecision:
    decision.converted = True
    return decision


def count_by_variant(experiment_id: int) -> Dict[int, Tuple[int, int]]:
    """
    Devuelve {variant_index: (impresiones, conversiones)} a partir del registro:
    N[a] es el número de decisiones con la variante a y R[a], la suma de sus recompensas.
    Las variantes que aún no se han mostrado no aparecen.
    """
    rows = (
        db.session.query(
            ExperimentDecision.variant_index,
            func.count(ExperimentDecision.decision_id),
            # Sin el cast, la suma heredaría el tipo Boolean de la columna y valdría True o False.
            func.sum(cast(ExperimentDecision.converted, Integer)),
        )
        .filter(ExperimentDecision.experiment_id == experiment_id)
        .group_by(ExperimentDecision.variant_index)
        .all()
    )
    return {index: (int(n), int(r)) for index, n, r in rows}
