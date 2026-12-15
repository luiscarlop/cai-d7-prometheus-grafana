# app/algorithms/collaborative/logic.py
"""Helpers puros para filtrado colaborativo basados en predicciones SVD."""

from __future__ import annotations

from typing import Dict, Iterable, List, Mapping, Sequence, Tuple

import numpy as np
from scipy import sparse
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import svds

DEFAULT_TOP_K = 100


def _unique(values: Iterable[int]) -> Tuple[List[int], Dict[int, int]]:
    seen: Dict[int, int] = {}
    for value in values:
        if value not in seen:
            seen[value] = len(seen)
    return list(seen.keys()), seen


def build_rating_matrix(
    ratings: Mapping[Tuple[int, int], float],
) -> Tuple[csr_matrix, List[int], List[int]]:
    """
    Construye la matriz artículos x usuarios (Y) en formato CSR a partir de los ratings brutos.
    """
    if not ratings:
        raise ValueError("Ratings está vacío")

    items = list(ratings.items())

    users, u_pos = _unique(user_id for (user_id, _), _ in items)
    articles, a_pos = _unique(article_id for (_, article_id), _ in items)

    shape = (len(articles), len(users))
    data = np.empty(len(items), dtype=np.float32)
    rows = np.empty(len(items), dtype=np.int32)
    cols = np.empty(len(items), dtype=np.int32)

    for idx, ((user_id, article_id), score) in enumerate(items):
        rows[idx] = a_pos[article_id]
        cols[idx] = u_pos[user_id]
        data[idx] = float(score)

    Y = sparse.csr_matrix((data, (rows, cols)), shape=shape, dtype=np.float32)
    return Y, users, articles


def compute_svd(Y, *, k: int):
    """
    Devuelve U, S, Vt de la SVD truncada a k factores.
    svds no ordena los valores singulares de forma descendente; el producto
    U * S @ Vt no depende de ese orden.
    """
    mat_csr = sparse.csr_matrix(Y)
    U, S, Vt = svds(mat_csr, k=k) 
    return U, S, Vt


def generate_topk_predictions(
    Y: csr_matrix,
    *,
    factors: int,
    top_k: int = DEFAULT_TOP_K,
) -> np.ndarray:
    """
    Devuelve una matriz (num_users x top_k) con los índices de artículos mejor valorados
    para cada usuario (excluyendo los ya observados).
    """
    if not sparse.isspmatrix_csr(Y):
        Y = Y.tocsr()

    num_articles, num_users = Y.shape
    if num_articles == 0 or num_users == 0:
        raise ValueError("Se requieren usuarios y artículos para generar predicciones")

    if Y.data.size == 0:
        raise ValueError("No hay ratings para generar predicciones")

    y_mean = float(Y.data.mean())

    Y_centered = Y.astype(np.float32, copy=True)
    Y_centered.data -= y_mean

    U, S, Vt = compute_svd(Y_centered, k=factors)
    U_scaled = U * S  # (n_items x k)

    effective_top_k = min(int(top_k), num_articles)
    if effective_top_k <= 0:
        raise ValueError("top_k debe ser mayor que cero")
    recommendations = np.full((num_users, effective_top_k), -1, dtype=np.int32)

    Y_csc = Y.tocsc()  # CSC permite acceder rápido a las columnas (usuarios) ya observadas
    scores = np.empty(num_articles, dtype=np.float32)

    for user_idx in range(num_users):
        scores[:] = U_scaled @ Vt[:, user_idx]
        scores += y_mean

        start, end = Y_csc.indptr[user_idx], Y_csc.indptr[user_idx + 1]  # índices de artículos valorados por ese usuario
        observed_indices = Y_csc.indices[start:end]
        scores[observed_indices] = -np.inf

        num_candidates = num_articles - observed_indices.size
        if num_candidates <= 0:
            continue

        k_eff = min(effective_top_k, num_candidates)
        if k_eff <= 0:
            continue

        if k_eff >= num_articles:
            sorted_idx = np.argsort(scores)[::-1][:k_eff]
        else:
            candidate_idx = np.argpartition(scores, -k_eff)[-k_eff:]
            sorted_idx = candidate_idx[np.argsort(scores[candidate_idx])[::-1]]
        recommendations[user_idx, :k_eff] = sorted_idx

    return recommendations


def build_predictions_for_user(
    top_indices: np.ndarray,
    user_ids: Sequence[int],
    article_ids: Sequence[int],
) -> Dict[int, List[int]]:
    """
    Convierte la matriz ``top_indices`` en un diccionario user_id -> lista de article_ids.
    """
    if top_indices.ndim != 2:
        raise ValueError("top_indices debe ser una matriz 2D")
    if top_indices.shape[0] != len(user_ids):
        raise ValueError("La matriz de predicciones no coincide con el número de usuarios")

    article_array = np.asarray(article_ids, dtype=int)
    predictions_by_user: Dict[int, List[int]] = {}

    for user_pos, user_id in enumerate(user_ids):
        indices = top_indices[user_pos]
        valid = indices[indices >= 0]
        if valid.size == 0:
            predictions_by_user[int(user_id)] = []
            continue
        predictions_by_user[int(user_id)] = article_array[valid].tolist()

    return predictions_by_user
