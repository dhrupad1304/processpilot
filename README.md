# ProcessPilot

ProcessPilot turns a written business process into a working AI assistant. The example process is customer refunds.

- **User Assist** helps customers request a refund, check a case and ask about the policy.
- **Agent Assist** gives support staff a case summary, the next best action, the policy section and a draft reply.
- **watsonx Orchestrate** agents and a **watsonx Assistant** extension use the same API.
- **IBM Granite on watsonx.ai** reads the customer's message and words the replies.

The company, orders and policy are fictional. "User Assist" and "Agent Assist" describe the two kinds of help here.
They are not IBM's own accelerators, and this project does not use IBM's internal IDCP or Consulting Advantage platforms.

## Screenshots

These show the local app running offline, without Granite.

| User Assist: refund approved by the rules | Agent Assist: case waiting for a person |
|---|---|
| ![A customer's refund for a damaged speaker is approved, and a policy question is answered](docs/screenshots/user-assist.png) | ![A support agent sees the case summary, next step, policy, draft reply and decision buttons](docs/screenshots/agent-assist.png) |

## How it works

```mermaid
flowchart LR
  C[Customer] --> WA[watsonx Assistant or<br/>Orchestrate User Assist agent]
  S[Support agent] --> OA[Orchestrate<br/>Agent Assist agent]
  S --> UI[ProcessPilot app]
  WA --> API[FastAPI]
  OA --> API
  UI --> API
  API --> G[Granite on watsonx.ai<br/>reads and writes text]
  API --> R[refund_process.yaml<br/>makes the decision]
  API --> DB[(SQLite)]
```

Three design choices matter most:

1. **Rules decide, not the LLM.** `process/refund_process.yaml` holds the limits. Granite only picks a refund reason from
   a fixed list. Unclear reasons go to a person.
2. **AI agents cannot approve a refund that needs review.** That endpoint is left out of the files given to Orchestrate
   and Assistant.
3. **Customers and staff are separate.** Each has its own API key, agent and tool file.

## Run it locally

Needs Python 3.11 or later.

```bash
python3.11 -m venv .venv
```
```bash
.venv/bin/pip install -r requirements-dev.txt
```
```bash
cp .env.example .env
```
Put two different random keys in `.env` (skip the copy if you already have one), then start the app:
```bash
.venv/bin/uvicorn app.main:app --port 8017
```
Open http://localhost:8017 and enter the keys from `.env`. Without watsonx.ai details it runs offline, using keywords and
templates. Delete `processpilot.db` to reset the demo.

```bash
.venv/bin/python -m pytest -q
```
```bash
.venv/bin/python -m scripts.evaluate
```

## Results

| Reason classifier | Easy messages (25) | Hard messages (15) |
|---|---|---|
| Keywords | 25 | 3 |
| Granite | not run yet | not run yet |

All messages are synthetic. The keywords were written alongside the easy set, so only the hard set tests unseen wording.
One keyword fix was made after seeing the hard set, which raised its score from 1 to 3.

## Connect the IBM services

### 1. watsonx.ai
Create a watsonx.ai project and an IBM Cloud API key. Add them to `.env` with the ID of a Granite chat model that is
available in your region. Run the evaluation again and add the Granite numbers above.

### 2. Deploy
[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/dhrupad1304/processpilot)

`render.yaml` sets up a free public demo on Render with random keys. In demo mode every visitor gets both keys, Granite is
off, and anyone can reset the cases, so keep it to this synthetic data. The free plan sleeps after 15 minutes without
visitors, so the first page load can be slow.

Orchestrate and Assistant also need a public HTTPS address. For those, set `DEMO_MODE` to `false` and add your watsonx.ai
values as secrets in Render. The `Dockerfile` is there for other hosts, such as IBM Cloud Code Engine. SQLite loses its data when a container restarts, so run one instance for the
demo and use a managed database for anything real.

```bash
.venv/bin/python -m scripts.export_openapi https://YOUR-APP-URL
```

### 3. watsonx Orchestrate
Start the free trial and copy your instance URL and API key.

```bash
.venv/bin/orchestrate env add -n trial -u YOUR-INSTANCE-URL --type ibm_iam --activate
```

Use `--type mcsp` instead if your trial is hosted on AWS. Then import everything into the draft environment:

```bash
bash scripts/connect_orchestrate.sh https://YOUR-APP-URL
```

Run `orchestrate models list` first. If the model in the agent files is not in your list, change the `llm` line.

### 4. watsonx Assistant
Follow [assistant/SETUP.md](assistant/SETUP.md).

## Status

| Part | State |
|---|---|
| Rules, API, web app | Tested locally |
| Orchestrate files | Load in IBM's ADK 3.0.0. Not yet imported into a live instance |
| OpenAPI files | Valid OpenAPI 3.0. Not yet used by a live instance |
| Granite calls | Tested against a mock. Not yet run on watsonx.ai |
| Assistant actions | Written as steps. Not yet built |
| Render settings | Commands tested locally. Not yet deployed |
| Dockerfile | Not yet built |

Update this table as you complete each part.
