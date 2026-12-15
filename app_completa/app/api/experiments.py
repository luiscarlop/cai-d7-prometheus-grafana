# app/api/experiments.py
from __future__ import annotations

from flask import Blueprint, request, jsonify, url_for
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.exceptions import BadRequest

from app.services import auth_service, experiments_service

bp = Blueprint("experiments", __name__)


def _experiment_payload(experiment, counts) -> dict:
    """Experimento con las impresiones, conversiones y CTR de cada variante."""
    variants = []
    for variant in experiment.variants:
        impressions, conversions = counts.get(variant.variant_index, (0, 0))
        variants.append({
            "variant_index": variant.variant_index,
            "title": variant.title,
            "impressions": impressions,
            "conversions": conversions,
            "ctr": conversions / impressions if impressions else None,
        })
    return {
        "experiment_id": experiment.experiment_id,
        "article_id": experiment.article_id,
        "algorithm": experiment.algorithm,
        "status": experiment.status,
        "variants": variants,
    }


def _json_object() -> dict:
    data = request.get_json()
    if not isinstance(data, dict):
        raise BadRequest("Se esperaba un objeto JSON")
    return data


# -------------------------------------------------
# Gestión de experimentos (solo el autor del artículo)
# Se crean en la colección de su artículo, que también sirve para encontrar el
# experimento de un artículo; después se leen, activan y borran en su propia URI.
# -------------------------------------------------

@bp.route("/articles/<int:article_id>/experiments", methods=["POST"])
@jwt_required()
def create_experiment(article_id: int):
    user = auth_service.require_user(get_jwt_identity())
    experiment = experiments_service.create_experiment(article_id=article_id, data=_json_object(), user=user)

    resp = jsonify(_experiment_payload(experiment, {}))
    resp.status_code = 201
    resp.headers["Location"] = url_for(
        "experiments.get_experiment", experiment_id=experiment.experiment_id, _external=True
    )
    return resp


@bp.route("/articles/<int:article_id>/experiments", methods=["GET"])
@jwt_required()
def list_experiments(article_id: int):
    """Lista con el experimento del artículo (vacía si no tiene)."""
    user = auth_service.require_user(get_jwt_identity())
    found = experiments_service.get_experiment_for_article(article_id=article_id, user=user)
    return jsonify([_experiment_payload(*found)] if found else []), 200


@bp.route("/experiments/<int:experiment_id>", methods=["GET"])
@jwt_required()
def get_experiment(experiment_id: int):
    user = auth_service.require_user(get_jwt_identity())
    experiment, counts = experiments_service.get_experiment(experiment_id=experiment_id, user=user)
    return jsonify(_experiment_payload(experiment, counts)), 200


@bp.route("/experiments/<int:experiment_id>/activate", methods=["PUT"])
@jwt_required()
def activate_experiment(experiment_id: int):
    user = auth_service.require_user(get_jwt_identity())
    experiment, counts = experiments_service.activate_experiment(experiment_id=experiment_id, user=user)
    return jsonify(_experiment_payload(experiment, counts)), 200


@bp.route("/experiments/<int:experiment_id>", methods=["DELETE"])
@jwt_required()
def delete_experiment(experiment_id: int):
    user = auth_service.require_user(get_jwt_identity())
    experiments_service.delete_experiment(experiment_id=experiment_id, user=user)
    return "", 204


# -------------------------------------------------
# Decisiones y conversiones (públicas)
# -------------------------------------------------

@bp.route("/experiments/decisions", methods=["POST"])
def create_decisions():
    """
    Cuerpo: {"items": [{"article_id": 2349}, ...]}
    Respuesta: {"decisions": [{"article_id", "title", "experiment_id", "variant_index", "decision_id"}, ...]}
    Los tres últimos campos son null en los artículos sin experimento activo.
    POST porque cada decisión queda registrada como una impresión.
    """
    data = _json_object()
    if set(data) != {"items"}:
        raise BadRequest("El cuerpo debe tener solo el campo 'items'")
    decisions = experiments_service.decide(data["items"])
    return jsonify({"decisions": decisions}), 200


@bp.route("/experiments/decisions/<int:decision_id>/conversion", methods=["PUT"])
def convert_decision(decision_id: int):
    """
    Registra que el lector abrió el artículo desde el título de esa decisión (R_t = 1).
    PUT porque es idempotente: repetirlo no cuenta otra conversión.
    """
    decision = experiments_service.convert(decision_id)
    return jsonify({
        "decision_id": decision.decision_id,
        "experiment_id": decision.experiment_id,
        "variant_index": decision.variant_index,
        "converted": decision.converted,
    }), 200
