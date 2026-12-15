#!/usr/bin/env python3
"""
Cuestión 5 de la P4: consulta los artículos similares a un artículo elegido al azar.
Muestra el artículo consultado y sus similares (título y fragmento del resumen)
y comprueba que la respuesta es correcta.
"""

from __future__ import annotations

import random

import requests

ORIGIN = "http://127.0.0.1:5000"
URL_ARTICLES = f"{ORIGIN}/api/articulos"
TIMEOUT = 10
ARTICLE_ID_MIN = 1
ARTICLE_ID_MAX = 1000
LIMIT = 10
SNIPPET_WORDS = 25


def record(desc: str, response: requests.Response, expected: int, content_ok: bool = True) -> None:
    ok = response.status_code == expected and content_ok
    print(f"   {'PASS' if ok else 'FAIL'} | {desc}: {response.status_code} (esperado {expected})")


def snippet(text: str | None) -> str:
    words = (text or "").split()
    if not words:
        return "<sin resumen>"
    return " ".join(words[:SNIPPET_WORDS]) + (" ..." if len(words) > SNIPPET_WORDS else "")


def main() -> None:
    article_id = random.randint(ARTICLE_ID_MIN, ARTICLE_ID_MAX)

    r = requests.get(f"{URL_ARTICLES}/{article_id}", timeout=TIMEOUT)
    record(f"GET /api/articulos/{article_id}", r, 200)
    if r.status_code != 200:
        return
    article = r.json()
    print(f"\nArtículo consultado: {article_id} - {article['title']}")
    print(snippet(article["summary"]))
    print()

    r = requests.get(f"{ORIGIN}/api/articles/{article_id}/similars", params={"limit": LIMIT}, timeout=TIMEOUT)
    similars = r.json() if r.status_code == 200 else []
    ids = [item["article_id"] for item in similars]
    record(
        f"GET /api/articles/{article_id}/similars?limit={LIMIT}",
        r,
        200,
        content_ok=0 < len(similars) <= LIMIT and article_id not in ids,
    )

    for idx, item in enumerate(similars, start=1):
        print(f"\nSimilar {idx}: {item['article_id']} - {item['title']}")
        print(snippet(item["summary"]))


if __name__ == "__main__":
    main()
