#!/usr/bin/env python3
"""
Cuestión 6 de la P5: un autor crea un artículo y un experimento con tres
títulos, y se simulan 200 cargas de la portada. En cada una, el servicio de
experimentos decide qué título mostrar y, si es el de índice 2, el lector abre
el artículo (conversión). Al final comprueba los contadores del experimento,
muestra cuántas veces se ha mostrado cada título y borra el experimento y el
artículo.

Uso, con la aplicación en marcha:
    python scripts/full_experiment_flow.py ALGORITMO
donde ALGORITMO es 0 (eps_greedy), 1 (ucb1), 2 (softmax) o 3 (thompson).
"""

from __future__ import annotations

import sys

import requests

ORIGIN = "http://127.0.0.1:5000"
URL_LOGIN = f"{ORIGIN}/api/auth/login"
URL_ARTICLES = f"{ORIGIN}/api/articulos"
URL_DECISIONS = f"{ORIGIN}/api/experiments/decisions"
TIMEOUT = 10
PASSWORD = "ChangeMe123!"

ALGORITHMS = ["eps_greedy", "ucb1", "softmax", "thompson"]
AUTHOR_USERNAME = "ana-zangler"
ARTICLE = {
    "title": "Cómo elegir el mejor título con algoritmos bandit",
    "body": (
        "Este artículo se crea para probar el servicio de experimentos. Su autor propone "
        "varios títulos y un algoritmo bandit decide cuál mostrar a cada lector."
    ),
}
TITLES = [
    "Descubre cómo lanzar un experimento bandit en minutos",
    "Aprende a optimizar títulos con Multi-Armed Bandits",
    "Guía práctica para activar un experimento de títulos",
]
CLICKED_VARIANT = 2   # los lectores solo abren el artículo cuando ven este título
PAGE_SIZE = 5         # artículos de la portada simulada
ITERATIONS = 200


def record(desc: str, response: requests.Response, expected: int, content_ok: bool = True) -> bool:
    ok = response.status_code == expected and content_ok
    print(f"   {'PASS' if ok else 'FAIL'} | {desc}: {response.status_code} (esperado {expected})")
    return ok


def login(username: str) -> dict:
    r = requests.post(URL_LOGIN, json={"username": username, "password": PASSWORD}, timeout=TIMEOUT)
    record(f"LOGIN {username}", r, 200)
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def parse_algorithm(args: list[str]) -> str:
    if len(args) != 1 or args[0] not in {"0", "1", "2", "3"}:
        options = ", ".join(f"{i} ({name})" for i, name in enumerate(ALGORITHMS))
        sys.exit(f"Uso: python scripts/full_experiment_flow.py ALGORITMO, con ALGORITMO en {options}")
    return ALGORITHMS[int(args[0])]


def simulate_readers(article_id: int, experiment_id: int) -> dict | None:
    """
    Simula ITERATIONS cargas de la portada. Devuelve las impresiones de cada
    variante o None si el servicio de experimentos falla.
    """
    # La portada muestra los artículos más recientes; el del experimento es el primero.
    r = requests.get(URL_ARTICLES, timeout=TIMEOUT)
    page = [a["article_id"] for a in r.json()[:PAGE_SIZE]]
    record(f"GET /api/articulos (el artículo {article_id} está en la portada)", r, 200, content_ok=article_id in page)
    items = [{"article_id": aid} for aid in page]

    impressions = {}
    for i in range(1, ITERATIONS + 1):
        r = requests.post(URL_DECISIONS, json={"items": items}, timeout=TIMEOUT)
        if r.status_code != 200:
            record("POST /api/experiments/decisions", r, 200)
            print("   Revisa el error en la consola del servidor. Si es NotImplementedError, completa las")
            print("   funciones de app/algorithms/experiments/logic.py con las del notebook de la P5 (cuestión 6).")
            return None
        decision = next(d for d in r.json()["decisions"] if d["article_id"] == article_id)
        if i == 1:
            others = [d for d in r.json()["decisions"] if d["article_id"] != article_id]
            record("POST /api/experiments/decisions (primera carga)", r, 200,
                   content_ok=decision["experiment_id"] == experiment_id
                   and all(d["decision_id"] is None for d in others))
            print(f"   Título decidido: {decision['title']!r} (variante {decision['variant_index']})")

        variant = decision["variant_index"]
        impressions[variant] = impressions.get(variant, 0) + 1
        if variant == CLICKED_VARIANT:
            r = requests.put(f"{URL_DECISIONS}/{decision['decision_id']}/conversion", timeout=TIMEOUT)
            if r.status_code != 200:
                record(f"PUT conversión de la decisión {decision['decision_id']}", r, 200)
    return impressions


def main() -> None:
    algorithm = parse_algorithm(sys.argv[1:])
    print(f"Algoritmo: {algorithm}")

    author = login(AUTHOR_USERNAME)
    r = requests.post(URL_ARTICLES, json=ARTICLE, headers=author, timeout=TIMEOUT)
    record("POST /api/articulos", r, 201)
    article_id = r.json()["article_id"]
    url_experiments = f"{ORIGIN}/api/articles/{article_id}/experiments"

    r = requests.post(url_experiments, json={"titles": TITLES, "algorithm": algorithm}, headers=author, timeout=TIMEOUT)
    record("POST experimento (draft)", r, 201)
    experiment_id = r.json()["experiment_id"]
    url_experiment = f"{ORIGIN}/api/experiments/{experiment_id}"   # la URI propia del experimento
    r = requests.put(f"{url_experiment}/activate", headers=author, timeout=TIMEOUT)
    record("PUT activar experimento", r, 200, content_ok=r.json()["status"] == "active")

    impressions = simulate_readers(article_id, experiment_id)
    if impressions is not None:
        print(f"   Impresiones por variante: {dict(sorted(impressions.items()))}")
        # El API calcula los contadores a partir del registro de decisiones.
        r = requests.get(url_experiment, headers=author, timeout=TIMEOUT)
        variants = r.json()["variants"]
        counters_ok = all(
            v["impressions"] == impressions.get(v["variant_index"], 0)
            and v["conversions"] == (v["impressions"] if v["variant_index"] == CLICKED_VARIANT else 0)
            for v in variants
        )
        record("GET experimento (impresiones y conversiones de cada variante)", r, 200, content_ok=counters_ok)
        for v in variants:
            print(f"   Variante {v['variant_index']}: {v['impressions']} impresiones, "
                  f"{v['conversions']} conversiones, CTR={v['ctr']}")

    # Limpieza: el experimento y después el artículo
    r = requests.delete(url_experiment, headers=author, timeout=TIMEOUT)
    record("DELETE experimento (limpieza)", r, 204)
    r = requests.delete(f"{URL_ARTICLES}/{article_id}", headers=author, timeout=TIMEOUT)
    record(f"DELETE /api/articulos/{article_id} (limpieza)", r, 204)


if __name__ == "__main__":
    main()
