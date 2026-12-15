# app/services/auth_service.py
from __future__ import annotations
from typing import Optional

from werkzeug.exceptions import BadRequest, Conflict, Unauthorized
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token

from sqlalchemy.exc import IntegrityError
from app.repositories import user_repo
from app.models import db, User  # para transacciones

# ---------- Registro / Login / JWT ----------

def register_user(username: str, email: Optional[str], password: str):
    if not isinstance(username, str):
        raise BadRequest("'username' debe ser texto")
    uname = username.strip()
    if not uname:
        raise BadRequest("El nombre de usuario no puede estar vacío")
    if len(uname) > 64:
        raise BadRequest("'username' supera 64 caracteres")
    if email is not None and not isinstance(email, str):
        raise BadRequest("'email' debe ser texto o null")
    email_norm = (email.strip().lower() or None) if email is not None else None
    if email_norm is not None and len(email_norm) > 120:
        raise BadRequest("'email' supera 120 caracteres")
    if not isinstance(password, str) or not password.strip():
        raise BadRequest("La contraseña no puede estar vacía")

    if user_repo.get_by_username(uname):
        raise Conflict("El nombre de usuario ya existe")
    if email_norm and user_repo.get_by_email(email_norm):
        raise Conflict("El email ya está registrado")

    pw_hash = generate_password_hash(password)
    try:
        user = user_repo.create(
            username=uname,
            email=email_norm,
            password_hash=pw_hash,
        )
        db.session.commit()
        return user
    except IntegrityError as exc:
        db.session.rollback()
        raise Conflict("El nombre de usuario o el email ya existe") from exc

def authenticate_user(username: str, password: str):
    if not isinstance(username, str):
        raise BadRequest("'username' debe ser texto")
    uname = username.strip()
    if not uname:
        raise BadRequest("'username' es obligatorio")
    if len(uname) > 64:
        raise BadRequest("'username' supera 64 caracteres")
    if not isinstance(password, str) or not password.strip():
        raise BadRequest("'password' es obligatorio")

    user = user_repo.get_by_username(uname)
    if not user or not check_password_hash(user.password_hash, password):
        raise Unauthorized("Credenciales inválidas")
    return user

def create_token(user_id: int):
    # En flask-jwt-extended v4, identity debe ser string.
    # Sin expires_delta, la extensión aplica JWT_ACCESS_TOKEN_EXPIRES.
    return create_access_token(identity=str(user_id))

# ---------- Helpers de identidad ----------

def get_user_or_none(identity) -> Optional[User]:
    """Convierte identity (string del JWT) a int y devuelve el User o None."""
    if identity is None:
        return None
    try:
        uid = int(identity)
    except (TypeError, ValueError):
        return None
    return user_repo.get_by_id(uid)

def require_user(identity) -> "User":
    """Como get_user_or_none, pero lanza 401 si no existe o no es válido."""
    user = get_user_or_none(identity)
    if not user:
        raise Unauthorized("Autenticación requerida")
    return user

# ----------  autorización de dominio ----------

def can_edit_article(user, article) -> bool:
    if not user or not article:
        return False
    return user.user_id == article.author_id
