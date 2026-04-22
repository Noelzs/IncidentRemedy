# backend/queue.py
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlmodel import Session, col, select

from .models import QueueMessage, QueueStatus


def enqueue(
    db: Session,
    *,
    topic: str,
    payload: dict[str, Any],
    delay_seconds: int = 0,
) -> QueueMessage:
    now = datetime.now(timezone.utc)
    msg = QueueMessage(
        topic=topic,
        payload=payload,
        status=QueueStatus.pending,
        available_at=now + timedelta(seconds=delay_seconds),
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def lease_next(db: Session, *, now: datetime | None = None) -> QueueMessage | None:
    """Works with SQLite - good enough for hackathon"""
    now = now or datetime.now(timezone.utc)
    
    # SQLite doesn't support SKIP LOCKED, but for single worker it's fine
    stmt = (
        select(QueueMessage)
        .where(col(QueueMessage.status) == QueueStatus.pending)
        .where(col(QueueMessage.available_at) <= now)
        .order_by(QueueMessage.id.asc())
        .limit(1)
    )
    msg = db.exec(stmt).first()
    if not msg:
        return None
    
    msg.status = QueueStatus.processing
    msg.attempts += 1
    msg.updated_at = datetime.now(timezone.utc)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def mark_done(db: Session, msg: QueueMessage) -> None:
    msg.status = QueueStatus.done
    msg.updated_at = datetime.now(timezone.utc)
    db.add(msg)
    db.commit()


def mark_failed(db: Session, msg: QueueMessage, *, error: str, backoff_seconds: int = 5) -> None:
    msg.last_error = error[:2000]
    if msg.attempts >= 5:
        msg.status = QueueStatus.dead
    else:
        msg.status = QueueStatus.pending
        msg.available_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)
    msg.updated_at = datetime.now(timezone.utc)
    db.add(msg)
    db.commit()