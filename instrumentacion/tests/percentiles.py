"""CAI2-16 · Percentiles con latencias conocidas a través de la instrumentación real.

Cada escenario fija una lista de duraciones exactas. Se hace pasar cada una por
cai_metrics (Flask + prometheus_client, con el reloj sustituido), se lee /metrics
y se calcula el percentil como lo haría histogram_quantile de Prometheus. Se
compara con el percentil exacto de los datos (rango más cercano) y con la media.

Uso, desde instrumentacion/:
    python tests/percentiles.py            # tabla Markdown para las evidencias
"""
import math
import os
import sys
from itertools import chain
from unittest.mock import patch

from flask import Flask
from prometheus_client.parser import text_string_to_metric_families

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cai_metrics import BUCKETS, init_metrics  # noqa: E402

QUANTILES = (0.5, 0.95, 0.99)
METRIC = 'cai_http_request_duration_seconds'


def _spread(n, low, high):
    """n duraciones repartidas de forma uniforme y determinista en [low, high]."""
    if n == 1:
        return [low]
    return [low + (high - low) * i / (n - 1) for i in range(n)]


# Escenarios: nombre -> (descripción, duraciones en segundos)
SCENARIOS = {
    'normal': ('1000 peticiones entre 10 y 40 ms', _spread(1000, 0.010, 0.040)),
    'cola_2pct': ('980 a 15–30 ms + 20 lentas a 1,2–2 s (2 %)',
                  _spread(980, 0.015, 0.030) + _spread(20, 1.2, 2.0)),
    'cola_8pct': ('920 a 15–30 ms + 80 lentas a 1,2–2 s (8 %)',
                  _spread(920, 0.015, 0.030) + _spread(80, 1.2, 2.0)),
    'fuera_de_rango': ('980 a 20 ms + 20 a 8 s (2 %, por encima del último bucket de 5 s)',
                       [0.020] * 980 + [8.0] * 20),
}


def exact_quantile(values, q):
    """Percentil por rango más cercano: el valor en la posición ceil(q·n)."""
    ordered = sorted(values)
    rank = max(1, math.ceil(q * len(ordered)))
    return ordered[rank - 1]


def histogram_quantile(q, buckets):
    """Réplica del histogram_quantile clásico de Prometheus (promql/quantile.go).

    buckets: lista [(le, recuento_acumulado)] que incluye +Inf.
    """
    if q < 0:
        return -math.inf
    if q > 1:
        return math.inf
    buckets = sorted(buckets)
    if len(buckets) < 2 or not math.isinf(buckets[-1][0]):
        return math.nan
    # Prometheus fuerza la monotonía de los recuentos antes de calcular.
    counts, top = [], 0.0
    for _, c in buckets:
        top = max(top, c)
        counts.append(top)
    total = counts[-1]
    if total == 0:
        return math.nan
    rank = q * total
    b = next(i for i, c in enumerate(counts) if c >= rank)
    if b == len(buckets) - 1:
        return buckets[-2][0]          # cae en +Inf: devuelve el último límite finito
    if b == 0 and buckets[0][0] <= 0:
        return buckets[0][0]
    start, end = (0.0 if b == 0 else buckets[b - 1][0]), buckets[b][0]
    below = 0.0 if b == 0 else counts[b - 1]
    return start + (end - start) * (rank - below) / (counts[b] - below)


def bucket_of(value):
    """Intervalo (inferior, superior] de BUCKETS que contiene value."""
    edges = (0.0,) + BUCKETS + (math.inf,)
    for low, high in zip(edges, edges[1:]):
        if low < value <= high:
            return low, high
    return 0.0, edges[1]


def scrape(durations):
    """Hace pasar cada duración por la instrumentación real y devuelve /metrics parseado."""
    app = Flask(__name__, static_folder=None)
    app.add_url_rule('/api/articulos', 'listar', lambda: '')
    init_metrics(app)
    client = app.test_client()
    # Cada petición llama dos veces a perf_counter: inicio y fin. Empezar en 0.0
    # hace que fin - inicio sea exactamente d, sin error de coma flotante en los límites.
    clock = chain.from_iterable((0.0, d) for d in durations)
    with patch('cai_metrics.perf_counter', side_effect=clock):
        for _ in durations:
            client.get('/api/articulos')
    text = client.get('/metrics').get_data(as_text=True)
    return [s for f in text_string_to_metric_families(text) for s in f.samples]


def analyse(durations):
    samples = scrape(durations)
    buckets = [(float(s.labels['le']), s.value) for s in samples if s.name == METRIC + '_bucket']
    total = next(s.value for s in samples if s.name == METRIC + '_count')
    seconds = next(s.value for s in samples if s.name == METRIC + '_sum')
    rows = {}
    for q in QUANTILES:
        rows[q] = {
            'exacto': exact_quantile(durations, q),
            'prometheus': histogram_quantile(q, buckets),
        }
    return {
        'count': total,
        'media_metricas': seconds / total if total else math.nan,
        'media_exacta': sum(durations) / len(durations),
        'quantiles': rows,
        'buckets': buckets,
    }


def ms(x):
    return 'NaN' if math.isnan(x) else f'{x * 1000:.1f}'


def report():
    lines = [
        '| Escenario | Datos | Media (ms) | p50 exacto / Prom. | p95 exacto / Prom. | p99 exacto / Prom. |',
        '| --- | --- | --- | --- | --- | --- |',
    ]
    for name, (desc, durations) in SCENARIOS.items():
        r = analyse(durations)
        cells = [f"{ms(r['quantiles'][q]['exacto'])} / {ms(r['quantiles'][q]['prometheus'])}"
                 for q in QUANTILES]
        lines.append(f"| `{name}` | {desc} | {ms(r['media_metricas'])} | " + ' | '.join(cells) + ' |')
    lines.append('')
    lines.append('Sin tráfico (0 observaciones): histogram_quantile = '
                 f"{histogram_quantile(0.95, [(b, 0) for b in BUCKETS] + [(math.inf, 0)])}.")
    return '\n'.join(lines)


if __name__ == '__main__':
    print(report())
