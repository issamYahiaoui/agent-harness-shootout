"""Check documents against the committed C1 JSON Schema, as a consumer of the files would."""

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, ValidationError, validate

SCHEMA_FILE = Path(__file__).resolve().parents[1] / "schemas" / "trajectory.v1.json"


def committed_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))


def schema_error(document: object) -> str | None:
    """Why `document` breaks the committed schema, or None when it is valid."""
    try:
        validate(document, committed_schema(), cls=Draft202012Validator)
    except ValidationError as error:
        return error.message
    return None
