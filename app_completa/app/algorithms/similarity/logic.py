# app/algorithms/similarity/logic.py
from __future__ import annotations

from typing import List, Sequence, Tuple, Optional

from nltk.stem import WordNetLemmatizer
from scipy.sparse import csr_matrix, vstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

import re
import unicodedata

# ============================
# Preprocesado
# ============================

def preprocess(
    text: str,
    *,
    stop_words: Optional[Sequence[str]] = None,
    lemmatizer: Optional[WordNetLemmatizer] = None,
) -> List[str]:
    """
    Preprocesa texto → lista de tokens.
    - lower
    - elimina tildes, diéresis... (marcas diacríticas)
    - elimina todo lo que no sea una letra de la a a la z o un espacio
    - split por espacios
    - eliminación de stopwords (si se aporta)
    - lematización (si se aporta)
    """
    if not text:
        return []
    s = text.lower()
    # Sin la eliminación de marcas diacríticas, la expresión regular quitaría las
    # letras acentuadas: "café" quedaría "caf".
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    s = re.sub(r'[^a-z\s]', '', s)
    tokens = [t for t in s.split() if t]
    if stop_words:
        sw = set(stop_words)
        tokens = [t for t in tokens if t not in sw]
    if lemmatizer:
        tokens = [lemmatizer.lemmatize(t) for t in tokens]
    return tokens


def join_tokens(tokens: Sequence[str]) -> str:
    """Convierte tokens a una única cadena adecuada para TF-IDF."""
    return " ".join(tokens)


# ============================
# TF-IDF (ajuste y transformación)
# ============================

def build_vectorizer(
    *,
    max_features: Optional[int] = 5000,
    ngram_range: Tuple[int, int] = (1, 2),
    lowercase: bool = True,
    norm: str = "l2",
) -> TfidfVectorizer:
    """
    Crea un TfidfVectorizer sin ajustarlo.
    """
    return TfidfVectorizer(
        max_features=max_features,
        ngram_range=ngram_range,
        lowercase=lowercase,
        norm=norm,
    )


def fit_tfidf(
    corpus_texts: Sequence[str],
    *,
    vectorizer: Optional[TfidfVectorizer] = None,
    max_features: Optional[int] = 5000,
    ngram_range: Tuple[int, int] = (1, 2),
) -> Tuple[TfidfVectorizer, csr_matrix]:
    """
    Ajusta TF-IDF sobre un corpus de documentos ya “tokenizados” (como texto).
    Devuelve (vectorizer ajustado, matriz TF-IDF).
    """
    if vectorizer is None:
        vectorizer = build_vectorizer(max_features=max_features, ngram_range=ngram_range)

    matrix = vectorizer.fit_transform(corpus_texts)
    return vectorizer, matrix


def transform_tokens(tokens: Sequence[str], vectorizer: TfidfVectorizer) -> csr_matrix:
    """
    Transforma una lista de tokens a vector TF-IDF usando un vectorizador ya ajustado.
    """
    return vectorizer.transform([join_tokens(tokens)])


# ============================
# Índice de vecinos (coseno)
# ============================

def fit_nn(
    matrix: csr_matrix,
    *,
    n_neighbors: int = 50,
    metric: str = "cosine",
    algorithm: str = "brute",
) -> NearestNeighbors:
    """
    Ajusta un índice de vecinos sobre la matriz TF-IDF.
    """
    n = min(n_neighbors, matrix.shape[0]) if matrix.shape[0] > 0 else 1
    nn = NearestNeighbors(n_neighbors=n, metric=metric, algorithm=algorithm)
    nn.fit(matrix)
    return nn

# ============================
# Devolución de similares
# ============================

def topk_from_vector(
    query_vec: csr_matrix,
    nn: NearestNeighbors,
    article_ids: Sequence[int],
    *,
    k: int = 10,
) -> Tuple[List[int], List[float]]:
    """
    Devuelve (ids, scores) de mayor a menor similitud.
    Si no hay artículos en el índice, devuelve listas vacías.
    """
    if not article_ids:
        return [], []

    if query_vec.shape[0] != 1:
        raise ValueError("query_vec debe ser una matriz CSR de una sola fila")

    distances, indices = nn.kneighbors(query_vec, n_neighbors=k)

    inds = indices[0].tolist()
    dists = distances[0].tolist()

    ids = []
    sims = []

    for idx, dist in zip(inds, dists):
        sim = 1.0 - float(dist)
        aid = int(article_ids[idx])
        ids.append(aid)
        sims.append(sim)
        if len(ids) >= k:
            break

    return ids, sims


def topk_from_index(
    matrix: csr_matrix,
    nn: NearestNeighbors,
    article_ids: Sequence[int],
    query_index: int,
    *,
    k: int = 10,
) -> List[int]:
    """
    Devuelve los k IDs más similares para la fila indicada, sin incluir el propio artículo.
    """
    limit = min(k + 1, len(article_ids))
    query_vec = matrix.getrow(query_index)
    ids, _ = topk_from_vector(query_vec, nn, article_ids, k=limit)

    # Se pide un vecino más y se descarta el propio artículo, que suele ser el más cercano.
    query_id = article_ids[query_index]
    return [aid for aid in ids if aid != query_id][:k]


# ============================
# Inserción / eliminación de vectores
# ============================

def add_vector_to_index(
    base_matrix: csr_matrix,
    base_article_ids: Sequence[int],
    new_vec: csr_matrix,
    new_article_id: int,
) -> Tuple[csr_matrix, List[int]]:
    """
    Añade un vector al “corpus” en memoria (no reentrena TF-IDF).
    Devuelve (nueva_matriz, nuevos_article_ids).
    """
    if new_vec.shape[0] != 1:
        raise ValueError("new_vec debe ser una matriz CSR de una sola fila")

    new_matrix = vstack([base_matrix, new_vec]) if base_matrix.shape[0] > 0 else new_vec.copy()
    new_ids = list(base_article_ids) + [int(new_article_id)]
    return new_matrix, new_ids


def replace_vector_in_index(
    matrix: csr_matrix,
    row_index: int,
    new_vec: csr_matrix,
) -> csr_matrix:
    """
    Devuelve una matriz nueva en la que la fila `row_index` es `new_vec`.
    """
    return vstack([matrix[:row_index], new_vec, matrix[row_index + 1 :]], format="csr")


def remove_vector_from_index(
    matrix: csr_matrix,
    article_ids: Sequence[int],
    row_index: int,
) -> Tuple[csr_matrix, List[int]]:
    """
    Elimina el vector e ID asociados a `row_index`.
    """
    new_matrix = vstack([matrix[:row_index], matrix[row_index + 1 :]], format="csr")
    new_ids = list(article_ids)
    new_ids.pop(row_index)
    return new_matrix, new_ids
