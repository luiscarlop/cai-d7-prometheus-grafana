# Grafana para la demo D7 (CAI2-18)

Grafana no guarda métricas: consulta a Prometheus con PromQL y dibuja el resultado.
La fuente de datos se **provisiona** desde [`provisioning/datasources/prometheus.yml`](provisioning/datasources/prometheus.yml):
al arrancar, Grafana la crea sola (uid `cai-prometheus`, `http://127.0.0.1:9090`).
No hay claves en el repo: Prometheus local no tiene autenticación y el usuario de Grafana
es el `admin` por defecto, que pide cambiar la contraseña al entrar por primera vez.

Todos los comandos se lanzan **desde la raíz del repo**.

## 1. Descargar Grafana

En <https://grafana.com/grafana/download?platform=windows&edition=oss>, edición **OSS**,
descargar el ZIP *Standalone Windows Binaries* (`grafana-<versión>.windows-amd64.zip`)
y descomprimirlo en `herramientas\grafana\` (que quede `herramientas\grafana\bin\grafana.exe`).
La carpeta `herramientas/` no se sube al repo.

## 2. Arrancar

Antes, Prometheus y la app tienen que estar arrancados (ver [`../prometheus/README.md`](../prometheus/README.md)).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\grafana\arrancar-grafana.ps1
```

El script apunta Grafana a `grafana\provisioning` y guarda sus datos, logs y plugins en
`$env:TEMP\cai-d7-grafana` (fuera del repo). Grafana queda en
<http://127.0.0.1:3000>, solo accesible desde el propio equipo.

Para empezar desde un entorno limpio basta con parar Grafana y borrar `$env:TEMP\cai-d7-grafana`.

## 3. Comprobar (criterio de cierre de CAI2-18)

1. Entrar en <http://127.0.0.1:3000> con `admin` / `admin` (y fijar una contraseña nueva, que no se versiona).
2. *Connections → Data sources*: aparece **Prometheus** (provisionada, no editable). *Test* → "Successfully queried the Prometheus API".
3. *Explore* con la fuente Prometheus y la consulta `up{job="cai-flask"}` → devuelve `1`.

## 4. Dashboard «CAI D7 - API Flask»

Se provisiona desde [`dashboards/cai-d7.json`](dashboards/cai-d7.json) (carpeta *CAI D7* en
*Dashboards*) mediante [`provisioning/dashboards/cai-d7.yml`](provisioning/dashboards/cai-d7.yml).
Se refresca cada 5 s y muestra los últimos 15 min. Si se retoca en la UI, hay que exportar el JSON
(*Export → Export as JSON*) y sustituir `dashboards/cai-d7.json` para que el cambio quede en el repo.

| Panel | Consulta | Ticket |
|---|---|---|
| Tráfico: peticiones por segundo | `sum(rate(cai_http_requests_total{job="cai-flask"}[1m]))` y `sum by (route) (...)` | CAI2-2 |
| Fallos: proporción de respuestas 5xx (4xx aparte) y «5xx en el último minuto» | `(sum(rate(...{status_class="5xx"}[1m])) or vector(0)) / sum(rate(...[1m]))`, igual para 4xx | CAI2-25 |
| Latencia: percentiles p50, p95 y p99 (respuestas 2xx) | `histogram_quantile(0.99, sum by (le) (rate(cai_http_request_duration_seconds_bucket{job="cai-flask",status_class="2xx"}[5m])))`, igual con 0.50 y 0.95, más la media `_sum/_count` como referencia | CAI2-10 |

Comprobación del panel de tráfico: con tráfico local (por ejemplo, el bucle de
[`../prometheus/README.md`](../prometheus/README.md)) la serie *Total* sube en pocos segundos,
cada ruta aparece por separado y el eje indica peticiones/s.

Comprobación del panel de fallos: con la app arrancada con `demo/arrancar-app.ps1`, lanzar
`python demo/provocar_5xx.py` (ver [`../demo/README.md`](../demo/README.md)). La línea roja de 5xx
sube y el indicador cambia de color; los 404 de una ruta inexistente solo suben la línea naranja
de 4xx. Un minuto después de parar todo el tráfico, el indicador muestra «sin tráfico».

Comprobación del panel de percentiles: tráfico rápido a `/api/articulos/1` (unos 2 ms) y, mezclada,
1 de cada 20 peticiones a `/api/articulos` (devuelve todos los artículos, unos 200 ms). Resultado
de referencia (15/12, ventana de 5 min):

| Tráfico | p50 | p95 | p99 | media |
|---|---|---|---|---|
| Solo rápidas (7.011 peticiones) | 2,5 ms | 4,8 ms | 5,0 ms | 1,9 ms |
| Con cola lenta (1,5 % de la ventana) | 2,5 ms | 4,8 ms | **153 ms** | 4,3 ms |

El p99 ve la cola y la media apenas se mueve. El p95 solo la vería si las lentas superasen el 5 %.
