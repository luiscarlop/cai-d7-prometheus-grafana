# Paquete de evidencias técnicas para la memoria y la presentación (CAI2-22)

Para Terra (memoria, CAI2-21; Beamer, CAI2-15). Todo lo que aparece aquí está comprobado y cada
resultado enlaza a su prueba. Si una cifra no está aquí, no se ha medido: no conviene inventarla.

- **Repositorio:** `luiscarlop/cai-d7-prometheus-grafana` (privado), rama `gonzalo/prometheus-grafana`,
  commit `64dd106` o posterior. La rama incluye el trabajo de `mistolio/metricas-flask` (Luis).
- **Entorno probado:** Windows 11, Python 3.13 (entorno `CAI` de la asignatura), Flask 3.1.2,
  prometheus-client 0.26.0, Prometheus 3.17.0 y Grafana OSS 13.4.0. Todo en local (`127.0.0.1`).
- **Fecha de las medidas:** 15/12/2026.

## 1. Qué se ha construido

| Pieza | Qué hace | Dónde |
|---|---|---|
| Instrumentación | Un `before_request`/`after_request` en Flask cuenta cada respuesta y mide su duración; expone `/metrics` | [`instrumentacion/cai_metrics.py`](../instrumentacion/cai_metrics.py) |
| App | P6 (`app_completa`) con la instrumentación integrada en dos líneas | [`app_completa/app/__init__.py`](../app_completa/app/__init__.py) |
| Prometheus | Raspa `127.0.0.1:5000/metrics` cada 5 s (modelo *pull*) | [`prometheus/prometheus.yml`](../prometheus/prometheus.yml) |
| Grafana | Fuente de datos y dashboard provisionados desde ficheros, sin pasos manuales | [`grafana/`](../grafana/) |
| Demo | Arranque sobre una copia de la base de datos, tres escenarios y fallos 5xx reales | [`demo/`](../demo/) |

## 2. Métricas que expone el API (contrato v1)

| Métrica | Tipo | Etiquetas | Para qué |
|---|---|---|---|
| `cai_http_requests_total` | Counter | `method`, `route`, `status_class` | Tráfico (peticiones/s) y proporción de fallos |
| `cai_http_request_duration_seconds` | Histogram (`_bucket{le}`, `_sum`, `_count`) | las mismas | Percentiles de latencia y media |

- Buckets en segundos: 0,005 · 0,01 · 0,025 · 0,05 · 0,1 · 0,25 · 0,5 · 1 · 2,5 · 5 · +Inf.
- `route` es la plantilla de Flask (`/api/articulos/<int:article_id>`), nunca el ID ni la query string:
  número de series acotado y sin datos personales. Las URL inexistentes van a `__unmatched__`.
- `/metrics` no se cuenta a sí mismo.
- Prueba: [`instrumentacion/README.md`](../instrumentacion/README.md) y la revisión
  [`REVISION_METRICAS.md`](../instrumentacion/REVISION_METRICAS.md), sección 1 (19 pruebas unitarias).

## 3. Consultas PromQL de cada panel

| Panel | PromQL | Ventana |
|---|---|---|
| Tráfico | `sum(rate(cai_http_requests_total{job="cai-flask"}[1m]))` y `sum by (route) (...)` | 1 min |
| Fallos 5xx | `(sum(rate(cai_http_requests_total{job="cai-flask",status_class="5xx"}[1m])) or vector(0)) / sum(rate(cai_http_requests_total{job="cai-flask"}[1m]))` | 1 min |
| Fallos 4xx (aparte) | igual con `status_class="4xx"` | 1 min |
| Percentiles | `histogram_quantile(0.99, sum by (le) (rate(cai_http_request_duration_seconds_bucket{job="cai-flask",status_class="2xx"}[5m])))`, igual con 0.50 y 0.95 | 5 min |
| Media (referencia) | `sum(rate(..._sum{...2xx}[5m])) / sum(rate(..._count{...2xx}[5m]))` | 5 min |

Decisiones y su motivo (prueba: [`REVISION_METRICAS.md`](../instrumentacion/REVISION_METRICAS.md), secciones 1–2):
- **`sum by (le)`** al agregar: sin `le` no se puede calcular el percentil.
- **Solo 2xx en latencia:** un 401 tarda 0,6 ms y un 404 1 ms; mezclados, bajarían los percentiles.
- **`or vector(0)`** en el numerador: sin ningún 5xx el panel marca 0 % en vez de quedarse vacío.
- **Sin tráfico** la proporción es 0/0 = NaN y el indicador muestra «sin tráfico», no un 0 % que
  parecería salud.

## 4. Comandos para reproducirlo

Desde la raíz del repo; guion paso a paso en [`demo/README.md`](../demo/README.md).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\demo\arrancar-app.ps1 -Limpia
.\herramientas\prometheus\prometheus.exe --config.file=.\prometheus\prometheus.yml --storage.tsdb.path=$env:TEMP\cai-d7-prometheus-data --web.listen-address=127.0.0.1:9090
powershell -NoProfile -ExecutionPolicy Bypass -File .\grafana\arrancar-grafana.ps1
python demo/escenarios.py
```

Pruebas automáticas:

```powershell
cd instrumentacion; python -m unittest discover -s tests -v; cd ..
python instrumentacion/tests/percentiles.py
python instrumentacion/tests/contrastar_prometheus.py
```

## 5. Cifras verificadas

### 5.1 Percentiles frente a media con latencias conocidas (CAI2-16)

1000 duraciones exactas pasadas por la instrumentación real. Prueba:
[`tests/percentiles.py`](../instrumentacion/tests/percentiles.py) y
[`REVISION_METRICAS.md`](../instrumentacion/REVISION_METRICAS.md), sección 3.

| Escenario | Media | p50 exacto / Prometheus | p95 exacto / Prometheus | p99 exacto / Prometheus |
|---|---|---|---|---|
| 1000 entre 10 y 40 ms | 25,0 ms | 25,0 / 25,0 ms | 38,5 / 47,5 ms | 39,7 / 49,5 ms |
| 2 % lentas (1,2–2 s) | **54,0 ms** | 22,6 / 21,5 ms | 29,5 / 47,7 ms | **1.578,9 / 1.750,0 ms** |
| 8 % lentas (1,2–2 s) | 148,7 ms | 23,1 / 22,2 ms | **1.493,7 / 1.562,5 ms** | 1.898,7 / 2.312,5 ms |
| 2 % a 8 s (fuera del último bucket) | 179,6 ms | 20,0 / 17,7 ms | 20,0 / 24,5 ms | 8.000 / **5.000 ms** |

- Con un 2 % de lentas la media (54 ms) no describe a nadie: la mayoría tarda unos 22 ms y las
  lentas más de 1,2 s. El p99 sí ve la cola; el p95 solo cuando supera el 5 % (fila del 8 %).
- **La estimación de Prometheus coincide exactamente con la réplica** en los 12 casos, contrastado
  contra Prometheus 3.17.0 real: [`tests/contrastar_prometheus.py`](../instrumentacion/tests/contrastar_prometheus.py).

### 5.2 Latencias reales de la P6 (servidor, sin red)

Prueba: [`REVISION_METRICAS.md`](../instrumentacion/REVISION_METRICAS.md), sección 4.

| Ruta | p50 | Respuesta |
|---|---|---|
| `GET /api/articulos` (todos los artículos) | 218 ms | 13,8 MB |
| `GET /api/users` | 48 ms | 204 KB |
| `GET /api/articles/<id>/similars` | 19 ms | 18 KB |
| `GET /api/articulos/<id>` | 2,1 ms | 8 KB |
| 404 / 401 | 0,9 / 0,6 ms | — |

### 5.3 Demo en Prometheus y Grafana

| Comprobación | Resultado | Prueba |
|---|---|---|
| Scraping | target `cai-flask` **UP**, scrape de unos 40 ms | [captura 01](01-prometheus-target-up.png) |
| Fuente de datos | *Test* correcto; `up{job="cai-flask"}` = 1 | [capturas 02](02-grafana-fuente-prometheus-test.png) y [03](03-grafana-explore-up.png) |
| Tráfico | 12,5 req/s en total; 7,6 / 2,5 / 2,5 req/s por ruta, según lo enviado (3:1:1) | [captura 04](04-panel-trafico.png) |
| Fallos | 4xx = 33,3 % con 1 de cada 3 peticiones a una ruta inexistente; 5xx = 0 %. Con la base de datos bloqueada, 5xx = 73 % | [captura 05](05-panel-fallos.png) |
| Percentiles | 1 de cada 20 peticiones lentas: p50 2,7 ms ≤ p95 101 ms ≤ p99 238 ms; media 11,7 ms | [captura 06](06-panel-percentiles.png) |
| Demo completa desde cero | tres tramos a 10 req/s: 4xx ≈ 11 %; 5xx hasta 84,7 %; p99 hasta 720 ms con media 29,7 ms | [captura 07](07-demo-completa-tres-escenarios.png), [`demo/README.md`](../demo/README.md) |

Valores de los paneles al terminar cada escenario de `demo/escenarios.py` (prueba aislada):

| Tras el escenario | 5xx | 4xx | p50 | p95 | p99 | media |
|---|---|---|---|---|---|---|
| normal | 0 % | 11 % | 3,8 ms | 34 ms | 47 ms | 7,5 ms |
| lento | 0 % | 11 % | 3,8 ms | 40 ms | 538 ms | 17,8 ms |
| fallos | 84 % | 0 % | 3,7 ms | 40 ms | 681 ms | 27,5 ms |

## 6. Límites (para la memoria, no esconderlos)

1. **Los percentiles son estimaciones.** Prometheus interpola dentro del bucket: con buckets anchos el
   error puede ser de cientos de ms (p99 real 1.898,7 ms, estimado 2.312,5 ms). Es el precio de
   agregar en el servidor con buckets fijos; un *summary* da cuantiles exactos pero no se puede
   agregar entre instancias.
2. **Tope de 5 s:** por encima del último bucket el percentil se queda en 5 s (fila «2 % a 8 s»).
   En la demo de fallos cada petición espera ~5–7 s, así que el p99 de ese tramo está recortado.
3. **Ventanas:** `rate[1m]` hace que las curvas suban y bajen en rampa durante 1 min aunque el
   tráfico cambie de golpe; los percentiles usan 5 min y reaccionan más despacio.
4. **Fallos provocados, no reales:** los 5xx se generan bloqueando una copia de la base de datos
   (no se añadieron endpoints de fallo, como exige CAI2-23).
5. **Entorno de laboratorio:** una sola instancia, servidor de desarrollo de Flask, todo en
   `127.0.0.1` y sin autenticación en `/metrics`. No es una medida de rendimiento de producción.
6. **`status_class` agrupa códigos:** se distingue 4xx de 5xx, pero no 401 de 404.
7. **Respuestas cortadas por un `before_request` previo no se contarían.** La P6 no tiene ninguno
   (comprobado), pero añadir, por ejemplo, un limitador de peticiones lo cambiaría
   ([`REVISION_METRICAS.md`](../instrumentacion/REVISION_METRICAS.md), hallazgo 1).
8. **Latencia de cliente y de servidor difieren:** `demo/escenarios.py` mide en el cliente
   (incluye transferencia y cola); Grafana muestra la del servidor.

## 7. Aportaciones reales del equipo

| Persona | Aportación | Prueba |
|---|---|---|
| Luis Carretero | Planificación en Jira; `cai_metrics.py` (contrato v1, buckets), sus pruebas y la prueba sobre la P6 | commits `66ee147`, `aeb5bd3`, `edf81d4` |
| Gonzalo Pérez | Revisión del contrato y verificación de percentiles (CAI2-19, CAI2-16); integración de la P6; Prometheus, Grafana, paneles, scripts de demo y evidencias (CAI2-24, 18, 2, 25, 10, 17, 22) | commits de Gonzalo Pérez desde `e6e691f` |
| Hugo Bravo | Prometheus, Grafana, paneles y demo junto con Gonzalo (CAI2-24, 18, 2, 25, 10, 17); presentación y vídeo (CAI2-4) | Jira |
| Sol y Terra (agentes de IA) | Esquemas de memoria y presentación (Sol); redacción de memoria y Beamer (Terra) | Jira CAI2-20, 14, 21, 13, 15 |

Todo lo que figura aquí se ejecutó y se comprobó (pruebas automáticas, Prometheus y Grafana reales y
capturas de la demo).

## 8. Fuentes para la bibliografía

- [42] Google SRE Book, «Monitoring Distributed Systems» (cuatro señales de oro; percentiles frente a media).
- [43] Documentación de Prometheus, «Histograms and summaries» (`histogram_quantile`, error de estimación, agregación).
