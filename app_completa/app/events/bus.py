# app/events/bus.py
"""
Bus de eventos en memoria.

Los servicios publican eventos de dominio (por ejemplo, "article.created") y los
servicios que mantienen estado derivado en memoria se suscriben a ellos: los de
recomendación; para "article.deleted", el agente bandit, y para "friendship.created"
y "friendship.deleted", el análisis de red social. Así, el servicio que publica un
evento no necesita conocer qué servicios reaccionan a sus cambios.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable, Dict, List

from flask import current_app

Handler = Callable[[dict], None]

_subscribers: Dict[str, List[Handler]] = defaultdict(list)


def clear_subscribers() -> None:
    """Elimina todas las suscripciones."""
    _subscribers.clear()


def subscribe(event_name: str, handler: Handler) -> None:
    """Registra un manejador para un evento de dominio."""
    _subscribers[event_name].append(handler)


def publish(event_name: str, payload: dict) -> None:
    """
    Ejecuta de forma síncrona los manejadores del evento.

    Se publica después del commit, cuando el cambio ya está guardado. Por eso un
    fallo en un manejador se registra con su traza en el log, pero no se propaga:
    el cliente no debe recibir un error por una operación que sí se ha realizado.
    """
    for handler in _subscribers[event_name]:
        try:
            handler(payload)
        except Exception:
            current_app.logger.exception("Error en un manejador del evento '%s'", event_name)
