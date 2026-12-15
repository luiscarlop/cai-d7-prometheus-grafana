# app/__init__.py
from __future__ import annotations

from flask import Flask
# from flask_jwt_extended import JWTManager

from .config import Config
from .models import db
from .errors import register_error_handlers  # si lo tienes en app/errors.py

from .api.auth import bp as auth_bp, jwt as auth_jwt
from .api.articles import bp as articles_bp
from .api.rating import bp as rating_bp
from .api.recs import bp as recs_bp
from .api.experiments import bp as experiments_bp
from .api.users import bp as users_bp
from .api.social import bp as social_bp
from .api.social_analysis import bp as social_analysis_bp

from .events import init_events
from .algorithms.similarity import init_similarity
from .algorithms.collaborative import init_collaborative
from .algorithms.social_analysis import init_social_analysis
from .services import rec_service, bandit_service, social_analysis_service

def create_app():
    # Las rutas de configuración relativas se resuelven desde instance/.
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    # Inicializa la extensión SQLAlchemy (crea default + binds)
    db.init_app(app)

    # Servicios de recomendación: cargan su configuración y sus artefactos
    init_similarity(app)
    init_collaborative(app)
    # Análisis de red social: criterio de centralidad
    init_social_analysis(app)

    # Core extensions
    auth_jwt.init_app(app)

    # Registrar blueprints
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(articles_bp, url_prefix='/api/articulos')
    app.register_blueprint(rating_bp, url_prefix='/api/articulos')
    app.register_blueprint(recs_bp, url_prefix='/api')
    app.register_blueprint(experiments_bp, url_prefix='/api')
    app.register_blueprint(users_bp, url_prefix='/api/users')
    app.register_blueprint(social_bp, url_prefix='/api')
    app.register_blueprint(social_analysis_bp, url_prefix='/api')

    # La factoría crea las tablas que falten en la base de esta instancia.
    with app.app_context():
        db.create_all()
        # Bus de eventos: los servicios de recomendación se suscriben a los cambios
        # de artículos y valoraciones; el agente bandit, al borrado de artículos, y
        # el análisis de red social, a las amistades creadas y borradas.
        init_events()
        # El modelo colaborativo se entrena con las valoraciones de la base.
        rec_service.bootstrap_collaborative_model()
        # El agente bandit carga N y R de los experimentos activos desde el registro.
        bandit_service.bootstrap()
        # El análisis de red social carga las amistades de la base y calcula
        # centralidades y comunidades.
        social_analysis_service.bootstrap()

    register_error_handlers(app)

    # D7: métricas Prometheus en /metrics (instrumentacion/cai_metrics.py, contrato v1)
    from cai_metrics import init_metrics
    init_metrics(app)

    return app
