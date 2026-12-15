# app/algorithms/collaborative/client.py
"""Cliente con estado que genera recomendaciones CF a partir de las valoraciones."""

from __future__ import annotations

from typing import Dict, Iterable, List, Tuple

from app.algorithms.collaborative import logic


class CollaborativeClientNotReady(RuntimeError):
    """Se lanza al pedir recomendaciones antes de entrenar el modelo."""


class CollaborativeClient:
    """
    Mantiene en memoria las valoraciones y las recomendaciones de cada usuario.

    Para no repetir la SVD con cada valoración, el modelo se reentrena cada
    RETRAIN_EVERY cambios. Hasta entonces, las recomendaciones no reflejan
    los cambios más recientes.
    """

    RETRAIN_EVERY = 10

    def __init__(self) -> None:
        self._factors = 50
        self._ratings: Dict[Tuple[int, int], float] = {}
        self._recommendations: Dict[int, List[int]] | None = None
        self._pending_changes = 0

    def configure(self, *, factors: int) -> None:
        """Fija el número de factores latentes de la SVD."""
        self._factors = factors

    # ------------------------------------------------------------------
    # Entrenamiento
    # ------------------------------------------------------------------

    def load_ratings(self, ratings: Iterable[Tuple[int, int, float]]) -> None:
        """Sustituye las valoraciones en memoria por las tuplas (user_id, article_id, score)."""
        self._ratings = {(user_id, article_id): score for user_id, article_id, score in ratings}

    def update_predictions(self) -> None:
        """Reentrena el modelo con las valoraciones en memoria y recalcula las recomendaciones."""
        self._pending_changes = 0
        if not self._ratings:
            self._recommendations = None
            return

        Y, user_ids, article_ids = logic.build_rating_matrix(self._ratings)
        top_indices = logic.generate_topk_predictions(Y=Y, factors=self._factors)
        self._recommendations = logic.build_predictions_for_user(top_indices, user_ids, article_ids)

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------

    def get_recommendations(self, user_id: int, limit: int) -> List[int]:
        """IDs recomendados al usuario. Lanza KeyError si el modelo no incluye al usuario."""
        if self._recommendations is None:
            raise CollaborativeClientNotReady("El modelo de filtrado colaborativo no está entrenado")
        return self._recommendations[user_id][:limit]

    # ------------------------------------------------------------------
    # Cambios en las valoraciones
    # ------------------------------------------------------------------

    def upsert_rating(self, user_id: int, article_id: int, score: float) -> None:
        """Inserta o actualiza una valoración."""
        self._ratings[(user_id, article_id)] = score
        self._register_change()

    def delete_rating(self, user_id: int, article_id: int) -> None:
        """Elimina una valoración existente."""
        del self._ratings[(user_id, article_id)]
        self._register_change()

    def delete_article(self, article_id: int) -> None:
        """Elimina las valoraciones de un artículo borrado."""
        for key in [key for key in self._ratings if key[1] == article_id]:
            del self._ratings[key]
        self._register_change()

    def _register_change(self) -> None:
        self._pending_changes += 1
        if self._pending_changes >= self.RETRAIN_EVERY:
            self.update_predictions()
