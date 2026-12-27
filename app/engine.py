"""Runs a process definition. Decisions come only from the YAML rules, never from the LLM."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUTCOMES = {"auto_approve", "manual_review", "reject"}
OPS = {
    "eq": lambda a, b: a == b,
    "in": lambda a, b: a in b,
    "lt": lambda a, b: a < b,
    "gt": lambda a, b: a > b,
    "gte": lambda a, b: a >= b,
}


def load_process(path: Path = ROOT / "process" / "refund_process.yaml") -> dict:
    process = yaml.safe_load(path.read_text())
    ids = set()
    for rule in [*process["rules"], process["default"]]:
        if rule["id"] in ids:
            raise ValueError(f"Duplicate rule id {rule['id']}")
        ids.add(rule["id"])
        if rule["outcome"] not in OUTCOMES:
            raise ValueError(f"{rule['id']}: unknown outcome {rule['outcome']}")
        for cond in rule.get("when", []):
            if cond["op"] not in OPS:
                raise ValueError(f"{rule['id']}: unknown operator {cond['op']}")
    return process


def decide(process: dict, facts: dict) -> dict:
    checked = []
    for rule in process["rules"]:
        matched = all(OPS[c["op"]](facts[c["field"]], c["value"]) for c in rule["when"])
        checked.append({"rule": rule["id"], "matched": matched})
        if matched:
            return _result(rule, checked)
    return _result(process["default"], checked)


def _result(rule: dict, checked: list) -> dict:
    return {
        "outcome": rule["outcome"], "rule_id": rule["id"],
        "policy_section": rule["policy"], "explanation": rule["explain"], "checked": checked,
    }
