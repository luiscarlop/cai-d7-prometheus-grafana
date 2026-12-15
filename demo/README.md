# Demo D7: arranque de la app y escenarios

Todos los comandos se lanzan **desde la raíz del repo** con el entorno `CAI` activado.

## Arrancar la app

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\demo\arrancar-app.ps1
```

La app escucha en `127.0.0.1:5000` y usa una **copia** de `app_completa/instance`
en `$env:TEMP\cai-d7-app`, así que la demo nunca modifica `app_completa/instance/articles.db`,
que está versionada. Con `-Limpia` se descarta la copia y se vuelve a copiar.

## Provocar fallos 5xx (panel de fallos, CAI2-25)

```powershell
python demo/provocar_5xx.py
```

No añade endpoints de fallo a la app. Bloquea en exclusiva la copia de la base de datos durante
15 s (`--segundos`) mientras 4 clientes (`--clientes`) piden `/api/articulos/1`: cada lectura espera
el timeout de SQLite (5 s), falla y la app responde **500**. Al liberar el bloqueo la app vuelve a
responder 200. El script se niega a bloquear una base de datos que esté dentro del repo.

Resultado de referencia (15/12, bloqueo de 20 s): 12 peticiones, 8 con 500 y 4 con 200 (las que
terminaron tras liberar el bloqueo), de unos 6,7 s cada una.

Como esas respuestas tardan más de 5 s, caen por encima del último bucket del histograma: en el
panel de percentiles el p99 se queda en 5 s mientras dura el bloqueo (ver
`instrumentacion/REVISION_METRICAS.md`, hallazgo 4).

## Los tres escenarios seguidos (CAI2-17)

```powershell
python demo/escenarios.py
```

Lanza tres escenarios de 60 s (`--duracion`) con 4 clientes (`--clientes`) a un ritmo fijo de
10 peticiones/s en total (`--ritmo`), para que los tramos sean comparables, y al final de cada
uno imprime cuántas peticiones hizo, sus códigos y la latencia de las 2xx medida en el cliente.
Con `--solo normal|lento|fallos` se lanza uno solo.

| Escenario | Tráfico | Qué debe verse en Grafana |
|---|---|---|
| normal | artículos, valoraciones, similares y usuarios; 1 de cada 10 a un artículo inexistente | tráfico estable por ruta; 4xx ≈ 10 %, 5xx = 0 %; percentiles de pocos ms |
| lento | lo mismo + 1 de cada 20 a `GET /api/articulos` (~200 ms) | sube el p99 (y el p95 si las lentas pasan del 5 % de la ventana); la media apenas se mueve |
| fallos | tráfico normal; a los 5 s se bloquea la copia de la base de datos hasta el final | 500 reales: sube la proporción de 5xx y el indicador se pone rojo; el tráfico cae porque cada petición espera 5 s |

Resultado de referencia (15/12, 60 s por escenario a 10 req/s; valores de los paneles al terminar cada uno):

| Tras el escenario | 5xx | 4xx | p50 | p95 | p99 | media |
|---|---|---|---|---|---|---|
| normal | 0 % | 11 % | 3,8 ms | 34 ms | 47 ms | 7,5 ms |
| lento | 0 % | 11 % | 3,8 ms | 40 ms | **538 ms** | 17,8 ms |
| fallos | **84 %** | 0 % | 3,7 ms | 40 ms | 681 ms | 27,5 ms |

Las latencias que imprime el script son las del cliente (incluyen la transferencia de la
respuesta y la espera en cola) y son mayores que las del servidor que muestra Grafana.

## Guion de la demo desde cero

1. Parar app, Prometheus y Grafana si estaban en marcha y borrar sus datos para empezar limpio:
   ```powershell
   Remove-Item -Recurse -Force $env:TEMP\cai-d7-prometheus-data, $env:TEMP\cai-d7-grafana -ErrorAction SilentlyContinue
   ```
2. Terminal 1, app sobre una copia nueva de la base de datos:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\demo\arrancar-app.ps1 -Limpia
   ```
3. Terminal 2, Prometheus:
   ```powershell
   .\herramientas\prometheus\prometheus.exe --config.file=.\prometheus\prometheus.yml --storage.tsdb.path=$env:TEMP\cai-d7-prometheus-data --web.listen-address=127.0.0.1:9090
   ```
4. Terminal 3, Grafana:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\grafana\arrancar-grafana.ps1
   ```
5. Comprobar `http://127.0.0.1:9090/targets` (cai-flask **UP**) y abrir en Grafana
   *Dashboards → CAI D7 → CAI D7 - API Flask*, con rango *Last 15 minutes*.
6. Terminal 4: `python demo/escenarios.py` y esperar unos 3 min.
7. Hacer la captura del dashboard con los tres tramos visibles y guardar la salida del script.

Series y ventanas que usa cada panel:

| Panel | Serie | Ventana |
|---|---|---|
| Tráfico | `cai_http_requests_total` | `rate[1m]` |
| Fallos e indicador 5xx | `cai_http_requests_total` por `status_class` | `rate[1m]` |
| Percentiles | `cai_http_request_duration_seconds_bucket` (`_sum`, `_count` para la media), solo `status_class="2xx"` | `rate[5m]` |

La captura y el JSON del dashboard (`grafana/dashboards/cai-d7.json`) no contienen datos privados:
solo rutas de la API, códigos agregados y tiempos; los usuarios de la base de datos son de prueba
(`lector-N@example.com`).
