#!/usr/bin/env python3
"""
Cuestión 16 de la P4: un autor publica un artículo, varios usuarios lo valoran,
uno cambia su valoración y otro la borra. Al final se borra el artículo.
Tras cada paso comprueba la valoración media y el número de valoraciones.
"""

from __future__ import annotations

import requests

ORIGIN = "http://127.0.0.1:5000"
URL_LOGIN = f"{ORIGIN}/api/auth/login"
URL_ARTICLES = f"{ORIGIN}/api/articulos"
TIMEOUT = 10
PASSWORD = "ChangeMe123!"

AUTHOR_USERNAME = "ana-zangler"
ARTICLE = {
    "title": "Runtime Observability Patterns",
    "summary": "Notes on lightweight observability techniques for recommender services.",
    "body": (
        "Observability can stay pragmatic: expose structured traces for each recommendation request, "
        "persist feature snapshots beside prediction IDs, and stitch both with request/response IDs. "
        "This story walks through three concrete patterns teams can apply without adopting a full service mesh."
    ),
}

# Usuarios que puntuarán inicialmente
INITIAL_RATINGS = {
    "manuel-trumvet": 5,
    "sofia-duvet": 4,
    "sofia-plover": 3,
    "ivan-trangler": 5,
    "alberto-plifnor": 2,
    "miguel-brimnor": 4,
}
RATING_CHANGE = ("sofia-duvet", 1)
RATING_DELETE = "miguel-brimnor"


def record(desc: str, response: requests.Response, expected: int, content_ok: bool = True) -> None:
    ok = response.status_code == expected and content_ok
    print(f"   {'PASS' if ok else 'FAIL'} | {desc}: {response.status_code} (esperado {expected})")


def login(username: str) -> dict:
    r = requests.post(URL_LOGIN, json={"username": username, "password": PASSWORD}, timeout=TIMEOUT)
    record(f"LOGIN {username}", r, 200)
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def check_rating(article_id: int, scores: dict, label: str) -> None:
    """Compara la valoración que devuelve el API con la calculada a partir de scores."""
    r = requests.get(f"{URL_ARTICLES}/{article_id}/rating", timeout=TIMEOUT)
    data = r.json()
    expected_avg = round(sum(scores.values()) / len(scores), 6)
    print(f"   {label}: rating_avg={data['rating_avg']}, rating_count={data['rating_count']}")
    record(
        f"GET /api/articulos/{article_id}/rating (esperado {expected_avg}, {len(scores)})",
        r,
        200,
        content_ok=data["rating_count"] == len(scores) and abs(data["rating_avg"] - expected_avg) < 1e-6,
    )


def main() -> None:
    author = login(AUTHOR_USERNAME)
    r = requests.post(URL_ARTICLES, json=ARTICLE, headers=author, timeout=TIMEOUT)
    record("POST /api/articulos", r, 201)
    article_id = r.json()["article_id"]
    url_rating = f"{URL_ARTICLES}/{article_id}/rating"

    scores = {}
    for username, score in INITIAL_RATINGS.items():
        r = requests.put(url_rating, json={"score": score}, headers=login(username), timeout=TIMEOUT)
        record(f"PUT rating={score} de {username}", r, 200)
        scores[username] = score
    check_rating(article_id, scores, "tras las valoraciones iniciales")

    r = requests.put(url_rating, json={"score": 5}, headers=author, timeout=TIMEOUT)
    record("PUT rating del propio autor", r, 403)

    username, score = RATING_CHANGE
    r = requests.put(url_rating, json={"score": score}, headers=login(username), timeout=TIMEOUT)
    record(f"PUT rating={score} de {username} (cambio)", r, 200)
    scores[username] = score
    check_rating(article_id, scores, f"tras el cambio de {username}")

    r = requests.delete(url_rating, headers=login(RATING_DELETE), timeout=TIMEOUT)
    record(f"DELETE rating de {RATING_DELETE}", r, 204)
    del scores[RATING_DELETE]
    check_rating(article_id, scores, f"tras el borrado de {RATING_DELETE}")

    r = requests.delete(f"{URL_ARTICLES}/{article_id}", headers=author, timeout=TIMEOUT)
    record(f"DELETE /api/articulos/{article_id} (limpieza)", r, 204)
    r = requests.get(url_rating, timeout=TIMEOUT)
    record(f"GET /api/articulos/{article_id}/rating (artículo borrado)", r, 404)


if __name__ == "__main__":
    main()
