# app/algorithms/experiments/logic.py
"""
Estrategias bandit para elegir el título de un experimento.

Cada estrategia recibe las listas N (impresiones de cada variante) y R (suma de
recompensas, es decir, conversiones de cada variante) y devuelve el índice de la
variante que se mostrará. Son las funciones del notebook de la práctica.
"""
import math
import random
from typing import Callable, Dict, List


def argmax(values: List[float]) -> int:
    """Índice del valor máximo, desempatando al azar entre los mejores."""
    max_value = max(values)
    # desempatar aleatoriamente entre los mejores para evitar sesgo sistemático
    best_indices = [i for i, v in enumerate(values) if v == max_value]
    return random.choice(best_indices)


def epsilon_greedy(N: List[int], R: List[int], EPS: float = 0.1) -> int:
    """Con probabilidad EPS explora una variante al azar; si no, explota la de mayor CTR."""
    m = len(N)

    # Exploración
    if random.random() < EPS:
        return random.randrange(m)

    # Explotación
    ctr = [(R[a] / N[a]) if N[a] > 0 else 0.0 for a in range(m)]
    return argmax(ctr)


def ucb1(N: List[int], R: List[int]) -> int:
    """Elige la variante con mayor cota superior de confianza (UCB1)."""
    m = len(N)

    # Explorar arms no probados
    for a in range(m):
        if N[a] == 0:
            return a

    t = sum(N)
    ucb = []
    for a in range(m):
        mean = R[a] / N[a]
        conf = math.sqrt(2.0 * math.log(t) / N[a])
        ucb.append(mean + conf)

    #  elegir el mejor (romper empates aleatoriamente)
    return argmax(ucb)


def softmax(N: List[int], R: List[int], eta: float = 10.0) -> int:
    """Elige una variante al azar con probabilidades softmax; eta alto implica más explotación."""
    m = len(N)

    # Q[a] = CTR observado
    Q = [(R[a] / N[a]) if N[a] > 0 else 0.0 for a in range(m)]

    # h[a] = eta * Q[a]
    h = [eta * q for q in Q]

    # Softmax numéricamente estable: restar max(h) evita el desbordamiento de exp
    max_h = max(h)
    exp_h = [math.exp(x - max_h) for x in h]
    Z = sum(exp_h)
    pi = [x / Z for x in exp_h]

    # Muestreo según π
    r = random.random()
    acc = 0.0
    for a, p in enumerate(pi):
        acc += p
        if r < acc:
            return a

    # Solo se llega aquí si el redondeo deja la suma de pi ligeramente por debajo de r
    return m - 1


def thompson_sampling(N: List[int], R: List[int]) -> int:
    """Thompson Sampling para recompensas binarias, con prior Beta(1, 1) en cada variante."""
    m = len(N)
    samples = []
    for a in range(m):
        alfa = R[a] + 1
        beta = N[a] - R[a] + 1  # cada conversión pertenece a una impresión: R[a] <= N[a]
        samples.append(random.betavariate(alfa, beta))

    return argmax(samples)


# --- Registro de estrategias: el experimento guarda la clave de su algoritmo ---

StrategyFn = Callable[[List[int], List[int]], int]

STRATEGIES: Dict[str, StrategyFn] = {
    "eps_greedy": epsilon_greedy,
    "ucb1": ucb1,
    "softmax": softmax,
    "thompson": thompson_sampling,
}


def choose(strategy: str, N: List[int], R: List[int]) -> int:
    """Elige una variante con la estrategia indicada, que el servicio ya ha validado."""
    return STRATEGIES[strategy](N, R)
