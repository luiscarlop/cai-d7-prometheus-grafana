"""Latencias reales de rutas GET de la P6 instrumentada (sección 4 de REVISION_METRICAS.md).

Ejecutar desde app_completa ya instrumentada, sobre una COPIA de la base (solo hace GET):
    PYTHONPATH="$PWD" python /ruta/a/instrumentacion/tests/medir_latencias_p6.py
"""
import os
import statistics
import sys
import time

os.environ.setdefault('DEBUG', '0')
sys.path.insert(0, os.getcwd())

t0 = time.perf_counter()
from wsgi import app  # noqa: E402
print(f'Arranque (create_app): {time.perf_counter() - t0:.2f} s')

client = app.test_client()
ids = [a.get('article_id', a.get('id')) for a in client.get('/api/articulos').get_json()][:20]
users = [u['user_id'] for u in client.get('/api/users').get_json()][:20]
print(f'{len(ids)} artículos de muestra, {len(users)} usuarios de muestra')

routes = {
    'GET /api/articulos': ['/api/articulos'] * 20,
    'GET /api/articulos/<id>': [f'/api/articulos/{i}' for i in ids],
    'GET /api/articulos/<id> (404)': [f'/api/articulos/{10**7 + i}' for i in range(20)],
    'GET /api/users': ['/api/users'] * 20,
    'GET /api/articles/<id>/similars': [f'/api/articles/{i}/similars' for i in ids],
    'GET /api/users/<id>/recommendations': [f'/api/users/{u}/recommendations' for u in users],
    'GET /api/users/<id>/friend_suggestions': [f'/api/users/{u}/friend_suggestions' for u in users],
    'GET /api/users/<id>/community/central_users': [f'/api/users/{u}/community/central_users' for u in users],
    'GET /api/users/<id>/community/top_articles': [f'/api/users/{u}/community/top_articles' for u in users],
}
print('| Ruta | Códigos | n | p50 (ms) | máx (ms) | Tamaño resp. |')
print('| --- | --- | --- | --- | --- | --- |')
for name, urls in routes.items():
    times, codes, size = [], set(), 0
    for u in urls:
        s = time.perf_counter()
        r = client.get(u)
        times.append((time.perf_counter() - s) * 1000)
        codes.add(r.status_code)
        size = len(r.data)
    print(f'| {name} | {sorted(codes)} | {len(times)} | {statistics.median(times):.1f} | {max(times):.1f} | {size / 1024:.0f} KiB |')

text = client.get('/metrics').get_data(as_text=True)
print('\n/metrics: ' + str(sum(1 for line in text.splitlines() if line and not line.startswith('#'))) + ' muestras')
print('\n'.join(l for l in text.splitlines() if l.startswith('cai_http_requests_total')))
