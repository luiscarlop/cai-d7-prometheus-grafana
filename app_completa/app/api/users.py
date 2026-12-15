# app/api/users.py
from __future__ import annotations

from flask import Blueprint, request, jsonify

from app.services import user_service
from app.api.serializers import serialize_public_user

bp = Blueprint("users", __name__)

# Consultas públicas: solo devuelven los datos públicos de cada usuario.


@bp.route("", methods=["GET"])
def list_users():
    username = request.args.get("username")
    if username is None:
        users = user_service.list_users()
    else:
        users = user_service.list_users_by_username(username)
    return jsonify([serialize_public_user(u) for u in users])


@bp.route("/<int:user_id>", methods=["GET"])
def get_user(user_id: int):
    user = user_service.get_user_or_404(user_id)
    return jsonify(serialize_public_user(user)), 200
