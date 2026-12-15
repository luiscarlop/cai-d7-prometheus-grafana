# app/repositories/social_repo.py
from __future__ import annotations

from typing import List, Optional, Tuple

from sqlalchemy import and_, or_

from app.models import db, FriendRequest, Friendship, User

# Ninguna función hace commit: la transacción la coordina el servicio, que también
# valida los datos y aplica las reglas de dominio.

# -----------------------------
# Solicitudes de contacto (solo pendientes)
# -----------------------------

def get_request(request_id: int) -> Optional[FriendRequest]:
    return db.session.get(FriendRequest, request_id)


def get_request_between(user_id: int, other_user_id: int) -> Optional[FriendRequest]:
    """Solicitud pendiente entre los dos usuarios, en cualquiera de los dos sentidos."""
    return (
        FriendRequest.query
        .filter(or_(
            and_(FriendRequest.requester_id == user_id, FriendRequest.target_user_id == other_user_id),
            and_(FriendRequest.requester_id == other_user_id, FriendRequest.target_user_id == user_id),
        ))
        .first()
    )


def list_received_requests(user_id: int) -> List[FriendRequest]:
    """
    Solicitudes pendientes dirigidas al usuario, de la más reciente a la más antigua.
    Los nombres de sus dos usuarios se obtienen con las relaciones requester y target_user.
    """
    return (
        FriendRequest.query
        .filter(FriendRequest.target_user_id == user_id)
        .order_by(FriendRequest.request_id.desc())
        .all()
    )


def create_request(*, requester_id: int, target_user_id: int) -> FriendRequest:
    friend_request = FriendRequest(requester_id=requester_id, target_user_id=target_user_id)
    db.session.add(friend_request)
    return friend_request


def delete_request(friend_request: FriendRequest) -> None:
    db.session.delete(friend_request)


# -----------------------------
# Amistades
# -----------------------------

def get_friendship(friendship_id: int) -> Optional[Friendship]:
    return db.session.get(Friendship, friendship_id)


def get_friendship_between(user_id: int, other_user_id: int) -> Optional[Friendship]:
    low, high = sorted((user_id, other_user_id))
    return Friendship.query.filter_by(user_id=low, friend_id=high).one_or_none()


def list_friendship_pairs() -> List[Tuple[int, int]]:
    """Todas las amistades como parejas (user_id, friend_id): los enlaces del grafo de la red social."""
    q = db.session.query(Friendship.user_id, Friendship.friend_id).order_by(Friendship.friendship_id)
    return [(user_id, friend_id) for user_id, friend_id in q]


def list_friends(user_id: int) -> List[Tuple[int, User]]:
    """
    Contactos del usuario como [(friendship_id, contacto)], de la amistad más reciente
    a la más antigua. Como la pareja se guarda ordenada, el usuario puede estar en
    cualquiera de las dos columnas: el contacto es el usuario de la otra.
    """
    return (
        db.session.query(Friendship.friendship_id, User)
        .join(User, or_(
            and_(Friendship.user_id == user_id, User.user_id == Friendship.friend_id),
            and_(Friendship.friend_id == user_id, User.user_id == Friendship.user_id),
        ))
        .order_by(Friendship.friendship_id.desc())
        .all()
    )


def create_friendship(user_id: int, other_user_id: int) -> Friendship:
    """Crea la amistad guardando la pareja ordenada (user_id < friend_id)."""
    low, high = sorted((user_id, other_user_id))
    friendship = Friendship(user_id=low, friend_id=high)
    db.session.add(friendship)
    return friendship


def delete_friendship(friendship: Friendship) -> None:
    db.session.delete(friendship)
