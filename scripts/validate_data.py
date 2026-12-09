#!/usr/bin/env python3
"""Validate synthetic data files against schemas/incident.schema.json and schemas/deploys.schema.json.

Stdlib only so it runs anywhere (CI, cloud routines, laptops) without pip installs.
Exit code 1 and one line per problem when something is wrong.
"""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMAS_DIR = ROOT / "schemas"


def _type_matches(value: Any, expected: str) -> bool:
    if expected == "null":
        return value is None
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "string":
        return isinstance(value, str)
    if expected == "array":
        return isinstance(value, list)
    if expected == "object":
        return isinstance(value, dict)
    return True


def validate_against_schema(value: Any, schema: dict, path_label: str, errors: list[str]) -> None:
    expected_type = schema.get("type")
    if expected_type is not None:
        types = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(_type_matches(value, t) for t in types):
            errors.append(f"{path_label}: expected type {types}, got {type(value).__name__}")
            return

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path_label}: value {value!r} not in enum {schema['enum']}")

    if isinstance(value, str) and "minLength" in schema and len(value) < schema["minLength"]:
        errors.append(f"{path_label}: string length < {schema['minLength']}")

    if isinstance(value, dict):
        required = schema.get("required", [])
        missing = [k for k in required if k not in value]
        if missing:
            errors.append(f"{path_label}: missing required keys {sorted(missing)}")

        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = sorted(set(value.keys()) - set(props.keys()))
            if extra:
                errors.append(f"{path_label}: unexpected keys {extra}")

        for key, subschema in props.items():
            if key in value:
                validate_against_schema(value[key], subschema, f"{path_label}.{key}", errors)

    if isinstance(value, list) and "items" in schema:
        item_schema = schema["items"]
        for i, item in enumerate(value):
            validate_against_schema(item, item_schema, f"{path_label}[{i}]", errors)


def load_json(path: pathlib.Path, errors: list[str]) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        errors.append(f"{path.relative_to(ROOT)}: invalid JSON ({e})")
        return None


def main() -> int:
    errors: list[str] = []
    incident_schema = load_json(SCHEMAS_DIR / "incident.schema.json", errors)
    deploys_schema = load_json(SCHEMAS_DIR / "deploys.schema.json", errors)

    incidents = sorted((ROOT / "issues").glob("*.json"))
    for p in incidents:
        data = load_json(p, errors)
        if data is None or incident_schema is None:
            continue
        rel = str(p.relative_to(ROOT))
        validate_against_schema(data, incident_schema, rel, errors)
        if isinstance(data, dict) and data.get("id") != p.stem:
            errors.append(f"{rel}: id {data.get('id')!r} does not match file name {p.stem!r}")

    deploys_path = ROOT / "deploys" / "recent.json"
    deploys_data = load_json(deploys_path, errors)
    if deploys_data is not None and deploys_schema is not None:
        validate_against_schema(deploys_data, deploys_schema, "deploys/recent.json", errors)

    for e in errors:
        print(e)
    print(f"{len(incidents)} incidents checked against JSON Schemas, {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
