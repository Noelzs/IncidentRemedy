## Event-Driven Incident Management System (Demo)

This repo is a **from-scratch incident orchestration engine** + **realtime dashboard** that demonstrates:

- **Event-driven processing** via a durable queue (`queue_messages` table)
- **Classification + routing** into different workflows (**Infrastructure** vs **Application**)
- **Full incident lifecycle**: detection → triage → escalation → resolution → post-mortem
- **Priority handling**: infra incidents are always treated as **high priority**, auto-notified, auto-remediated, and **auto-escalated**
- **Realtime UI** via WebSockets
- **Optional analytics**: MTTR + incident frequency by service

### Architecture (local)

- **Backend API**: FastAPI (`backend/app/main.py`)
- **Worker**: background queue consumer (`backend/app/worker.py`)
- **Queue**: SQLite-backed durable queue table (`backend/app/queue.py`)
- **DB**: SQLite (`backend/incident.db`)
- **Frontend**: Vite + React dashboard (`frontend/`)
- **Simulator**: sends synthetic alerts (`backend/scripts/simulate_alerts.py`)

### Run it

#### 1) Backend (API + worker)

```bash
cd /Users/danish/Documents/hacka
. .venv/bin/activate
pip install -r backend/requirements.txt
```

Terminal A:

```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal B:

```bash
cd backend
python -m app.worker
```

#### 2) Frontend dashboard

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open the dashboard at `http://127.0.0.1:5173`.

### Demo flows (required)

The simulator generates both required flows:

- **Infrastructure incident**: `db-primary` “node down” outage
  - **High priority**
  - Immediate incident record creation
  - Notifications: Slack + SMS (demo prints to console unless configured)
  - Automated remediation action is triggered
  - **Auto-escalates if unresolved** after `INCIDENT_INFRA_ESCALATE_AFTER_S` (default 15s)

- **Application incident**: `checkout-api` “5xx error spike”
  - Lower priority
  - Logged + tracked through resolution
  - Notification: Email (demo prints to console unless configured)
  - No automatic escalation

Run the demo:

```bash
cd backend
. ../.venv/bin/activate
python scripts/simulate_alerts.py --demo both --base-url http://127.0.0.1:8000
```

### Manual intervention controls

From the UI you can:

- **Acknowledge**
- **Escalate**
- **Resolve**

Or via API:

```bash
curl -X POST http://127.0.0.1:8000/api/incidents/1/ack -H 'content-type: application/json' -d '{"owner":"oncall"}'
curl -X POST http://127.0.0.1:8000/api/incidents/1/escalate
curl -X POST http://127.0.0.1:8000/api/incidents/1/resolve
```

### Notification configuration (optional)

By default, notifications are “noop” and print to stdout.

You can configure:

- **Slack**: `INCIDENT_SLACK_WEBHOOK_URL`
- **Email SMTP**: `INCIDENT_EMAIL_SMTP_URL` (placeholder adapter)
- **SMS Provider**: `INCIDENT_SMS_PROVIDER_URL` (placeholder adapter)

### Notes / trade-offs

- The “message queue” is implemented as a **durable queue table** to keep the demo self-contained (no Redis/Docker required).
- If you want a real broker, you can swap `backend/app/queue.py` for Redis Streams, RabbitMQ, SQS, etc., without changing the workflow API.

