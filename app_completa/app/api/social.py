# app/api/social.py
"""
Rutas del servicio de red social.

Las solicitudes y las amistades tienen identificador propio y se consultan, aceptan
y borran en /api/social/; las listas de un usuario están en /api/users/<id>/, como
sus recomendaciones. Todas exigen JWT, y el servicio comprueba que el usuario
autenticado puede acceder a cada recurso.
"""
from __future__ import annotations

from flask import Blueprint, request, jsonify, url_for
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.exceptions import BadRequest

from app.services import auth_service, social_service
from app.api.serializers import serialize_public_user

bp = Blueprint("social", __name__)


def _request_payload(friend_request) -> dict:
    return {
        "request_id": friend_request.request_id,
        "requester": serialize_public_user(friend_request.requester),
        "target_user": serialize_public_user(friend_request.target_user),
    }


def _friendship_payload(friendship) -> dict:
    return {
        "friendship_id": friendship.friendship_id,
        "users": [serialize_public_user(friendship.user), serialize_public_user(friendship.friend)],
    }


# -------------------------------------------------
# Solicitudes de contacto
# -------------------------------------------------

@bp.route("/social/requests", methods=["POST"])
@jwt_required()
def create_request():
    """Cuerpo: {"target_user_id": <entero>}"""
    user = auth_service.require_user(get_jwt_identity())  # 401 si no válido

    data = request.get_json()
    if not isinstance(data, dict):
        raise BadRequest("Se esperaba un objeto JSON")

    friend_request = social_service.create_request(data=data, user=user)
    resp = jsonify(_request_payload(friend_request))
    resp.status_code = 201
    resp.headers["Location"] = url_for("social.get_request", request_id=friend_request.request_id, _external=True)
    return resp


@bp.route("/social/requests/<int:request_id>", methods=["GET"])
@jwt_required()
def get_request(request_id: int):
    user = auth_service.require_user(get_jwt_identity())
    friend_request = social_service.get_request(request_id=request_id, user=user)
    return jsonify(_request_payload(friend_request)), 200


@bp.route("/social/requests/<int:request_id>/accept", methods=["POST"])
@jwt_required()
def accept_request(request_id: int):
    user = auth_service.require_user(get_jwt_identity())
    friendship = social_service.accept_request(request_id=request_id, user=user)

    resp = jsonify(_friendship_payload(friendship))
    resp.status_code = 201
    resp.headers["Location"] = url_for("social.get_friendship", friendship_id=friendship.friendship_id, _external=True)
    return resp


@bp.route("/social/requests/<int:request_id>", methods=["DELETE"])
@jwt_required()
def delete_request(request_id: int):
    """El destinatario rechaza la solicitud o el solicitante la cancela."""
    user = auth_service.require_user(get_jwt_identity())
    social_service.delete_request(request_id=request_id, user=user)
    return "", 204


@bp.route("/users/<int:user_id>/friend_requests", methods=["GET"])
@jwt_required()
def list_friend_requests(user_id: int):
    """Solicitudes pendientes que ha recibido el usuario."""
    user = auth_service.require_user(get_jwt_identity())
    received = social_service.list_received_requests(user_id=user_id, user=user)
    return jsonify([_request_payload(r) for r in received]), 200


# -------------------------------------------------
# Amistades
# -------------------------------------------------

@bp.route("/users/<int:user_id>/friends", methods=["GET"])
@jwt_required()
def list_friends(user_id: int):
    """Contactos del usuario, cada uno con la amistad que permite borrarlo."""
    user = auth_service.require_user(get_jwt_identity())
    friends = social_service.list_friends(user_id=user_id, user=user)
    return jsonify([
        {"friendship_id": friendship_id, **serialize_public_user(friend)}
        for friendship_id, friend in friends
    ]), 200


@bp.route("/social/friendships/<int:friendship_id>", methods=["GET"])
@jwt_required()
def get_friendship(friendship_id: int):
    user = auth_service.require_user(get_jwt_identity())
    friendship = social_service.get_friendship(friendship_id=friendship_id, user=user)
    return jsonify(_friendship_payload(friendship)), 200


@bp.route("/social/friendships/<int:friendship_id>", methods=["DELETE"])
@jwt_required()
def delete_friendship(friendship_id: int):
    user = auth_service.require_user(get_jwt_identity())
    social_service.delete_friendship(friendship_id=friendship_id, user=user)
    return "", 204
