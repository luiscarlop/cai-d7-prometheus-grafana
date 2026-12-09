# CAI D7 · Métricas HTTP del API Flask (P6)

Origen comprobado: `Practicas/Codigo_P6/app_completa` del Máster Teleco UPCT.
Punto de entrada: `wsgi.py:app`, creado por `app/__init__.py:create_app()`.
Rutas verificadas: `GET /api/articulos`, `GET /api/users` y
`GET /api/articulos/<int:article_id>`. El ZIP no incluye la aplicación base,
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
- `cai_http_requests_total`: contador de respuestas HTTP finalizadas.
- `cai_http_request_duration_seconds`: histograma de la preparación de la respuesta en
  Flask, medido con reloj monótono. No incluye tiempo de red ni transmisión del cuerpo
  de respuestas en streaming. Buckets en segundos: .005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5 y +Inf.
- Etiquetas: `method` (lista fija u OTHER), `route` (plantilla declarada en Flask;
  `__unmatched__` si no hay ruta) y `status_class` (2xx, 4xx, etc.).
  Nunca se usan URLs concretas, IDs, queries, cabeceras ni cuerpos. No se cuenta el scrape.
- Usa un proceso para la demo. No suma varios workers: para despliegues multiproceso
  hace falta configurar la agregación Prometheus por separado.

## Pruebas
- Desde esta carpeta, con Flask y prometheus-client:
  `python -m unittest discover -s tests -v`.
- Desde `app_completa` ya instrumentada y con las dependencias de P6:
  `PYTHONPATH="$PWD" python /ruta/a/este/paquete/tests/smoke_p6.py`.
  Usa la factoría real, SQLite temporal y artefactos TF-IDF sintéticos; no usa datos
  de la práctica. Verifica dos respuestas 200, dos 404 en una sola serie normalizada,
  contador e histograma concordantes y scrapes que no cambian las métricas.
