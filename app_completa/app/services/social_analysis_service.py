# app/services/social_analysis_service.py
"""
Servicio de análisis de red social: sugerencias de contacto, usuarios más centrales
de la comunidad de un usuario y artículos mejor valorados en ella.

El grafo de la red social, la centralidad de los usuarios y las comunidades son
estado derivado de las amistades que guarda social_service. Se mantienen en
memoria en el cliente de algoritmos (social_client):

- Al arrancar la aplicación, bootstrap() carga todas las amistades de la base y
  calcula el análisis.
- Después, los manejadores de events/social_handlers.py lo actualizan tras cada
  commit que crea o borra una amistad (eventos friendship.created y friendship.deleted).

Como la base es la fuente de verdad, el estado en memoria se reconstruye al reiniciar
la aplicación. Cada usuario solo puede consultar su propio análisis, como sus
recomendaciones; esa regla se aplica aquí.
"""
from __future__ import annotations

from typing import List, Tuple

from flask import current_app
from werkzeug.exceptions import Forbidden

from app.algorithms.social_analysis import social_client
from app.models import Article, User
from app.repositories import social_repo
from app.services import article_service, rating_service, user_service


# ---------------------------
# Reconstrucción y actualización del grafo
# ---------------------------

def bootstrap() -> None:
    """Carga en el grafo las amistades de la base y calcula el análisis."""
    social_client.load_friendships(social_repo.list_friendship_pairs())


def add_friendship(user_id: int, friend_id: int) -> None:
    """Incorpora al grafo una amistad nueva (evento friendship.created)."""
    social_client.add_friendship(user_id, friend_id)


def remove_friendship(user_id: int, friend_id: int) -> None:
    """Quita del grafo una amistad borrada (evento friendship.deleted)."""
    social_client.remove_friendship(user_id, friend_id)


# ---------------------------
# Consultas
# ---------------------------

def get_friend_suggestions(*, user: User, user_id: int, limit: int) -> List[Tuple[User, int]]:
    """Usuarios que aún no son contactos del usuario, con sus contactos en común."""
    if user.user_id != user_id:
        raise Forbidden("Solo puede consultar sus propias sugerencias de contacto")

    return [
        (user_service.get_user_or_404(candidate_id), common_friends)
        for candidate_id, common_friends in social_client.friend_suggestions(user_id, limit)
    ]


def get_central_users(*, user: User, user_id: int, limit: int) -> List[Tuple[User, float]]:
    """Usuarios más centrales de la comunidad del usuario, con su centralidad."""
    if user.user_id != user_id:
        raise Forbidden("Solo puede consultar los usuarios centrales de su comunidad")

    return [
        (user_service.get_user_or_404(member_id), centrality)
        for member_id, centrality in social_client.central_users(user_id, limit)
    ]


def get_top_articles(*, user: User, user_id: int, limit: int) -> List[Tuple[Article, float, int]]:
    """
    Artículos mejor valorados por la comunidad del usuario, como (artículo, media,
    número de valoraciones), contando solo las valoraciones de sus miembros.
    """
    if user.user_id != user_id:
        raise Forbidden("Solo puede consultar los artículos mejor valorados de su comunidad")

    members = social_client.community_members(user_id)
    if not members:
        # Un usuario sin contactos no pertenece a ninguna comunidad.
        return []

    scored_articles = rating_service.top_rated_articles(
        members,
        min_ratings=current_app.config["SOCIAL_ANALYSIS_MIN_RATINGS"],
        limit=limit,
    )
    return [
        (article_service.get_article_or_404(article_id), avg_score, rating_count)
        for article_id, avg_score, rating_count in scored_articles
    ]
