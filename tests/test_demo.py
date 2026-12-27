from fastapi.testclient import TestClient

from app.llm import Watsonx
from app.main import create_app

from .conftest import AGENT
from .test_api import submit


def test_demo_routes_do_not_exist_by_default(client):
    assert client.get("/demo").status_code == 404
    assert client.post("/demo/reset").status_code == 404
    assert client.get("/health").json()["demo"] is False


def test_demo_mode_shares_keys_resets_cases_and_turns_granite_off(client, tmp_path, monkeypatch):
    for name in ("WATSONX_API_KEY", "WATSONX_PROJECT_ID", "WATSONX_MODEL_ID"):
        monkeypatch.setenv(name, "set")
    monkeypatch.setenv("DEMO_MODE", "true")
    with TestClient(create_app(str(tmp_path / "demo.db"), Watsonx())) as demo:
        assert demo.get("/health").json() == {"ok": True, "granite": False, "demo": True}
        assert demo.get("/demo").json() == {"customer_key": "test-customer", "agent_key": "test-agent"}
        submit(demo, "ORD-1002", "ravi@example.com")
        assert len(demo.get("/agent-assist/queue", headers=AGENT).json()["cases"]) == 1
        demo.post("/demo/reset")
        assert demo.get("/agent-assist/queue", headers=AGENT).json()["cases"] == []
