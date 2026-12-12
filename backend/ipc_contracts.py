"""Load and validate the small JSON Schema subset used by the IPC contracts."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

_CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"
SCHEMAS = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in _CONTRACTS.glob("*.schema.json")}
METHODS = frozenset(name.removesuffix(".schema.json") for name, doc in SCHEMAS.items() if "params" in doc["$defs"])
PROTOCOL_VERSION = SCHEMAS["protocol.schema.json"]["$defs"]["version"]["const"]
ERRORS = {
    item["properties"]["code"]["const"]: item["properties"]["message"]["const"]
    for item in SCHEMAS["protocol.schema.json"]["$defs"]["error"]["oneOf"]
}
_ERROR_ALIASES = {"NOT_READY": "CONFLICT", "REFRESH_FAILED": "INTERNAL", "INTERRUPTED": "INTERNAL"}


def public_error(code: str) -> dict:
    """Use only messages from the public catalog, never exception details."""
    code = _ERROR_ALIASES.get(code, code)
    return {"code": code if code in ERRORS else "INTERNAL", "message": ERRORS.get(code, ERRORS["INTERNAL"])}


def schema(name: str, definition: str) -> dict:
    return SCHEMAS[f"{name}.schema.json"]["$defs"][definition]


def _is_integer(value) -> bool:
    return type(value) is int or type(value) is float and math.isfinite(value) and value.is_integer()


def valid(value, rule: dict) -> bool:
    """Validate values against trusted repository schemas, not caller-defined rules."""
    if "$ref" in rule:
        file, entry = rule["$ref"].split("#/$defs/", 1)
        return valid(value, SCHEMAS[file]["$defs"][entry])
    if "oneOf" in rule:
        return sum(valid(value, alternative) for alternative in rule["oneOf"]) == 1
    if "const" in rule:
        constant = rule["const"]
        if type(constant) is int:
            return _is_integer(value) and value == constant
        return type(value) is type(constant) and value == constant
    if "enum" in rule:
        return any(valid(value, {"const": item}) for item in rule["enum"])

    kind = rule["type"]
    if kind == "null":
        return value is None
    if kind == "boolean":
        return type(value) is bool
    if kind == "integer":
        return _is_integer(value) and rule["minimum"] <= value <= rule["maximum"]
    if kind == "string":
        return (isinstance(value, str) and rule.get("minLength", 0) <= len(value) <= rule.get("maxLength", len(value))
                and ("pattern" not in rule or re.search(rule["pattern"], value) is not None))
    if kind == "array":
        return (isinstance(value, list) and len(value) <= rule.get("maxItems", len(value))
                and all(valid(item, rule["items"]) for item in value))
    if kind == "object":
        if not isinstance(value, dict) or not all(key in value for key in rule["required"]):
            return False
        properties = rule["properties"]
        return all(valid(item, properties[key]) if key in properties else rule["additionalProperties"]
                   for key, item in value.items())
    raise ValueError(f"Unsupported schema type: {kind}")
