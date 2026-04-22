# backend/notifications.py
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import httpx
from sqlmodel import Session, col, select

from .models import (
    Incident, IncidentEvent, IncidentType, NotificationRule, Severity,
    Schedule, ScheduleLayer, ScheduleEntry, EscalationPolicy, EscalationStep
)
from .settings import settings


def _severity_rank(s: Severity) -> int:
    return {Severity.low: 1, Severity.medium: 2, Severity.high: 3}[s]


def _rule_matches(rule: NotificationRule, incident: Incident) -> bool:
    if not rule.enabled:
        return False
    if rule.incident_type and rule.incident_type != incident.type:
        return False
    if rule.min_severity and _severity_rank(incident.severity) < _severity_rank(rule.min_severity):
        return False
    return True


@dataclass(frozen=True)
class Notification:
    channel: str
    target: str
    subject: str
    body: str
    meta: dict[str, Any]


async def dispatch(notification: Notification) -> None:
    if notification.channel == "slack":
        await _send_slack(notification)
        return
    if notification.channel == "email":
        await _send_email(notification)
        return
    if notification.channel == "sms":
        await _send_sms(notification)
        return
    raise ValueError(f"Unknown notification channel: {notification.channel}")


async def _send_slack(n: Notification) -> None:
    url = n.target or settings.slack_webhook_url
    if not url or url == "console":
        print(f"[notify:slack][noop] {n.subject} :: {n.body}")
        return
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(
            url,
            json={"text": f"*{n.subject}*\n{n.body}\n```{json.dumps(n.meta, indent=2)}```"},
        )


async def _send_email(n: Notification) -> None:
    if not settings.email_smtp_url:
        print(f"[notify:email][noop] to={n.target} subj={n.subject} body={n.body}")
        return
    print(f"[notify:email][placeholder] to={n.target} subj={n.subject}")


async def _send_sms(n: Notification) -> None:
    if not settings.sms_provider_url:
        print(f"[notify:sms][noop] to={n.target} text={n.subject} - {n.body}")
        return
    print(f"[notify:sms][placeholder] to={n.target}")


def build_notifications(db: Session, *, incident: Incident, reason: str) -> list[Notification]:
    rules = db.exec(select(NotificationRule).where(col(NotificationRule.enabled) == True)).all()  # noqa: E712
    matched = [r for r in rules if _rule_matches(r, incident)]

    subject = f"[{incident.type.value.upper()}][{incident.severity.value.upper()}] {incident.title}"
    body = f"Status={incident.status.value} Service={incident.service} Env={incident.environment} Owner={incident.owner or 'unassigned'} Reason={reason}"
    meta = {"incident_id": incident.id, "type": incident.type.value, "severity": incident.severity.value, "status": incident.status.value}

    out: list[Notification] = []
    for r in matched:
        out.append(Notification(channel=r.channel, target=r.target, subject=subject, body=body, meta=meta))
    return out


def record_notification_event(db: Session, *, incident_id: int, channel: str, target: str) -> None:
    db.add(
        IncidentEvent(
            incident_id=incident_id,
            kind="notification.sent",
            detail={"channel": channel, "target": target},
        )
    )
    db.commit()


def seed_demo_schedules(db: Session) -> None:
    """Create demo schedules for hackathon"""
    
    # Check if already seeded
    existing = db.exec(select(Schedule)).first()
    if existing:
        return
    
    # Create primary schedule
    primary = Schedule(
        name="Primary On-Call",
        description="24/7 primary responder",
        timezone="UTC"
    )
    db.add(primary)
    db.commit()
    db.refresh(primary)
    
    # Create secondary schedule (escalation)
    secondary = Schedule(
        name="Secondary On-Call",
        description="Escalation team",
        timezone="UTC"
    )
    db.add(secondary)
    db.commit()
    db.refresh(secondary)
    
    # Create layer for primary
    layer = ScheduleLayer(
        schedule_id=primary.id,
        name="Primary Rotation",
        priority=0,
        rotation_days=7,
        start_date=datetime.utcnow() - timedelta(days=3),
        handoff_time_utc="09:00"
    )
    db.add(layer)
    db.commit()
    db.refresh(layer)
    
    # Create layer for secondary
    layer2 = ScheduleLayer(
        schedule_id=secondary.id,
        name="Secondary Rotation",
        priority=1,
        rotation_days=7,
        start_date=datetime.utcnow() - timedelta(days=1),
        handoff_time_utc="09:00"
    )
    db.add(layer2)
    db.commit()
    db.refresh(layer2)
    
    # Add current on-call person (primary)
    now = datetime.utcnow()
    entry = ScheduleEntry(
        layer_id=layer.id,
        user_email="alice@example.com",
        user_name="Alice Engineer",
        phone_number="+15555550123",
        start_time=now - timedelta(days=3),
        end_time=now + timedelta(days=4)
    )
    db.add(entry)
    
    # Add secondary on-call
    entry2 = ScheduleEntry(
        layer_id=layer2.id,
        user_email="bob@example.com",
        user_name="Bob Senior",
        phone_number="+15555550456",
        start_time=now - timedelta(days=1),
        end_time=now + timedelta(days=6)
    )
    db.add(entry2)
    
    # Create escalation policy
    policy = EscalationPolicy(
        name="Default",
        description="Standard escalation - primary then secondary",
        service_filter="*",
        enabled=True
    )
    db.add(policy)
    db.commit()
    db.refresh(policy)
    
    # Add escalation steps
    steps = [
        EscalationStep(policy_id=policy.id, step_order=0, delay_minutes=0, schedule_id=primary.id, notify_channels="slack,sms"),
        EscalationStep(policy_id=policy.id, step_order=1, delay_minutes=5, schedule_id=secondary.id, notify_channels="slack,email"),
        EscalationStep(policy_id=policy.id, step_order=2, delay_minutes=15, schedule_id=secondary.id, notify_channels="email"),
    ]
    for step in steps:
        db.add(step)
    
    db.commit()
    print("[Seed] Created demo schedules and escalation policies")


def seed_default_rules(db: Session) -> None:
    """Seed notification rules AND demo schedules"""
    # Seed schedules first
    seed_demo_schedules(db)
    
    # Then notification rules
    existing = db.exec(select(NotificationRule)).first()
    if existing:
        return
    db.add_all(
        [
            NotificationRule(incident_type=IncidentType.infrastructure, min_severity=Severity.high, channel="slack", target=settings.slack_webhook_url or "console"),
            NotificationRule(incident_type=IncidentType.infrastructure, min_severity=Severity.high, channel="sms", target=settings.sms_provider_url or "+15555550100"),
            NotificationRule(incident_type=IncidentType.application, min_severity=Severity.medium, channel="email", target="app-team@example.com"),
        ]
    )
    db.commit()