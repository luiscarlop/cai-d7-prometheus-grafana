"""Lanza los tres escenarios de la demo D7 seguidos y resume lo que debería verse (CAI2-17).

1. normal  : tráfico variado y rápido (artículos, valoraciones, similares, usuarios) con
             1 de cada 10 peticiones a un artículo inexistente (404).
2. lento   : lo mismo, pero 1 de cada 20 peticiones a GET /api/articulos, que devuelve todos
             los artículos y tarda ~200 ms: debe subir el p99 (y el p95 si pasa del 5 %).
3. fallos  : tráfico normal y, a los 5 s, bloqueo de la copia de la base de datos hasta el final
             (como demo/provocar_5xx.py): respuestas 500 reales y subida de la proporción de 5xx.

El ritmo es fijo (10 req/s por defecto) para que los tres tramos sean comparables en Grafana.

Solo usa la biblioteca estándar y no modifica la app ni la base de datos del repo.

Uso (desde la raíz del repo, con la app arrancada con demo/arrancar-app.ps1):
    python demo/escenarios.py                       # 60 s por escenario, unos 3 min en total
    python demo/escenarios.py --duracion 90 --solo lento
"""
import argparse
import collections
import math
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from provocar_5xx import DB_POR_DEFECTO, bloqueo_exclusivo, validar_db  # noqa: E402

N_ARTICULOS = 2348  # artículos de app_completa/instance/articles.db


def ruta_normal(rng):
    aid = rng.randint(1, N_ARTICULOS)
    r = rng.random()
    if r < 0.10:
        return "/api/articulos/999999"                 # 404: artículo inexistente
    if r < 0.50:
        return f"/api/articulos/{aid}"                 # ~2 ms
    if r < 0.70:
        return f"/api/articulos/{aid}/rating"
    if r < 0.90:
        return f"/api/articles/{aid}/similars"         # ~20 ms
    return f"/api/users/{rng.randint(1, 5000)}"


def ruta_lenta(rng, n):
    return "/api/articulos" if n % 20 == 0 else ruta_normal(rng)   # 1 de cada 20, ~200 ms


def cliente(base, elegir, fin, resultados, semilla, intervalo):
    rng, n = random.Random(semilla), 0
    siguiente = time.monotonic()
    while time.monotonic() < fin:
        espera = siguiente - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        siguiente = max(siguiente + intervalo, time.monotonic())
        n += 1
        ruta = elegir(rng, n)
        inicio = time.perf_counter()
        try:
            with urllib.request.urlopen(base + ruta, timeout=30) as r:
                r.read()
                codigo = r.status
        except urllib.error.HTTPError as e:
            codigo = e.code
        except OSError:
            codigo = 0
        resultados.append((codigo, time.perf_counter() - inicio))


def percentil(valores, q):
    return valores[max(0, math.ceil(q * len(valores)) - 1)] if valores else float("nan")


def resumir(nombre, resultados, segundos):
    codigos = collections.Counter(c for c, _ in resultados)
    total = len(resultados)
    clase = collections.Counter("sin respuesta" if c == 0 else f"{c // 100}xx" for c, _ in resultados)
    ok = sorted(d for c, d in resultados if 200 <= c < 300)
    ms = lambda s: f"{s * 1000:.1f} ms"
    print(f"\n== {nombre}: {total} peticiones en {segundos:.0f} s ({total / segundos:.1f} req/s)")
    print("   códigos: " + ", ".join(f"{c or 'sin respuesta'} -> {n}" for c, n in sorted(codigos.items())))
    print("   proporción: " + ", ".join(f"{k} {100 * v / total:.1f} %" for k, v in sorted(clase.items())))
    if ok:
        print(f"   latencia 2xx: p50 {ms(percentil(ok, .5))}, p95 {ms(percentil(ok, .95))}, "
              f"p99 {ms(percentil(ok, .99))}, media {ms(sum(ok) / len(ok))}")


def escenario(nombre, base, elegir, duracion, clientes, ritmo, bloqueo_db=None):
    print(f"\n-> {nombre} durante {duracion:.0f} s, {clientes} clientes, ~{ritmo:.0f} req/s...", flush=True)
    resultados, fin = [], time.monotonic() + duracion
    hilos = [threading.Thread(target=cliente, args=(base, elegir, fin, resultados, i, clientes / ritmo),
                              daemon=True)
             for i in range(clientes)]
    inicio = time.monotonic()
    for h in hilos:
        h.start()
    if bloqueo_db:
        time.sleep(5)                                # unos segundos de tráfico sano antes del fallo
        with bloqueo_exclusivo(bloqueo_db):
            print("   base de datos bloqueada", flush=True)
            time.sleep(max(0, fin - time.monotonic()))
        print("   bloqueo liberado", flush=True)
    for h in hilos:
        h.join()
    resumir(nombre, resultados, time.monotonic() - inicio)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", default="http://127.0.0.1:5000")
    p.add_argument("--duracion", type=float, default=60, help="segundos por escenario (por defecto 60)")
    p.add_argument("--clientes", type=int, default=4, help="clientes simultáneos (por defecto 4)")
    p.add_argument("--ritmo", type=float, default=10, help="peticiones por segundo en total (por defecto 10)")
    p.add_argument("--solo", choices=["normal", "lento", "fallos"], help="lanzar un único escenario")
    p.add_argument("--db", type=Path, default=DB_POR_DEFECTO, help="copia de la base de datos que usa la app")
    a = p.parse_args()

    try:
        urllib.request.urlopen(a.base + "/metrics", timeout=5).read()
    except OSError as e:
        sys.exit(f"La app no responde en {a.base} ({e}). Arráncala con demo/arrancar-app.ps1.")

    todos = {
        "normal": dict(elegir=lambda rng, n: ruta_normal(rng)),
        "lento": dict(elegir=ruta_lenta),
        "fallos": dict(elegir=lambda rng, n: ruta_normal(rng), bloqueo_db=None),
    }
    if a.solo in (None, "fallos"):
        todos["fallos"]["bloqueo_db"] = validar_db(a.db)
    for nombre, kw in todos.items():
        if a.solo in (None, nombre):
            escenario(nombre, a.base, duracion=a.duracion, clientes=a.clientes, ritmo=a.ritmo, **kw)
    print("\nListo. En Grafana (CAI D7 - API Flask) se ve cada escenario en su tramo de tiempo.")


if __name__ == "__main__":
    main()
