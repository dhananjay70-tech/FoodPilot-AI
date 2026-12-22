"""JSON-serialization helpers for tool payloads."""

from fastapi.encoders import jsonable_encoder


def to_jsonable(value):
    """Convert service payloads (Decimal/UUID/datetime) to JSON-safe data."""
    return jsonable_encoder(value)
