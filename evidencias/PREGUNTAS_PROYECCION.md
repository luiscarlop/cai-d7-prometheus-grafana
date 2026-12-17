# Preguntas para la proyección del 17/12 (CAI2-7)

Contrastada con la memoria (`Memoria_D7.pdf`, CAI2-21) y con la presentación (CAI2-15): las
respuestas y las cifras coinciden con las de los dos documentos.

Respuestas cortas, de unos 30 segundos, con su responsable. El responsable es quien presenta esa
parte en el vídeo; si no está, responde el siguiente de la columna «Apoyo». Todas las cifras salen de
[PAQUETE_TERRA.md](PAQUETE_TERRA.md); si preguntan algo que no se midió, se dice que no se midió.

| Bloque | Responsable | Apoyo |
|---|---|---|
| A. Métricas y buckets (diapositiva 2) | Luis | Gonzalo |
| B. Scraping y Grafana (diapositiva 3) | Hugo | Luis |
| C. 4xx frente a 5xx (diapositiva 4) | Hugo | Gonzalo |
| D. Percentiles p95/p99 (diapositivas 5 y 6) | Gonzalo | Hugo |
| E. Límites del prototipo (diapositiva 7) | Gonzalo | Luis |

## A. Métricas y buckets · Luis

**A1. ¿Por qué solo dos métricas?**
Con un contador (`cai_http_requests_total`) sacamos tráfico y proporción de fallos, y con un
histograma (`cai_http_request_duration_seconds`) la media y los percentiles. Es lo que pide el
enunciado: tráfico, fallos y latencia. Las dos comparten etiquetas `method`, `route` y `status_class`.

**A2. ¿Por qué esos buckets (5 ms … 5 s)?**
Medimos la P6: las rutas típicas tardan 2, 19, 48 y 218 ms y cada una cae en un bucket distinto, así
que el percentil se estima con buena resolución. El último límite finito es 5 s porque nada del API
debería acercarse a eso; lo que lo supera solo cae en `+Inf`.

**A3. ¿Por qué la ruta es la plantilla y no la URL real?**
Si guardáramos `/api/articulos/17`, cada artículo crearía series nuevas (cardinalidad sin control) y
podríamos guardar datos de usuarios. Con la plantilla (`/api/articulos/<int:article_id>`) el número de
series es fijo, unas 100 del contador. Las URL inexistentes van todas a `__unmatched__`.

**A4. ¿Por qué un histograma y no un summary?**
El summary calcula cuantiles exactos en cada proceso, pero no se pueden sumar entre instancias. El
histograma se agrega en Prometheus con `sum by (le)` y luego `histogram_quantile`. A cambio, el
percentil es una estimación (ver E1).

**A5. ¿Cómo sabéis que la instrumentación cuenta bien?**
19 pruebas unitarias: códigos 2xx/4xx/5xx, excepciones, 404, 405, redirecciones, buckets en segundos y
que `/metrics` no se cuenta a sí mismo. Una es un fallo esperado a propósito: documenta que una
respuesta cortada por un `before_request` anterior no se contaría (la P6 no tiene ninguno).

## B. Scraping y Grafana · Hugo

**B1. ¿Qué es el modelo pull?**
El API no envía nada: publica sus contadores en `/metrics` y Prometheus va a leerlos cada 5 s. Si la
app se cae, Prometheus lo detecta porque el scrape falla y `up{job="cai-flask"}` pasa a 0.

**B2. ¿Por qué cada 5 s?**
Da 12 muestras por minuto, suficientes para `rate(...[1m])` en los paneles, y cada scrape cuesta unos
40 ms. Más rápido no aporta nada en una demo; más lento haría las curvas más bruscas.

**B3. ¿Qué pasa si Prometheus no puede leer `/metrics`?**
El target sale DOWN y hay un hueco en las gráficas, como el de la captura 03 cuando reiniciamos la
app. Al reiniciar, los contadores de la app vuelven a cero; `rate` lo detecta como un reinicio y no
da valores negativos.

**B4. ¿Cómo se configura Grafana?**
Nada a mano. La fuente de datos Prometheus y el dashboard se cargan al arrancar desde ficheros del
repo (`grafana/provisioning` y `grafana/dashboards/cai-d7.json`). Quien clone el repo obtiene lo mismo.

**B5. ¿Por qué las curvas suben en rampa si el tráfico empieza de golpe?**
`rate(...[1m])` es la media del último minuto: tarda un minuto en reflejar del todo un cambio.

## C. 4xx frente a 5xx · Hugo

**C1. ¿Por qué separar 4xx de 5xx?**
Un 4xx es un error del cliente (ruta que no existe, falta de login) y el servicio está bien. Un 5xx es
un fallo nuestro. Si los mezcláramos, un cliente que pide rutas inexistentes parecería una caída.

**C2. ¿Por qué una proporción y no el número de fallos?**
10 fallos con 10.000 peticiones no es lo mismo que con 20. La proporción es comparable a cualquier
nivel de tráfico.

**C3. ¿Qué hace `or vector(0)`?**
Si nunca ha habido un 5xx, la serie no existe y Prometheus no devuelve nada: el panel quedaría vacío.
`or vector(0)` lo convierte en 0 %.

**C4. ¿Y si no hay tráfico?**
La proporción es 0/0 = NaN y el indicador muestra «sin tráfico». Un 0 % haría creer que todo va bien
cuando en realidad no sabemos nada.

**C5. ¿Cómo provocasteis los 5xx?**
Bloqueando en exclusiva una copia de la base de datos SQLite: las consultas esperan 5 s, fallan y la
app devuelve 500 reales. No añadimos endpoints de fallo a la app y nunca tocamos la base del repo.

**C6. ¿Por qué en el tramo de fallos los 4xx bajan a 0 %?**
Para saber que un artículo no existe, la app tiene que consultar la base de datos. Con la base
bloqueada, esa consulta también falla y la petición que antes era un 404 acaba en 500.

## D. Percentiles p95/p99 · Gonzalo

**D1. ¿Por qué no basta la media?**
Con un 2 % de peticiones lentas la media sale 54 ms, pero la mayoría tarda unos 22 ms y las lentas
más de 1,2 s: la media no describe a nadie. El p99 sí ve la cola (1.578,9 ms exacto).

**D2. ¿Qué significa p99 = 238 ms?**
Que el 99 % de las peticiones correctas tardó 238 ms o menos, y el 1 % más lento tardó más.

**D3. ¿Por qué mostrar p95 y p99?**
El p95 solo ve la cola cuando las lentas superan el 5 %: con un 2 % se queda en 29,5 ms y con un 8 %
sube a 1.493,7 ms. El p99 la ve antes. Juntos dicen cuánta gente sufre la lentitud.

**D4. ¿Por qué solo respuestas 2xx en la latencia?**
Un 404 tarda 1 ms y un 401 0,6 ms. Mezclados con las respuestas correctas bajarían los percentiles y
esconderían la lentitud real. Los 500 del bloqueo tardan 5–7 s y también los falsearían.

**D5. ¿Cómo sabéis que el percentil está bien calculado?**
Pasamos 1000 latencias conocidas por la instrumentación real, replicamos `histogram_quantile` y lo
contrastamos con Prometheus 3.17.0: coinciden en los 12 casos (4 escenarios × 3 percentiles).

**D6. ¿Por qué ventana de 5 min en los percentiles y de 1 min en el resto?**
Un percentil necesita bastantes muestras para ser estable; con 1 min y poco tráfico saltaría mucho.
A cambio, reacciona más despacio.

## E. Límites del prototipo · Gonzalo

**E1. ¿Son exactos los percentiles de Prometheus?**
No: interpola dentro del bucket. Con buckets anchos el error puede ser de cientos de ms (p99 real
1.898,7 ms frente a 2.312,5 ms estimado). Siempre cae dentro del bucket correcto.

**E2. ¿Qué pasa con una petición de 8 s?**
Cae en `+Inf` y el percentil se queda en 5 s, el último límite finito. Si fuera habitual, habría que
añadir buckets mayores.

**E3. ¿Esto valdría en producción?**
No tal cual: una sola instancia, servidor de desarrollo de Flask, todo en `127.0.0.1` y `/metrics` sin
autenticación. Haría falta un servidor WSGI, proteger `/metrics` o exponerlo solo en la red interna,
y alertas.

**E4. ¿Qué haríais después?**
Reglas de alerta en Prometheus (por ejemplo, 5xx por encima del 5 % durante 5 min o p99 por encima de
un umbral) y separar la latencia por ruta para saber qué endpoint arreglar: en la demo, la lenta es
`GET /api/articulos`, que devuelve 13,8 MB.

**E5. ¿Por qué `status_class` y no el código exacto?**
Para mantener pocas series. Basta para separar cliente de servidor; a cambio no distinguimos un 401
de un 404.

**E6. ¿La latencia de Grafana es la que nota el usuario?**
No exactamente. Grafana muestra la latencia del servidor, medida dentro de Flask. La que imprime
`demo/escenarios.py` es la del cliente, mayor porque incluye la transferencia de la respuesta y la
espera en cola.
