# backend/classifier.py
from __future__ import annotations

from dataclasses import dataclass

from .models import IncidentType, Severity


@dataclass(frozen=True)
class Classification:
    incident_type: IncidentType
    severity: Severity
    title: str
    should_auto_remediate: bool = False
    suppression_reason: str | None = None


INFRA_KEYWORDS = {
    "node down",
    "host unreachable",
    "disk full",
    "cpu throttling",
    "oomkill",
    "kubelet",
    "service restart loop",
    "connection refused (db)",
    "out of memory",
    "no space left",
}

APP_KEYWORDS = {
    "5xx",
    "error spike",
    "exception",
    "timeout",
    "latency",
    "failed request",
    "panic",
    "crash",
}

CRITICAL_KEYWORDS = {
    "outage",
    "down",
    "unavailable",
    "data loss",
    "security breach",
}


def classify(*, service: str, message: str, source: str, correlation_context: dict | None = None) -> Classification:
    m = (message or "").lower()

    # Check correlation context for cascading failures
    if correlation_context and correlation_context.get("impact", {}).get("cascading"):
        return Classification(
            incident_type=IncidentType.infrastructure,
            severity=Severity.high,
            title=f"🚨 CASCADING FAILURE: {service}",
            should_auto_remediate=True,
        )
    
    # Check for suppression
    if correlation_context:
        should_suppress, reason = correlation_context.get("should_suppress", (False, ""))
        if should_suppress:
            return Classification(
                incident_type=IncidentType.application,
                severity=Severity.low,
                title=f"Suppressed: {service}",
                suppression_reason=reason,
            )

    # Infrastructure detection (enhanced)
    is_infra = any(k in m for k in INFRA_KEYWORDS) or service.lower().startswith(("infra-", "k8s-", "db-", "redis-", "mq-"))
    
    # Check for critical severity
    is_critical = any(k in m for k in CRITICAL_KEYWORDS)
    
    if is_infra:
        severity = Severity.high if is_critical else Severity.high  # All infra is high by default
        return Classification(
            incident_type=IncidentType.infrastructure,
            severity=severity,
            title=f"Infra incident: {service}",
            should_auto_remediate=True,  # Auto-remediate infra issues
        )

    # Application incidents with smarter severity
    if any(k in m for k in APP_KEYWORDS) or source in {"logs", "metrics"}:
        severity = Severity.medium
        
        # Smart severity escalation
        if is_critical:
            severity = Severity.high
        elif "panic" in m or "crash" in m:
            severity = Severity.high
        elif "minor" in m or "low" in m or "warning" in m:
            severity = Severity.low
        
        # Check correlation context for impact
        if correlation_context:
            impact_level = correlation_context.get("impact", {}).get("level", "low")
            if impact_level == "critical":
                severity = Severity.high
            elif impact_level == "high" and severity == Severity.low:
                severity = Severity.medium
        
        return Classification(
            incident_type=IncidentType.application,
            severity=severity,
            title=f"App incident: {service}",
            should_auto_remediate=False,
        )

    # Default: Low severity app incident
    return Classification(
        incident_type=IncidentType.application,
        severity=Severity.low,
        title=f"Event: {service}",
        should_auto_remediate=False,
    )