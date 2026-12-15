# Revisión técnica de las métricas HTTP (CAI2-19 y CAI2-16)

Revisor: Gonzalo Pérez · Base revisada: `edf81d4` (rama `mistolio/metricas-flask`) · Contrato v1 del
[README](README.md#contrato-de-métricas-v1).

Todo lo que se afirma aquí está comprobado con una prueba ejecutable:

```bash
cd instrumentacion
python -m unittest discover -s tests -v   # 19 pruebas: OK (1 fallo esperado, documentado)
python tests/percentiles.py               # tabla de percentiles de la sección 3
# Desde app_completa instrumentada (P6): smoke_p6.py y medir_latencias_p6.py (sección 4)
```

## 1. Contrato v1 (CAI2-19)

### Nombres y unidades — correcto
- `cai_http_requests_total`: contador con sufijo `_total`, como pide la convención de Prometheus.
- `cai_http_request_duration_seconds`: histograma en la unidad base (segundos). Expone `_bucket{le}`,
  `_sum` y `_count`; la media sale exacta de `_sum / _count` (comprobado con un error < 1e-9).

### Etiquetas — acotadas, sin datos personales
- `method`: 7 valores fijos + `OTHER`. `HEAD` se cuenta aparte de `GET`.
- `route`: el patrón de Flask (`/api/articulos/<int:article_id>`), nunca el ID ni la query string.
- `status_class`: `1xx`…`5xx` (más `other`). Basta para separar fallos del servidor (5xx) de errores
  del cliente (4xx); se pierde el código exacto (401 frente a 404 frente a 429), cosa aceptable en D7.
- Cardinalidad estimada: unas 30 rutas × 1–2 métodos × 2–3 clases ≈ 100 series de contador y unas 1.300
  del histograma (13 series por combinación). Asumible para Prometheus.

### Comportamiento con códigos HTTP — comprobado en `tests/test_revision_contrato.py`
| Caso | Etiquetas resultantes | Consecuencia para los paneles |
| --- | --- | --- |
| Excepción no controlada en una vista (con y sin el manejador genérico de `app/errors.py`) | `route` de la vista, `5xx` | Los fallos reales sí aparecen en el panel de 5xx |
| `abort(404)` dentro de una vista existente | `route` de la vista, `4xx` | Un ID inexistente no crea series nuevas |
| URL que no existe | `__unmatched__`, `4xx` | Un escaneo de rutas solo suma en una serie |
| Método no permitido (405) | `__unmatched__`, `4xx` | El 405 no se atribuye a la ruta |
| Redirección por barra final (308) | `__unmatched__`, `3xx` | Aparecerá un `3xx` si el cliente omite la barra |

### Hallazgos
1. **No afecta a la P6 · Respuestas cortadas por un `before_request` anterior no se cuentan.** Si
   otro hook registrado antes que `init_metrics` responde (un 401 de autenticación o un 429 de
   limitación), `cai_start` no llega a ejecutarse y esa respuesta no aparece en ninguna métrica. Lo
   documenta `test_respuesta_cortada_por_un_before_request_previo_se_cuenta` (marcada como fallo
   esperado). **Comprobado en la P6: no registra ningún `before_request`** (la autenticación JWT va en
   decoradores dentro de las vistas), y sus 401 sí se cuentan. Solo importaría si se añade, por
   ejemplo, Flask-Limiter; el arreglo sería registrar `cai_start` el primero, con
   `app.before_request_funcs.setdefault(None, []).insert(0, cai_start)`.
2. **Media · Mezcla de 4xx y 2xx en los percentiles.** En la P6, un 401 tarda 0,6 ms y un 404 1 ms,
   frente a los 2–220 ms de las respuestas correctas (sección 4). Si se agregan juntos, bajan p50/p95.
   El panel de latencia debe filtrar `status_class="2xx"` o mostrarlo por clase.
3. **Resuelto · Resolución de los buckets.** Con el reparto `normal` (10–40 ms), el p95 real es 38,5 ms
   y Prometheus estima 47,5 ms (+9 ms, dentro del bucket de 25 ms de ancho). Medida la P6 (sección 4),
   sus latencias típicas (2, 19, 48 y 218 ms) caen en buckets distintos y ninguna ruta se concentra en
   un tramo ancho, así que **se mantiene el contrato v1** sin cambiar los buckets.
4. **Baja · Tope en 5 s.** Una observación por encima del último bucket solo cae en `+Inf`, y
   `histogram_quantile` devuelve 5 s (el último límite finito). El escenario lento de CAI2-23 debe
   quedarse por debajo de 5 s (por ejemplo 1–2 s), o el panel lo mostrará recortado.
5. **Nota para CAI2-24 · Exposición de `/metrics`.** `/metrics` no tiene autenticación y comparte el
   puerto con el API. Si Prometheus corre en Docker y Flask en el host, Flask tendrá que escuchar en una
   interfaz alcanzable desde el contenedor; no usar `0.0.0.0` en una red que no sea de confianza.
6. **Limitaciones ya documentadas (para las preguntas del 17/12):** un registro por proceso (con varios
   workers de Gunicorn cada uno cuenta lo suyo); la duración mide hasta que Flask prepara la respuesta,
   no la red; las peticiones que mueren antes de llegar a Flask (timeout del servidor WSGI) no se ven.

## 2. Checklist de consultas y señales esperadas para los tres paneles

Supuestos: intervalo de scraping de 5–15 s; ventana de `rate()` de al menos 4 veces ese intervalo
(1m para tráfico y fallos, 5m para percentiles, que necesitan más muestras).

### Panel de tráfico (CAI2-2) — unidad: peticiones/s
```promql
sum(rate(cai_http_requests_total[1m]))
sum by (route) (rate(cai_http_requests_total[1m]))
```
- [ ] Sin tráfico: la serie vale 0 (no desaparece mientras el proceso siga vivo).
- [ ] Con el script de CAI2-23 a N peticiones/s, la línea se estabiliza cerca de N en ~1 min.
- [ ] Reiniciar Flask no produce un pico negativo (`rate` corrige los reinicios del contador).
- [ ] No aparece ninguna serie con `route="/metrics"`.

### Panel de respuestas fallidas (CAI2-25) — unidad: % (0–1)
```promql
# Proporción de 5xx; 0 si hay tráfico sin fallos, NaN ("sin tráfico") si no hay peticiones
(sum(rate(cai_http_requests_total{status_class="5xx"}[1m])) or vector(0))
  / sum(rate(cai_http_requests_total[1m]))

# 4xx aparte, misma forma
(sum(rate(cai_http_requests_total{status_class="4xx"}[1m])) or vector(0))
  / sum(rate(cai_http_requests_total[1m]))
```
- [ ] **Importante:** sin el `or vector(0)`, la serie 5xx no existe hasta el primer fallo y el panel
      sale vacío en vez de 0 %.
- [ ] Sin tráfico el cociente es 0/0 = NaN: en Grafana, mapear NaN/null a «sin tráfico» para no
      confundirlo con 0 %.
- [ ] Con un 10 % de 5xx provocados, el panel marca ≈ 0,10.
- [ ] Una ráfaga de 404 sube la línea de 4xx y no toca la de 5xx.

### Panel de percentiles de latencia (CAI2-10) — unidad: segundos
```promql
histogram_quantile(0.50, sum by (le) (rate(cai_http_request_duration_seconds_bucket{status_class="2xx"}[5m])))
histogram_quantile(0.95, sum by (le) (rate(cai_http_request_duration_seconds_bucket{status_class="2xx"}[5m])))
histogram_quantile(0.99, sum by (le) (rate(cai_http_request_duration_seconds_bucket{status_class="2xx"}[5m])))

# Media, para enseñar en la demo por qué no basta
sum(rate(cai_http_request_duration_seconds_sum{status_class="2xx"}[5m]))
  / sum(rate(cai_http_request_duration_seconds_count{status_class="2xx"}[5m]))
```
- [ ] Al agregar se conserva `le` (`sum by (le)` o `sum by (le, route)`); sin `le` el resultado es NaN.
- [ ] Siempre p50 ≤ p95 ≤ p99 cuando hay muestras.
- [ ] Sin tráfico en la ventana: NaN (el panel queda vacío, no a 0).
- [ ] Con un 2 % de peticiones lentas sube p99 y p95 apenas se mueve; con un 8 % sube también p95
      (ver la tabla de la sección 3).
- [ ] Ningún percentil supera 5 s (tope del último bucket).

## 3. Verificación de percentiles con latencias conocidas (CAI2-16)

`tests/percentiles.py` hace pasar cada duración por la instrumentación real (Flask +
`prometheus_client`, con el reloj sustituido), lee `/metrics` y calcula los percentiles con una réplica
del `histogram_quantile` clásico de Prometheus. Se compara con el percentil exacto de los datos
(rango más cercano, `ceil(q·n)`).

| Escenario | Datos | Media (ms) | p50 exacto / Prom. | p95 exacto / Prom. | p99 exacto / Prom. |
| --- | --- | --- | --- | --- | --- |
| `normal` | 1000 peticiones entre 10 y 40 ms | 25.0 | 25.0 / 25.0 | 38.5 / 47.5 | 39.7 / 49.5 |
| `cola_2pct` | 980 a 15–30 ms + 20 lentas a 1,2–2 s (2 %) | 54.0 | 22.6 / 21.5 | 29.5 / 47.7 | 1578.9 / 1750.0 |
| `cola_8pct` | 920 a 15–30 ms + 80 lentas a 1,2–2 s (8 %) | 148.7 | 23.1 / 22.2 | 1493.7 / 1562.5 | 1898.7 / 2312.5 |
| `fuera_de_rango` | 980 a 20 ms + 20 a 8 s (2 %, por encima del último bucket de 5 s) | 179.6 | 20.0 / 17.7 | 20.0 / 24.5 | 8000.0 / 5000.0 |

Sin tráfico (0 observaciones): `histogram_quantile` = NaN.

**Tolerancia:** en todos los casos la estimación cae dentro del bucket que contiene el valor exacto, así
que el error está acotado por el ancho de ese bucket (`test_estimacion_dentro_del_bucket_del_valor_exacto`).
La única excepción es la prevista: por encima de 5 s el resultado se recorta a 5 s.

**Lectura para la memoria y el vídeo:**
- Con un 2 % de peticiones lentas la media pasa a 54 ms: más del doble de lo que tarda la mayoría
  (≈ 22 ms) y muy lejos de lo que sufren los lentos (≥ 1,2 s). No describe a nadie. El p99 sí muestra la
  cola (1,75 s) y el p50 sigue mostrando la experiencia típica.
- El p95 solo ve la cola cuando esta supera el 5 % de las peticiones (`cola_8pct`). Por eso conviene
  enseñar p95 **y** p99.
- La estimación interpola de forma lineal dentro del bucket: con buckets anchos (1–2,5 s) el p99 puede
  desviarse cientos de ms (1.898,7 frente a 2.312,5 ms). Es el coste de agregar en el servidor con buckets
  fijos, frente a un summary, que calcula cuantiles exactos pero no se puede agregar entre instancias.

**Contrastado con Prometheus 3.17.0 (15/12):** `tests/contrastar_prometheus.py` sirve el `/metrics`
de cada escenario, deja que un Prometheus real lo raspe y le pregunta `histogram_quantile`. En los
12 casos (4 escenarios × 3 percentiles) el valor de Prometheus coincide exactamente con el de la
réplica de esta tabla.

## 4. Latencias reales de la P6 instrumentada

Medido el 15/12 con `tests/medir_latencias_p6.py`: P6 terminada (`app_completa`) con `init_metrics`
añadido según el README, copia de la base real, 20 peticiones por ruta con el cliente de pruebas de
Flask (sin red). `smoke_p6.py` también pasa sobre esta misma app.

| Ruta | Código | p50 (ms) | máx (ms) | Tamaño de la respuesta |
| --- | --- | --- | --- | --- |
| `GET /api/articulos` | 200 | 218,2 | 430,8 | 13,8 MB |
| `GET /api/users` | 200 | 48,1 | 214,4 | 204 KB |
| `GET /api/articles/<id>/similars` | 200 | 18,7 | 31,0 | 18 KB |
| `GET /api/articulos/<id>` | 200 | 2,1 | 6,3 | 8 KB |
| `GET /api/articulos/<id>` inexistente | 404 | 0,9 | 1,3 | — |
| Recomendaciones y análisis social, sin login | 401 | 0,6 | 1,0 | — |

- Arranque de la app: unos 5–6 s (entrena el modelo colaborativo y calcula las comunidades).
- `GET /api/articulos` devuelve todos los artículos con su texto: es la ruta lenta natural de la demo,
  sin añadir retardos artificiales a la app (lo prohíbe CAI2-23).
- Las rutas de recomendaciones y análisis social exigen JWT: el script de tráfico debe registrar un
  usuario de demo y hacer login, o solo generará 401.
- Varían entre ejecuciones (en una segunda pasada, `GET /api/articulos` dio 195 ms de p50). Son de una sola máquina y sin red; sirven para elegir buckets y escenarios, no como cifras
  de rendimiento de la memoria.
