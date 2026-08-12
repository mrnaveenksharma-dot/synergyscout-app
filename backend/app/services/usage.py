"""Usage ledger for paid / rate-limited external calls.

Unlike :mod:`app.services.providers` (which tracks free-tier *quota* so the
pipeline can fail over), this ledger records every costly call the system makes
— LLM chat/embedding calls and tokens, plus each provider request — so the
Settings page can show "how much of each platform did we actually use".

State is persisted to ``~/.synergyscout/usage.json`` and survives restarts.
Counters are bucketed by UTC day and month and reset automatically when the
bucket rolls over.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

STATE_DIR = Path.home() / ".synergyscout"
USAGE_STATE_FILE = STATE_DIR / "usage.json"


@dataclass
class UsageCounter:
    day: str = ""  # YYYY-MM-DD bucket currently being accumulated
    month: str = ""  # YYYY-MM bucket currently being accumulated
    day_calls: int = 0
    day_tokens: int = 0
    month_calls: int = 0
    month_tokens: int = 0


class UsageStore:
    """Persists per-platform usage counters to disk."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or USAGE_STATE_FILE
        self.counters: dict[str, UsageCounter] = {}
        self._load()

    def _load(self) -> None:
        try:
            if not self.path.exists():
                return
            raw = json.loads(self.path.read_text())
            for name, val in raw.items():
                self.counters[name] = UsageCounter(**val)
        except (json.JSONDecodeError, TypeError, KeyError) as exc:
            logger.warning("could not load usage ledger (%s) — starting fresh", exc)

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.counters, indent=2, default=asdict))
        except OSError as exc:  # pragma: no cover - filesystem dependent
            logger.warning("could not save usage ledger: %s", exc)

    def _counter(self, name: str) -> UsageCounter:
        now = time.gmtime()
        today = time.strftime("%Y-%m-%d", now)
        month = time.strftime("%Y-%m", now)
        c = self.counters.setdefault(name, UsageCounter())
        if c.day != today:
            c.day = today
            c.day_calls = 0
            c.day_tokens = 0
        if c.month != month:
            c.month = month
            c.month_calls = 0
            c.month_tokens = 0
        return c

    def record(self, name: str, *, tokens: int = 0) -> None:
        """Record one call (optionally with token cost) against a platform."""
        c = self._counter(name)
        c.day_calls += 1
        c.month_calls += 1
        c.day_tokens += tokens
        c.month_tokens += tokens
        self._save()

    def summary(self) -> dict[str, Any]:
        """Per-platform usage for the current day and month, plus totals."""
        now = time.gmtime()
        today = time.strftime("%Y-%m-%d", now)
        month = time.strftime("%Y-%m", now)
        items: list[dict[str, Any]] = []
        for name, c in sorted(self.counters.items()):
            if c.day != today:
                day_calls = day_tokens = 0
            else:
                day_calls, day_tokens = c.day_calls, c.day_tokens
            if c.month != month:
                month_calls = month_tokens = 0
            else:
                month_calls, month_tokens = c.month_calls, c.month_tokens
            if day_calls or month_calls:
                items.append(
                    {
                        "name": name,
                        "day_calls": day_calls,
                        "day_tokens": day_tokens,
                        "month_calls": month_calls,
                        "month_tokens": month_tokens,
                    }
                )
        return {
            "today": today,
            "month": month,
            "items": items,
        }


_store = UsageStore()


def record_usage(name: str, *, tokens: int = 0) -> None:
    _store.record(name, tokens=tokens)


def usage_summary() -> dict[str, Any]:
    return _store.summary()
