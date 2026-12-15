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
