# app/algorithms/social_analysis/__init__.py
"""
Punto de acceso del paquete `social_analysis`:
- `social_client`: instancia única del cliente que mantiene el grafo de la red social.
- `init_social_analysis(app)`: configura el cliente con la configuración de la app.
"""
from __future__ import annotations

from flask import Flask

from .client import SocialAnalysisClient

# Instancia compartida (única) para todo el proceso
social_client = SocialAnalysisClient()


def init_social_analysis(app: Flask) -> None:
    """
    Configura el criterio de centralidad del cliente. El grafo se carga después,
    en create_app, con social_analysis_service.bootstrap().
    """
    social_client.configure(centrality=app.config["SOCIAL_ANALYSIS_CENTRALITY"])


__all__ = ["social_client", "init_social_analysis"]
