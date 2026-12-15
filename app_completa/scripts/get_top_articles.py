#!/usr/bin/env python3
"""
Cuestión 5: inicia sesión con el usuario indicado y muestra los artículos mejor
valorados por su comunidad, con la media y el número de valoraciones de sus
miembros. Comprueba que la respuesta es correcta.
El endpoint exige JWT y cada usuario solo puede consultar su propia comunidad.

Uso, con la aplicación en marcha:
    python scripts/get_top_articles.py --user-id 3 --limit 5
"""

from __future__ import annotations

import argparse

import requests

ORIGIN = "http://127.0.0.1:5000"
URL_LOGIN = f"{ORIGIN}/api/auth/login"
URL_USERS = f"{ORIGIN}/api/users"
URL_ARTICLES = f"{ORIGIN}/api/articulos"
TIMEOUT = 10
PASSWORD = "ChangeMe123!"
MIN_RATINGS = 3  # SOCIAL_ANALYSIS_MIN_RATINGS en config.py


def record(desc: str, response: requests.Response, expected: int, content_ok: bool = True) -> None:
    ok = response.status_code == expected and content_ok
    print(f"   {'PASS' if ok else 'FAIL'} | {desc}: {response.status_code} (esperado {expected})")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Artículos mejor valorados en la comunidad de un usuario.")
    parser.add_argument("--user-id", type=int, default=1, help="identificador del usuario (por defecto 1)")
    parser.add_argument("--limit", type=int, default=10, help="número máximo de artículos (por defecto 10)")
    return parser.parse_args()


def login(user_id: int) -> dict | None:
    """Obtiene el nombre del usuario, inicia sesión y devuelve las cabeceras con el token."""
    r = requests.get(f"{URL_USERS}/{user_id}", timeout=TIMEOUT)
    record(f"GET /api/users/{user_id}", r, 200)
    if r.status_code != 200:
        return None
    username = r.json()["username"]

    r = requests.post(URL_LOGIN, json={"username": username, "password": PASSWORD}, timeout=TIMEOUT)
    record(f"LOGIN {username}", r, 200)
    if r.status_code != 200:
        return None
    print(f"\n=== {username} (usuario {user_id}) ===\n")
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def main() -> None:
    args = parse_args()
    headers = login(args.user_id)
    if headers is None:
        return

    # Un usuario sin contactos no pertenece a ninguna comunidad
    r = requests.get(f"{URL_USERS}/{args.user_id}/friends", headers=headers, timeout=TIMEOUT)
    record(f"GET /api/users/{args.user_id}/friends", r, 200)
    has_friends = r.status_code == 200 and len(r.json()) > 0

    url = f"{URL_USERS}/{args.user_id}/community/top_articles"
    r = requests.get(url, params={"limit": args.limit}, headers=headers, timeout=TIMEOUT)
    articles = r.json() if r.status_code == 200 else []
    ranking = [(-a["avg_score"], -a["rating_count"], a["article_id"]) for a in articles]
    record(
        f"GET /api/users/{args.user_id}/community/top_articles?limit={args.limit}",
        r,
        200,
        # Ordenados por media y número de valoraciones, con el mínimo de valoraciones
        content_ok=(
            len(articles) <= args.limit
            and (has_friends or not articles)
            and all(a["rating_count"] >= MIN_RATINGS and 1 <= a["avg_score"] <= 5 for a in articles)
            and ranking == sorted(ranking)
        ),
    )

    print()
    if not articles:
        print("Sin artículos: el usuario no tiene contactos y no pertenece a ninguna comunidad.")
    for idx, a in enumerate(articles, start=1):
        print(f"{idx:02d}. {a['title']} (artículo {a['article_id']})")
        print(f"    media {a['avg_score']:.2f} con {a['rating_count']} valoraciones de la comunidad")
    print()

    # Cada artículo existe y la lista muestra su título
    for a in articles:
        r = requests.get(f"{URL_ARTICLES}/{a['article_id']}", timeout=TIMEOUT)
        record(f"GET /api/articulos/{a['article_id']}", r, 200, content_ok=r.json().get("title") == a["title"])

    # Un usuario no puede consultar la comunidad de otro
    other_url = f"{URL_USERS}/{args.user_id + 1}/community/top_articles"
    r = requests.get(other_url, headers=headers, timeout=TIMEOUT)
    record(f"GET /api/users/{args.user_id + 1}/community/top_articles con el token del usuario {args.user_id}", r, 403)
    r = requests.get(url, timeout=TIMEOUT)
    record(f"GET /api/users/{args.user_id}/community/top_articles sin token", r, 401)


if __name__ == "__main__":
    main()
