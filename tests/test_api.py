import pytest

from .conftest import AGENT, CUSTOMER


def submit(client, order="ORD-1001", email="asha@example.com", message="It arrived broken"):
    return client.post("/user-assist/refunds", headers=CUSTOMER, json={"order_id": order, "email": email, "message": message})


@pytest.mark.parametrize("order, email, message, status", [
    ("ORD-1001", "asha@example.com", "It arrived broken", "approved"),
    ("ORD-1002", "ravi@example.com", "It arrived broken", "pending_review"),
    ("ORD-1003", "meera@example.com", "I changed my mind", "rejected"),
    ("ORD-1005", "sara@example.com", "It arrived broken", "rejected"),
    ("ORD-1008", "arjun@example.com", "I want my money back", "pending_review"),
])
def test_refund_outcomes(client, order, email, message, status):
    r = submit(client, order, email, message)
    assert r.status_code == 200 and r.json()["status"] == status


def test_the_word_wrong_alone_does_not_approve_a_refund(client):
    assert submit(client, message="What is wrong with your website").json()["status"] == "pending_review"


def test_second_request_returns_the_same_case(client):
    assert submit(client).json() == submit(client, message="I changed my mind").json()


def test_wrong_email_and_unknown_order_look_the_same(client):
    a, b = submit(client, email="x@example.com"), submit(client, order="ORD-9999")
    assert a.status_code == b.status_code == 404 and a.json() == b.json()


def test_keys(client):
    assert client.get("/agent-assist/queue").status_code == 401
    assert client.get("/agent-assist/queue", headers=CUSTOMER).status_code == 401
    assert client.get("/agent-assist/queue", headers=AGENT).status_code == 200


def test_unset_keys_never_open_the_api(client, monkeypatch):
    monkeypatch.setenv("AGENT_API_KEY", "")
    assert client.get("/agent-assist/queue", headers={"x-api-key": ""}).status_code == 401


def test_customer_cannot_read_someone_elses_case(client):
    case = submit(client).json()["case_id"]
    ask = lambda email: client.post("/user-assist/case-status", headers=CUSTOMER, json={"case_id": case, "email": email})
    assert ask("ravi@example.com").status_code == 404 and ask("asha@example.com").status_code == 200


def test_agent_review(client):
    case = submit(client, "ORD-1002", "ravi@example.com").json()["case_id"]
    assert [c["case_id"] for c in client.get("/agent-assist/queue", headers=AGENT).json()["cases"]] == [case]
    brief = client.get(f"/agent-assist/cases/{case}", headers=AGENT).json()
    assert brief["policy"]["section"] == "6" and "photo" in brief["next_best_action"]
    url, body = f"/agent-assist/cases/{case}/decision", {"approve": True, "note": "Photo checked"}
    assert client.post(url, headers=CUSTOMER, json=body).status_code == 401
    assert client.post(url, headers=AGENT, json=body).json()["status"] == "approved"
    assert client.post(url, headers=AGENT, json={"approve": False, "note": "Changed"}).status_code == 409
    assert "approved" in client.get(f"/agent-assist/cases/{case}", headers=AGENT).json()["draft_reply"]


@pytest.mark.parametrize("question, section", [
    ("Can I return something if I change my mind?", "1"),
    ("My item came damaged, what now?", "2"),
    ("My parcel has not arrived", "3"),
    ("Is a final sale item returnable?", "4"),
    ("xyzzy", ""),
])
def test_policy_answers(client, question, section):
    r = client.post("/user-assist/policy", headers=CUSTOMER, json={"question": question})
    assert r.json()["policy_section"] == section
