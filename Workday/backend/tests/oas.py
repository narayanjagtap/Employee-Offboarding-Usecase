"""Validate native REST responses against the ARCHIVED Workday OAS documents (docs/Official documentation links/specifications/rest)."""
import copy
import json
from functools import lru_cache
from pathlib import Path

import jsonschema

SPEC_DIR = Path(__file__).resolve().parents[2] / "docs" / "Official documentation links" / "specifications" / "rest"
SPECS = {"staffing": "staffing/v7/staffing_v7_20261128_oas3.json", "businessProcess": "businessProcess/v1/businessProcess_v1_20261128_oas3.json",
         "wql": "wql/v1/wql_v1_20261128_oas3.json", "common": "common/v1/common_v1_swagger.json"}


def _nullable(node):
    """OAS 3.0 `nullable: true` -> JSON Schema type union."""
    if isinstance(node, dict):
        node = {k: _nullable(v) for k, v in node.items()}
        if node.pop("nullable", False) and "type" in node:
            node["type"] = [node["type"], "null"] if isinstance(node["type"], str) else node["type"] + ["null"]
        return node
    if isinstance(node, list):
        return [_nullable(v) for v in node]
    return node


@lru_cache
def spec(name: str) -> dict:
    return _nullable(json.loads((SPEC_DIR / SPECS[name]).read_text(encoding="utf-8")))


def response_schema(name: str, path: str, method: str = "get", status: str = "200") -> dict:
    d = spec(name)
    op = d["paths"][path][method]
    resp = op["responses"][status]
    if "content" in resp:
        sch = resp["content"]["application/json"]["schema"]
        defs_key = "components"
    else:  # swagger 2
        sch = resp["schema"]
        defs_key = "definitions"
    root = {defs_key: d[defs_key], "allOf": [copy.deepcopy(sch)]}
    return root


def validate(name: str, path: str, body, method: str = "get", status: str = "200") -> None:
    jsonschema.Draft7Validator(response_schema(name, path, method, status)).validate(body)
