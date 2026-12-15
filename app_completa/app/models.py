# app/models.py
from __future__ import annotations

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, Float, String, Text, ForeignKey, Boolean, DateTime,
    UniqueConstraint, CheckConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.types import PickleType

# Inicializa la extensión SQLAlchemy
db = SQLAlchemy()

# ------------------------------------------------
# Modelos de dominio (monolito) - tablas principales
# ------------------------------------------------

class User(db.Model):
    """
    Usuario de la plataforma.
    """
    __tablename__ = 'user'
    user_id       = Column(Integer, primary_key=True)
    username      = Column(String(64), unique=True, nullable=False)
    email         = Column(String(120), unique=True, nullable=True)
    password_hash = Column(String(128), nullable=False)
    is_admin      = Column(Boolean, default=False, nullable=False)

    # Relación con artículos
    articles      = relationship('Article', back_populates='author')

    def to_dict(self):
        """
        Serializa el usuario, sin el hash de la contraseña, para las respuestas de
        autenticación del propio usuario. Fuera de /api/auth se usa
        serialize_public_user (api/serializers.py), solo con user_id y username.
        """
        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "is_admin": self.is_admin
        }


class Article(db.Model):
    __tablename__ = 'article'

    article_id   = Column(Integer, primary_key=True)
    title        = Column(String(255), nullable=False)
    body         = Column(Text, nullable=False)
    summary      = Column(Text, nullable=True)
    author_id    = Column(Integer, ForeignKey('user.user_id'), nullable=False)

    # Agregados de las valoraciones del artículo
    rating_avg   = Column(Float, default=0.0, nullable=False)
    rating_count = Column(Integer, default=0, nullable=False)

    # relaciones
    author     = relationship('User', back_populates='articles')

    def to_dict(self):
        return {
            "article_id": self.article_id,
            "title": self.title,
            "body": self.body,
            "summary": self.summary,
            "author": self.author.username if self.author else None,
        }


# ------------------------------------------------
# Similitud (TF-IDF)
# ------------------------------------------------

class ArticleTokens(db.Model):
    """
    Lista de tokens del artículo tras el preprocesado, guardada con pickle.
    """
    __tablename__ = "article_tokens"

    article_id = Column(Integer, primary_key=True)
    tokens     = Column(PickleType, nullable=False)


# ------------------------------------------------
# Ratings
# ------------------------------------------------

class Rating(db.Model):
    """
    Puntuación individual de un usuario sobre un artículo.
    Hay como máximo una por pareja (user_id, article_id).
    """
    __tablename__ = 'rating'

    # Clave primaria compuesta para garantizar unicidad por usuario y artículo.
    # Las valoraciones de ejemplo son de los 5000 usuarios de la base: los autores
    # (usuarios 1 a 117) y los lectores simulados (118 a 5000).
    user_id    = Column(Integer, primary_key=True)
    article_id = Column(Integer, primary_key=True)

    # Valor del rating (1..5). El rango se valida en la capa de servicio.
    score      = Column(Integer, nullable=False)


# ------------------------------------------------
# Experimentos de títulos (algoritmos bandit)
# ------------------------------------------------

class Experiment(db.Model):
    """
    Experimento de títulos de un artículo. Cada artículo tiene como máximo uno.
    Se crea en estado 'draft' y solo decide títulos en estado 'active'.
    """
    __tablename__ = "experiment"
    # AUTOINCREMENT: SQLite no reutiliza los identificadores de los experimentos borrados.
    __table_args__ = {"sqlite_autoincrement": True}

    experiment_id = Column(Integer, primary_key=True)
    article_id    = Column(Integer, ForeignKey("article.article_id"), unique=True, nullable=False)
    algorithm     = Column(String(32), nullable=False)   # clave de STRATEGIES en algorithms/experiments/logic.py
    status        = Column(String(16), nullable=False, default="draft")

    # Las acciones del bandit: un título por variante, en el orden de su índice (0, 1, ...)
    variants = relationship(
        "ExperimentVariant",
        order_by="ExperimentVariant.variant_index",
        cascade="all, delete-orphan",
    )


class ExperimentVariant(db.Model):
    """Título candidato de un experimento; variant_index es la acción a del bandit."""
    __tablename__ = "experiment_variant"

    experiment_id = Column(Integer, ForeignKey("experiment.experiment_id"), primary_key=True)
    variant_index = Column(Integer, primary_key=True)
    title         = Column(String(255), nullable=False)


class ExperimentDecision(db.Model):
    """
    Una etapa t del bandit: el título (variante A_t) que se mostró a un lector.
    converted es la recompensa R_t: vale False hasta que el lector abre el artículo
    desde ese título. Las impresiones N[a] y las conversiones R[a] de cada variante
    se calculan a partir de este registro.
    """
    __tablename__ = "experiment_decision"
    # AUTOINCREMENT: un decision_id antiguo nunca puede referirse a una decisión nueva de otro
    # experimento, porque SQLite no reutiliza los identificadores de las filas borradas.
    __table_args__ = {"sqlite_autoincrement": True}

    decision_id   = Column(Integer, primary_key=True)
    experiment_id = Column(Integer, ForeignKey("experiment.experiment_id"), nullable=False, index=True)
    variant_index = Column(Integer, nullable=False)
    converted     = Column(Boolean, nullable=False, default=False)
    decided_at    = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


# ------------------------------------------------
# Red social
# ------------------------------------------------

class FriendRequest(db.Model):
    """
    Solicitud de contacto pendiente de requester_id a target_user_id.
    La tabla solo contiene solicitudes pendientes: al aceptarla se borra y se crea
    la amistad en la misma transacción, y al rechazarla o cancelarla se borra.
    """
    __tablename__ = "friend_request"
    __table_args__ = (
        UniqueConstraint("requester_id", "target_user_id", name="uq_friend_request_pair"),
        CheckConstraint("requester_id != target_user_id", name="ck_friend_request_distinct_users"),
        # AUTOINCREMENT: SQLite no reutiliza los identificadores de las solicitudes borradas.
        {"sqlite_autoincrement": True},
    )

    request_id     = Column(Integer, primary_key=True)
    requester_id   = Column(Integer, ForeignKey("user.user_id"), nullable=False)
    target_user_id = Column(Integer, ForeignKey("user.user_id"), nullable=False)

    requester   = relationship("User", foreign_keys=[requester_id])
    target_user = relationship("User", foreign_keys=[target_user_id])


class Friendship(db.Model):
    """
    Amistad entre dos usuarios: cada uno es contacto del otro. La pareja se guarda
    una sola vez y ordenada (user_id < friend_id), así que el contacto de un usuario
    puede estar en cualquiera de las dos columnas.
    """
    __tablename__ = "friendship"
    __table_args__ = (
        UniqueConstraint("user_id", "friend_id", name="uq_friendship_pair"),
        CheckConstraint("user_id < friend_id", name="ck_friendship_user_lt_friend"),
        # AUTOINCREMENT: el identificador de una amistad borrada no pasa a otra amistad.
        {"sqlite_autoincrement": True},
    )

    friendship_id = Column(Integer, primary_key=True)
    user_id       = Column(Integer, ForeignKey("user.user_id"), nullable=False)
    friend_id     = Column(Integer, ForeignKey("user.user_id"), nullable=False)

    user   = relationship("User", foreign_keys=[user_id])
    friend = relationship("User", foreign_keys=[friend_id])
