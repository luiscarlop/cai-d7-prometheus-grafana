"""Instrumentación HTTP de CAI D7 para una instancia Flask por proceso."""
from time import perf_counter

from flask import Response, g, request
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest

BUCKETS = (.005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5)
METHODS = frozenset({'GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'})
LABELS = ('method', 'route', 'status_class')


def init_metrics(app):
    """Registrar una vez y aislar las series de cada app/factoría."""
    if 'cai_metrics' in app.extensions:
        return app.extensions['cai_metrics']
    if any(rule.rule == '/metrics' for rule in app.url_map.iter_rules()):
        raise RuntimeError('La aplicación ya tiene una ruta /metrics')

    registry = CollectorRegistry()
    requests = Counter('cai_http_requests_total', 'Respuestas HTTP de Flask', LABELS, registry=registry)
    seconds = Histogram('cai_http_request_duration_seconds', 'Duración de la respuesta en segundos',
                        LABELS, buckets=BUCKETS, registry=registry)

    @app.before_request
    def cai_start():
        if request.path not in ('/metrics', '/metrics/'):
            g.cai_d7_start = perf_counter()

    @app.after_request
    def cai_record(response):
        elapsed_from = g.pop('cai_d7_start', None)
        if elapsed_from is not None:
            method = request.method if request.method in METHODS else 'OTHER'
            rule = request.url_rule
            route = rule.rule if rule is not None else '__unmatched__'
            code = response.status_code
            status_class = f'{code // 100}xx' if 100 <= code < 600 else 'other'
            requests.labels(method, route, status_class).inc()
            seconds.labels(method, route, status_class).observe(perf_counter() - elapsed_from)
        return response

    @app.get('/metrics')
    def cai_scrape():
        return Response(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)

    app.extensions['cai_metrics'] = registry
    return registry
