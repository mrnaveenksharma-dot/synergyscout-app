"""Score candidates on the free data before paying to fetch them (B1 + B2).

Every SERP result already carries a ``title`` and a ``snippet``, and for a
LinkedIn result those two fields contain the name, the headline, and usually the
location. That is most of what decides whether the person is worth a second look
— and it arrives free with the search credit we have already spent.

The pipeline used to ignore both fields completely and go straight to a paid
profile fetch for every URL discovered, then an LLM summary, an embedding and a
contact waterfall for every one of those, and only *then* compute a fit score.
The relevance decision was made after all the money was spent.

This module makes the decision first. Given the discovered records it returns
them re-ordered so the most promising are profiled first, with the weakest and
the ones whose snippet points at the wrong country pushed to the back, and a
count of what it moved. Nothing is thrown away: ordering, not exclusion, is the
mechanism. If the run has capacity left after the good ones, the doubtful ones
still get their chance — which matters because a snippet is a fragment, and E7
already taught us what happens when a fragment is treated as proof.

Two things follow from that:

* Raising ``xray_max_results`` from 10 to 100 (A1) becomes affordable. Serper
  bills per request, not per result, so the same credits return ~10x the URLs —
  but only if the extra volume does not turn into 10x the fetch cost. Ranking
  plus the per-run ceiling (B4) is what keeps that bill flat.
* The location filter stops running after the money is spent (B2). It used to be
  applied to the fetched, normalised profile — one Exa call, one waterfall, one
  summary and one embedding too late.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from app.services.location import countries_in, country_of

logger = logging.getLogger(__name__)

# A snippet is a fragment, so its score is not comparable to a real fit score
# computed over a full profile. It is only ever used to rank records against each
# other and to spot the ones with no overlap at all.
NO_TEXT_SCORE = -1.0


@dataclass
class Shortlist:
    """The discovery list, re-ordered, plus what the ordering was based on.

    ``records`` is every input record — none are dropped here. ``order`` is the
    part that costs or saves money: the pipeline profiles them in this order and
    stops when its per-run ceiling is reached, so anything near the back is what
    the ceiling actually excludes.
    """

    records: list[dict[str, Any]] = field(default_factory=list)
    scored: int = 0
    unscoreable: int = 0
    location_conflicts: int = 0
    no_overlap: int = 0

    def summary(self) -> str:
        return (
            f"{len(self.records)} records: {self.scored} scored on snippet, "
            f"{self.unscoreable} had no snippet to score, "
            f"{self.no_overlap} showed no skill overlap, "
            f"{self.location_conflicts} pointed at another country"
        )


def prescreen_text(record: dict[str, Any]) -> str:
    """The free text a SERP gave us about this person.

    Title and snippet, joined. For a people-provider or GitHub record the
    structured payload plays the same role — those arrive with a headline and a
    bio already attached, so there is no fetch to save and nothing to guess.
    """
    parts: list[str] = [str(record.get("title") or ""), str(record.get("snippet") or "")]

    people = record.get("people_record")
    if isinstance(people, dict):
        parts += [
            str(people.get("full_name") or ""),
            str(people.get("headline") or ""),
            str(people.get("current_company") or ""),
            str(people.get("location") or ""),
            str(people.get("raw_bio") or "")[:600],
        ]

    gh = record.get("github_profile")
    if isinstance(gh, dict):
        parts += [
            str(gh.get("login") or ""),
            str(gh.get("name") or ""),
            str(gh.get("bio") or ""),
            str(gh.get("company") or ""),
            str(gh.get("location") or ""),
        ]

    return " ".join(p for p in parts if p).strip()


def needs_paid_fetch(record: dict[str, Any]) -> bool:
    """True when profiling this record means paying a fetch provider.

    A people-provider record is already structured data and a GitHub record
    costs one cheap REST call, so neither is what the pre-screen is protecting
    against. Nor is a record that already carries ``full_text`` — Exa's
    ``/search`` hands back the page text with the results for the same credit
    (A3), so that profile has already been paid for exactly once. A bare URL from
    a SERP is the expensive case: that one is an Exa ``/contents`` call or a
    browser launch.
    """
    if record.get("people_record") or record.get("github_profile"):
        return False
    text = record.get("full_text")
    return not (isinstance(text, str) and text.strip())


def prescreen_score(parsed_skills: dict[str, list[str]], text: str) -> float:
    """Rough skill overlap over the free text, 0-100, or ``NO_TEXT_SCORE``.

    Deliberately the same keyword-overlap shape as the real fit score, so the
    ranking here and the ranking after enrichment do not disagree about what
    "promising" means. It is not the same *number* — a snippet mentions three of
    a candidate's skills where their profile lists twelve — which is why it is
    only ever used for ordering and never stored on the row.
    """
    if not text.strip():
        return NO_TEXT_SCORE
    all_skills = [s for group in (parsed_skills or {}).values() for s in group]
    if not all_skills:
        return 50.0
    lower = text.lower()
    hits = sum(1 for skill in all_skills if skill.lower() in lower)
    return round((hits / len(all_skills)) * 100.0, 1)


def location_conflict(text: str, constraint: str | None) -> bool:
    """True when the free text points at a country other than the required one.

    Conservative on purpose, and the reason it demotes rather than drops. Two
    conditions both have to hold: some country is identifiable in the text, and
    the required country is nowhere in it. A LinkedIn snippet for someone based
    in India nearly always says "India" or names an Indian city, so its absence
    alongside a clear "Seattle, Washington" is real evidence. But a snippet is a
    fragment — a Bangalore engineer's headline can mention a US employer and
    nothing else — so this signal orders the queue instead of emptying it.
    """
    if not constraint or not text.strip():
        return False
    required = country_of(constraint)
    if not required:
        return False
    found = countries_in(text)
    if not found:
        return False
    return required not in found


def shortlist(
    records: list[dict[str, Any]],
    parsed_skills: dict[str, list[str]],
    constraint: str | None,
    *,
    min_score: float = 0.0,
    location_filter: bool = True,
) -> Shortlist:
    """Re-order ``records`` so the money is spent on the best of them first.

    Sort key, in order: records that need no paid fetch stay at the front (they
    are nearly free and already carry structured data); then no location
    conflict before a conflict; then descending snippet score; then original
    discovery order, so the ranking is stable and reproducible for a given
    search.

    ``min_score`` demotes records whose snippet shows no meaningful overlap with
    the JD at all. It does not drop them either — a snippet can be a truncated
    "... 500+ connections" string with no skills in it at all, and that is a fact
    about the snippet, not about the person.
    """
    out = Shortlist()
    ranked: list[tuple[bool, bool, bool, float, int, dict[str, Any]]] = []

    for idx, record in enumerate(records):
        text = prescreen_text(record)
        paid = needs_paid_fetch(record)
        score = prescreen_score(parsed_skills, text)

        if score == NO_TEXT_SCORE:
            out.unscoreable += 1
        else:
            out.scored += 1

        conflict = location_filter and paid and location_conflict(text, constraint)
        if conflict:
            out.location_conflicts += 1

        weak = score != NO_TEXT_SCORE and score < min_score
        if weak:
            out.no_overlap += 1

        record["prescreen_score"] = None if score == NO_TEXT_SCORE else score
        record["prescreen_location_conflict"] = conflict
        # Sort ascending on the booleans (False first) and descending on score,
        # which is why the score is negated rather than reverse-sorted: reversing
        # the whole key would also reverse the tie-break on discovery order.
        ranked.append((paid, conflict, weak, -score, idx, record))

    ranked.sort(key=lambda r: r[:5])
    out.records = [r[5] for r in ranked]
    return out
