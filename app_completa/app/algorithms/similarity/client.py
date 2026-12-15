# app/algorithms/similarity/client.py
from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

from scipy.sparse import csr_matrix

from app.algorithms.similarity import logic
from app.algorithms.similarity.artifact_store import TfidfArtifactStore


class SimilarityClient:
    """
    Índice de similitud TF-IDF en memoria.

    Al configurarlo carga los artefactos del almacén. Cada cambio del índice
    (artículo nuevo, editado o borrado) se guarda también en el almacén, para que
    se conserve al reiniciar la aplicación.
    """

    def __init__(self) -> None:
        self._store: TfidfArtifactStore | None = None
        self._max_features = 5000
        self._ngram_range: Tuple[int, int] = (1, 2)
        self._nn_neighbors = 50
        self._stop_words = None
        self._lemmatizer = None
        self._vectorizer = None
        self._matrix: csr_matrix | None = None
        self._article_ids: List[int] = []
        self._id_to_index: Dict[int, int] = {}
        self._nn = None

    def configure(
        self,
        store: TfidfArtifactStore,
        *,
        max_features: int,
        ngram_range: Tuple[int, int],
        nn_neighbors: int,
    ) -> None:
        """Fija los hiperparámetros y carga los artefactos del almacén."""
        missing = store.missing_files()
        if missing:
            raise RuntimeError(
                f"Faltan artefactos TF-IDF en {store.base_dir}: {', '.join(missing)}"
            )

        self._store = store
        self._max_features = max_features
        self._ngram_range = ngram_range
        self._nn_neighbors = nn_neighbors

        resources = store.load_nltk_resources()
        self._stop_words = resources["stop_words"]
        self._lemmatizer = resources["lemmatizer"]
        self._vectorizer = store.load_vectorizer()
        self._set_index(store.load_matrix(), store.load_article_ids())

    # ------------------------------------------------------------------
    # API principal
    # ------------------------------------------------------------------

    def similar_to(self, article_id: int, k: int = 10) -> List[int]:
        """IDs de los k artículos más similares; lista vacía si no está indexado."""
        idx = self._id_to_index.get(article_id)
        if idx is None:
            return []
        return logic.topk_from_index(self._matrix, self._nn, self._article_ids, idx, k=k)

    def extract_tokens(self, text: str) -> List[str]:
        return logic.preprocess(text, stop_words=self._stop_words, lemmatizer=self._lemmatizer)

    def index_article(self, article_id: int, tokens: Sequence[str]) -> None:
        """Añade el vector del artículo al índice o sustituye el que tenía."""
        vec = logic.transform_tokens(tokens, self._vectorizer)
        idx = self._id_to_index.get(article_id)
        if idx is None:
            matrix, article_ids = logic.add_vector_to_index(
                self._matrix, self._article_ids, vec, article_id
            )
        else:
            matrix = logic.replace_vector_in_index(self._matrix, idx, vec)
            article_ids = self._article_ids
        self._set_index(matrix, article_ids)
        self._save_index()

    def remove_article(self, article_id: int) -> None:
        idx = self._id_to_index.get(article_id)
        if idx is None:
            return
        matrix, article_ids = logic.remove_vector_from_index(self._matrix, self._article_ids, idx)
        self._set_index(matrix, article_ids)
        self._save_index()

    def rebuild_index(self, corpus: Sequence[Tuple[int, Sequence[str]]]) -> Tuple[int, int]:
        """
        Reentrena el vectorizador TF-IDF con el corpus (article_id, tokens)
        y guarda todos los artefactos. Devuelve la forma de la matriz.
        """
        article_ids = [aid for aid, _ in corpus]
        corpus_texts = [logic.join_tokens(tokens) for _, tokens in corpus]
        vectorizer, matrix = logic.fit_tfidf(
            corpus_texts,
            max_features=self._max_features,
            ngram_range=self._ngram_range,
        )

        self._vectorizer = vectorizer
        self._store.save_vectorizer(vectorizer)
        self._set_index(matrix, article_ids)
        self._save_index()
        return matrix.shape

    # ------------------------------------------------------------------
    # Utilidades internas
    # ------------------------------------------------------------------

    def _set_index(self, matrix: csr_matrix, article_ids: Sequence[int]) -> None:
        """Actualiza la matriz y los IDs y reajusta el modelo de vecinos."""
        self._matrix = matrix
        self._article_ids = list(article_ids)
        self._id_to_index = {aid: idx for idx, aid in enumerate(self._article_ids)}
        self._nn = logic.fit_nn(self._matrix, n_neighbors=self._nn_neighbors)

    def _save_index(self) -> None:
        self._store.save_matrix(self._matrix)
        self._store.save_article_ids(self._article_ids)
