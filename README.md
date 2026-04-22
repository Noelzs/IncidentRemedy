#  IncidentRemedy - Event-Driven Incident Management System

A **from-scratch incident orchestration engine** + **realtime operational dashboard** built for modern DevOps teams. The system automatically detects, classifies, routes, and manages incidents through a complete lifecycle with tiered on-call escalations and real-time visibility.

![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.12+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green)
![React](https://img.shields.io/badge/React-18+-61dafb)

---

##  Features

###  Core Capabilities
- **Event-driven processing** via durable queue (`queue_messages` table)
- **Intelligent classification** - Infrastructure vs Application incidents
- **Smart deduplication** - Groups similar alerts using fingerprinting
- **Complete incident lifecycle**: `detection → triage → escalation → resolution → post-mortem`
- **Tiered on-call rotation** (L1 → L2 → L3) with auto-escalation
- **Auto-remediation** for infrastructure incidents
- **Real-time dashboard** with WebSocket updates
- **Editable incident descriptions** for investigation notes

###  Dashboard Features
- **KPI Cards**: Total, Active, Resolved, Critical (P1), MTTR
- **Live Incident Table**: Filterable, sortable, real-time updates
- **Analytics Dashboard**: MTTR trends, severity distribution, service breakdown, hourly heatmap
- **On-Call Rotation**: Weekly calendar + escalation chain visualization
- **Infrastructure Health**: Service status monitoring (Healthy/Degraded/Down)
- **Slide-out Detail Panel**: Full incident context + lifecycle timeline + grouped alerts

###  Manual Controls
- **Escalate** - Bump to next tier (L1→L2→L3)
- **Resolve** - Close incident (triggers post-mortem for critical)
- **Assign** - Reassign to specific engineer
- **Edit Description** - Add investigation notes

---

### Tech Stack
| Layer | Technology |
|-------|------------|
| **Backend API** | FastAPI (Python) |
| **Worker** | Async Python with SQLModel |
| **Queue** | SQLite-backed durable queue |
| **Database** | SQLite (SQLModel ORM) |
| **Frontend** | React 18 + Chart.js |
| **Real-time** | WebSockets (FastAPI native) |

## Start Backend Services

Terminal A - API Server:
bash

cd IncidentRemedy

uvicorn backend.app.main:app --reload --port 8000

Terminal B - Background Worker:
bash

cd IncidentRemedy

python -m backend.app.worker

## Start Frontend Dashboard

Terminal C:
bash

cd frontend

npm install

npm start

Open http://localhost:3000 to view the dashboard.

## Seed Demo Data

Terminal D:
bash

cd backend
python scripts/simulate_alerts.py
