"""Contrasta la réplica de histogram_quantile de percentiles.py con un Prometheus real.

Para cada escenario de percentiles.py genera el /metrics de la instrumentación real,
lo sirve en un puerto local, deja que Prometheus lo raspe y pregunta
histogram_quantile(q, cai_http_request_duration_seconds_bucket{job="<escenario>"})
sobre los contadores acumulados. Imprime una tabla Markdown réplica / Prometheus.

Uso, desde la raíz del repo (Prometheus descargado en herramientas/prometheus):
    python instrumentacion/tests/contrastar_prometheus.py
"""
import http.server
import json
import math
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from itertools import chain
from pathlib import Path
from unittest.mock import patch

from flask import Flask

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cai_metrics import init_metrics  # noqa: E402
from percentiles import METRIC, QUANTILES, SCENARIOS, analyse  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PROM = REPO / 'herramientas' / 'prometheus' / ('prometheus.exe' if os.name == 'nt' else 'prometheus')
PUERTO_METRICAS, PUERTO_PROM = 5099, 9099


def metrics_text(durations):
    app = Flask(__name__, static_folder=None)
    app.add_url_rule('/api/articulos', 'listar', lambda: '')
    init_metrics(app)
    client = app.test_client()
    clock = chain.from_iterable((0.0, d) for d in durations)
    with patch('cai_metrics.perf_counter', side_effect=clock):
        for _ in durations:
            client.get('/api/articulos')
    return client.get('/metrics').get_data()


def main():
    textos = {nombre: metrics_text(d) for nombre, (_, d) in SCENARIOS.items()}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            cuerpo = textos.get(self.path.strip('/'))
            self.send_response(200 if cuerpo else 404)
            self.send_header('Content-Type', 'text/plain; version=0.0.4')
            self.end_headers()
            self.wfile.write(cuerpo or b'')

        def log_message(self, *args):
            pass

    servidor = http.server.ThreadingHTTPServer(('127.0.0.1', PUERTO_METRICAS), Handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()

    with tempfile.TemporaryDirectory() as tmp:
        config = Path(tmp) / 'prom.yml'
        config.write_text('global:\n  scrape_interval: 1s\n  scrape_timeout: 1s\nscrape_configs:\n' + ''.join(
            f'  - job_name: {n}\n    metrics_path: /{n}\n    static_configs:\n'
            f'      - targets: ["127.0.0.1:{PUERTO_METRICAS}"]\n' for n in textos), encoding='utf-8')
        prom = subprocess.Popen([str(PROM), f'--config.file={config}', f'--storage.tsdb.path={Path(tmp) / "tsdb"}',
                                 f'--web.listen-address=127.0.0.1:{PUERTO_PROM}'],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            def consulta(expr):
                url = f'http://127.0.0.1:{PUERTO_PROM}/api/v1/query?' + urllib.parse.urlencode({'query': expr})
                r = json.load(urllib.request.urlopen(url, timeout=5))['data']['result']
                return float(r[0]['value'][1]) if r else math.nan

            for _ in range(60):
                time.sleep(1)
                try:
                    if all(not math.isnan(consulta(f'{METRIC}_count{{job="{n}"}}')) for n in textos):
                        break
                except OSError:
                    pass

            ms = lambda x: 'NaN' if math.isnan(x) else f'{x * 1000:.1f}'
            print('| Escenario | q | Exacto (ms) | Réplica (ms) | Prometheus 3 (ms) | Coinciden |')
            print('| --- | --- | --- | --- | --- | --- |')
            todas = True
            for nombre, (_, durations) in SCENARIOS.items():
                a = analyse(durations)
                for q in QUANTILES:
                    replica = a['quantiles'][q]['prometheus']
                    real = consulta(f'histogram_quantile({q}, {METRIC}_bucket{{job="{nombre}"}})')
                    ok = math.isclose(replica, real, rel_tol=1e-9, abs_tol=1e-12)
                    todas &= ok
                    print(f"| {nombre} | {q} | {ms(a['quantiles'][q]['exacto'])} | {ms(replica)} | {ms(real)} | "
                          f"{'sí' if ok else '**NO**'} |")
            print(f"\nResultado: {'la réplica coincide con Prometheus en todos los casos' if todas else 'HAY DIFERENCIAS'}")
            return 0 if todas else 1
        finally:
            prom.terminate()
            prom.wait(timeout=30)
            servidor.shutdown()


if __name__ == '__main__':
    sys.exit(main())
