# app/algorithms/similarity/artifact_store.py
"""Lectura y escritura de los artefactos TF-IDF en disco."""

from __future__ import annotations

import os
import pickle
from pathlib import Path
from typing import Any, Callable, Dict, List

from scipy.sparse import csr_matrix, load_npz, save_npz
from sklearn.feature_extraction.text import TfidfVectorizer


class TfidfArtifactStore:
    """
    Artefactos que genera el notebook y que usa el servicio de similitud:
    - tfidf_vectorizer.pkl: vectorizador TF-IDF ajustado al corpus.
    - tfidf_matrix.npz: matriz TF-IDF, una fila por artículo.
    - article_ids.pkl: article_id de cada fila de la matriz.
    - nltk_resources.pkl: stopwords y lematizador usados en el preprocesado.
    """

    VECTORIZER_FILE = "tfidf_vectorizer.pkl"
    MATRIX_FILE = "tfidf_matrix.npz"
    IDS_FILE = "article_ids.pkl"
    NLTK_FILE = "nltk_resources.pkl"

    def __init__(self, base_dir: os.PathLike[str] | str) -> None:
        self.base_dir = Path(base_dir)

    def missing_files(self) -> List[str]:
        """Devuelve los artefactos que no están en el directorio."""
        names = (self.VECTORIZER_FILE, self.MATRIX_FILE, self.IDS_FILE, self.NLTK_FILE)
        return [name for name in names if not (self.base_dir / name).exists()]

    # ------------------------------------------------------------------
    # Lectura
    # ------------------------------------------------------------------

    def load_vectorizer(self) -> TfidfVectorizer:
        return self._load_pickle(self.VECTORIZER_FILE)

    def load_matrix(self) -> csr_matrix:
        return load_npz(self.base_dir / self.MATRIX_FILE)

    def load_article_ids(self) -> List[int]:
        return [int(aid) for aid in self._load_pickle(self.IDS_FILE)]

    def load_nltk_resources(self) -> Dict[str, Any]:
        return self._load_pickle(self.NLTK_FILE)

    # ------------------------------------------------------------------
    # Escritura
    # ------------------------------------------------------------------

    def save_vectorizer(self, vectorizer: TfidfVectorizer) -> None:
        self._save(self.VECTORIZER_FILE, lambda path: self._dump_pickle(vectorizer, path))

    def save_matrix(self, matrix: csr_matrix) -> None:
        self._save(self.MATRIX_FILE, lambda path: save_npz(path, matrix))

    def save_article_ids(self, article_ids: List[int]) -> None:
        self._save(self.IDS_FILE, lambda path: self._dump_pickle(list(article_ids), path))

    # ------------------------------------------------------------------
    # Utilidades internas
    # ------------------------------------------------------------------

    def _load_pickle(self, filename: str) -> Any:
        with open(self.base_dir / filename, "rb") as fh:
            return pickle.load(fh)

    @staticmethod
    def _dump_pickle(obj: Any, path: Path) -> None:
        with open(path, "wb") as fh:
            pickle.dump(obj, fh, protocol=pickle.HIGHEST_PROTOCOL)

    def _save(self, filename: str, write: Callable[[Path], None]) -> None:
        """
        Escribe primero en un fichero temporal y después lo renombra.
        Si la escritura se interrumpe, el artefacto anterior sigue intacto.
        """
        self.base_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self.base_dir / f"tmp_{filename}"   # conserva la extensión que espera save_npz
        write(tmp_path)
        tmp_path.replace(self.base_dir / filename)
