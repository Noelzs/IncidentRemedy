# backend/correlator.py
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from typing import Any

from sqlmodel import Session, col, select

from .models import Alert, Incident


class AlertCorrelator:
    """Smart alert correlation without ML - practical for demo"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def compute_fingerprint(self, alert: Alert) -> str:
        """Create unique fingerprint for deduplication"""
        # Extract key parts of the message
        msg_parts = alert.message.lower().split()
        key_words = [w for w in msg_parts if len(w) > 3][:3]  # First 3 significant words
        
        key = f"{alert.service}:{alert.environment}:{':'.join(key_words)}"
        return hashlib.md5(key.encode()).hexdigest()[:12]
    
    def find_related_alerts(self, alert: Alert, window_minutes: int = 5) -> list[Alert]:
        """Find similar alerts in the last N minutes"""
        cutoff = datetime.utcnow() - timedelta(minutes=window_minutes)
        
        # Find alerts from same service
        stmt = (
            select(Alert)
            .where(col(Alert.service) == alert.service)
            .where(col(Alert.created_at) >= cutoff)
            .where(col(Alert.id) != alert.id)
            .order_by(col(Alert.created_at).desc())
        )
        return self.db.exec(stmt).all()
    
    def find_related_incidents(self, alert: Alert) -> list[Incident]:
        """Find open incidents that might be related"""
        from .models import IncidentStatus
        
        # Look for open incidents in same service
        stmt = (
            select(Incident)
            .where(col(Incident.service) == alert.service)
            .where(col(Incident.status).in_([
                IncidentStatus.detected,
                IncidentStatus.triage,
                IncidentStatus.escalated
            ]))
        )
        return self.db.exec(stmt).all()
    
    def should_suppress(self, alert: Alert) -> tuple[bool, str]:
        """Check if alert should be suppressed"""
        # Rule 1: Duplicate suppression
        fingerprint = self.compute_fingerprint(alert)
        cutoff = datetime.utcnow() - timedelta(minutes=2)
        
        stmt = (
            select(Alert)
            .where(col(Alert.service) == alert.service)
            .where(col(Alert.created_at) >= cutoff)
            .where(col(Alert.id) != alert.id)
        )
        recent = self.db.exec(stmt).all()
        
        for old_alert in recent:
            if self.compute_fingerprint(old_alert) == fingerprint:
                return True, f"Duplicate of alert {old_alert.id}"
        
        # Rule 2: Transient error suppression (flapping)
        if "timeout" in alert.message.lower() or "temporarily" in alert.message.lower():
            # Check if we've seen this 3+ times in 2 minutes
            if len(recent) >= 3:
                return True, "Transient error flapping - suppressed"
        
        return False, ""
    
    def calculate_impact(self, alert: Alert) -> dict[str, Any]:
        """Estimate business impact"""
        impact = {
            "level": "low",
            "affected_services": [alert.service],
            "estimated_users": 0,
            "revenue_impact": "minimal"
        }
        
        # Simple heuristics
        msg_lower = alert.message.lower()
        
        # Critical keywords
        if any(k in msg_lower for k in ["outage", "down", "unavailable", "panic"]):
            impact["level"] = "critical"
            impact["estimated_users"] = 1000
            impact["revenue_impact"] = "high"
        elif any(k in msg_lower for k in ["error spike", "5xx", "degraded"]):
            impact["level"] = "high"
            impact["estimated_users"] = 500
        elif "latency" in msg_lower or "slow" in msg_lower:
            impact["level"] = "medium"
            impact["estimated_users"] = 100
        
        # Service criticality
        critical_services = ["payment", "checkout", "auth", "login", "db"]
        if any(cs in alert.service.lower() for cs in critical_services):
            impact["level"] = max(impact["level"], "high", key=lambda x: ["low", "medium", "high", "critical"].index(x))
        
        # Time-based impact (3 AM on Sunday = maintenance window)
        now = datetime.utcnow()
        if now.weekday() == 6 and 0 <= now.hour <= 5:  # Sunday 12am-5am
            impact["during_maintenance_window"] = True
            impact["level"] = "low"  # Downgrade severity
        
        # Check for cascading failures
        related = self.find_related_incidents(alert)
        if related:
            impact["cascading"] = True
            impact["affected_services"].extend([i.service for i in related])
            impact["level"] = "critical"
        
        return impact
    
    def get_correlation_context(self, alert: Alert) -> dict[str, Any]:
        """Get full correlation context for alert"""
        return {
            "fingerprint": self.compute_fingerprint(alert),
            "related_alerts": len(self.find_related_alerts(alert)),
            "open_incidents": [i.id for i in self.find_related_incidents(alert)],
            "should_suppress": self.should_suppress(alert),
            "impact": self.calculate_impact(alert),
        }