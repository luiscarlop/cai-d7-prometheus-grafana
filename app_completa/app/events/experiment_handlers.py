# app/events/experiment_handlers.py
"""
Manejador del agente bandit para el evento article.deleted.

El servicio de artículos del núcleo no conoce los experimentos: publica
article.deleted, el mismo evento que reciben los servicios de recomendación, y
bandit_service olvida el experimento del artículo. El resto de su estado lo
actualiza experiments_service con llamadas directas.
"""
from __future__ import annotations

from app.events.bus import subscribe

# bandit_service se importa dentro del manejador, como en rec_handlers.py,
# para no crear un ciclo de importaciones con los servicios que publican eventos.


def _on_article_deleted(payload: dict) -> None:
    from app.services import bandit_service

    # El experimento del artículo ya se borró de la base junto con el artículo.
    bandit_service.remove_article(payload["article_id"])


def register_experiment_handlers() -> None:
    subscribe("article.deleted", _on_article_deleted)
