#!/usr/bin/env python3
"""
Cuestión 15 de la P4: inicia sesión con un autor y dos lectores simulados y
muestra, para cada uno, sus recomendaciones por filtrado colaborativo: título y
un fragmento (≈30 palabras) del resumen.
El endpoint exige JWT y cada usuario solo puede consultar sus propias recomendaciones.
"""

from __future__ import annotations

import requests

ORIGIN = "http://127.0.0.1:5000"
URL_LOGIN = f"{ORIGIN}/api/auth/login"
URL_USERS = f"{ORIGIN}/api/users"
TIMEOUT = 10
PASSWORD = "ChangeMe123!"

USERNAMES = ("alberto-brivler", "lector-0200", "lector-2500")
LIMIT = 5
SNIPPET_WORDS = 30


def record(desc: str, response: requests.Response, expected: int, content_ok: bool = True) -> None:
    ok = response.status_code == expected and content_ok
    print(f"   {'PASS' if ok else 'FAIL'} | {desc}: {response.status_code} (esperado {expected})")


def snippet(text: str | None) -> str:
    words = (text or "").split()
    if not words:
        return "<sin resumen>"
    return " ".join(words[:SNIPPET_WORDS]) + (" ..." if len(words) > SNIPPET_WORDS else "")


def login(username: str) -> tuple[int, dict]:
    """Inicia sesión y devuelve (user_id, cabeceras con el token)."""
    r = requests.post(URL_LOGIN, json={"username": username, "password": PASSWORD}, timeout=TIMEOUT)
    record(f"LOGIN {username}", r, 200)
    data = r.json()
    return data["user"]["user_id"], {"Authorization": f"Bearer {data['access_token']}"}


def main() -> None:
    sessions = [(username, *login(username)) for username in USERNAMES]

    for username, user_id, headers in sessions:
        r = requests.get(f"{URL_USERS}/{user_id}/recommendations", params={"limit": LIMIT}, headers=headers, timeout=TIMEOUT)
        recs = r.json() if r.status_code == 200 else []
        record(f"GET /api/users/{user_id}/recommendations", r, 200, content_ok=len(recs) == LIMIT)
        print(f"\n=== {username} (usuario {user_id}) ===")
        for idx, article in enumerate(recs, start=1):
            print(f"{idx:02d}. {article['title']}")
            print(f"    {snippet(article['summary'])}")
        print()

    # Un usuario no puede consultar las recomendaciones de otro
    (_, _, headers), (_, other_id, _) = sessions[0], sessions[1]
    r = requests.get(f"{URL_USERS}/{other_id}/recommendations", headers=headers, timeout=TIMEOUT)
    record(f"GET /api/users/{other_id}/recommendations con el token de {USERNAMES[0]}", r, 403)
    r = requests.get(f"{URL_USERS}/{other_id}/recommendations", timeout=TIMEOUT)
    record(f"GET /api/users/{other_id}/recommendations sin token", r, 401)


if __name__ == "__main__":
    main()
