"""Provoca respuestas 5xx reales en la app para la demo D7 (panel de fallos, CAI2-25).

No añade endpoints de fallo a la app: bloquea en exclusiva la COPIA de la base de datos
que usa la app arrancada con demo/arrancar-app.ps1 ($env:TEMP\\cai-d7-app). Mientras dura
el bloqueo, cada lectura de SQLite espera su timeout (5 s) y falla; el manejador de
errores de la app responde 500. Al terminar se libera el bloqueo y la app vuelve a 200.

Uso (desde la raíz del repo, con la app arrancada):
    python demo/provocar_5xx.py                 # 15 s de bloqueo, 4 clientes
    python demo/provocar_5xx.py --segundos 30 --clientes 8
"""
import argparse
import collections
import contextlib
import os
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DB_POR_DEFECTO = Path(os.environ.get("TEMP", "/tmp")) / "cai-d7-app" / "instance" / "articles.db"


def validar_db(db):
    """Devuelve la ruta absoluta de la copia de la base de datos o termina si no es segura."""
    db = Path(db).resolve()
    if REPO in db.parents:
        sys.exit(f"Me niego a bloquear {db}: está dentro del repo. Arranca la app con demo/arrancar-app.ps1.")
    if not db.exists():
        sys.exit(f"No existe {db}. Arranca antes la app con demo/arrancar-app.ps1.")
    return db


@contextlib.contextmanager
def bloqueo_exclusivo(db):
    """Bloquea en exclusiva la base de datos mientras dura el bloque with."""
    con = sqlite3.connect(validar_db(db), timeout=10, isolation_level=None)
    con.execute("BEGIN EXCLUSIVE")
    try:
        yield
    finally:
        con.execute("ROLLBACK")
        con.close()


def pedir(url, codigos, duraciones, parar):
    while not parar.is_set():
        inicio = time.perf_counter()
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                codigo = r.status
        except urllib.error.HTTPError as e:
            codigo = e.code
        except OSError:
            codigo = "sin respuesta"
        duraciones.append(time.perf_counter() - inicio)
        codigos[codigo] += 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--segundos", type=float, default=15, help="duración del bloqueo (por defecto 15)")
    p.add_argument("--clientes", type=int, default=4, help="peticiones simultáneas (por defecto 4)")
    p.add_argument("--url", default="http://127.0.0.1:5000/api/articulos/1")
    p.add_argument("--db", type=Path, default=DB_POR_DEFECTO, help="copia de la base de datos que usa la app")
    a = p.parse_args()

    db = validar_db(a.db)
    codigos, duraciones, parar = collections.Counter(), [], threading.Event()
    hilos = [threading.Thread(target=pedir, args=(a.url, codigos, duraciones, parar), daemon=True)
             for _ in range(a.clientes)]
    with bloqueo_exclusivo(db):
        print(f"Base de datos bloqueada ({db}) durante {a.segundos:.0f} s; {a.clientes} clientes contra {a.url}")
        for h in hilos:
            h.start()
        time.sleep(a.segundos)
    print("Bloqueo liberado.")
    parar.set()
    for h in hilos:
        h.join()

    total = sum(codigos.values())
    print(f"{total} peticiones: " + ", ".join(f"{c} -> {n}" for c, n in sorted(codigos.items(), key=str)))
    if duraciones:
        print(f"duración media {sum(duraciones) / len(duraciones):.2f} s, máxima {max(duraciones):.2f} s")


if __name__ == "__main__":
    main()
