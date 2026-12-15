# app/api/serializers.py
from flask import url_for

def serialize_article_list_item(a):
    """
    Recibe un artículo (ORM) y devuelve la estructura de los elementos de las listas
    de similares y recomendaciones: { article_id, title, summary, links:{article} }
    """
    return {
        "article_id": a.article_id,
        "title": a.title,
        "summary": a.summary,
        "links": {
            "article": url_for("articles.get_article", article_id=a.article_id, _external=False)
        }
    }


def serialize_article_list_items(articles):
    """
    Recibe una lista de artículos (ORM) y devuelve la estructura:
    [{ article_id, title, summary, links:{article} }, ...]
    """
    return [serialize_article_list_item(a) for a in articles]


def serialize_public_user(user):
    """
    Datos públicos de un usuario: { user_id, username }.
    email e is_admin solo aparecen en las respuestas de /api/auth del propio usuario.
    """
    return {"user_id": user.user_id, "username": user.username}
