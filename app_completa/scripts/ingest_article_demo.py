#!/usr/bin/env python3
"""
Cuestión 8 de la P4: publica un artículo nuevo, consulta sus similares y lo borra.
Comprueba que el servicio de similitud incorpora el artículo al publicarlo
y lo retira al borrarlo. Modifica TITLE, SUMMARY y BODY para probar otros textos.
"""

from __future__ import annotations

import requests

ORIGIN = "http://127.0.0.1:5000"
URL_LOGIN = f"{ORIGIN}/api/auth/login"
URL_ARTICLES = f"{ORIGIN}/api/articulos"
TIMEOUT = 10
LIMIT = 5
SNIPPET_WORDS = 25

USERNAME = "ana-zangler"
PASSWORD = "ChangeMe123!"

TITLE = "Introduction to Multi-Armed Bandit Algorithms"
SUMMARY = (
    "Brief overview of multi-armed bandit problems and why they matter in sequential decision making."
)
BODY = (
    "Multi-armed bandit algorithms offer a disciplined way to juggle exploration and exploitation when the world responds stochastically to our choices. "
    "Think of each arm of a vintage slot machine as a strategy with an unknown payout. The learner repeatedly pulls arms, collecting noisy rewards while constantly updating beliefs about which option is best. "
    "Simple heuristics such as epsilon-greedy sprinkle random trials among the current favorites so that promising alternatives are not overlooked forever, and we measure progress through regret, the gap between our cumulative reward and that of an oracle that always chooses the optimal arm. "
    "More principled methods push the frontier further. Upper Confidence Bound policies lean on concentration inequalities to assign optimism bonuses to under-explored arms, while Thompson Sampling samples hypotheses from Bayesian posteriors so the probability of drawing an arm mirrors the probability that it is optimal. "
    "Modern applications rarely stop there: contextual bandits incorporate side information about users or environments, hierarchical extensions share data across related arms, and delayed feedback models cope with lagged rewards. "
    "These ideas underpin adaptive A/B testing platforms, dynamic pricing engines, personalized recommender systems, and even sequential clinical trials. By treating learning as a conversation between curiosity and exploitation, multi-armed bandit algorithms deliver a lightweight alternative to full reinforcement learning that still scales to high-stakes, data-driven decisions."
)


def record(desc: str, response: requests.Response, expected: int, content_ok: bool = True) -> None:
    ok = response.status_code == expected and content_ok
    print(f"   {'PASS' if ok else 'FAIL'} | {desc}: {response.status_code} (esperado {expected})")


def snippet(text: str | None) -> str:
    words = (text or "").split()
    if not words:
        return "<sin resumen>"
    return " ".join(words[:SNIPPET_WORDS]) + (" ..." if len(words) > SNIPPET_WORDS else "")


def main() -> None:
    r = requests.post(URL_LOGIN, json={"username": USERNAME, "password": PASSWORD}, timeout=TIMEOUT)
    record(f"LOGIN {USERNAME}", r, 200)
    if r.status_code != 200:
        return
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}

    r = requests.post(URL_ARTICLES, json={"title": TITLE, "summary": SUMMARY, "body": BODY}, headers=headers, timeout=TIMEOUT)
    record("POST /api/articulos", r, 201)
    if r.status_code != 201:
        return
    article_id = r.json()["article_id"]
    print(f"\nArtículo {article_id} - {TITLE}")
    print(snippet(SUMMARY))
    print()

    url_similars = f"{ORIGIN}/api/articles/{article_id}/similars"
    r = requests.get(url_similars, params={"limit": LIMIT}, timeout=TIMEOUT)
    similars = r.json() if r.status_code == 200 else []
    record(f"GET /api/articles/{article_id}/similars (artículo indexado)", r, 200, content_ok=len(similars) == LIMIT)
    for item in similars:
        print(f"\nArtículo {item['article_id']} - {item['title']}")
        print(snippet(item["summary"]))
    print()

    r = requests.delete(f"{URL_ARTICLES}/{article_id}", headers=headers, timeout=TIMEOUT)
    record(f"DELETE /api/articulos/{article_id}", r, 204)
    r = requests.get(url_similars, timeout=TIMEOUT)
    record(f"GET /api/articles/{article_id}/similars (artículo borrado)", r, 404)


if __name__ == "__main__":
    main()
