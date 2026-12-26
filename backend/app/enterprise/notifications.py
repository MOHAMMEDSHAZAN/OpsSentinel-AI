"""SSRF-safe Enterprise Notification Center with fingerprint deduplication."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.ssrf import validate_monitoring_url
from app.models.enterprise import NotificationChannel, NotificationEvent


def create_notification_channel(
    db: Session,
    *,
    organization_id: str,
    name: str,
    channel_type: str,
    destination: str,
) -> NotificationChannel:
    if channel_type in {"webhook", "slack", "teams"}:
        validate_monitoring_url(destination, is_demo_target=False)
    ch = NotificationChannel(
        organization_id=organization_id,
        name=name.strip(),
        channel_type=channel_type,
        destination=destination.strip(),
        is_enabled=True,
    )
    db.add(ch)
    db.commit()
    db.refresh(ch)
    return ch


def emit_notification(
    db: Session,
    *,
    organization_id: str,
    category: str,
    severity: str,
    title: str,
    message: str,
    cooldown_minutes: int = 10,
) -> NotificationEvent:
    """Emit an in-app notification with cooldown-based fingerprint deduplication."""
    fp = hashlib.sha256(f"{organization_id}|{category}|{title}".encode()).hexdigest()[:32]
    now = datetime.now(UTC)
    cutoff = now - timedelta(minutes=cooldown_minutes)

    existing = (
        db.query(NotificationEvent)
        .filter(
            NotificationEvent.organization_id == organization_id,
            NotificationEvent.fingerprint == fp,
            NotificationEvent.last_seen_at >= cutoff,
        )
        .first()
    )
    if existing:
        existing.occurrence_count += 1
        existing.last_seen_at = now
        db.commit()
        db.refresh(existing)
        return existing

    ev = NotificationEvent(
        organization_id=organization_id,
        category=category,
        severity=severity,
        title=title[:200],
        message=message[:2000],
        fingerprint=fp,
        occurrence_count=1,
        status="unread",
        created_at=now,
        last_seen_at=now,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev
