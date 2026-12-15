# Prometheus para la demo D7 (CAI2-24)

Prometheus **raspa** (scrape) la app cada 5 s: hace `GET http://127.0.0.1:5000/metrics`,
guarda cada serie con su marca de tiempo y permite consultarla con PromQL.
La app no envía nada; solo expone sus contadores e histogramas en `/metrics`.

Todo es local: la app escucha en `127.0.0.1:5000` y Prometheus en `127.0.0.1:9090`.
Todos los comandos se lanzan **desde la raíz del repo**.

## 1. Requisitos

- La app [`../app_completa`](../app_completa) (P6), que ya trae la instrumentación integrada
  (`cai_metrics.py` junto a `wsgi.py` e `init_metrics(app)` en `app/__init__.py`).
- El entorno de la asignatura (`app_completa/CAI.lock.yml`) más `prometheus-client==0.26.0`:
  ```powershell
  pip install -r .\instrumentacion\requirements-metrics.txt
  ```
- Prometheus para Windows (probado con la **3.17.0**): el ZIP `prometheus-3.17.0.windows-amd64.zip` de
  <https://prometheus.io/download/>. Descomprimirlo en `herramientas\prometheus\`
  (de forma que quede `herramientas\prometheus\prometheus.exe`). La carpeta `herramientas/`
  está en `.gitignore`: los binarios no se suben al repo.
- La base de datos de Prometheus se guarda en `$env:TEMP`, fuera del repo.

## 2. Validar la configuración

```powershell
.\herramientas\prometheus\promtool.exe check config .\prometheus\prometheus.yml
```

Debe terminar con `SUCCESS`.

## 3. Arrancar la app (terminal 1)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\demo\arrancar-app.ps1
```

Arranca la app en `127.0.0.1:5000` sobre una copia de `app_completa/instance` en `$env:TEMP`,
para que la demo no modifique la base de datos versionada (ver [`../demo/README.md`](../demo/README.md)).

Comprobar que `http://127.0.0.1:5000/metrics` responde con texto que empieza por `# HELP`.

## 4. Arrancar Prometheus (terminal 2)

```powershell
.\herramientas\prometheus\prometheus.exe --config.file=.\prometheus\prometheus.yml --storage.tsdb.path=$env:TEMP\cai-d7-prometheus-data --web.listen-address=127.0.0.1:9090
```

## 5. Comprobar (criterio de cierre de CAI2-24)

1. `http://127.0.0.1:9090/targets`: el job `cai-flask` aparece en estado **UP**.
2. Generar algo de tráfico (terminal 3):
   ```powershell
   1..20 | ForEach-Object { Invoke-WebRequest http://127.0.0.1:5000/api/articulos/1 -UseBasicParsing | Out-Null }
   ```
3. En `http://127.0.0.1:9090/query`, la consulta `cai_http_requests_total` devuelve series
   con `job="cai-flask"`, `route="/api/articulos/<int:article_id>"` y `status_class="2xx"`.

Para parar, `Ctrl+C` en las terminales. Los datos quedan en `$env:TEMP\cai-d7-prometheus-data`
y se pueden borrar sin problema.
