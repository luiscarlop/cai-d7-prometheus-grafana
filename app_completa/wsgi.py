# wsgi.py

# “entry point” que usan servidores WSGI 
# para arrancar la aplicación Flask

import os
from app import create_app

# Opcional: leer FLASK_ENV o NODE_ENV para el entorno
env = os.environ.get('FLASK_ENV', 'production')

# Crear la aplicación usando la configuración adecuada
app = create_app()

if __name__ == "__main__":
    # Arranque local para desarrollo (no usar en producción)
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=(env == "development")
    )