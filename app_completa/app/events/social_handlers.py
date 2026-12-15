# app/events/social_handlers.py
"""
Manejadores que mantienen actualizado el análisis de la red social.

social_service guarda las amistades y publica friendship.created y
friendship.deleted después del commit; social_analysis_service actualiza con ellos
el grafo en memoria. Así, el servicio de red social no necesita conocer al de análisis.
"""
from __future__ import annotations

from app.events.bus import subscribe

# social_analysis_service se importa dentro de cada manejador, como en rec_handlers.py,
# para no crear un ciclo de importaciones con los servicios que publican eventos.


def _on_friendship_created(payload: dict) -> None:
    from app.services import social_analysis_service

    social_analysis_service.add_friendship(payload["user_id"], payload["friend_id"])


def _on_friendship_deleted(payload: dict) -> None:
    from app.services import social_analysis_service

    social_analysis_service.remove_friendship(payload["user_id"], payload["friend_id"])


def register_social_handlers() -> None:
    subscribe("friendship.created", _on_friendship_created)
    subscribe("friendship.deleted", _on_friendship_deleted)
