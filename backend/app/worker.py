from __future__ import annotations

import asyncio
import traceback
from datetime import datetime,timezone
from typing import Any

from .db import init_db, session
from .engine import (
    handle_alert_ingest,
    handle_incident_remediate,
    handle_incident_timer_escalate,
    handle_incident_timer_postmortem,
)
from .queue import lease_next, mark_done, mark_failed
from .settings import settings


async def _handle(topic: str, payload: dict[str, Any]) -> None:
    with session() as db:
        if topic == "alert.ingest":
            await handle_alert_ingest(db, alert_id=int(payload["alert_id"]))
            return
        if topic == "incident.timer.escalate":
            await handle_incident_timer_escalate(
                db,
                incident_id=int(payload["incident_id"]),
                expected_status_not_in=list(payload.get("expected_status_not_in", [])),
            )
            return
        if topic == "incident.remediate":
            await handle_incident_remediate(db, incident_id=int(payload["incident_id"]), action=str(payload.get("action", "restart_service")))
            return
        if topic == "incident.timer.postmortem":
            await handle_incident_timer_postmortem(db, incident_id=int(payload["incident_id"]))
            return
        raise ValueError(f"Unknown topic: {topic}")


async def run_worker() -> None:
    init_db()
    print("[worker] started")
    while True:
        with session() as db:

            #msg = lease_next(db, now=datetime.utcnow())
            msg = lease_next(db, now=datetime.now(timezone.utc))
            if not msg:
                print("[worker] No messages, sleeping...")  # DEBUG
                await asyncio.sleep(settings.worker_poll_interval_ms / 1000)
                continue
            print(f"[worker] Processing {msg.topic} - {msg.payload}")  # DEBUG
            try:
                await _handle(msg.topic, msg.payload)
                mark_done(db, msg)
                print(f"[worker] Done processing {msg.topic}")  # DEBUG
            except Exception as e:
                print(f"[worker] Failed: {e}")  # DEBUG
                mark_failed(db, msg, error=f"{e}\n{traceback.format_exc()}", backoff_seconds=2)


if __name__ == "__main__":
    asyncio.run(run_worker())

