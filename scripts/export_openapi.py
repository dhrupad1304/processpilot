"""Write one OpenAPI 3.0 file per audience, so a customer-facing agent never holds staff tools.

Usage: python -m scripts.export_openapi https://your-public-url
"""
import copy
import json
import sys

from app.engine import ROOT
from app.main import app

TARGETS = {"user_assist": "/user-assist/", "agent_assist": "/agent-assist/"}


def to_30(node):
    """FastAPI emits 3.1. The only 3.1-only constructs these models could use are rejected here."""
    if isinstance(node, dict):
        if node.get("type") == "null" or isinstance(node.get("type"), list):
            raise ValueError("Nullable fields need converting for OpenAPI 3.0")
        return {k: to_30(v) for k, v in node.items()}
    return [to_30(v) for v in node] if isinstance(node, list) else node


def refs(node) -> set[str]:
    if isinstance(node, dict):
        own = {node["$ref"].rsplit("/", 1)[1]} if "$ref" in node else set()
        return own.union(*(refs(v) for v in node.values()))
    return set().union(*(refs(v) for v in node)) if isinstance(node, list) else set()


def build(audience: str, url: str) -> dict:
    full = copy.deepcopy(app.openapi())
    paths = {p: ops for p, ops in full["paths"].items() if p.startswith(TARGETS[audience])}
    for ops in paths.values():
        for op in ops.values():
            op["responses"].pop("422", None)
    schemas, todo, keep = full["components"]["schemas"], refs(paths), {}
    while todo:
        name = todo.pop()
        keep[name] = schemas[name]
        todo |= refs(schemas[name]) - keep.keys()
    return to_30({"openapi": "3.0.3", "info": {**full["info"], "title": f"ProcessPilot {audience}"},
                  "servers": [{"url": url}], "paths": paths,
                  "components": {"schemas": keep, "securitySchemes": full["components"]["securitySchemes"]}})


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        sys.exit("Give the public https:// URL of your deployed API")
    for name in TARGETS:
        out = ROOT / "orchestrate" / f"{name}_openapi.json"
        out.write_text(json.dumps(build(name, sys.argv[1].rstrip("/")), indent=2) + "\n")
        print("Wrote", out.relative_to(ROOT))
