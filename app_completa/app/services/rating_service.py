# app/services/rating_service.py
from __future__ import annotations

from typing import List, Optional, Tuple

from werkzeug.exceptions import BadRequest, NotFound, Forbidden

from app.models import db, Article
from app.repositories import rating_repo
from app.events import publish
from app.services import article_service


def _apply_simple_average(
    *, prev: Optional[int], new: Optional[int], avg: float, count: int
) -> Tuple[float, int]:
    """
    Ajusta (avg, count) en O(1) según el cambio del rating:
      create:  prev=None, new=S
      update:  prev=P,    new=S
      delete:  prev=P,    new=None
      no-op:   prev=None, new=None
    """
    if prev is None and new is not None:
        total = avg * count + new
        count += 1
        avg = total / count
    elif prev is not None and new is not None:
        total = avg * count - prev + new
        avg = total / count
    elif prev is not None and new is None:
        if count <= 1:
            avg, count = 0.0, 0
        else:
            total = avg * count - prev
            count -= 1
            avg = total / count
    return round(avg, 6), count


# -------------------------------------------------
# API de módulo
# -------------------------------------------------

def set_rating(article_id: int, user_id: int, score) -> Article:
    """
    Valida y orquesta el ciclo de vida de un rating:
    - Valida 'score'
    - Upsert en rating_repo (sin commit)
    - Ajusta agregados del artículo y los persiste
    """
    # bool es un subtipo de int en Python: sin la segunda condición, true valdría 1.
    if not isinstance(score, int) or isinstance(score, bool) or not (1 <= score <= 5):
        raise BadRequest("'score' debe ser un entero entre 1 y 5")

    # Transacción única (UoW ligero)
    try:
        # 1) Bloquea/valida artículo
        article = article_service.get_article_for_update(article_id)
        if not article:
            raise NotFound("Artículo no encontrado")

        # 2) Regla de dominio: no puedes puntuar tu propio artículo
        if user_id == article.author_id:
            raise Forbidden("No puedes puntuar tu propio artículo")

        # 3) Upsert rating → (prev, new)
        prev, new = rating_repo.upsert(user_id=user_id, article_id=article_id, score=score)

        # 4) Recalcular agregados
        avg, count = _apply_simple_average(
            prev=prev, new=new, avg=article.rating_avg, count=article.rating_count
        )

        # 5) Persistir agregados
        updated = article_service.update_rating(article, avg=avg, count=count)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    # 6) Publicar el evento después del commit
    publish("rating.changed", {"article_id": article_id, "user_id": user_id, "prev": prev, "new": new})
    return updated


def delete_rating(article_id: int, user_id: int) -> Article:
    """
    DELETE idempotente: si no había rating, no cambia agregados.
    Devuelve el Article actualizado.
    """
    try:
        # 1) Bloquea/valida artículo
        article = article_service.get_article_for_update(article_id)
        if not article:
            raise NotFound("Artículo no encontrado")

        # 2) Borrar rating (prev=None si no existía)
        prev = rating_repo.delete(user_id=user_id, article_id=article_id)

        # 3) Recalcular agregados (no-op si prev es None)
        avg, count = _apply_simple_average(
            prev=prev, new=None, avg=article.rating_avg, count=article.rating_count
        )

        # 4) Persistir agregados (sin commit)
        updated = article_service.update_rating(article, avg=avg, count=count)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    # 5) Publicar el evento después del commit, solo si había una valoración que borrar
    if prev is not None:
        publish("rating.deleted", {"article_id": article_id, "user_id": user_id, "prev": prev})
    return updated


def list_all_scores():
    """Devuelve todos los ratings como (user_id, article_id, score)."""
    return list(rating_repo.iter_all_scores())


def top_rated_articles(user_ids: List[int], *, min_ratings: int, limit: int) -> List[Tuple[int, float, int]]:
    """
    Artículos mejor valorados por un grupo de usuarios, como (article_id, media,
    número de valoraciones del grupo), con al menos min_ratings valoraciones.
    """
    return rating_repo.top_rated_by_users(user_ids, min_ratings=min_ratings, limit=limit)
