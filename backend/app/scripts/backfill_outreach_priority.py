"""One-time backfill: score existing candidates for outreach priority.

New candidates get an ``outreach_priority`` computed during profiling. This
script does the same for people already in the database, so the "who to reach
out to next" badge appears on the whole roster, not just future runs.

For each candidate it:
  1. reads the parsed profile stored at ``raw_data['linkedin_profile']``;
  2. re-detects the explicit "open to work" banner from ``raw_bio`` (older
     rows were parsed before that flag existed, so it is missing from the
     stored profile);
  3. computes the priority and writes it back into ``raw_data`` — a dict-copy
     reassignment, because SQLAlchemy does not track in-place JSONB mutation.

Idempotent: safe to run repeatedly. Pass ``--force`` to recompute rows that
already carry a score (e.g. after tuning the weights); by default those are
skipped so a re-run only fills the gaps.

Run from the backend directory with the app venv:

    .venv/bin/python -m app.scripts.backfill_outreach_priority          # fill gaps
    .venv/bin/python -m app.scripts.backfill_outreach_priority --force  # recompute all
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.candidate import CandidateProfile
from app.services.linkedin_profile import _detect_open_to_work
from app.services.outreach_priority import compute_outreach_priority

logger = logging.getLogger("backfill.outreach_priority")


async def _run(force: bool) -> tuple[int, int]:
    """Score every candidate. Returns (scored, skipped)."""
    scored = 0
    skipped = 0
    async with SessionLocal() as session:
        result = await session.execute(select(CandidateProfile))
        candidates = result.scalars().all()
        logger.info("found %d candidates", len(candidates))

        for profile in candidates:
            raw = dict(profile.raw_data or {})
            if raw.get("outreach_priority") and not force:
                skipped += 1
                continue

            li_profile = dict(raw.get("linkedin_profile") or {})
            # Older rows were parsed before the flag existed; re-detect from the
            # stored bio so long-standing candidates aren't wrongly scored as
            # "not open to work" purely because the parse predates the feature.
            if "open_to_work" not in li_profile:
                li_profile["open_to_work"] = _detect_open_to_work(profile.raw_bio or "")
                # Persist the detected flag back onto the stored profile too, so
                # the score and the profile agree (a later open-to-work badge
                # reads the flag, not just the score's reason line).
                raw["linkedin_profile"] = li_profile

            raw["outreach_priority"] = compute_outreach_priority(li_profile)
            profile.raw_data = raw  # reassign — JSONB mutations aren't tracked
            scored += 1

        await session.commit()
    return scored, skipped


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="recompute candidates that already have a score",
    )
    args = parser.parse_args()

    scored, skipped = asyncio.run(_run(args.force))
    logger.info("done — scored %d, skipped %d (already scored)", scored, skipped)


if __name__ == "__main__":
    main()
