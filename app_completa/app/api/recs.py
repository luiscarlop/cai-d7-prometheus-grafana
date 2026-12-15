# app/api/recs.py

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.services import auth_service, rec_service
from app.api.params import parse_limit
from app.api.serializers import serialize_article_list_items

bp = Blueprint('recs', __name__)

@bp.route('/articles/<int:article_id>/similars', methods=['GET'])
def get_similar_articles(article_id):
    """
    Devuelve artículos similares al dado (TF-IDF).
    Parámetros de query:
      - limit: número máximo de resultados (int, por defecto 10)
    """
    limit = parse_limit(request.args.get("limit"))

    recs = rec_service.get_similar(article_id=article_id, limit=limit)

    payload = serialize_article_list_items(recs)
    return jsonify(payload), 200

@bp.route('/users/<int:user_id>/recommendations', methods=['GET'])
@jwt_required()
def get_user_recommendations(user_id):
    """
    Devuelve recomendaciones CF para un usuario. Exige JWT: cada usuario
    solo puede consultar las suyas.
    Parámetros de query:
      - limit: número máximo de resultados (int, por defecto 10)
    """
    user = auth_service.require_user(get_jwt_identity())  # 401 si no válido
    limit = parse_limit(request.args.get("limit"))

    recs = rec_service.get_recommendations(user=user, user_id=user_id, limit=limit)

    payload = serialize_article_list_items(recs)
    return jsonify(payload), 200
