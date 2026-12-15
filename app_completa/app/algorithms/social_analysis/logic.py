# app/algorithms/social_analysis/logic.py
"""
Funciones de análisis de redes sociales del notebook de la práctica.

No tienen estado ni dependen de la base ni de Flask: reciben un grafo de networkx
y devuelven el resultado. El cliente (client.py) las aplica al grafo de la red
social de la aplicación. top_common_neighbors es una copia de la función del
notebook; en la cuestión 5 se añade local_moving_heuristic.
"""
import random  # lo usa local_moving_heuristic (cuestión 5)
from typing import Callable, Dict, List

import networkx as nx
# modularity la usa local_moving_heuristic (cuestión 5)
from networkx.algorithms.community import greedy_modularity_communities, modularity


# -------------------------------------------------
# Sugerencia de contactos
# -------------------------------------------------

def top_common_neighbors(user_id, graph, k = 5) -> List[tuple[int, int]]:
    """
    Calcula los usuarios que comparten más vecinos comunes con ``user_id``.

    Parámetros de entrada
    ----------
    user_id : Usuario de referencia para el que se buscan candidatos.
    graph : Grafo de la red social
    k : Número máximo de resultados a devolver.

    Salida
    -------
    List[tuple[int, int]]
        Lista ordenada de parejas ``(usuario, num_vecinos_comunes)``, ordenada por:
        1) mayor número de vecinos comunes (descendente),
        2) id de usuario (ascendente) en caso de empate.
    """
    if k is not None and k <= 0:
        return []

    if not graph.has_node(user_id):
        return []

    direct_neighbors = set(graph.neighbors(user_id))
    if not direct_neighbors:
        return []

    candidates: Dict[int, int] = {}
    for neighbor in direct_neighbors:
        for candidate in graph.neighbors(neighbor):
            if candidate == user_id or candidate in direct_neighbors:
                continue
            candidates.setdefault(candidate, 0)
            candidates[candidate] += 1

    ranked = sorted(
        candidates.items(),
        key=lambda item: (-item[1], item[0]),
    )

    if k is not None:
        ranked = ranked[: k]
    return ranked


# -------------------------------------------------
# Centralidad de los nodos
# -------------------------------------------------

def _betweenness_centrality(graph):
    """Intermediación sin normalizar, como en teoría y en el notebook."""
    return nx.betweenness_centrality(graph, normalized=False)


# Los cuatro criterios de centralidad de teoría, con las funciones de networkx del notebook.
CENTRALITY_MEASURES: Dict[str, Callable[[nx.Graph], Dict[int, float]]] = {
    "degree": nx.degree_centrality,
    "eigenvector": nx.eigenvector_centrality,
    "closeness": nx.closeness_centrality,
    "betweenness": _betweenness_centrality,
}


def compute_centrality(graph, criterion: str) -> Dict[int, float]:
    """Centralidad de cada nodo con uno de los criterios de CENTRALITY_MEASURES."""
    return CENTRALITY_MEASURES[criterion](graph)


# -------------------------------------------------
# Detección de comunidades
# -------------------------------------------------

# Cuestión 5: copia aquí la función local_moving_heuristic del notebook.

def local_moving_heuristic(G, communities):
    """
    Parámetros
    ----------
    G : Grafo sobre el que se optimiza la modularidad.
    communities : Partición inicial del grafo.

    Devuelve
    --------
    (communities, modularity_vector)
        communities : lista de comunidades no vacías tras el reajuste local.
        modularity_vector : evolución de la modularidad en cada mejora.
    """
    # Normalizamos las comunidades a conjuntos mutables (por si vienen como frozenset)
    communities = [set(comm) for comm in communities]

    # Modularidad inicial
    Q = modularity(G, communities)
    modularity_vector = [Q]

    # Diccionario nodo -> índice de comunidad
    node_comm = {
        n: i
        for i, comm in enumerate(communities)
        for n in comm
    }

    sigue = True
    while sigue:
        sigue = False
        nodos = list(G.nodes)
        random.shuffle(nodos)

        for n in nodos:
            i = node_comm[n]
            # Copiamos cada comunidad para probar los movimientos sin modificar las actuales
            new_communities = [comm.copy() for comm in communities]
            # Sacamos el nodo de su comunidad actual
            new_communities[i].discard(n)

            best_j = i
            for j, community in enumerate(new_communities):
                if j == i:
                    continue
                community.add(n)  # probamos meterlo en la comunidad j
                new_Q = modularity(G, new_communities)
                if new_Q > Q:
                    best_j = j
                    Q = new_Q
                community.discard(n)  # revertimos para probar la siguiente

            # Si hay mejora, aceptamos el movimiento
            if best_j != i:
                sigue = True
                new_communities[best_j].add(n)
                communities = new_communities
                node_comm[n] = best_j
                modularity_vector.append(Q)

    # Eliminamos posibles comunidades vacías antes de devolver
    communities = [comm for comm in communities if comm]

    return communities, modularity_vector

def detect_communities(graph) -> list:
    """
    Comunidades del grafo, como lista de conjuntos de nodos, con el algoritmo de
    Clauset-Newman-Moore (greedy_modularity_communities).
    """
    communities = greedy_modularity_communities(graph)
    # Cuestión 5: mejora aquí la partición con local_moving_heuristic.
    local_communities, modularity_vector = local_moving_heuristic(graph, communities)

    return local_communities
