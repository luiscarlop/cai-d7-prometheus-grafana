# app/api/params.py
"""Validación de los parámetros de query que comparten varias rutas."""
from __future__ import annotations

from werkzeug.exceptions import BadRequest


def parse_limit(raw: str | None, *, default: int = 10) -> int:
    """Parámetro limit: un entero positivo, o el valor por defecto si no se indica."""
    if raw is None:
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise BadRequest("El parámetro limit debe ser un entero positivo") from exc
    if value <= 0:
        raise BadRequest("El parámetro limit debe ser un entero positivo")
    return value
