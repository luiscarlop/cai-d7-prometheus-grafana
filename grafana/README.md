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
powershell -ExecutionPolicy Bypass -File .\grafana\arrancar-grafana.ps1
```

El script apunta Grafana a `grafana\provisioning` y guarda sus datos, logs y plugins en
`$env:TEMP\cai-d7-grafana` (fuera del repo). Grafana queda en
<http://127.0.0.1:3000>, solo accesible desde el propio equipo.

Para empezar desde un entorno limpio basta con parar Grafana y borrar `$env:TEMP\cai-d7-grafana`.

## 3. Comprobar (criterio de cierre de CAI2-18)

1. Entrar en <http://127.0.0.1:3000> con `admin` / `admin` (y fijar una contraseña nueva, que no se versiona).
2. *Connections → Data sources*: aparece **Prometheus** (provisionada, no editable). *Test* → "Successfully queried the Prometheus API".
3. *Explore* con la fuente Prometheus y la consulta `up{job="cai-flask"}` → devuelve `1`.
