"""Run bookkeeping: the seen-URL ledger and per-run records (4.10a).

A second run of the same job should be cheap and honest. These tests pin the
two mechanisms that make it so:

* ``filter_unseen`` drops a URL a previous run already saw for this job (so a
  re-run pays one index lookup instead of a fetch + summary + embedding), keeps
  genuinely new ones, and writes a ledger row for each new one.
* ``start_run`` / ``finalize_run`` open and close one ``SourcingRun`` row, with
  ``finalize_run`` distinguishing a full run (``COMPLETE``) from one that came
  up short (``COMPLETE_UNDER_TARGET``).
* ``fail_active_runs`` closes a run left spinning in ``RUNNING`` — the reaper's
  hook for a process that died mid-run.

Database-backed, because the assertion is which rows exist and what state they
are in.
"""

import pytest
from sqlalchemy import select

from app.models import (
    CandidateProfile,
    JobCandidate,
    JobDescription,
    SourcingRun,
    SourcingSeenUrl,
)
from app.services import run_records

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def job(db_session) -> JobDescription:
    job = JobDescription(
        title="Backend Engineer",
        raw_text="We need a backend engineer.",
        status="SOURCING",
    )
    db_session.add(job)
    await db_session.flush()
    return job


async def _attach_candidate(db_session, job, name: str, key: str) -> None:
    profile = CandidateProfile(full_name=name, dedupe_key=key)
    db_session.add(profile)
    await db_session.flush()
    db_session.add(
        JobCandidate(job_id=job.id, candidate_id=profile.id, source_channel="XRAY")
    )
    await db_session.flush()


async def test_start_run_opens_a_running_record(db_session, job):
    run = await run_records.start_run(db_session, job.id, trigger="SCHEDULED")

    assert run.id is not None
    assert run.status == "RUNNING"
    assert run.trigger == "SCHEDULED"
    assert run.finished_at is None


async def test_filter_unseen_records_new_urls_and_keeps_them(db_session, job):
    run = await run_records.start_run(db_session, job.id)
    records = [
        {"url": "https://linkedin.com/in/priya", "source": "LINKEDIN"},
        {"url": "https://linkedin.com/in/arjun", "source": "LINKEDIN"},
    ]

    fresh, skipped = await run_records.filter_unseen(
        db_session, job.id, records, run_id=run.id
    )

    assert len(fresh) == 2
    assert skipped == 0
    ledger = (
        await db_session.execute(
            select(SourcingSeenUrl.url).where(SourcingSeenUrl.job_id == job.id)
        )
    ).scalars().all()
    assert len(ledger) == 2


async def test_filter_unseen_skips_a_url_seen_by_a_prior_run(db_session, job):
    # First run sees Priya.
    first = await run_records.start_run(db_session, job.id)
    await run_records.filter_unseen(
        db_session,
        job.id,
        [{"url": "https://linkedin.com/in/priya"}],
        run_id=first.id,
    )

    # Second run rediscovers Priya (in a different URL shape) plus a new person.
    second = await run_records.start_run(db_session, job.id)
    fresh, skipped = await run_records.filter_unseen(
        db_session,
        job.id,
        [
            {"url": "https://www.linkedin.com/in/priya/"},  # same human, messy URL
            {"url": "https://linkedin.com/in/arjun"},
        ],
        run_id=second.id,
    )

    assert skipped == 1
    assert [r["url"] for r in fresh] == ["https://linkedin.com/in/arjun"]
    # Priya is not ledgered twice.
    priya_rows = (
        await db_session.execute(
            select(SourcingSeenUrl).where(
                SourcingSeenUrl.job_id == job.id,
                SourcingSeenUrl.first_seen_run_id == first.id,
            )
        )
    ).scalars().all()
    assert len(priya_rows) == 1


async def test_filter_unseen_keeps_records_with_no_url(db_session, job):
    run = await run_records.start_run(db_session, job.id)
    records = [{"source": "GITHUB"}, {"url": ""}]

    fresh, skipped = await run_records.filter_unseen(
        db_session, job.id, records, run_id=run.id
    )

    assert len(fresh) == 2  # both kept — can't be checked, mustn't be dropped
    assert skipped == 0
    ledger = (
        await db_session.execute(
            select(SourcingSeenUrl).where(SourcingSeenUrl.job_id == job.id)
        )
    ).scalars().all()
    assert ledger == []  # nothing ledgered — no usable URL


async def test_filter_unseen_dedups_within_one_batch(db_session, job):
    run = await run_records.start_run(db_session, job.id)
    records = [
        {"url": "https://linkedin.com/in/priya"},
        {"url": "https://www.linkedin.com/in/priya/"},  # same human, this run
    ]

    fresh, skipped = await run_records.filter_unseen(
        db_session, job.id, records, run_id=run.id
    )

    # Both records are kept for profiling this run, but only one ledger row.
    assert len(fresh) == 2
    assert skipped == 0
    ledger = (
        await db_session.execute(
            select(SourcingSeenUrl).where(SourcingSeenUrl.job_id == job.id)
        )
    ).scalars().all()
    assert len(ledger) == 1


async def test_finalize_run_marks_complete_when_target_met(db_session, job):
    run = await run_records.start_run(db_session, job.id)
    await _attach_candidate(db_session, job, "Priya", "li:priya")
    await _attach_candidate(db_session, job, "Arjun", "li:arjun")

    await run_records.finalize_run(
        db_session,
        run,
        target=2,
        internal_pool_hits=1,
        urls_seen=5,
        queries_issued=3,
    )

    assert run.status == "COMPLETE"
    assert run.new_candidates == 2
    assert run.internal_pool_hits == 1
    assert run.urls_seen == 5
    assert run.queries_issued == 3
    assert run.finished_at is not None


async def test_finalize_run_marks_under_target_when_short(db_session, job):
    run = await run_records.start_run(db_session, job.id)
    await _attach_candidate(db_session, job, "Priya", "li:priya")

    await run_records.finalize_run(db_session, run, target=10)

    assert run.status == "COMPLETE_UNDER_TARGET"
    assert run.new_candidates == 1
    assert run.finished_at is not None


async def test_finalize_run_tolerates_no_run(db_session):
    # A pipeline that never opened a run (e.g. early failure) must not crash here.
    await run_records.finalize_run(db_session, None, target=5)  # no raise


async def test_fail_active_runs_closes_running_rows(db_session, job):
    running = await run_records.start_run(db_session, job.id)
    done = await run_records.start_run(db_session, job.id)
    done.status = "COMPLETE"
    await db_session.flush()

    await run_records.fail_active_runs(db_session, job.id)

    refreshed = (
        await db_session.execute(
            select(SourcingRun).where(SourcingRun.job_id == job.id)
        )
    ).scalars().all()
    by_id = {r.id: r for r in refreshed}
    assert by_id[running.id].status == "FAILED"
    assert by_id[running.id].finished_at is not None
    assert by_id[done.id].status == "COMPLETE"  # untouched
