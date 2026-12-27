"""Check the integration files against IBM's own ADK models and the OpenAPI 3.0 schema."""
import pytest
import yaml
from openapi_spec_validator import validate

from app.engine import ROOT
from scripts.export_openapi import build

AGENTS = {"user_assist": "user_assist.yaml", "agent_assist": "agent_assist.yaml"}


def tool_names(spec):
    return {op["operationId"] for ops in spec["paths"].values() for op in ops.values()}


@pytest.mark.parametrize("audience", AGENTS)
def test_spec_and_agent_match(audience):
    spec = build(audience, "https://example.com")
    validate(spec)
    assert all(op["description"] for ops in spec["paths"].values() for op in ops.values())
    agent = yaml.safe_load((ROOT / "orchestrate/agents" / AGENTS[audience]).read_text())
    assert set(agent["tools"]) == tool_names(spec)


def test_no_ai_agent_can_decide_a_refund_and_customers_get_no_staff_tools():
    user, staff = build("user_assist", "https://example.com"), build("agent_assist", "https://example.com")
    assert not any("decision" in p for p in [*user["paths"], *staff["paths"]])
    assert not tool_names(user) & tool_names(staff)


def test_files_load_in_the_adk():
    pytest.importorskip("ibm_watsonx_orchestrate")
    from ibm_watsonx_orchestrate.agent_builder.agents import Agent
    from ibm_watsonx_orchestrate.agent_builder.knowledge_bases.knowledge_base import KnowledgeBase
    for f in AGENTS.values():
        assert Agent.from_spec(str(ROOT / "orchestrate/agents" / f)).name.startswith("processpilot_")
    assert KnowledgeBase.from_spec(str(ROOT / "orchestrate/refund_policy_kb.yaml")).name == "processpilot_refund_policy"
