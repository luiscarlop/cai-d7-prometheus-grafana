# Trabajo D7 · Vigilar la aplicación con Prometheus y Grafana

Trabajo D7 del Bloque II de **Conceptos Avanzados de Internet** (Máster Universitario en Ingeniería de
Telecomunicación, UPCT, curso 2026-27).

**Equipo:** Luis Carretero López, Gonzalo Pérez Gil y Hugo Bravo Gómez.

> ¿Cuántas peticiones recibe el API, cuántas fallan y cuánto tardan? Explicar cómo recoge Prometheus esas
> medidas, por qué el tiempo de respuesta se resume con percentiles y no con la media, y qué medidas
> expondría el API. Se valorará instrumentarlo y montar un panel en Grafana. (Enunciado D7)

Instrumentamos el API Flask de la práctica 6 con dos métricas, Prometheus las recoge cada 5 s y un
dashboard de Grafana muestra tráfico, proporción de fallos (4xx y 5xx por separado) y percentiles de
latencia (p50, p95 y p99). Todo funciona en local (`127.0.0.1`).

## Qué hay en el repositorio

| Carpeta | Contenido |
|---|---|
| [`instrumentacion/`](instrumentacion) | `cai_metrics.py` (la instrumentación), el contrato de métricas v1, las pruebas unitarias y la revisión técnica ([`REVISION_METRICAS.md`](instrumentacion/REVISION_METRICAS.md)) |
| [`app_completa/`](app_completa) | La app de la P6 con la instrumentación ya integrada (`init_metrics(app)` en `app/__init__.py`) y su base de datos de prueba |
| [`prometheus/`](prometheus) | `prometheus.yml` (job `cai-flask`, scrape cada 5 s) e instrucciones |
| [`grafana/`](grafana) | Fuente de datos y dashboard provisionados desde ficheros, y script de arranque |
| [`demo/`](demo) | Arranque de la app, los tres escenarios de la demo (normal, lento y con fallos) y el guion para repetirla desde cero |
| [`evidencias/`](evidencias) | Capturas 01–07 de la demo y el paquete de evidencias con cifras, consultas PromQL y límites ([`PAQUETE_TERRA.md`](evidencias/PAQUETE_TERRA.md)) |

## Métricas que expone el API (`GET /metrics`)

| Métrica | Tipo | Etiquetas | Para qué |
|---|---|---|---|
| `cai_http_requests_total` | Counter | `method`, `route`, `status_class` | Tráfico y proporción de fallos |
| `cai_http_request_duration_seconds` | Histogram | `method`, `route`, `status_class` | Percentiles de latencia y media |

- `route` es la plantilla de Flask (`/api/articulos/<int:article_id>`), nunca el ID ni la query string;
  las URL que no existen se agrupan en `__unmatched__`. Así el número de series está acotado.
- Buckets fijos de 5 ms a 5 s (0,005 … 5) más `+Inf`.
- `/metrics` no se cuenta a sí mismo.

El contrato completo está en [`instrumentacion/README.md`](instrumentacion/README.md#contrato-de-métricas-v1).

## Requisitos

Probado en Windows 11 con PowerShell.

- El entorno de la asignatura ([`app_completa/CAI.lock.yml`](app_completa/CAI.lock.yml), Python 3.13 y Flask 3.1.2)
  más `prometheus-client`:
  ```powershell
  pip install -r .\instrumentacion\requirements-metrics.txt   # prometheus-client==0.26.0
  ```
- **Prometheus 3.17.0** para Windows, descomprimido en `herramientas\prometheus\` ([`prometheus/README.md`](prometheus/README.md)).
- **Grafana OSS 13.4.0** para Windows, descomprimido en `herramientas\grafana\` ([`grafana/README.md`](grafana/README.md)).

La carpeta `herramientas/` está en `.gitignore`: los binarios no se suben al repositorio.

## Ejecutar la demo

Todos los comandos se lanzan **desde la raíz del repositorio**, cada servicio en su terminal.

```powershell
# 1. App en 127.0.0.1:5000, sobre una copia de la base de datos en $env:TEMP
powershell -NoProfile -ExecutionPolicy Bypass -File .\demo\arrancar-app.ps1 -Limpia

# 2. Prometheus en 127.0.0.1:9090
.\herramientas\prometheus\prometheus.exe --config.file=.\prometheus\prometheus.yml --storage.tsdb.path=$env:TEMP\cai-d7-prometheus-data --web.listen-address=127.0.0.1:9090

# 3. Grafana en 127.0.0.1:3000, con la fuente de datos y el dashboard ya provisionados
powershell -NoProfile -ExecutionPolicy Bypass -File .\grafana\arrancar-grafana.ps1

# 4. Tráfico: tres escenarios de 60 s a 10 req/s (normal, lento y con fallos)
python demo/escenarios.py
```

Después:

1. En `http://127.0.0.1:9090/targets`, el target `cai-flask` debe aparecer en **UP**.
2. En Grafana (`http://127.0.0.1:3000`), abrir *Dashboards → CAI D7 → CAI D7 - API Flask* con rango
   *Last 15 minutes*. La contraseña de `admin` se fija al entrar por primera vez.

El guion completo, con el resultado esperado de cada escenario y las series y ventanas de cada panel,
está en [`demo/README.md`](demo/README.md).

## Pruebas

```powershell
cd instrumentacion
python -m unittest discover -s tests -v   # 19 pruebas: OK (1 fallo esperado, documentado)
cd ..
```

La prueba marcada como fallo esperado documenta a propósito un límite conocido (una respuesta dada desde
un `before_request` registrado antes que el nuestro no se cuenta). `instrumentacion/tests/contrastar_prometheus.py`
contrasta nuestra réplica de `histogram_quantile` con Prometheus real (coincide en los 12 casos).

## Entregables

- **Memoria** (`Memoria_D7.pdf`, plantilla Conference-template-A4) y **presentación** (`presentacion_D7.pdf`):
  se entregan en el ZIP de Aula Virtual junto con este repositorio.
- **Vídeo** de la presentación (~8 min): enlace en OneDrive indicado en la entrega.

## Seguridad

El repositorio no contiene claves ni secretos: Prometheus y Grafana corren en local sin credenciales
versionadas, la app usa su configuración de desarrollo y los usuarios de la base de datos son de prueba
(`lector-N@example.com`). Los datos de ejecución de Prometheus, Grafana y la app se guardan en `$env:TEMP`,
fuera del repositorio.
