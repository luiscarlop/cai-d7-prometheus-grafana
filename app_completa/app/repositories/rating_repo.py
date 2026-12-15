# app/repositories/rating_repo.py
from __future__ import annotations

from typing import List, Optional, Tuple

from sqlalchemy import func

from app.models import db, Rating


# -----------------------------
# API de módulo
# -----------------------------

def iter_all_scores():
    """Itera (user_id, article_id, score) de la tabla Rating."""
    q = db.session.query(Rating.user_id, Rating.article_id, Rating.score)
    for uid, aid, score in q:
        yield int(uid), int(aid), float(score)


def top_rated_by_users(user_ids: List[int], *, min_ratings: int, limit: int) -> List[Tuple[int, float, int]]:
    """
    Artículos mejor valorados por un grupo de usuarios, como (article_id, media,
    número de valoraciones), contando solo las valoraciones de esos usuarios.
    Incluye los artículos con al menos min_ratings valoraciones del grupo, ordenados
    por media y número de valoraciones, de mayor a menor, y a igualdad por identificador.
    """
    avg_score = func.avg(Rating.score)
    rating_count = func.count()
    q = (
        db.session.query(Rating.article_id, avg_score, rating_count)
        .filter(Rating.user_id.in_(user_ids))
        .group_by(Rating.article_id)
        .having(rating_count >= min_ratings)
        .order_by(avg_score.desc(), rating_count.desc(), Rating.article_id)
        .limit(limit)
    )
    return [(int(aid), float(avg), int(count)) for aid, avg, count in q]


def get(user_id: int, article_id: int) -> Optional[Rating]:
    """
    Obtiene el rating (si existe) para (user_id, article_id).
    """
    return db.session.get(Rating, {"user_id": user_id, "article_id": article_id})


def upsert(user_id: int, article_id: int, score: int) -> Tuple[Optional[int], int]:
    """
    Crea/actualiza el rating del usuario. Devuelve (prev_score, new_score).
    Operación idempotente. (Sin commit)
    """
    r = get(user_id, article_id)
    if r:
        prev = r.score
        r.score = score
    else:
        prev = None
        r = Rating(user_id=user_id, article_id=article_id, score=score)
        db.session.add(r)
    # sin commit
    return prev, score


def delete(user_id: int, article_id: int) -> Optional[int]:
    """
    Elimina el rating del usuario. Devuelve prev_score si existía; None si no existía (idempotente).
    (Sin commit)
    """
    r = get(user_id, article_id)
    if not r:
        return None
    prev = r.score
    db.session.delete(r)
    # sin commit
    return prev


def delete_all_for_article(article_id: int) -> int:
    """
    Elimina todos los ratings asociados a un artículo.
    Devuelve el número de filas afectadas. (Sin commit)
    """
    return (
        db.session.query(Rating)
        .filter(Rating.article_id == article_id)
        .delete(synchronize_session=False)
    )
