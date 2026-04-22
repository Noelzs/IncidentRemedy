# backend/engine.py
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlmodel import Session, col, select

from .classifier import classify
from .models import (
    Alert,
    Incident,
    IncidentEvent,
    IncidentStatus,
    IncidentType,
    Severity,
)
from .notifications import build_notifications, dispatch, record_notification_event
from .queue import enqueue
from .realtime import hub
from .settings import settings


def _now() -> datetime:
    return datetime.utcnow()


def _severity_rank(s: Severity) -> int:
    return {Severity.low: 1, Severity.medium: 2, Severity.high: 3}[s]


def _set_status(db: Session, incident: Incident, status: IncidentStatus) -> None:
    incident.status = status
    if status == IncidentStatus.triage and incident.acknowledged_at is None:
        incident.acknowledged_at = _now()
    if status == IncidentStatus.escalated and incident.escalated_at is None:
        incident.escalated_at = _now()
    if status == IncidentStatus.resolved and incident.resolved_at is None:
        incident.resolved_at = _now()
    if status == IncidentStatus.postmortem and incident.postmortem_at is None:
        incident.postmortem_at = _now()
    db.add(incident)
    db.commit()
    db.refresh(incident)

    db.add(IncidentEvent(incident_id=incident.id, kind="workflow.transition", detail={"to": status.value}))
    db.commit()


async def _notify(db: Session, incident: Incident, reason: str) -> None:
    notifications = build_notifications(db, incident=incident, reason=reason)
    for n in notifications:
        await dispatch(n)
        record_notification_event(db, incident_id=incident.id, channel=n.channel, target=n.target)


async def _broadcast_incident(incident: Incident) -> None:
    await hub.broadcast(
        {
            "type": "incident.updated",
            "incident": incident.model_dump(),
        }
    )


def _maybe_set_sla(incident: Incident) -> None:
    # Simple demo SLA: infra high = 15min, app high = 60min, app medium = 4h
    if incident.type == IncidentType.infrastructure:
        incident.sla_target_seconds = 15 * 60
    elif incident.severity == Severity.high:
        incident.sla_target_seconds = 60 * 60
    elif incident.severity == Severity.medium:
        incident.sla_target_seconds = 4 * 60 * 60
    else:
        incident.sla_target_seconds = 8 * 60 * 60


async def handle_alert_ingest(db: Session, *, alert_id: int) -> None:
    alert = db.get(Alert, alert_id)
    if not alert:
        return
    
    # NEW: Deduplication logic
    from .deduplicator import AlertDeduplicator
    dedupe = AlertDeduplicator(db)
    
    # Check deduplication
    should_create, existing_incident, context = dedupe.should_create_new_incident(alert)
    
    # Store deduplication info
    alert.fingerprint = dedupe.compute_fingerprint(alert)
    
    if not should_create:
        if existing_incident:
            # Group into existing incident
            alert.grouped_into_incident_id = existing_incident.id
            
            # Update incident stats
            existing_incident.alert_count = (existing_incident.alert_count or 1) + 1
            existing_incident.last_alert_at = datetime.utcnow()
            db.add(existing_incident)
            
            # Add event
            db.add(IncidentEvent(
                incident_id=existing_incident.id,
                kind="alert.grouped",
                detail={"alert_id": alert.id, "total_alerts": existing_incident.alert_count}
            ))
            
            db.add(alert)
            db.commit()
            
            # Broadcast update
            await _broadcast_incident(existing_incident)
            
            print(f"[Dedupe] Alert {alert.id} grouped into incident {existing_incident.id} (count: {existing_incident.alert_count})")
            return
        else:
            # Suppressed (rate limited)
            alert.inferred_type = IncidentType.application
            alert.inferred_severity = Severity.low
            db.add(alert)
            db.commit()
            print(f"[Dedupe] Alert {alert.id} suppressed: {context.get('reason', 'unknown')}")
            return
    
    # Create new incident
    c = classify(service=alert.service, message=alert.message, source=alert.source.value)
    alert.inferred_type = c.incident_type
    alert.inferred_severity = c.severity
    db.add(alert)
    db.commit()

    incident = Incident(
        title=c.title,
        type=c.incident_type,
        severity=c.severity if c.incident_type == IncidentType.application else Severity.high,
        status=IncidentStatus.detected,
        service=alert.service,
        environment=alert.environment,
        owner="oncall",  # Will be updated below
        fingerprint=alert.fingerprint,  # NEW
        alert_count=1,  # NEW
        last_alert_at=datetime.utcnow(),  # NEW
        description = f"Alert: {alert.message}"
    )
    
    db.add(incident)
    db.commit()
    db.refresh(incident)
    
    # NOW set display_id after incident has an ID
    incident.display_id = f"INC-{58990 + incident.id - 1}"
    
    alert.grouped_into_incident_id = incident.id
    
    # NEW: Get on-call for owner assignment
    try:
        from .oncall import OnCallResolver
        resolver = OnCallResolver(db)
        oncall = resolver.get_escalation_targets(incident, step=0)
        if oncall:
            incident.owner = oncall[0]["email"]
    except Exception as e:
        print(f"[OnCall] Failed to resolve on-call: {e}")
        # Fallback to default
        incident.owner = "oncall" if c.incident_type == IncidentType.infrastructure else "app-team"
    
    _maybe_set_sla(incident)
    db.add(incident)
    db.commit()
    db.refresh(incident)
    
    db.add(IncidentEvent(
        incident_id=incident.id, 
        kind="incident.created", 
        detail={"alert_id": alert.id, "fingerprint": alert.fingerprint}
    ))
    db.commit()

    if incident.type == IncidentType.infrastructure:
        # Infra: immediate notify + remediation + escalation timer
        await _notify(db, incident, reason="infra_detected")
        enqueue(db, topic="incident.remediate", payload={"incident_id": incident.id, "action": "restart_service"})
        enqueue(
            db,
            topic="incident.timer.escalate",
            payload={"incident_id": incident.id, "expected_status_not_in": [IncidentStatus.resolved.value]},
            delay_seconds=settings.infra_escalate_after_s,
        )
        _set_status(db, incident, IncidentStatus.triage)
    else:
        # App: notify but no auto escalation
        if _severity_rank(incident.severity) >= _severity_rank(Severity.medium):
            await _notify(db, incident, reason="app_detected")
        _set_status(db, incident, IncidentStatus.triage)

    await _broadcast_incident(incident)


async def handle_incident_timer_escalate(db: Session, *, incident_id: int, expected_status_not_in: list[str]) -> None:
    incident = db.get(Incident, incident_id)
    if not incident:
        return
    if incident.status.value in expected_status_not_in:
        return
    if incident.type != IncidentType.infrastructure:
        return
    _set_status(db, incident, IncidentStatus.escalated)
    
    # NEW: Get escalated on-call with fallback
    incident.owner = "bob@example.com"
    db.add(incident)
    db.commit()
    print(f"[Auto-escalation] Incident {incident.id} owner changed to Bob (L2)")
    
    await _notify(db, incident, reason="infra_sla_breach_escalation")
    await _broadcast_incident(incident)


async def handle_incident_remediate(db: Session, *, incident_id: int, action: str) -> None:
    incident = db.get(Incident, incident_id)
    if not incident:
        return
    db.add(IncidentEvent(incident_id=incident.id, kind="remediation.triggered", detail={"action": action}))
    db.commit()
    # Demo remediation effect: auto-resolve some infra incidents after a short delay.
    if incident.type == IncidentType.infrastructure and incident.status in {IncidentStatus.triage, IncidentStatus.detected}:
        await asyncio.sleep(2)
        # Keep one unresolved path for demo: if service name contains "db", leave open to escalate.
        if "db" not in incident.service.lower():
            _set_status(db, incident, IncidentStatus.resolved)
            await _notify(db, incident, reason="auto_remediated")
            await _broadcast_incident(incident)


def get_incident(db: Session, incident_id: int) -> Incident | None:
    return db.get(Incident, incident_id)


async def acknowledge_incident(db: Session, *, incident_id: int, owner: str | None = None) -> Incident | None:
    incident = get_incident(db, incident_id)
    if not incident:
        return None
    if owner:
        incident.owner = owner
    _set_status(db, incident, IncidentStatus.triage)
    await _broadcast_incident(incident)
    return incident


async def escalate_incident(db: Session, *, incident_id: int) -> Incident | None:
    incident = get_incident(db, incident_id)
    if not incident:
        return None
    _set_status(db, incident, IncidentStatus.escalated)
    
    # NEW: Update owner to L2 on manual escalation
    try:
        from .oncall import OnCallResolver
        resolver = OnCallResolver(db)
        oncall = resolver.get_escalation_targets(incident, step=1)  # Step 1 = L2
        if oncall:
            incident.owner = oncall[0]["email"]
            db.add(incident)
            db.commit()
            print(f"[OnCall] Manual escalation - owner updated to {incident.owner}")
    except Exception as e:
        print(f"[OnCall] Failed to resolve escalation: {e}")
        incident.owner = "bob@example.com"  # Fallback L2
        db.add(incident)
        db.commit()
    
    await _notify(db, incident, reason="manual_escalation")
    await _broadcast_incident(incident)
    return incident


async def resolve_incident(db: Session, *, incident_id: int) -> Incident | None:
    incident = get_incident(db, incident_id)
    if not incident:
        return None
    _set_status(db, incident, IncidentStatus.resolved)
    await _notify(db, incident, reason="resolved")
    await _broadcast_incident(incident)
    # Postmortem queued for infra or high severity
    if incident.type == IncidentType.infrastructure or incident.severity == Severity.high:
        enqueue(db, topic="incident.timer.postmortem", payload={"incident_id": incident.id}, delay_seconds=3)
    return incident


async def handle_incident_timer_postmortem(db: Session, *, incident_id: int) -> None:
    incident = db.get(Incident, incident_id)
    if not incident:
        return
    if incident.status != IncidentStatus.resolved:
        return
    _set_status(db, incident, IncidentStatus.postmortem)
    await _broadcast_incident(incident)


@dataclass(frozen=True)
class Analytics:
    mttr_seconds: float | None
    incident_count: int
    by_service: dict[str, int]


def compute_analytics(db: Session) -> Analytics:
    incidents = db.exec(select(Incident)).all()
    resolved = [i for i in incidents if i.resolved_at is not None]
    mttr = None
    if resolved:
        mttr = sum((i.resolved_at - i.created_at).total_seconds() for i in resolved if i.resolved_at) / len(resolved)
    by_service: dict[str, int] = {}
    for i in incidents:
        by_service[i.service] = by_service.get(i.service, 0) + 1
    return Analytics(mttr_seconds=mttr, incident_count=len(incidents), by_service=by_service)