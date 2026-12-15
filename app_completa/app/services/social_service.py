# app/services/social_service.py
"""
Servicio de red social: solicitudes de contacto y amistades.

Las solicitudes y las amistades son hechos que se guardan en la transacción de este
servicio. La tabla friend_request solo contiene solicitudes pendientes: aceptar una
la borra y crea la amistad en la misma transacción, y rechazarla o cancelarla la borra.

Cada usuario solo puede consultar sus propias listas y las solicitudes y amistades
en las que participa. Esas reglas se aplican aquí, como en rec_service.

Después del commit que crea o borra una amistad se publica un evento
(friendship.created o friendship.deleted), para que los servicios que mantienen
estado derivado de la red social lo actualicen solo con cambios ya confirmados,
sin que este servicio necesite conocerlos.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from werkzeug.exceptions import BadRequest, Conflict, Forbidden, NotFound

from app.events import publish
from app.models import db, FriendRequest, Friendship, User
from app.repositories import social_repo
from app.services import user_service

_ALLOWED_REQUEST_FIELDS = {"target_user_id"}


# -------------------------------------------------
# Solicitudes de contacto
# -------------------------------------------------

def create_request(*, data: Dict[str, Any], user: User) -> FriendRequest:
    """El usuario solicita contacto al usuario target_user_id."""
    target_user_id = _validate_request_payload(data)
    if target_user_id == user.user_id:
        raise BadRequest("No puede enviarse una solicitud a sí mismo")
    user_service.get_user_or_404(target_user_id)

    if social_repo.get_friendship_between(user.user_id, target_user_id) is not None:
        raise Conflict("Los dos usuarios ya son contactos")
    if social_repo.get_request_between(user.user_id, target_user_id) is not None:
        raise Conflict("Ya hay una solicitud pendiente entre los dos usuarios")

    try:
        friend_request = social_repo.create_request(requester_id=user.user_id, target_user_id=target_user_id)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return friend_request


def get_request(*, request_id: int, user: User) -> FriendRequest:
    return _get_own_request(request_id, user)


def list_received_requests(*, user_id: int, user: User) -> List[FriendRequest]:
    if user.user_id != user_id:
        raise Forbidden("Solo puede consultar sus propias solicitudes")
    return social_repo.list_received_requests(user_id)


def accept_request(*, request_id: int, user: User) -> Friendship:
    """El destinatario acepta: la solicitud se sustituye por la amistad en la misma transacción."""
    friend_request = _get_own_request(request_id, user)
    if friend_request.target_user_id != user.user_id:
        raise Forbidden("Solo el destinatario puede aceptar la solicitud")

    try:
        friendship = social_repo.create_friendship(friend_request.requester_id, friend_request.target_user_id)
        social_repo.delete_request(friend_request)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    publish("friendship.created", _friendship_event(friendship))
    return friendship


def delete_request(*, request_id: int, user: User) -> None:
    """El destinatario rechaza la solicitud o el solicitante la cancela."""
    friend_request = _get_own_request(request_id, user)
    try:
        social_repo.delete_request(friend_request)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


# -------------------------------------------------
# Amistades
# -------------------------------------------------

def list_friends(*, user_id: int, user: User) -> List[Tuple[int, User]]:
    """Contactos del usuario como [(friendship_id, contacto)]."""
    if user.user_id != user_id:
        raise Forbidden("Solo puede consultar sus propios contactos")
    return social_repo.list_friends(user_id)


def get_friendship(*, friendship_id: int, user: User) -> Friendship:
    return _get_own_friendship(friendship_id, user)


def delete_friendship(*, friendship_id: int, user: User) -> None:
    """Cualquiera de los dos contactos puede borrar la amistad."""
    friendship = _get_own_friendship(friendship_id, user)
    # Los datos del evento se leen antes de borrar la fila.
    event = _friendship_event(friendship)
    try:
        social_repo.delete_friendship(friendship)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    publish("friendship.deleted", event)


# -------------------------------------------------
# Utilidades internas
# -------------------------------------------------

def _get_own_request(request_id: int, user: User) -> FriendRequest:
    """La solicitud debe existir y el usuario debe ser su solicitante o su destinatario."""
    friend_request = social_repo.get_request(request_id)
    if friend_request is None:
        raise NotFound("Solicitud no encontrada")
    if user.user_id not in (friend_request.requester_id, friend_request.target_user_id):
        raise Forbidden("Solo pueden acceder a la solicitud sus dos usuarios")
    return friend_request


def _get_own_friendship(friendship_id: int, user: User) -> Friendship:
    """La amistad debe existir y el usuario debe ser uno de sus dos contactos."""
    friendship = social_repo.get_friendship(friendship_id)
    if friendship is None:
        raise NotFound("Amistad no encontrada")
    if user.user_id not in (friendship.user_id, friendship.friend_id):
        raise Forbidden("Solo pueden acceder a la amistad sus dos contactos")
    return friendship


def _friendship_event(friendship: Friendship) -> Dict[str, Any]:
    """Datos de la amistad que necesitan los servicios que mantienen el grafo de la red."""
    return {
        "friendship_id": friendship.friendship_id,
        "user_id": friendship.user_id,
        "friend_id": friendship.friend_id,
    }


def _validate_request_payload(data: Dict[str, Any]) -> int:
    unknown = set(data) - _ALLOWED_REQUEST_FIELDS
    if unknown:
        raise BadRequest(f"Campos no permitidos: {', '.join(sorted(unknown))}")
    if "target_user_id" not in data:
        raise BadRequest("Faltan campos: target_user_id")

    target_user_id = data["target_user_id"]
    # bool es un subtipo de int en Python: sin la segunda condición, true valdría 1.
    if not isinstance(target_user_id, int) or isinstance(target_user_id, bool):
        raise BadRequest("'target_user_id' debe ser un entero")
    return target_user_id
