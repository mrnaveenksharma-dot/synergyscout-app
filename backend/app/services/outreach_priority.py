"""Outreach priority: how receptive a candidate is likely to be *right now*.

This answers the recruiter's real question — "who do I contact next?" — with a
single 0-100 number, a plain-language tier, and the one reason that drove it.

It is modelled on the signals LinkedIn Recruiter's paid "Spotlights" proved
work, renamed in plain English:

  - "Open to work"    — the explicit on-profile banner (strongest signal).
  - "Due for a move"  — at the current role about as long as they usually stay
                        before switching (the user's 2-year instinct, measured
                        against the person's *own* pattern rather than a flat
                        cutoff).
  - "Just changed"    — started the current role recently (~6 months), the
                        strongest career-moment signal LinkedIn surfaces.
  - "Likely to reply" — well-networked people (connections/followers) respond
                        more often.
  - "Employment gap"  — a recent gap can mean they are looking (small nudge).

We only ever *read* signals that are explicitly present. Availability is never
inferred from a gap alone — that would misread someone on sabbatical as job
hunting. The score degrades gracefully: a profile with only a headline and no
dated history still returns a valid (low-confidence) neutral score.
"""

from __future__ import annotations

import re
from typing import Any

# Tier thresholds (score >= cut -> tier). Ordered high to low.
_TIERS: list[tuple[int, str, str]] = [
    (80, "reach_now", "Reach out now"),
    (55, "good_time", "Good time to reach"),
    (30, "warm", "Warm"),
    (0, "long_shot", "Long shot"),
]

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

# "1y 9m", "2 months", "6 years" — the parenthetical LinkedIn appends to a range.
_DUR_RE = re.compile(
    r"(?:(\d+)\s*(?:y|yr|yrs|year|years))?\s*(?:(\d+)\s*(?:m|mo|mos|month|months))?",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")


def _months_from_paren(period: str) -> float | None:
    """Read a duration LinkedIn already computed, e.g. '(1y 9m)' -> 21.0."""
    m = re.search(r"\(([^)]*)\)", period)
    if not m:
        return None
    dm = _DUR_RE.match(m.group(1).strip())
    if not dm or (dm.group(1) is None and dm.group(2) is None):
        return None
    years = int(dm.group(1) or 0)
    months = int(dm.group(2) or 0)
    total = years * 12 + months
    return float(total) if total > 0 else None


def _months_from_years_range(period: str) -> float | None:
    """Fallback: '2009 - 2015' -> 72 months (year-only ranges)."""
    years = [int(y) for y in re.findall(r"(?:19|20)\d{2}", period)]
    if len(years) >= 2 and years[1] >= years[0]:
        return float((years[1] - years[0]) * 12)
    return None


def role_tenure_months(period: str | None) -> float | None:
    """Best-effort months-in-role from a scraped period string.

    Prefers the parenthetical LinkedIn already computed ('(1y 9m)'), then falls
    back to a year-only range. Returns None when nothing datelike is present.
    """
    if not period:
        return None
    return _months_from_paren(period) or _months_from_years_range(period)


def _is_current(role: dict[str, Any]) -> bool:
    if role.get("is_current"):
        return True
    return "present" in str(role.get("period", "")).lower()


def _typical_stay_months(experience: list[dict[str, Any]]) -> float | None:
    """Median months-per-role across *past* (completed) roles.

    This is the person's own job-change cadence. We compare current tenure to
    it, so "due for a move" means "at this job about as long as they usually
    stay" — not a flat two-year rule that misreads a 15-year lifer as ripe.
    """
    durations = [
        m
        for role in experience
        if not _is_current(role)
        for m in [role_tenure_months(role.get("period"))]
        if m is not None and m > 0
    ]
    if not durations:
        return None
    durations.sort()
    n = len(durations)
    mid = n // 2
    return durations[mid] if n % 2 else (durations[mid - 1] + durations[mid]) / 2


def _started_recently(period: str | None, *, months: int = 6) -> bool:
    """True when a role's tenure is short enough to be a recent change."""
    t = role_tenure_months(period)
    return t is not None and t <= months


def compute_outreach_priority(profile: dict[str, Any] | None) -> dict[str, Any]:
    """Score how receptive a candidate is likely to be, 0-100.

    ``profile`` is the structured LinkedIn/parsed profile (the shape
    ``parse_linkedin_markdown`` returns). Returns a dict:

        {score, tier, tier_label, reason, signals, confidence}

    Safe on partial or empty input — an empty profile yields a neutral warm
    score with low confidence, never an error.
    """
    p = profile or {}
    experience: list[dict[str, Any]] = p.get("experience") or []
    current = next((r for r in experience if _is_current(r)), None)
    if current is None and experience:
        current = experience[0]

    signals: list[dict[str, Any]] = []
    score = 40.0  # neutral "warm" baseline before any signal moves it

    # 1. Open to work — the explicit banner. Strongest single signal.
    open_to_work = bool(p.get("open_to_work"))
    if open_to_work:
        score += 40
        signals.append({"key": "open_to_work", "label": "Open to work", "weight": 40})

    # Current-role tenure drives both "due for a move" and "just changed".
    cur_tenure = role_tenure_months(current.get("period")) if current else None
    typical = _typical_stay_months(experience)

    # 2. Due for a move — at the current role about as long as they usually stay.
    #    Falls back to the user's 2-year instinct when we have no personal
    #    pattern to compare against.
    if cur_tenure is not None:
        threshold = typical if typical and typical > 0 else 24.0
        if cur_tenure >= threshold:
            yrs = cur_tenure / 12
            score += 22
            signals.append(
                {
                    "key": "due_for_move",
                    "label": f"Due for a move ({yrs:.1f} yrs in role)",
                    "weight": 22,
                }
            )
        # 3. Just changed roles — a fresh start/promotion, ~last 6 months.
        elif _started_recently(current.get("period")):
            score += 18
            signals.append(
                {
                    "key": "just_changed",
                    "label": "Just changed roles",
                    "weight": 18,
                }
            )

    # 4. Likely to reply — well-networked people respond more often.
    connections = int(p.get("connections") or 0)
    followers = int(p.get("followers") or 0)
    if connections >= 500 or followers >= 500:
        score += 8
        signals.append({"key": "likely_reply", "label": "Likely to reply", "weight": 8})

    # 5. Employment gap — a recent gap can mean they are looking (small nudge).
    if _has_recent_gap(experience):
        score += 6
        signals.append({"key": "gap", "label": "Recent employment gap", "weight": 6})

    score = max(0.0, min(100.0, score))
    tier, tier_label = _tier_for(score)

    # The headline reason is the highest-weight signal that fired.
    reason = signals[0]["label"] if signals else "No standout signals yet"

    # Confidence reflects how much dated history we could actually read.
    confidence = "high" if cur_tenure is not None else "low"

    return {
        "score": round(score),
        "tier": tier,
        "tier_label": tier_label,
        "reason": reason,
        "signals": [s["label"] for s in signals],
        "confidence": confidence,
    }


def _has_recent_gap(experience: list[dict[str, Any]]) -> bool:
    """True when the two most recent dated roles don't overlap/adjoin in time.

    Conservative: only fires when both roles carry parseable end/start years and
    the newer role began more than a year after the older one ended.
    """
    dated = [r for r in experience if _YEAR_RE.search(str(r.get("period", "")))]
    if len(dated) < 2:
        return False
    newer, older = dated[0], dated[1]
    new_start = _start_year(newer.get("period"))
    old_end = _end_year(older.get("period"))
    if new_start is None or old_end is None:
        return False
    return new_start - old_end >= 2


def _start_year(period: str | None) -> int | None:
    ys = re.findall(r"(?:19|20)\d{2}", period or "")
    return int(ys[0]) if ys else None


def _end_year(period: str | None) -> int | None:
    if not period:
        return None
    if "present" in period.lower():
        return None
    ys = re.findall(r"(?:19|20)\d{2}", period)
    return int(ys[-1]) if ys else None


def _tier_for(score: float) -> tuple[str, str]:
    for cut, tier, label in _TIERS:
        if score >= cut:
            return tier, label
    return "long_shot", "Long shot"
