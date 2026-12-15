#!/usr/bin/env python3
"""
Cuestión 5: inicia sesión con el usuario indicado y muestra los usuarios más
centrales de su comunidad, con su centralidad (el criterio se fija en config.py,
SOCIAL_ANALYSIS_CENTRALITY). Comprueba que la respuesta es correcta.
El endpoint exige JWT y cada usuario solo puede consultar su propia comunidad.

Uso, con la aplicación en marcha:
    python scripts/get_central_users.py --user-id 3 --limit 5
"""

from __future__ import annotations

import argparse

import requests

ORIGIN = "http://127.0.0.1:5000"
URL_LOGIN = f"{ORIGIN}/api/auth/login"
URL_USERS = f"{ORIGIN}/api/users"
TIMEOUT = 10
PASSWORD = "ChangeMe123!"


def record(desc: str, response: requests.Response, expected: int, content_ok: bool = True) -> None:
    ok = response.status_code == expected and content_ok
    print(f"   {'PASS' if ok else 'FAIL'} | {desc}: {response.status_code} (esperado {expected})")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Usuarios más centrales de la comunidad de un usuario.")
    parser.add_argument("--user-id", type=int, default=1, help="identificador del usuario (por defecto 1)")
    parser.add_argument("--limit", type=int, default=10, help="número máximo de usuarios (por defecto 10)")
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

    # Un usuario con contactos pertenece a una comunidad; uno sin contactos, a ninguna
    r = requests.get(f"{URL_USERS}/{args.user_id}/friends", headers=headers, timeout=TIMEOUT)
    record(f"GET /api/users/{args.user_id}/friends", r, 200)
    has_friends = r.status_code == 200 and len(r.json()) > 0

    url = f"{URL_USERS}/{args.user_id}/community/central_users"
    r = requests.get(url, params={"limit": args.limit}, headers=headers, timeout=TIMEOUT)
    central_users = r.json() if r.status_code == 200 else []
    ranking = [(-u["centrality"], u["user_id"]) for u in central_users]
    record(
        f"GET /api/users/{args.user_id}/community/central_users?limit={args.limit}",
        r,
        200,
        # Lista vacía solo sin contactos, y ordenada de mayor a menor centralidad
        content_ok=(
            len(central_users) <= args.limit
            and bool(central_users) == has_friends
            and ranking == sorted(ranking)
        ),
    )

    print()
    if not central_users:
        print("Sin usuarios: el usuario no tiene contactos y no pertenece a ninguna comunidad.")
    for idx, u in enumerate(central_users, start=1):
        me = "  <- usuario consultado" if u["user_id"] == args.user_id else ""
        print(f"{idx:02d}. {u['username']} (usuario {u['user_id']}): centralidad {u['centrality']:.4f}{me}")
    print()

    # Un usuario no puede consultar la comunidad de otro
    other_url = f"{URL_USERS}/{args.user_id + 1}/community/central_users"
    r = requests.get(other_url, headers=headers, timeout=TIMEOUT)
    record(f"GET /api/users/{args.user_id + 1}/community/central_users con el token del usuario {args.user_id}", r, 403)
    r = requests.get(url, timeout=TIMEOUT)
    record(f"GET /api/users/{args.user_id}/community/central_users sin token", r, 401)


if __name__ == "__main__":
    main()
