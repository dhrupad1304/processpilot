import pytest
from fastapi.testclient import TestClient

from app.llm import Watsonx
from app.main import create_app

CUSTOMER, AGENT = {"x-api-key": "test-customer"}, {"x-api-key": "test-agent"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    for name in ("WATSONX_API_KEY", "WATSONX_PROJECT_ID", "WATSONX_MODEL_ID"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("DEMO_MODE", "")
    monkeypatch.setenv("CUSTOMER_API_KEY", "test-customer")
    monkeypatch.setenv("AGENT_API_KEY", "test-agent")
    with TestClient(create_app(str(tmp_path / "t.db"), Watsonx())) as c:
        yield c
