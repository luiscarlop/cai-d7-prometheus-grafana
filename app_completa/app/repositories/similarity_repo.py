# app/repositories/similarity_repo.py
from __future__ import annotations

from typing import Iterable, List, Tuple

from app.models import ArticleTokens, db


def upsert_tokens(article_id: int, tokens: List[str]) -> ArticleTokens:
    """Inserta o actualiza los tokens asociados a un artículo. No realiza commit."""
    obj: ArticleTokens | None = db.session.get(ArticleTokens, article_id)
    if obj is None:
        obj = ArticleTokens(article_id=article_id, tokens=tokens)
        db.session.add(obj)
    else:
        obj.tokens = tokens
    return obj


def delete_tokens(article_id: int) -> None:
    """Elimina los tokens del artículo si existen. No realiza commit."""
    obj: ArticleTokens | None = db.session.get(ArticleTokens, article_id)
    if obj is not None:
        db.session.delete(obj)


def list_all_tokens() -> Iterable[Tuple[int, List[str]]]:
    """Itera sobre (article_id, tokens) de todos los artículos, ordenados por article_id."""
    query = db.session.query(ArticleTokens.article_id, ArticleTokens.tokens).order_by(ArticleTokens.article_id)
    for article_id, tokens in query:
        yield article_id, list(tokens)
