"""ProcessPilot API. The customer key and the agent key open different endpoints."""
import json
import os
import secrets
import sqlite3
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.responses import FileResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from . import assist
from .engine import ROOT, decide, load_process
from .llm import Watsonx

load_dotenv(ROOT / ".env")
STATUS = {"auto_approve": "approved", "manual_review": "pending_review", "reject": "rejected"}
api_key = APIKeyHeader(name="x-api-key", auto_error=False)


def _require(*env_names: str):
    def check(key: str | None = Security(api_key)):
        valid = [os.environ[n] for n in env_names if os.getenv(n)]
        if not key or not any(secrets.compare_digest(key.encode(), v.encode()) for v in valid):
            raise HTTPException(401, "Missing or wrong API key")
    return check


customer = Depends(_require("CUSTOMER_API_KEY", "AGENT_API_KEY"))
agent = Depends(_require("AGENT_API_KEY"))


class RefundRequest(BaseModel):
    order_id: str = Field(description="Order number, for example ORD-1001", max_length=20)
    email: str = Field(description="Email address used for the order", max_length=200)
    message: str = Field(description="The customer's own words about why they want a refund", min_length=1, max_length=1000)


class CaseLookup(BaseModel):
    case_id: str = Field(description="Case number returned when the request was made", max_length=20)
    email: str = Field(description="Email address used for the order", max_length=200)


class CaseResult(BaseModel):
    case_id: str
    order_id: str
    status: str = Field(description="approved, pending_review or rejected")
    reason: str
    explanation: str
    policy_section: str


class Question(BaseModel):
    question: str = Field(description="A question about the refund policy", min_length=1, max_length=500)


class PolicyAnswer(BaseModel):
    answer: str
    policy_section: str
    source: str


class PolicySection(BaseModel):
    section: str
    title: str
    text: str


class AgentBrief(BaseModel):
    case_id: str
    status: str
    summary: str
    next_best_action: str
    draft_reply: str
    policy: PolicySection
    source: str


class Queue(BaseModel):
    cases: list[CaseResult]


class Decision(BaseModel):
    approve: bool
    note: str = Field(min_length=3, max_length=500)


def create_app(db_path: str | None = None, llm: Watsonx | None = None) -> FastAPI:
    process = load_process()
    orders = {o["order_id"]: o for o in json.loads((ROOT / "data" / "orders.json").read_text())}
    llm = llm or Watsonx()
    # Demo mode hands both keys to every visitor, so it is only for the synthetic data in this repo.
    demo = os.getenv("DEMO_MODE", "").lower() == "true"
    if demo:
        llm.disable()  # Anonymous visitors must not be able to spend the owner's watsonx.ai quota.
    path = db_path or os.getenv("DB_PATH", str(ROOT / "processpilot.db"))

    def db() -> sqlite3.Connection:
        con = sqlite3.connect(path, timeout=5)
        con.row_factory = sqlite3.Row
        return con

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        with db() as con:
            # One case per order, enforced by the database, so an order cannot be refunded twice.
            con.execute("""CREATE TABLE IF NOT EXISTS cases (case_id TEXT PRIMARY KEY, order_id TEXT UNIQUE,
                status TEXT, reason TEXT, confidence REAL, classifier TEXT, rule_id TEXT, policy_section TEXT,
                explanation TEXT, trace TEXT, note TEXT DEFAULT '', created TEXT DEFAULT CURRENT_TIMESTAMP)""")
        yield

    app = FastAPI(title="ProcessPilot", version="1.0.0", lifespan=lifespan,
                  description="Refund process automation with User Assist and Agent Assist.")

    def find_case(case_id: str) -> dict:
        with db() as con:
            row = con.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Case not found")
        return dict(row)

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/health", include_in_schema=False)
    def health():
        return {"ok": True, "granite": llm.enabled, "demo": demo}

    if demo:
        @app.get("/demo", include_in_schema=False)
        def demo_keys():
            return {"customer_key": os.getenv("CUSTOMER_API_KEY", ""), "agent_key": os.getenv("AGENT_API_KEY", "")}

        @app.post("/demo/reset", include_in_schema=False)
        def demo_reset():
            with db() as con:
                con.execute("DELETE FROM cases")
            return {"ok": True}

    @app.post("/user-assist/refunds", operation_id="submit_refund_request", response_model=CaseResult, dependencies=[customer],
              description="Submit a refund request and get the decision. Needs the order number, the order email and the "
                          "customer's reason. If the order already has a case, that case is returned.")
    def submit(req: RefundRequest):
        order = orders.get(req.order_id.strip().upper())
        # Same message for both failures, so the API does not reveal which orders exist.
        if not order or order["email"] != req.email.strip().lower():
            raise HTTPException(404, "No order matches that order number and email")
        found = assist.classify(req.message, process["reasons"], llm)
        result = decide(process, {**order, "reason": found["reason"], "confidence": found["confidence"]})
        with db() as con:
            con.execute("""INSERT OR IGNORE INTO cases (case_id, order_id, status, reason, confidence, classifier,
                rule_id, policy_section, explanation, trace) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        ("CASE-" + uuid.uuid4().hex[:8].upper(), order["order_id"], STATUS[result["outcome"]],
                         found["reason"], found["confidence"], found["source"], result["rule_id"],
                         result["policy_section"], result["explanation"], json.dumps(result["checked"])))
            row = con.execute("SELECT * FROM cases WHERE order_id = ?", (order["order_id"],)).fetchone()
        return dict(row)

    @app.post("/user-assist/case-status", operation_id="get_refund_status", response_model=CaseResult, dependencies=[customer],
              description="Get the status of a refund case. Needs the case number and the order email.")
    def case_status(req: CaseLookup):
        case = find_case(req.case_id.strip().upper())
        if orders[case["order_id"]]["email"] != req.email.strip().lower():
            raise HTTPException(404, "Case not found")
        return case

    @app.post("/user-assist/policy", operation_id="ask_refund_policy", response_model=PolicyAnswer, dependencies=[customer],
              description="Answer a question about the refund policy, with the policy section it came from.")
    def policy(req: Question):
        return assist.answer_policy(req.question, llm)

    @app.get("/agent-assist/queue", operation_id="list_cases_for_review", response_model=Queue, dependencies=[agent],
             description="List refund cases waiting for a support agent, oldest first.")
    def queue():
        with db() as con:
            rows = con.execute("SELECT * FROM cases WHERE status = 'pending_review' ORDER BY created, rowid").fetchall()
        return {"cases": [dict(r) for r in rows]}

    @app.get("/agent-assist/cases/{case_id}", operation_id="get_agent_brief", response_model=AgentBrief, dependencies=[agent],
             description="Prepare a support agent for a case: summary, next best action, policy section and a draft reply.")
    def brief(case_id: str):
        case = find_case(case_id)
        return assist.agent_brief(case, orders[case["order_id"]], llm)

    # Left out of the published API spec: a person approves refunds, not an AI agent.
    @app.post("/agent-assist/cases/{case_id}/decision", include_in_schema=False, response_model=CaseResult, dependencies=[agent])
    def decision(case_id: str, req: Decision):
        find_case(case_id)
        with db() as con:
            changed = con.execute(
                "UPDATE cases SET status = ?, explanation = ?, note = ? WHERE case_id = ? AND status = 'pending_review'",
                ("approved" if req.approve else "rejected",
                 "Approved by a support agent." if req.approve else "Declined after review by a support agent.",
                 req.note, case_id)).rowcount
        if not changed:
            raise HTTPException(409, "This case is already closed")
        return find_case(case_id)

    return app


app = create_app()
