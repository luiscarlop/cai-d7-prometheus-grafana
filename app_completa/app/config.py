# app/config.py

import os
from datetime import timedelta

# Rutas base
BASE_DIR     = os.path.abspath(os.path.dirname(__file__))      # …/app
PROJECT_DIR  = os.path.dirname(BASE_DIR)                       # carpeta de la aplicación
INSTANCE_DIR = os.environ.get("INSTANCE_DIR", os.path.join(PROJECT_DIR, "instance"))
DATA_DIR     = os.environ.get("DATA_DIR", os.path.join(INSTANCE_DIR, "data"))

class Config:
    """
    Configuración de la aplicación de artículos y de sus servicios de recomendación
    y de análisis de red social.
    """

    # Seguridad / JWT
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=int(os.environ.get("JWT_EXPIRES_DAYS", "1")))

    # Entorno
    TESTING = False
    DEBUG = os.environ.get("DEBUG", "0") == "1"

    # Base de datos (una sola, en instance/)
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(INSTANCE_DIR, "articles.db"),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # JSON / API
    JSON_SORT_KEYS = False

    # Similitud por contenido: artefactos TF-IDF (en instance/data) e hiperparámetros
    TFIDF_ARTIFACT_DIR = os.environ.get(
        "TFIDF_ARTIFACT_DIR",
        os.path.join(DATA_DIR, "tfidf_artifacts"),
    )
    TFIDF_MAX_FEATURES = int(os.environ.get("TFIDF_MAX_FEATURES", "5000"))
    TFIDF_NGRAM_RANGE  = tuple(int(n) for n in os.environ.get("TFIDF_NGRAM_RANGE", "1,2").split(","))
    TFIDF_NN_NEIGHBORS = int(os.environ.get("TFIDF_NN_NEIGHBORS", "50"))

    # Filtrado colaborativo: número de factores latentes de la SVD
    SVD_FACTORS = int(os.environ.get("SVD_FACTORS", "50"))

    # Análisis de red social: criterio de centralidad de los usuarios centrales de una
    # comunidad ('degree', 'eigenvector', 'closeness' o 'betweenness') y número mínimo
    # de valoraciones de los miembros de la comunidad para que un artículo figure
    # entre sus artículos mejor valorados.
    SOCIAL_ANALYSIS_CENTRALITY = os.environ.get("SOCIAL_ANALYSIS_CENTRALITY", "closeness")
    SOCIAL_ANALYSIS_MIN_RATINGS = int(os.environ.get("SOCIAL_ANALYSIS_MIN_RATINGS", "3"))
