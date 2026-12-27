import json

import httpx
import pytest

from app.assist import classify
from app.llm import Watsonx

REASONS = ["damaged", "wrong_item", "not_delivered", "changed_mind", "other"]


@pytest.fixture
def granite(monkeypatch):
    for k, v in {"WATSONX_API_KEY": "k", "WATSONX_PROJECT_ID": "p", "WATSONX_MODEL_ID": "ibm/granite-test"}.items():
        monkeypatch.setenv(k, v)

    def make(content, status=200):
        calls = []

        def handler(request):
            calls.append(request)
            if request.url.host == "iam.cloud.ibm.com":
                return httpx.Response(200, json={"access_token": "tok", "expires_in": 3600})
            return httpx.Response(status, json={"choices": [{"message": {"content": content}}]})
        return Watsonx(httpx.Client(transport=httpx.MockTransport(handler))), calls
    return make


def test_granite_request_and_token_reuse(granite):
    llm, calls = granite('{"reason": "damaged", "confidence": 0.95}')
    for _ in range(2):
        assert classify("odd noise", REASONS, llm) == {"reason": "damaged", "confidence": 0.95, "source": "granite"}
    assert [c.url.path for c in calls] == ["/identity/token", "/ml/v1/text/chat", "/ml/v1/text/chat"]
    assert calls[1].headers["authorization"] == "Bearer tok"
    assert json.loads(calls[1].content)["project_id"] == "p"


@pytest.mark.parametrize("content, status", [
    ("not json", 200), ('{"reason": "approve_refund", "confidence": 1}', 200),
    ('{"reason": "damaged", "confidence": 7}', 200), ("", 500),
])
def test_bad_granite_output_falls_back(granite, content, status):
    llm, _ = granite(content, status)
    assert classify("It is broken", REASONS, llm)["source"] == "keywords"
