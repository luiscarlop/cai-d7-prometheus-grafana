# app/algorithms/similarity/__init__.py
"""
Punto de acceso del paquete `similarity`:
- `sim_client`: instancia única del cliente de similitud (estado en memoria).
- `init_similarity(app)`: configura el cliente con el almacén de artefactos de la app.
"""
from __future__ import annotations

from flask import Flask

from .artifact_store import TfidfArtifactStore
from .client import SimilarityClient

# Instancia compartida (única) para todo el proceso
sim_client = SimilarityClient()


def init_similarity(app: Flask) -> None:
    """Configura el cliente de similitud con la configuración de la app."""
    sim_client.configure(
        TfidfArtifactStore(app.config["TFIDF_ARTIFACT_DIR"]),
        max_features=app.config["TFIDF_MAX_FEATURES"],
        ngram_range=app.config["TFIDF_NGRAM_RANGE"],
        nn_neighbors=app.config["TFIDF_NN_NEIGHBORS"],
    )


__all__ = ["sim_client", "init_similarity"]
