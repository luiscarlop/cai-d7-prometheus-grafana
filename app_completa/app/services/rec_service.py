# app/services/rec_service.py
from typing import List

from werkzeug.exceptions import Forbidden, NotFound, ServiceUnavailable

from app.algorithms.similarity import sim_client
from app.algorithms.collaborative import collab_client, CollaborativeClientNotReady
from app.models import db, Article, User
from app.repositories import similarity_repo
from app.services import article_service, rating_service


# ---------------------------
# Similarity Recommendations
# ---------------------------

def get_similar(article_id: int, limit: int) -> List[Article]:
    article_service.get_article_or_404(article_id)

    ids = sim_client.similar_to(article_id, k=limit)

    articles = [article_service.get_article(aid) for aid in ids]
    return [a for a in articles if a is not None]


def ingest_article(article_id: int, title: str, body: str) -> None:
    """Guarda los tokens del artículo y lo incorpora al índice de similitud."""
    tokens = save_article_tokens(article_id, title, body)
    sim_client.index_article(article_id, tokens)


def save_article_tokens(article_id: int, title: str, body: str) -> List[str]:
    """Preprocesa el título y el cuerpo del artículo y guarda sus tokens."""
    tokens = sim_client.extract_tokens(f"{title} {body}")
    try:
        similarity_repo.upsert_tokens(article_id, tokens)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return tokens


def remove_article(article_id: int) -> None:
    """Quita el artículo borrado de los servicios de recomendación."""
    try:
        similarity_repo.delete_tokens(article_id)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    sim_client.remove_article(article_id)
    # Sus valoraciones ya se borraron de la base junto con el artículo.
    collab_client.delete_article(article_id)


def rebuild_similarity_index() -> tuple[int, int]:
    """Reentrena el índice TF-IDF con los tokens guardados de todos los artículos."""
    return sim_client.rebuild_index(list(similarity_repo.list_all_tokens()))


# ---------------------------
# CF Recommendations
# ---------------------------

def bootstrap_collaborative_model() -> None:
    """Carga las valoraciones de la base y entrena el modelo colaborativo."""
    collab_client.load_ratings(rating_service.list_all_scores())
    collab_client.update_predictions()


def get_recommendations(*, user: User, user_id: int, limit: int) -> List[Article]:
    """Devuelve artículos recomendados vía filtrado colaborativo."""
    # Cada usuario solo puede consultar sus propias recomendaciones.
    if user.user_id != user_id:
        raise Forbidden("Solo puede consultar sus propias recomendaciones")

    try:
        rec_ids = collab_client.get_recommendations(user_id=user_id, limit=limit)
    except CollaborativeClientNotReady as exc:
        # create_app entrena el modelo; solo falta si la base no tiene valoraciones.
        raise ServiceUnavailable("El modelo de filtrado colaborativo no está disponible") from exc
    except KeyError as exc:
        # El modelo solo incluye a los usuarios con valoraciones en el último entrenamiento.
        raise NotFound(f"Usuario {user_id} sin recomendaciones disponibles") from exc

    articles = [article_service.get_article(aid) for aid in rec_ids]
    return [a for a in articles if a is not None]


def upsert_rating(user_id: int, article_id: int, score: float) -> None:
    """Comunica al modelo colaborativo una valoración nueva o modificada."""
    collab_client.upsert_rating(user_id=user_id, article_id=article_id, score=score)


def delete_rating(user_id: int, article_id: int) -> None:
    """Comunica al modelo colaborativo una valoración eliminada."""
    collab_client.delete_rating(user_id=user_id, article_id=article_id)
