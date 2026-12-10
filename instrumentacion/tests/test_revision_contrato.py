"""CAI2-19 · Revisión del contrato de métricas v1 con casos que no cubren las pruebas base.

Cada prueba fija un comportamiento comprobado (no supuesto) que afecta a los paneles.
La que documenta un hueco conocido está marcada con expectedFailure: si alguien lo
corrige en cai_metrics.py, la prueba pasará a "unexpected success" y habrá que
quitar la marca.
"""
import unittest

from flask import Flask, jsonify
from prometheus_client.parser import text_string_to_metric_families
from werkzeug.exceptions import HTTPException

from cai_metrics import init_metrics


def counter(client):
    text = client.get('/metrics').get_data(as_text=True)
    return {(s.labels['method'], s.labels['route'], s.labels['status_class']): s.value
            for f in text_string_to_metric_families(text) for s in f.samples
            if s.name == 'cai_http_requests_total'}


def build_app(with_p5_error_handler=True, before=None):
    app = Flask(__name__, static_folder=None)
    app.logger.disabled = True  # el 500 provocado no debe ensuciar la salida de las pruebas
    if before is not None:
        app.before_request(before)

    @app.get('/api/articulos')
    def listar():
        return jsonify([])

    @app.get('/api/articulos/<int:article_id>')
    def detalle(article_id):
        return jsonify({'id': article_id})

    @app.get('/api/fallo')
    def fallo():
        raise RuntimeError('fallo no controlado')

    @app.get('/api/con-barra/')
    def con_barra():
        return ''

    if with_p5_error_handler:
        # Igual que el manejador genérico de app/errors.py de la P5/P6.
        @app.errorhandler(Exception)
        def inesperado(e):
            if isinstance(e, HTTPException):
                return jsonify(error=e.name), e.code
            return jsonify(error='Internal server error'), 500

    init_metrics(app)
    return app


class RevisionContrato(unittest.TestCase):
    def test_excepcion_no_controlada_cuenta_como_5xx(self):
        for handler in (True, False):
            with self.subTest(manejador_p5=handler):
                client = build_app(with_p5_error_handler=handler).test_client()
                self.assertEqual(client.get('/api/fallo').status_code, 500)
                self.assertEqual(counter(client), {('GET', '/api/fallo', '5xx'): 1})

    def test_405_no_tiene_ruta_y_va_a_unmatched(self):
        client = build_app().test_client()
        self.assertEqual(client.post('/api/articulos').status_code, 405)
        self.assertEqual(counter(client), {('POST', '__unmatched__', '4xx'): 1})

    def test_redireccion_de_barra_final_va_a_unmatched_3xx(self):
        client = build_app().test_client()
        self.assertEqual(client.get('/api/con-barra').status_code, 308)
        self.assertEqual(counter(client), {('GET', '__unmatched__', '3xx'): 1})

    def test_head_se_etiqueta_aparte_de_get(self):
        client = build_app().test_client()
        client.get('/api/articulos')
        client.head('/api/articulos')
        self.assertEqual(counter(client), {('GET', '/api/articulos', '2xx'): 1,
                                           ('HEAD', '/api/articulos', '2xx'): 1})

    def test_404_de_recurso_inexistente_conserva_la_ruta(self):
        # Un 404 que lanza la vista (abort) sí tiene url_rule; uno sin ruta no.
        app = build_app()

        @app.get('/api/users/<int:user_id>')
        def usuario(user_id):
            from flask import abort
            abort(404)

        client = app.test_client()
        client.get('/api/users/7')
        client.get('/no-existe')
        self.assertEqual(counter(client), {('GET', '/api/users/<int:user_id>', '4xx'): 1,
                                           ('GET', '__unmatched__', '4xx'): 1})

    @unittest.expectedFailure
    def test_respuesta_cortada_por_un_before_request_previo_se_cuenta(self):
        """Hueco conocido: un hook anterior que responde (p. ej. un 401 o un 429)
        impide que se ejecute cai_start, así que esa respuesta no se cuenta."""
        def corta():
            from flask import request
            if request.path.startswith('/api/'):
                return jsonify(error='Unauthorized'), 401
            return None

        client = build_app(before=corta).test_client()
        self.assertEqual(client.get('/api/articulos').status_code, 401)
        self.assertEqual(counter(client), {('GET', '/api/articulos', '4xx'): 1})


if __name__ == '__main__':
    unittest.main()
