# app/api/articles.py
from __future__ import annotations

from flask import Blueprint, request, jsonify, url_for
from werkzeug.exceptions import BadRequest
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services import article_service, auth_service

bp = Blueprint("articles", __name__)


@bp.route("", methods=["GET"])
def list_articles():
    author = request.args.get("author")
    if author is None:
        articles = article_service.list_articles()
    else:
        articles = article_service.list_articles_by_author(author)
    return jsonify([a.to_dict() for a in articles])


@bp.route("/<int:article_id>", methods=["GET"])
def get_article(article_id: int):
    article = article_service.get_article_or_404(article_id)
    return jsonify(article.to_dict()), 200


@bp.route("", methods=["POST"])
@jwt_required()  # exige JWT
def create_article():
    identity = get_jwt_identity()
    user = auth_service.require_user(identity)  # 401 si no válido

    data = request.get_json()
    if not isinstance(data, dict):
        raise BadRequest("Se esperaba un objeto JSON")
    
    article = article_service.create_article(data, user)
    resp = jsonify(article.to_dict())
    resp.status_code = 201
    resp.headers["Location"] = url_for("articles.get_article", article_id=article.article_id, _external=True)
    return resp


@bp.route("/<int:article_id>", methods=["PUT"])
@jwt_required() 
def update_article(article_id: int):
    identity = get_jwt_identity()
    user = auth_service.require_user(identity)  # 401 si no válido

    data = request.get_json()
    if not isinstance(data, dict):
        raise BadRequest("Se esperaba un objeto JSON")
    updated = article_service.update_article(article_id=article_id, data=data, user=user)
    return jsonify(updated.to_dict()), 200


@bp.route("/<int:article_id>", methods=["DELETE"])
@jwt_required() 
def delete_article(article_id: int):
    identity = get_jwt_identity()
    user = auth_service.require_user(identity)  # 401 si no válido
    article_service.delete_article(article_id=article_id, user=user)
    return "", 204
