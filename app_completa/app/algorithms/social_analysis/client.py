# app/algorithms/social_analysis/client.py
"""Cliente con estado que mantiene el grafo de la red social y su análisis."""

from __future__ import annotations

from typing import AbstractSet, Dict, Iterable, List, Tuple

import networkx as nx

from app.algorithms.social_analysis import logic


class SocialAnalysisClient:
    """
    Mantiene en memoria el grafo de la red social y su análisis: la centralidad de
    cada usuario, con el criterio configurado, y las comunidades.

    El grafo tiene un enlace por amistad y un nodo por cada usuario con algún
    contacto. Un usuario sin contactos no está en el grafo ni en ninguna comunidad,
    y sus consultas devuelven listas vacías.

    Cada amistad nueva o borrada recalcula todo el análisis. Es una limitación
    deliberada: es la forma más sencilla de mantenerlo actualizado y basta para la
    red de la práctica, pero su coste crece deprisa con el tamaño de la red, sobre
    todo el de local_moving_heuristic, que recalcula la modularidad completa para
    cada movimiento candidato.
    """

    def __init__(self) -> None:
        self._centrality_criterion = "closeness"
        self._graph = nx.Graph()
        self._centrality: Dict[int, float] = {}
        self._communities: List[AbstractSet[int]] = []

    def configure(self, *, centrality: str) -> None:
        """Fija el criterio de centralidad: 'degree', 'eigenvector', 'closeness' o 'betweenness'."""
        if centrality not in logic.CENTRALITY_MEASURES:
            raise ValueError(f"Criterio de centralidad desconocido: {centrality!r}")
        self._centrality_criterion = centrality

    # ------------------------------------------------------------------
    # Carga y actualización del grafo
    # ------------------------------------------------------------------

    def load_friendships(self, friendships: Iterable[Tuple[int, int]]) -> None:
        """Sustituye el grafo por el de las amistades (user_id, friend_id) y lo analiza."""
        self._graph = nx.Graph()
        self._graph.add_edges_from(friendships)
        self._analyze()

    def add_friendship(self, user_id: int, friend_id: int) -> None:
        """Añade el enlace de una amistad nueva y recalcula el análisis."""
        self._graph.add_edge(user_id, friend_id)
        self._analyze()

    def remove_friendship(self, user_id: int, friend_id: int) -> None:
        """
        Quita el enlace de una amistad borrada y recalcula el análisis. Un usuario que
        se queda sin contactos sale del grafo, como si se cargara de nuevo desde la base.
        """
        self._graph.remove_edge(user_id, friend_id)
        for node in (user_id, friend_id):
            if self._graph.degree(node) == 0:
                self._graph.remove_node(node)
        self._analyze()

    def _analyze(self) -> None:
        """Recalcula la centralidad de cada usuario y las comunidades."""
        if self._graph.number_of_nodes() == 0:
            # networkx no calcula la centralidad de autovector de un grafo vacío.
            self._centrality, self._communities = {}, []
            return
        self._centrality = logic.compute_centrality(self._graph, self._centrality_criterion)
        self._communities = logic.detect_communities(self._graph)

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------

    def friend_suggestions(self, user_id: int, limit: int) -> List[Tuple[int, int]]:
        """Usuarios con más contactos en común con user_id: [(user_id, contactos en común)]."""
        return logic.top_common_neighbors(user_id, self._graph, k=limit)

    def community_members(self, user_id: int) -> List[int]:
        """Usuarios de la comunidad de user_id, incluido él, o lista vacía si no tiene contactos."""
        for community in self._communities:
            if user_id in community:
                return sorted(community)
        return []

    def central_users(self, user_id: int, limit: int) -> List[Tuple[int, float]]:
        """
        Usuarios de la comunidad de user_id con mayor centralidad, como
        [(user_id, centralidad)], de mayor a menor y, a igualdad, por identificador.
        """
        members = self.community_members(user_id)
        ranked = sorted(members, key=lambda member: (-self._centrality[member], member))
        return [(member, self._centrality[member]) for member in ranked[:limit]]
