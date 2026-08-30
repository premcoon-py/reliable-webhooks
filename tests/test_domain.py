from datetime import datetime, timezone

from app.domain import backoff_delay, next_attempt_time, sign_payload


def test_signature_is_deterministic_for_dict_order() -> None:
    first = sign_payload("secret", {"b": 2, "a": 1})
    second = sign_payload("secret", {"a": 1, "b": 2})
    assert first == second
    assert first.startswith("sha256=")


def test_backoff_is_exponential_and_capped() -> None:
    assert backoff_delay(1).total_seconds() == 60
    assert backoff_delay(2).total_seconds() == 120
    assert backoff_delay(3).total_seconds() == 240
    assert backoff_delay(20).total_seconds() == 3600


def test_next_attempt_time_uses_supplied_clock() -> None:
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert (next_attempt_time(2, now=now) - now).total_seconds() == 120
