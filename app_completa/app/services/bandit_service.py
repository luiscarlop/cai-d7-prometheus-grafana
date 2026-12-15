# app/services/bandit_service.py
"""
Agente bandit de los experimentos de títulos (la clase BanditService del notebook).

Mantiene en memoria, para cada experimento activo, las listas N (impresiones) y
R (conversiones) de sus variantes, y elige la variante con la estrategia del
experimento. Es estado derivado del registro de decisiones que guarda
experiments_service:

- Al arrancar la aplicación se reconstruye desde la base (estimación por lotes).
- Después, experiments_service lo actualiza tras cada commit (estimación
  incremental): un experimento activado se carga, cada impresión suma 1 a N[a],
  cada conversión suma 1 a R[a] y un experimento borrado se olvida.
- El experimento de un artículo borrado se olvida con el evento article.deleted,
  que publica el servicio de artículos (events/experiment_handlers.py).

Como la base es la fuente de verdad, el estado en memoria siempre se puede
reconstruir al reiniciar la aplicación.
"""
from __future__ import annotations

from typing import Dict, List

from app.algorithms.experiments import logic
from app.models import Experiment
from app.repositories import experiments_repo


class _ExperimentStats:
    """N y R de las variantes de un experimento, con su algoritmo y su artículo."""

    def __init__(self, experiment: Experiment, N: List[int], R: List[int]) -> None:
        self.article_id = experiment.article_id
        self.algorithm = experiment.algorithm
        self.N = N
        self.R = R


_stats: Dict[int, _ExperimentStats] = {}


# ---------------------------
# Reconstrucción desde el registro
# ---------------------------

def bootstrap() -> None:
    """Carga N y R de todos los experimentos activos a partir del registro de decisiones."""
    _stats.clear()
    for experiment in experiments_repo.list_active():
        load_experiment(experiment.experiment_id)


def load_experiment(experiment_id: int) -> None:
    """Calcula N y R de un experimento con las decisiones guardadas."""
    experiment = experiments_repo.get_by_id(experiment_id)
    counts = experiments_repo.count_by_variant(experiment_id)
    m = len(experiment.variants)
    N = [counts.get(a, (0, 0))[0] for a in range(m)]
    R = [counts.get(a, (0, 0))[1] for a in range(m)]
    _stats[experiment_id] = _ExperimentStats(experiment, N, R)


# ---------------------------
# Decisión
# ---------------------------

def choose(experiment_id: int) -> int:
    """Elige la variante que se mostrará con la estrategia del experimento."""
    stats = _stats[experiment_id]
    return logic.choose(stats.algorithm, stats.N, stats.R)


# ---------------------------
# Actualización incremental (la llama experiments_service tras cada commit)
# ---------------------------

def record_impression(experiment_id: int, variant_index: int) -> None:
    _stats[experiment_id].N[variant_index] += 1


def record_conversion(experiment_id: int, variant_index: int) -> None:
    _stats[experiment_id].R[variant_index] += 1


def remove_experiment(experiment_id: int) -> None:
    del _stats[experiment_id]


def remove_article(article_id: int) -> None:
    """Olvida el experimento de un artículo borrado, si lo tenía activo (evento article.deleted)."""
    for experiment_id in [eid for eid, s in _stats.items() if s.article_id == article_id]:
        del _stats[experiment_id]
