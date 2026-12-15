# app/events/__init__.py
from app.events.bus import clear_subscribers, subscribe, publish

from .rec_handlers import register_rec_handlers
from .experiment_handlers import register_experiment_handlers
from .social_handlers import register_social_handlers


def init_events() -> None:
    """Registra los manejadores de los servicios de recomendación, del agente bandit y del análisis de red social."""
    # Se parte de cero para no duplicar manejadores si se crea la aplicación varias veces.
    clear_subscribers()
    register_rec_handlers()
    register_experiment_handlers()
    register_social_handlers()
