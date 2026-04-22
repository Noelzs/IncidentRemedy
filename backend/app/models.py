# backend/models.py
from __future__ import annotations

import enum
from datetime import datetime
from typing import Any

from sqlmodel import JSON, Field, SQLModel


class AlertSource(str, enum.Enum):
    logs = "logs"
    metrics = "metrics"
    monitoring = "monitoring"


class IncidentType(str, enum.Enum):
    infrastructure = "infrastructure"
    application = "application"


class Severity(str, enum.Enum):
    high = "high"
    medium = "medium"
    low = "low"


class IncidentStatus(str, enum.Enum):
    detected = "detected"
    triage = "triage"
    escalated = "escalated"
    resolved = "resolved"
    postmortem = "post-mortem"


class QueueStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    dead = "dead"


class QueueMessage(SQLModel, table=True):
    __tablename__ = "queue_messages"

    id: int | None = Field(default=None, primary_key=True)
    topic: str = Field(index=True)
    payload: dict[str, Any] = Field(sa_type=JSON)
    status: QueueStatus = Field(default=QueueStatus.pending, index=True)
    attempts: int = Field(default=0)
    available_at: datetime = Field(default_factory=lambda: datetime.utcnow(), index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.utcnow(), index=True)
    updated_at: datetime = Field(default_factory=lambda: datetime.utcnow(), index=True)
    last_error: str | None = None


class Alert(SQLModel, table=True):
    __tablename__ = "alerts"

    id: int | None = Field(default=None, primary_key=True)
    source: AlertSource = Field(index=True)
    service: str = Field(index=True)
    environment: str = Field(default="prod", index=True)
    message: str
    raw: dict[str, Any] = Field(default_factory=dict, sa_type=JSON)

    inferred_type: IncidentType | None = Field(default=None, index=True)
    inferred_severity: Severity | None = Field(default=None, index=True)
    
    # NEW: Deduplication fields
    fingerprint: str | None = Field(default=None, index=True)
    grouped_into_incident_id: int | None = Field(default=None, foreign_key="incidents.id")

    created_at: datetime = Field(default_factory=lambda: datetime.utcnow(), index=True)


class Incident(SQLModel, table=True):
    __tablename__ = "incidents"

    id: int | None = Field(default=None, primary_key=True)
    title: str
    type: IncidentType = Field(index=True)
    severity: Severity = Field(index=True)
    status: IncidentStatus = Field(default=IncidentStatus.detected, index=True)

    service: str = Field(index=True)
    environment: str = Field(default="prod", index=True)
    owner: str | None = Field(default=None, index=True)

    created_at: datetime = Field(default_factory=lambda: datetime.utcnow(), index=True)
    acknowledged_at: datetime | None = Field(default=None, index=True)
    escalated_at: datetime | None = Field(default=None, index=True)
    resolved_at: datetime | None = Field(default=None, index=True)
    postmortem_at: datetime | None = Field(default=None, index=True)
    display_id: str | None = Field(default=None, index=True, unique=True)
    description: str | None = Field(default=None)

    sla_target_seconds: int | None = None
    
    # NEW: Deduplication tracking
    fingerprint: str | None = Field(default=None, index=True)
    alert_count: int = Field(default=1)
    last_alert_at: datetime | None = Field(default=None)


class IncidentEvent(SQLModel, table=True):
    __tablename__ = "incident_events"

    id: int | None = Field(default=None, primary_key=True)
    incident_id: int = Field(index=True, foreign_key="incidents.id")
    kind: str = Field(index=True)
    detail: dict[str, Any] = Field(default_factory=dict, sa_type=JSON)
    created_at: datetime = Field(default_factory=lambda: datetime.utcnow(), index=True)


class NotificationRule(SQLModel, table=True):
    __tablename__ = "notification_rules"

    id: int | None = Field(default=None, primary_key=True)

    incident_type: IncidentType | None = Field(default=None, index=True)
    min_severity: Severity | None = Field(default=None, index=True)
    channel: str = Field(index=True)
    target: str
    enabled: bool = Field(default=True, index=True)

    created_at: datetime = Field(default_factory=lambda: datetime.utcnow(), index=True)


# NEW: On-Call Schedule Models
class Schedule(SQLModel, table=True):
    __tablename__ = "schedules"
    
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    description: str | None = None
    timezone: str = Field(default="UTC")
    enabled: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.utcnow())


class ScheduleLayer(SQLModel, table=True):
    __tablename__ = "schedule_layers"
    
    id: int | None = Field(default=None, primary_key=True)
    schedule_id: int = Field(foreign_key="schedules.id")
    name: str
    priority: int = Field(default=0)
    rotation_days: int = Field(default=7)
    start_date: datetime
    handoff_time_utc: str = Field(default="09:00")
    created_at: datetime = Field(default_factory=lambda: datetime.utcnow())


class ScheduleEntry(SQLModel, table=True):
    __tablename__ = "schedule_entries"
    
    id: int | None = Field(default=None, primary_key=True)
    layer_id: int = Field(foreign_key="schedule_layers.id")
    user_email: str = Field(index=True)
    user_name: str
    phone_number: str | None = None
    start_time: datetime
    end_time: datetime
    created_at: datetime = Field(default_factory=lambda: datetime.utcnow())


class EscalationPolicy(SQLModel, table=True):
    __tablename__ = "escalation_policies"
    
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(unique=True)
    description: str | None = None
    service_filter: str | None = None
    enabled: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.utcnow())


class EscalationStep(SQLModel, table=True):
    __tablename__ = "escalation_steps"
    
    id: int | None = Field(default=None, primary_key=True)
    policy_id: int = Field(foreign_key="escalation_policies.id")
    step_order: int
    delay_minutes: int = Field(default=0)
    schedule_id: int = Field(foreign_key="schedules.id")
    notify_channels: str = Field(default="email,slack")
    created_at: datetime = Field(default_factory=lambda: datetime.utcnow())