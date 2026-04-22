from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, WebSocket
from pydantic import BaseModel, Field as PydField
from sqlmodel import col, select

from . import engine as incident_engine
from .db import session
from .models import Alert, AlertSource, Incident, IncidentStatus, IncidentType, Severity
from .queue import enqueue
from .realtime import hub

router = APIRouter()


class AlertIn(BaseModel):
    source: AlertSource
    service: str
    environment: str = "prod"
    message: str
    raw: dict[str, Any] = {}


class IncidentActionIn(BaseModel):
    owner: str | None = None


class IncidentUpdateIn(BaseModel):
    owner: str | None = None
    description: str | None = None


@router.post("/alerts", response_model=dict)
def ingest_alert(payload: AlertIn) -> dict:
    with session() as db:
        alert = Alert(
            source=payload.source,
            service=payload.service,
            environment=payload.environment,
            message=payload.message,
            raw=payload.raw,
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        enqueue(db, topic="alert.ingest", payload={"alert_id": alert.id})
        return {"ok": True, "alert_id": alert.id}


@router.get("/incidents", response_model=list[Incident])
def list_incidents(
    status: IncidentStatus | None = None,
    type: IncidentType | None = None,  # noqa: A002
    severity: Severity | None = None,
    service: str | None = None,
) -> list[Incident]:
    with session() as db:
        stmt = select(Incident)
        if status:
            stmt = stmt.where(col(Incident.status) == status)
        if type:
            stmt = stmt.where(col(Incident.type) == type)
        if severity:
            stmt = stmt.where(col(Incident.severity) == severity)
        if service:
            stmt = stmt.where(col(Incident.service) == service)
        stmt = stmt.order_by(col(Incident.created_at).desc())
        return db.exec(stmt).all()


@router.get("/incidents/{incident_id}", response_model=Incident)
def get_incident(incident_id: int) -> Incident:
    with session() as db:
        inc = db.get(Incident, incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="incident not found")
        return inc


@router.post("/incidents/{incident_id}/ack", response_model=Incident)
async def ack_incident(incident_id: int, body: IncidentActionIn) -> Incident:
    with session() as db:
        inc = await incident_engine.acknowledge_incident(db, incident_id=incident_id, owner=body.owner)
        if not inc:
            raise HTTPException(status_code=404, detail="incident not found")
        return inc


@router.post("/incidents/{incident_id}/escalate", response_model=Incident)
async def escalate_incident(incident_id: int) -> Incident:
    with session() as db:
        inc = await incident_engine.escalate_incident(db, incident_id=incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="incident not found")
        return inc


@router.post("/incidents/{incident_id}/resolve", response_model=Incident)
async def resolve_incident(incident_id: int) -> Incident:
    with session() as db:
        inc = await incident_engine.resolve_incident(db, incident_id=incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="incident not found")
        return inc


@router.post("/incidents/{incident_id}/assign", response_model=Incident)
async def assign_incident(incident_id: int, body: IncidentActionIn) -> Incident:
    with session() as db:
        inc = db.get(Incident, incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="incident not found")
        if body.owner:
            inc.owner = body.owner
            db.add(inc)
            db.commit()
            db.refresh(inc)
            await hub.broadcast({"type": "incident.updated", "incident": inc.model_dump()})
        return inc


@router.post("/incidents/{incident_id}/update", response_model=Incident)
async def update_incident(incident_id: int, body: IncidentUpdateIn) -> Incident:
    with session() as db:
        inc = db.get(Incident, incident_id)
        if not inc:
            raise HTTPException(status_code=404, detail="incident not found")
        if body.owner:
            inc.owner = body.owner
        if body.description is not None:
            inc.description = body.description
        db.add(inc)
        db.commit()
        db.refresh(inc)
        await hub.broadcast({"type": "incident.updated", "incident": inc.model_dump()})
        return inc


class AnalyticsOut(BaseModel):
    mttr_seconds: float | None
    incident_count: int
    by_service: dict[str, int]
    computed_at: datetime = PydField(default_factory=lambda: datetime.utcnow())


@router.get("/analytics", response_model=AnalyticsOut)
def analytics() -> AnalyticsOut:
    with session() as db:
        a = incident_engine.compute_analytics(db)
        return AnalyticsOut(mttr_seconds=a.mttr_seconds, incident_count=a.incident_count, by_service=a.by_service)


@router.websocket("/ws")
async def websocket(ws: WebSocket) -> None:
    await hub.connect(ws)
    try:
        await ws.send_json({"type": "hello"})
        while True:
            await ws.receive_text()
    except Exception:
        await hub.disconnect(ws)