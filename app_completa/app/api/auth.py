# app/api/auth.py
from __future__ import annotations
from flask import Blueprint, request, jsonify
from flask_jwt_extended import JWTManager, jwt_required, get_jwt_identity
from werkzeug.exceptions import BadRequest

from app.services import auth_service

bp = Blueprint("auth", __name__)
jwt = JWTManager()

@bp.route("/register", methods=["POST"])
def register():
    data = request.get_json()  # 400 si el JSON está mal formado; 415 si no es JSON
    if not isinstance(data, dict):
        raise BadRequest("Se esperaba un objeto JSON")
    unknown = set(data) - {"username", "email", "password"}
    if unknown:
        raise BadRequest(f"Campos no permitidos: {', '.join(sorted(unknown))}")

    user = auth_service.register_user(
        username=data.get("username"),
        email=data.get("email"),
        password=data.get("password"),
    )
    token = auth_service.create_token(user.user_id)
    return jsonify({"user": user.to_dict(), "access_token": token}), 201

@bp.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    if not isinstance(data, dict):
        raise BadRequest("Se esperaba un objeto JSON")
    unknown = set(data) - {"username", "password"}
    if unknown:
        raise BadRequest(f"Campos no permitidos: {', '.join(sorted(unknown))}")

    user = auth_service.authenticate_user(
        username=data.get("username"),
        password=data.get("password"),
    )
    token = auth_service.create_token(user.user_id)
    return jsonify({"user": user.to_dict(), "access_token": token}), 200

@bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    identity = get_jwt_identity()          # normalmente string
    user = auth_service.require_user(identity)  # 401 si el usuario ya no existe
    return jsonify({"user": user.to_dict()}), 200

@bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    # Confirma la petición, pero no revoca el JWT: seguirá válido hasta expirar.
    return jsonify({"status": "ok"}), 200
