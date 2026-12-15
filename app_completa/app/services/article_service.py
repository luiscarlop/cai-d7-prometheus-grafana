# app/services/article_service.py
from __future__ import annotations

from typing import Dict, Any, Optional, List
from werkzeug.exceptions import BadRequest, NotFound, Forbidden

from app.repositories import article_repo, rating_repo, experiments_repo
from app.services import auth_service
from app.models import db, Article
from app.events import publish

# En esta práctica, el servicio usa errores HTTP de Werkzeug y coordina la transacción ORM.
# Tras cada commit publica un evento para que los servicios que mantienen estado
# derivado (recomendación y agente bandit) lo actualicen solo con cambios ya confirmados.

_ALLOWED_FIELDS = {"title", "body", "summary"}
_REQUIRED_CREATE_FIELDS = {"title", "body"}

# -------------------------------------------------
# API de módulo
# -------------------------------------------------

def list_articles() -> List[Article]:
    """Lista todos los artículos ordenados por creación."""
    return article_repo.list_latest()


def list_articles_by_author(author: str) -> List[Article]:
    """Conserva el filtro por nombre de autor de la versión sin autenticación."""
    return article_repo.list_by_author(author)


def get_article_or_404(article_id: int) -> Article:
    art = article_repo.get_by_id(article_id)
    if not art:
        raise NotFound("Artículo no encontrado")
    return art


def get_article(article_id: int) -> Optional[Article]:
    """Devuelve Article o None (no lanza)."""
    return article_repo.get_by_id(article_id)


def get_article_for_update(article_id: int) -> Optional[Article]:
    """Obtiene el artículo bloqueándolo para actualización."""
    return article_repo.get_by_id_for_update(article_id)


def update_rating(article: Article, *, avg: float, count: int) -> Article:
    """Actualiza los agregados de rating del artículo."""
    return article_repo.update_rating_aggregates(article, avg=avg, count=count)


def create_article(data: Dict[str, Any], author) -> Article:
    payload = _validate_payload(data, for_update=False)

    title = payload["title"]
    body = payload["body"]

    # Opcional: summary se valida con el resto del payload; omitirlo guarda null.
    summary = payload.get("summary")

    try:
        article = article_repo.create(
            title=title, body=body, summary=summary, author=author
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    publish("article.created", _article_event(article))
    return article


def update_article(*, article_id: int, data: Dict[str, Any], user) -> Article:
    article = article_repo.get_by_id(article_id)
    if not article:
        raise NotFound("Artículo no encontrado")

    # Solo el autor puede editar el artículo.
    if not auth_service.can_edit_article(user, article):
        raise Forbidden("No puede editar este artículo")

    updates = _validate_payload(data, for_update=True)
    if not updates:
        return article

    try:
        updated = article_repo.update(article, **updates)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    publish("article.updated", _article_event(updated))
    return updated


def delete_article(*, article_id: int, user) -> None:
    article = article_repo.get_by_id(article_id)
    if not article:
        raise NotFound("Artículo no encontrado")

    if not auth_service.can_edit_article(user, article):
        raise Forbidden("No puede borrar este artículo")

    try:
        # Las valoraciones y el experimento del artículo se borran en la misma transacción.
        rating_repo.delete_all_for_article(article_id)
        experiments_repo.delete_for_article(article_id)
        article_repo.delete(article)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    publish("article.deleted", {"article_id": article_id})

# -------------------------------------------------
# Utilidades internas
# -------------------------------------------------

def _article_event(article: Article) -> Dict[str, Any]:
    """Datos del artículo que necesitan los servicios de recomendación."""
    return {
        "article_id": article.article_id,
        "title": article.title,
        "body": article.body,
    }


def _validate_payload(data: Dict[str, Any], *, for_update: bool) -> Dict[str, Any]:
    """Normaliza datos y aplica validaciones básicas inspiradas en app_4.validate."""
    unknown = set(data) - _ALLOWED_FIELDS
    if unknown:
        raise BadRequest(f"Campos no permitidos: {', '.join(sorted(unknown))}")

    if not for_update:
        missing = _REQUIRED_CREATE_FIELDS - set(data)
        if missing:
            raise BadRequest(f"Faltan campos: {', '.join(sorted(missing))}")

    normalized: Dict[str, Any] = {}

    if "title" in data:
        title = data["title"]
        if not isinstance(title, str):
            raise BadRequest("'title' debe ser texto")
        title = title.strip()
        if not title:
            raise BadRequest("'title' no puede estar vacío")
        if len(title) > 255:
            raise BadRequest("'title' supera 255 caracteres")
        normalized["title"] = title

    if "body" in data:
        body = data["body"]
        if not isinstance(body, str):
            raise BadRequest("'body' debe ser texto")
        body = body.strip()
        if not body:
            raise BadRequest("'body' no puede estar vacío")
        normalized["body"] = body

    if "summary" in data:
        summary = data["summary"]
        if summary is not None and not isinstance(summary, str):
            raise BadRequest("'summary' debe ser texto o null")
        normalized["summary"] = summary

    return normalized
