# app/events/rec_handlers.py
"""Manejadores que mantienen actualizados los servicios de recomendación."""
from __future__ import annotations

from app.events.bus import subscribe

# rec_service se importa dentro de cada manejador: importarlo aquí crearía un ciclo
# (rec_service -> article_service -> events -> rec_handlers -> rec_service).


def _on_article_saved(payload: dict) -> None:
    from app.services import rec_service

    rec_service.ingest_article(payload["article_id"], payload["title"], payload["body"])


def _on_article_deleted(payload: dict) -> None:
    from app.services import rec_service

    rec_service.remove_article(payload["article_id"])


def _on_rating_changed(payload: dict) -> None:
    from app.services import rec_service

    rec_service.upsert_rating(
        user_id=payload["user_id"],
        article_id=payload["article_id"],
        score=payload["new"],
    )


def _on_rating_deleted(payload: dict) -> None:
    from app.services import rec_service

    rec_service.delete_rating(user_id=payload["user_id"], article_id=payload["article_id"])


def register_rec_handlers() -> None:
    subscribe("article.created", _on_article_saved)
    subscribe("article.updated", _on_article_saved)
    subscribe("article.deleted", _on_article_deleted)
    subscribe("rating.changed", _on_rating_changed)
    subscribe("rating.deleted", _on_rating_deleted)
