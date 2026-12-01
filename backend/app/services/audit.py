"""Audit trail helper.

`details` holds non-sensitive metadata only: ids, field names, role codes, status transitions, reasons.
Never passwords, tokens, session ids, IP addresses or free text typed by users.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


def record_audit(
    db: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Adds an audit row to the current transaction; it is committed (or rolled back) with the change itself.

    `created_at` is set here rather than by the database: PostgreSQL's now() is fixed for a whole transaction,
    so several events in one request would otherwise share a timestamp and lose their order.
    """
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            created_at=datetime.now(UTC),
        )
    )
