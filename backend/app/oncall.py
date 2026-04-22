# backend/oncall.py
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlmodel import Session, col, select

from .models import (
    Incident, IncidentStatus,
    Schedule, ScheduleLayer, ScheduleEntry,
    EscalationPolicy, EscalationStep
)


class OnCallResolver:
    """Determine who should be paged"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_oncall_for_schedule(self, schedule_id: int, at_time: datetime | None = None) -> list[dict[str, Any]]:
        """Get who's on call right now for a schedule"""
        at_time = at_time or datetime.utcnow()
        
        # Get all active entries
        stmt = (
            select(ScheduleEntry, ScheduleLayer)
            .join(ScheduleLayer, ScheduleEntry.layer_id == ScheduleLayer.id)
            .where(ScheduleLayer.schedule_id == schedule_id)
            .where(col(ScheduleEntry.start_time) <= at_time)
            .where(col(ScheduleEntry.end_time) >= at_time)
            .order_by(ScheduleLayer.priority)
        )
        
        results = self.db.exec(stmt).all()
        
        oncall_list = []
        for entry, layer in results:
            oncall_list.append({
                "email": entry.user_email,
                "name": entry.user_name,
                "phone": entry.phone_number,
                "priority": layer.priority,
                "layer": layer.name
            })
        
        return oncall_list
    
    def get_escalation_targets(self, incident: Incident, step: int = 0) -> list[dict[str, Any]]:
        """Get who should be notified at this escalation step"""
        
        # Find matching escalation policy
        stmt = (
            select(EscalationPolicy)
            .where(col(EscalationPolicy.enabled) == True)
        )
        policies = self.db.exec(stmt).all()
        
        # Match policy to service (simple glob matching)
        matched_policy = None
        for policy in policies:
            if not policy.service_filter or policy.service_filter == "*":
                matched_policy = policy
                break
            if incident.service.startswith(policy.service_filter.replace("*", "")):
                matched_policy = policy
                break
        
        if not matched_policy:
            # Default fallback
            return [{"email": "app-team@example.com", "name": "App Team", "priority": 0}]
        
        # Get escalation step
        stmt = (
            select(EscalationStep)
            .where(col(EscalationStep.policy_id) == matched_policy.id)
            .where(col(EscalationStep.step_order) == step)
        )
        step_config = self.db.exec(stmt).first()
        
        if not step_config:
            return []
        
        # Get on-call from schedule
        return self.get_oncall_for_schedule(step_config.schedule_id)
    
    def calculate_next_escalation(self, incident: Incident) -> tuple[int, int]:
        """
        Returns: (current_step, seconds_until_next)
        """
        if incident.status == IncidentStatus.resolved:
            return 0, 0
        
        # Simple logic: escalate every 5 minutes
        elapsed = (datetime.utcnow() - incident.created_at).total_seconds()
        current_step = int(elapsed // 300)  # Every 5 minutes
        
        if current_step > 3:
            current_step = 3  # Max 3 steps
        
        next_escalation = ((current_step + 1) * 300) - elapsed
        
        return current_step, max(0, int(next_escalation))