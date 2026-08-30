from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from typing import Any


def canonical_json(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()


def sign_payload(secret: str, payload: dict[str, Any]) -> str:
    digest = hmac.new(secret.encode(), canonical_json(payload), hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def backoff_delay(attempt_number: int) -> timedelta:
    """1m, 2m, 4m ... capped at 1h."""
    seconds = min(60 * 2 ** max(attempt_number - 1, 0), 3600)
    return timedelta(seconds=seconds)


def next_attempt_time(attempt_number: int, *, now: datetime | None = None) -> datetime:
    current = now or datetime.now(timezone.utc)
    return current + backoff_delay(attempt_number)
