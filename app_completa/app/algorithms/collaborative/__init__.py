# app/algorithms/collaborative/__init__.py
"""
Punto de acceso del paquete `collaborative`:
- `collab_client`: instancia única del cliente de filtrado colaborativo.
- `init_collaborative(app)`: configura el cliente con la configuración de la app.
"""
from __future__ import annotations

from flask import Flask

from .client import CollaborativeClient, CollaborativeClientNotReady

# Instancia compartida (única) para todo el proceso
collab_client = CollaborativeClient()


def init_collaborative(app: Flask) -> None:
    """
    Configura el cliente de filtrado colaborativo. El modelo se entrena después,
    en create_app, con rec_service.bootstrap_collaborative_model().
    """
    collab_client.configure(factors=app.config["SVD_FACTORS"])


__all__ = ["collab_client", "init_collaborative", "CollaborativeClientNotReady"]
