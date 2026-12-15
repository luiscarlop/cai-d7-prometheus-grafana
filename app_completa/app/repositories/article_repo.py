# app/repositories/article_repo.py
from __future__ import annotations

from typing import Optional
from sqlalchemy import desc
from app.models import Article, User, db

# -----------------------------
# API de módulo
# -----------------------------

def get_by_id(article_id: int) -> Optional[Article]:
    return db.session.get(Article, article_id)


def list_latest() -> list[Article]:
    return (
        Article.query
        .order_by(desc(Article.article_id))
        .all()
    )


def list_by_author(author: str) -> list[Article]:
    """Filtra por el nombre del usuario relacionado con cada artículo."""
    return (
        Article.query
        .join(Article.author)
        .filter(User.username == author)
        .order_by(desc(Article.article_id))
        .all()
    )


def create(title: str, body: str, summary: str | None, author) -> Article:
    """
    Crea un Article y lo añade a la sesión (sin commit).
    """
    article = Article(
        title=title,
        body=body,
        summary=summary,
        author=author,
    )
    db.session.add(article)
    return article


def update(article: Article, **fields) -> Article:
    """
    Actualiza los campos ya validados por el servicio (sin commit).
    """
    for attr, val in fields.items():
        setattr(article, attr, val)
    return article


def delete(article: Article) -> None:
    """
    Elimina un artículo (sin commit).
    """
    db.session.delete(article)


def get_by_id_for_update(article_id: int) -> Optional[Article]:
    """
    Devuelve el artículo bloqueando la fila para update (o None si no existe).
    """
    return (
        db.session.query(Article)
        .filter_by(article_id=article_id)
        .with_for_update()
        .one_or_none()
    )


def update_rating_aggregates(article: Article, *, avg: float, count: int) -> Article:
    """
    Actualiza agregados de rating (sin commit).
    """
    article.rating_avg = avg
    article.rating_count = count
    return article
