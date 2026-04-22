# backend/deduplicator.py
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta
from typing import Any

from sqlmodel import Session, col, select

from .models import Alert, Incident, IncidentStatus


class AlertDeduplicator:
    """Intelligent alert deduplication - PagerDuty style"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def compute_fingerprint(self, alert: Alert) -> str:
        """Create stable fingerprint for deduplication"""
        # Normalize the message
        msg = alert.message.lower()
        
        # Remove variable parts (timestamps, IDs, IPs)
        msg = re.sub(r'\d{4}-\d{2}-\d{2}[tT]\d{2}:\d{2}:\d{2}', '<TIMESTAMP>', msg)
        msg = re.sub(r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}', '<IP>', msg)
        msg = re.sub(r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}', '<UUID>', msg)
        msg = re.sub(r'\d+', '<NUM>', msg)  # Replace numbers
        
        # Extract error pattern (first 100 chars)
        error_pattern = msg.split('\n')[0][:100]
        
        # Create fingerprint
        key = f"{alert.service}:{alert.environment}:{error_pattern}"
        return hashlib.md5(key.encode()).hexdigest()[:16]
    
    def find_similar_alerts(self, alert: Alert, window_minutes: int = 5) -> list[Alert]:
        """Find similar alerts in time window"""
        fingerprint = self.compute_fingerprint(alert)
        cutoff = datetime.utcnow() - timedelta(minutes=window_minutes)
        
        stmt = (
            select(Alert)
            .where(col(Alert.fingerprint) == fingerprint)
            .where(col(Alert.created_at) >= cutoff)
            .where(col(Alert.id) != alert.id)
            .order_by(col(Alert.created_at).desc())
        )
        return self.db.exec(stmt).all()
    
    def find_open_incident_for_fingerprint(self, fingerprint: str) -> Incident | None:
        """Find open incident with same fingerprint"""
        stmt = (
            select(Incident)
            .where(col(Incident.fingerprint) == fingerprint)
            .where(col(Incident.status).in_([
                IncidentStatus.detected,
                IncidentStatus.triage,
                IncidentStatus.escalated
            ]))
            .order_by(col(Incident.created_at).desc())
        )
        return self.db.exec(stmt).first()
    
    def should_create_new_incident(self, alert: Alert) -> tuple[bool, Incident | None, dict[str, Any]]:
        """
        Returns: (create_new, existing_incident, context)
        """
        fingerprint = self.compute_fingerprint(alert)
        alert.fingerprint = fingerprint
        
        # Check for duplicate alerts in last 2 minutes
        similar = self.find_similar_alerts(alert, window_minutes=2)
        
        if len(similar) >= 3:
            # Rate limiting - too many similar alerts
            context = {
                "action": "suppress",
                "reason": f"Rate limited: {len(similar)} similar alerts in 2 minutes",
                "similar_count": len(similar)
            }
            return False, None, context
        
        # Check for open incident with same fingerprint
        existing = self.find_open_incident_for_fingerprint(fingerprint)
        if existing:
            context = {
                "action": "group",
                "reason": f"Grouped into existing incident {existing.id}",
                "incident_id": existing.id
            }
            return False, existing, context
        
        # Check if this is a duplicate of a recent alert
        if similar:
            recent = similar[0]
            if recent.grouped_into_incident_id:
                incident = self.db.get(Incident, recent.grouped_into_incident_id)
                if incident and incident.status not in [IncidentStatus.resolved, IncidentStatus.postmortem]:
                    context = {
                        "action": "group",
                        "reason": f"Grouped via recent alert {recent.id}",
                        "incident_id": incident.id
                    }
                    return False, incident, context
        
        context = {"action": "create", "reason": "New incident type"}
        return True, None, context