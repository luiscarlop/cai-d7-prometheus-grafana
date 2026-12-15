#!/usr/bin/env python3
"""
Cuestión 5: inicia sesión con el usuario indicado y muestra sus sugerencias de
contacto: usuarios que aún no son contactos suyos, con el número de contactos que
tienen en común con él. Comprueba que la respuesta es correcta.
El endpoint exige JWT y cada usuario solo puede consultar sus propias sugerencias.

Uso, con la aplicación en marcha:
    python scripts/get_friend_suggestions.py --user-id 3 --limit 5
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
    parser = argparse.ArgumentParser(description="Sugerencias de contacto de un usuario.")
    parser.add_argument("--user-id", type=int, default=1, help="identificador del usuario (por defecto 1)")
    parser.add_argument("--limit", type=int, default=10, help="número máximo de sugerencias (por defecto 10)")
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

    # Contactos actuales, para comprobar que no se sugiere ninguno
    r = requests.get(f"{URL_USERS}/{args.user_id}/friends", headers=headers, timeout=TIMEOUT)
    record(f"GET /api/users/{args.user_id}/friends", r, 200)
    friend_ids = {friend["user_id"] for friend in r.json()} if r.status_code == 200 else set()

    url = f"{URL_USERS}/{args.user_id}/friend_suggestions"
    r = requests.get(url, params={"limit": args.limit}, headers=headers, timeout=TIMEOUT)
    suggestions = r.json() if r.status_code == 200 else []
    ids = [s["user_id"] for s in suggestions]
    ranking = [(-s["common_friends"], s["user_id"]) for s in suggestions]
    record(
        f"GET /api/users/{args.user_id}/friend_suggestions?limit={args.limit}",
        r,
        200,
        # Sin el propio usuario ni sus contactos, con algún contacto en común y ordenadas
        content_ok=(
            len(suggestions) <= args.limit
            and args.user_id not in ids
            and not friend_ids & set(ids)
            and all(s["common_friends"] > 0 for s in suggestions)
            and ranking == sorted(ranking)
        ),
    )

    print(f"\nContactos: {len(friend_ids)}")
    if not suggestions:
        print("Sin sugerencias: el usuario no tiene contactos o ya conoce a todos los contactos de sus contactos.")
    for idx, s in enumerate(suggestions, start=1):
        print(f"{idx:02d}. {s['username']} (usuario {s['user_id']}): {s['common_friends']} contactos en común")
    print()

    # Un usuario no puede consultar las sugerencias de otro
    other_url = f"{URL_USERS}/{args.user_id + 1}/friend_suggestions"
    r = requests.get(other_url, headers=headers, timeout=TIMEOUT)
    record(f"GET /api/users/{args.user_id + 1}/friend_suggestions con el token del usuario {args.user_id}", r, 403)
    r = requests.get(url, timeout=TIMEOUT)
    record(f"GET /api/users/{args.user_id}/friend_suggestions sin token", r, 401)


if __name__ == "__main__":
    main()
