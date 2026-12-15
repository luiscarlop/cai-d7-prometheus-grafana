# app/api/rating.py
from __future__ import annotations

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.exceptions import BadRequest

from app.services import auth_service, rating_service, article_service

bp = Blueprint("ratings", __name__)


def _rating_summary(article) -> dict:
    return {
        "article_id": article.article_id,
        "rating_avg": article.rating_avg,
        "rating_count": article.rating_count,
    }


@bp.route("/<int:article_id>/rating", methods=["PUT"])
@jwt_required()
def put_rating(article_id: int):
    identity = get_jwt_identity()
    user = auth_service.require_user(identity)

    data = request.get_json()
    if not isinstance(data, dict):
        raise BadRequest("Se esperaba un objeto JSON")
    unknown = set(data) - {"score"}
    if unknown:
        raise BadRequest(f"Campos no permitidos: {', '.join(sorted(unknown))}")

    updated_article = rating_service.set_rating(
        article_id=article_id,
        user_id=user.user_id,
        score=data.get("score"),
    )
    return jsonify(_rating_summary(updated_article)), 200


@bp.route("/<int:article_id>/rating", methods=["DELETE"])
@jwt_required()
def delete_rating(article_id: int):
    identity = get_jwt_identity()
    user = auth_service.require_user(identity)

    rating_service.delete_rating(article_id=article_id, user_id=user.user_id)
    return "", 204


@bp.route("/<int:article_id>/rating", methods=["GET"])
def get_rating(article_id: int):
    article = article_service.get_article_or_404(article_id)
    return jsonify(_rating_summary(article)), 200
