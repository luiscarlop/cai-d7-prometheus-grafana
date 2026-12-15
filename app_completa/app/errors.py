# app/errors.py
from flask import jsonify
from werkzeug.exceptions import HTTPException, BadRequest, NotFound, Unauthorized, Forbidden, Conflict

def register_error_handlers(app):
    # Cada manejador devuelve el error en JSON con su código de estado (e.code).
    @app.errorhandler(BadRequest)
    def handle_bad_request(e: BadRequest):
        return jsonify({
            "error": "BadRequest",
            "message": e.description
        }), e.code

    @app.errorhandler(NotFound)
    def handle_notfound_error(e: NotFound):
        return jsonify({
            "error": "NotFoundError",
            "message": e.description or "No encontrado"
        }), e.code

    @app.errorhandler(Unauthorized)
    def handle_unauthorized_error(e: Unauthorized):
        return jsonify({
            "error": "Unauthorized",
            "message": e.description
        }), e.code
    
    @app.errorhandler(Forbidden)
    def handle_forbidden_error(e: Forbidden):
        return jsonify({
            "error": "Forbidden",
            "message": e.description
        }), e.code
    
    @app.errorhandler(Conflict)
    def handle_conflict_error(e: Conflict):
        return jsonify({
            "error": "Conflict",
            "message": e.description or "Conflicto de datos"
        }), e.code

    @app.errorhandler(HTTPException)
    def handle_http_exception(e: HTTPException):
        return jsonify({
            "error": e.name,
            "message": e.description,
            "code": e.code
        }), e.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(e):
        if isinstance(e, HTTPException):
            return handle_http_exception(e)
        app.logger.exception("Error inesperado")
        return jsonify({
            "error": "Internal server error"
            }), 500
