# Evidencias de la demo D7 (15/12/2026)

Paquete completo para la memoria y la presentación (consultas, comandos, cifras, límites y aportaciones): [PAQUETE_TERRA.md](PAQUETE_TERRA.md).

Preguntas y respuestas para la proyección del 17/12 (versión provisional, pendiente de la memoria): [PREGUNTAS_PROYECCION.md](PREGUNTAS_PROYECCION.md).

Capturas de la demo local, recortadas para quitar las pestañas y la barra del navegador.
Solo muestran rutas de la API, códigos agregados y tiempos; no hay datos privados.

| Captura | Qué muestra | Ticket |
|---|---|---|
| [01-prometheus-target-up.png](01-prometheus-target-up.png) | Prometheus raspa `127.0.0.1:5000/metrics` cada 5 s: target `cai-flask` en **UP** | CAI2-24 |
| [02-grafana-fuente-prometheus-test.png](02-grafana-fuente-prometheus-test.png) | Fuente Prometheus provisionada; *Test* correcto | CAI2-18 |
| [03-grafana-explore-up.png](03-grafana-explore-up.png) | `up{job="cai-flask"}` = 1 en *Explore* (el hueco es un reinicio de la app) | CAI2-18 |
| [04-panel-trafico.png](04-panel-trafico.png) | Peticiones/s total y por ruta (hasta 12,5 req/s) | CAI2-2 |
| [05-panel-fallos.png](05-panel-fallos.png) | 4xx al 33,3 % con tráfico normal; con la base de datos bloqueada, 5xx al 73 % e indicador en rojo | CAI2-25 |
| [06-panel-percentiles.png](06-panel-percentiles.png) | Con 1 de cada 20 peticiones lentas: p50 2,7 ms, p95 101 ms, p99 238 ms y media 11,7 ms | CAI2-10 |
| [07-demo-completa-tres-escenarios.png](07-demo-completa-tres-escenarios.png) | Demo desde cero con `demo/escenarios.py`: tramos normal, lento y con fallos (5xx máx. 84,7 %, p99 hasta 720 ms, media 29,7 ms) | CAI2-17 |

En la captura 07 el indicador marca 0,0 % porque se tomó después de liberar el bloqueo, cuando
las 500 ya habían salido de la ventana de 1 min; el pico de 5xx se ve en el panel de fallos.
