# app/services/user_service.py
"""
Consulta de usuarios. Los datos públicos de un usuario son su identificador y su
nombre; el registro, el inicio de sesión y la identidad del JWT están en auth_service.
"""
from __future__ import annotations

from typing import List

from werkzeug.exceptions import NotFound

from app.models import User
from app.repositories import user_repo


def list_users() -> List[User]:
    return user_repo.list_all()


def list_users_by_username(username: str) -> List[User]:
    """Lista con el usuario de ese nombre, o vacía: el mismo formato que el filtro ?author= de los artículos."""
    user = user_repo.get_by_username(username)
    return [user] if user else []


def get_user_or_404(user_id: int) -> User:
    user = user_repo.get_by_id(user_id)
    if not user:
        raise NotFound("Usuario no encontrado")
    return user
