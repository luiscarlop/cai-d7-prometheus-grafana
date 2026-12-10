# CAI D7 · Métricas HTTP del API Flask (P6)

Origen comprobado: práctica 6 (`Practicas/Codigo_P6/app_completa`) del Máster Teleco UPCT, copia local sin etiqueta de versión identificada.
Punto de entrada: `wsgi.py:app`, creado por `app/__init__.py:create_app()`.
Rutas verificadas sin mutar datos, usando SQLite temporal: `GET /api/articulos` y `GET /api/users` devuelven 200; `GET /api/articulos/<int:article_id>` devuelve 404 para un ID inexistente. El ZIP no incluye la aplicación base,
bases de datos, secretos ni ficheros de prácticas. Usa tu copia autorizada de P6.

## Integración
1. Coloca `cai_metrics.py` al lado de `wsgi.py` dentro de `app_completa/`.
2. En `app/__init__.py`, dentro de `create_app()`, justo después de
   `register_error_handlers(app)` y antes de `return app`, añade:

   ```python
   from cai_metrics import init_metrics
   init_metrics(app)
   ```

3. Instala `prometheus-client` con `python -m pip install -r requirements-metrics.txt`
   además del entorno de dependencias de P6. Para arrancar la práctica con sus
   artefactos configurados: `python -m flask --app wsgi:app run --host 127.0.0.1 --port 5000`.
   Genera tráfico en el API antes de consultar `http://127.0.0.1:5000/metrics`.
   Prometheus necesita acceso de red al endpoint; no publiques el endpoint en Internet.
   La configuración de scraping y Grafana corresponde a la siguiente fase.

## Contrato de métricas v1
| Métrica | Tipo | Unidad | Etiquetas | Buckets |
| --- | --- | --- | --- | --- |
| `cai_http_requests_total` | Contador | respuestas HTTP | `method`, `route`, `status_class` | No aplica |
| `cai_http_request_duration_seconds` | Histograma | segundos | `method`, `route`, `status_class` | 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5 y +Inf |

- `method` pertenece a una lista fija o es `OTHER`; `route` es el patrón de Flask o `__unmatched__` si no hay ruta; `status_class` agrupa por centena (2xx, 4xx, etc.). No se recogen IDs, consultas, credenciales ni datos de usuario. `/metrics` y `/metrics/` quedan excluidos de ambas métricas.
- Reloj monótono: mide la preparación de la respuesta en Flask, no el tiempo de red ni la transmisión del cuerpo en streaming.
- Usa un proceso para la demo. No suma varios workers: para despliegues multiproceso
  hace falta configurar la agregación Prometheus por separado.

## Pruebas
- Desde esta carpeta, con Flask y prometheus-client:
  `python -m unittest discover -s tests -v`.
- Revisión del contrato y verificación de percentiles (CAI2-19, CAI2-16): ver
  [REVISION_METRICAS.md](REVISION_METRICAS.md); la tabla se regenera con `python tests/percentiles.py`.
- Desde `app_completa` ya instrumentada y con las dependencias de P6:
  `PYTHONPATH="$PWD" python /ruta/a/este/paquete/tests/smoke_p6.py`.
  Usa la factoría real, SQLite temporal y artefactos TF-IDF sintéticos; no usa datos
  de la práctica. Verifica dos respuestas 200, dos 404 en una sola serie normalizada,
  contador e histograma concordantes y scrapes que no cambian las métricas.
