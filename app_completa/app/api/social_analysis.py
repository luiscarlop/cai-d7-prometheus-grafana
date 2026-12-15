# app/api/social_analysis.py
"""
Rutas del servicio de análisis de red social.

Las tres exigen JWT, y cada usuario solo puede consultar su propio análisis, como
sus recomendaciones; el servicio comprueba esa regla. Un usuario sin contactos no
pertenece a ninguna comunidad y recibe listas vacías.
"""
from __future__ import annotations

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.services import auth_service, social_analysis_service
from app.api.params import parse_limit
from app.api.serializers import serialize_article_list_item, serialize_public_user

bp = Blueprint("social_analysis", __name__)


@bp.route("/users/<int:user_id>/friend_suggestions", methods=["GET"])
@jwt_required()
def get_friend_suggestions(user_id: int):
    """
    Usuarios que aún no son contactos de user_id, ordenados por el número de
    contactos que tienen en común con él.
    Parámetros de query:
      - limit: número máximo de resultados (int, por defecto 10)
    """
    user = auth_service.require_user(get_jwt_identity())  # 401 si no válido
    limit = parse_limit(request.args.get("limit"))

    suggestions = social_analysis_service.get_friend_suggestions(user=user, user_id=user_id, limit=limit)
    return jsonify([
        {**serialize_public_user(candidate), "common_friends": common_friends}
        for candidate, common_friends in suggestions
    ]), 200


@bp.route("/users/<int:user_id>/community/central_users", methods=["GET"])
@jwt_required()
def get_central_users(user_id: int):
    """
    Usuarios más centrales de la comunidad de user_id, con el criterio de
    centralidad de config.py.
    Parámetros de query:
      - limit: número máximo de resultados (int, por defecto 10)
    """
    user = auth_service.require_user(get_jwt_identity())
    limit = parse_limit(request.args.get("limit"))

    central_users = social_analysis_service.get_central_users(user=user, user_id=user_id, limit=limit)
    return jsonify([
        {**serialize_public_user(member), "centrality": centrality}
        for member, centrality in central_users
    ]), 200


@bp.route("/users/<int:user_id>/community/top_articles", methods=["GET"])
@jwt_required()
def get_top_articles(user_id: int):
    """
    Artículos mejor valorados por la comunidad de user_id, con el formato de
    similares y recomendaciones, más la media (avg_score) y el número de
    valoraciones (rating_count) de los usuarios de la comunidad.
    Parámetros de query:
      - limit: número máximo de resultados (int, por defecto 10)
    """
    user = auth_service.require_user(get_jwt_identity())
    limit = parse_limit(request.args.get("limit"))

    top_articles = social_analysis_service.get_top_articles(user=user, user_id=user_id, limit=limit)
    return jsonify([
        {**serialize_article_list_item(article), "avg_score": avg_score, "rating_count": rating_count}
        for article, avg_score, rating_count in top_articles
    ]), 200
