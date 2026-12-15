# app/repositories/user_repo.py
from __future__ import annotations

from typing import Optional

from app.models import db, User

# -----------------------------
# API de módulo
# -----------------------------

def get_by_id(user_id: int) -> Optional[User]:
    """Obtiene un usuario por PK. Devuelve None si no existe."""
    return db.session.get(User, user_id)


def list_all() -> list[User]:
    """Lista todos los usuarios, ordenados por identificador."""
    return db.session.query(User).order_by(User.user_id).all()


def get_by_username(username: str) -> Optional[User]:
    """Busca un usuario por username."""
    return db.session.query(User).filter_by(username=username).first()


def get_by_email(email: str) -> Optional[User]:
    """Busca un usuario por email."""
    return db.session.query(User).filter_by(email=email).first()


def create(
    *,
    username: str,
    email: Optional[str],
    password_hash: str,
    is_admin: bool = False,
) -> User:
    """
    Crea un usuario nuevo dentro de la transacción activa.
    Lanza IntegrityError si se violan constraints de unicidad.
    (Sin commit; hace flush para validar constraints.)
    """
    user = User(
        username=username,
        email=email,
        password_hash=password_hash,
        is_admin=is_admin,
    )
    db.session.add(user)
    # Valida constraints sin cerrar la transacción (UoW en la capa servicio)
    db.session.flush()
    return user


def update(user: User, **fields) -> User:
    """Actualiza campos existentes del usuario. (Sin commit)"""
    for attr, val in fields.items():
        if hasattr(user, attr):
            setattr(user, attr, val)
    return user


def delete(user: User) -> None:
    """Elimina un usuario. (Sin commit)"""
    db.session.delete(user)
