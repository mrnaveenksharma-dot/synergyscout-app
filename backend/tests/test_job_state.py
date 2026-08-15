"""A dead sourcing run must not be able to lock the job forever.

This is the one button the product hangs off. Before this, a pipeline whose
process was killed left the job saying `SOURCING` with nobody working on it, and
`POST /run` answered every retry with 409 — the job was unrecoverable from the
UI. And a failure that came *from the database* could not even be recorded,
because the handler committed on an already-poisoned session, so the commit threw
too and the job never reached FAILED at all.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import JobDescription
from app.services import job_state
from app.services.pipeline import Pipeline


def _job(status: str = "SOURCING", **kw) -> JobDescription:
    return JobDescription(
        title="Backend Engineer",
        raw_text="Python, FastAPI, Postgres",
        status=status,
        **kw,
    )


# --- staleness, pure ---------------------------------------------------------


def test_a_fresh_heartbeat_means_running():
    job = _job(heartbeat_at=job_state.utcnow())
    assert job_state.is_running(job)
    assert not job_state.is_stale(job)


def test_a_quiet_heartbeat_means_dead():
    job = _job(heartbeat_at=job_state.utcnow() - job_state.STALE_AFTER - timedelta(seconds=1))
    assert job_state.is_stale(job)
    assert not job_state.is_running(job)


def test_a_slow_but_living_run_is_not_reaped():
    """The threshold has to clear the slowest legitimate gap between heartbeats.

    One candidate's fetch-and-enrich cycle is several external calls at 25s each.
    Declaring that dead would let a second pipeline start writing to the same job.
    """
    job = _job(heartbeat_at=job_state.utcnow() - timedelta(minutes=4))
    assert not job_state.is_stale(job)


def test_no_heartbeat_on_a_running_job_is_stale():
    """Covers rows predating migration 0008, and a run that died before its first
    heartbeat. Both are genuinely dead and must not be unstartable."""
    assert job_state.is_stale(_job(heartbeat_at=None))


def test_a_naive_heartbeat_does_not_raise():
    """Mixing naive and aware datetimes raises at runtime, not at import.

    A driver or an older row can hand back a naive value, and this comparison is
    on the path of the Run button — it must degrade, not 500.
    """
    naive = job_state.utcnow().replace(tzinfo=None)
    assert job_state.is_stale(_job(heartbeat_at=naive)) is False


def test_finished_jobs_are_never_stale():
    """Staleness is only meaningful for a job claiming to be in progress."""
    for status in ("COMPLETE", "FAILED", "DRAFT"):
        job = _job(status, heartbeat_at=None)
        assert not job_state.is_stale(job), status
        assert not job_state.is_running(job), status


# --- the reaper, against the database ---------------------------------------


async def test_reaper_fails_abandoned_runs_and_leaves_live_ones(db_session):
    """The dashboard, runs list and job page all read `status`.

    Until something rewrites it they report work that stopped hours ago.
    """
    dead = _job(heartbeat_at=job_state.utcnow() - timedelta(hours=2))
    live = _job(heartbeat_at=job_state.utcnow())
    done = _job("COMPLETE", heartbeat_at=None)
    orphan = _job("QUEUED", heartbeat_at=None)
    db_session.add_all([dead, live, done, orphan])
    await db_session.flush()

    reaped = await job_state.reap_stale_jobs(db_session)

    assert set(reaped) == {dead.id, orphan.id}
    assert dead.status == "FAILED"
    assert orphan.status == "FAILED"
    assert live.status == "SOURCING", "a running job must survive the sweep"
    assert done.status == "COMPLETE"
    # The message is user-facing and has to say what to do about it.
    assert "Run again" in (dead.error_message or "")
    assert dead.heartbeat_at is None


async def test_reaper_is_a_no_op_when_nothing_is_stuck(db_session):
    db_session.add(_job("COMPLETE"))
    await db_session.flush()
    assert await job_state.reap_stale_jobs(db_session) == []


# --- failure recording ------------------------------------------------------


async def test_failure_is_recorded_even_when_the_error_came_from_the_database(db_session):
    """The regression this whole path exists for.

    The old handler set the fields and committed on the same session. If the
    original error came from the database, that session is already in a failed
    transaction — every further statement raises, so the commit raised too, the
    exception escaped, and the job sat in SOURCING forever, answered by 409 on
    every retry. The failure most worth reporting was the only one that could not
    be reported.

    Here the transaction is poisoned by a real Postgres error before
    `_record_failure` runs, exactly as it would be in production.
    """
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    job = _job(heartbeat_at=job_state.utcnow())
    db_session.add(job)
    # Committed first, mirroring production: `_set_progress` commits at 5% and 15%,
    # so by the time any later step can fail the job row is already durable. This
    # also matters because the rollback below discards uncommitted work — which is
    # the intended behaviour for a half-written candidate, but would take the job
    # row with it if the row were still pending.
    await db_session.commit()
    job_id = job.id

    with pytest.raises(DBAPIError):
        await db_session.execute(text("SELECT 1 / 0"))

    pipeline = Pipeline(db_session)
    await pipeline._record_failure(job_id, RuntimeError("could not connect to Postgres"))

    refreshed = await db_session.get(JobDescription, job_id)
    assert refreshed is not None
    assert refreshed.status == "FAILED", "a DB-sourced failure must still reach FAILED"
    assert refreshed.error_message == "could not connect to Postgres"
    assert refreshed.heartbeat_at is None
    # And because it is no longer stuck in a running state, the Run button works.
    assert not job_state.is_running(refreshed)


async def test_record_failure_writes_failed_state(db_session):
    job = _job(heartbeat_at=job_state.utcnow())
    db_session.add(job)
    # Committed, not just flushed: `_record_failure` rolls back first, which is the
    # point of it — a half-written candidate should not survive the failure. In
    # production the job row is already durable by then, because `_set_progress`
    # commits at 5%.
    await db_session.commit()

    pipeline = Pipeline(db_session)
    await pipeline._record_failure(job.id, RuntimeError("Serper returned 429"))

    refreshed = await db_session.get(JobDescription, job.id)
    assert refreshed is not None
    assert refreshed.status == "FAILED"
    assert refreshed.error_message == "Serper returned 429"
    # Cleared so a stale heartbeat never masks a real failure as "still running".
    assert refreshed.heartbeat_at is None


async def test_record_failure_discards_a_half_written_candidate(db_session):
    """The rollback is not just about unpoisoning the session.

    A pipeline that dies mid-candidate has typically written a profile row, maybe a
    contact, maybe a job link — and not the rest. Committing that state (which the
    old handler did) leaves a candidate in the pool with no contact and no score.
    Rolling back first drops the partial work and keeps only the failure.
    """
    from app.models import CandidateProfile

    job = _job(heartbeat_at=job_state.utcnow())
    db_session.add(job)
    await db_session.commit()

    db_session.add(CandidateProfile(full_name="Half Written", dedupe_key="li:half-written"))
    await db_session.flush()

    pipeline = Pipeline(db_session)
    await pipeline._record_failure(job.id, RuntimeError("Exa timed out"))

    survivors = (await db_session.execute(select(CandidateProfile))).scalars().all()
    assert survivors == []
    refreshed = await db_session.get(JobDescription, job.id)
    assert refreshed is not None and refreshed.status == "FAILED"


async def test_record_failure_survives_a_poisoned_session(db_session, monkeypatch):
    """When even the rollback path cannot write, fall back to a fresh session.

    Simulated by making the first attempt raise; the point is that the method
    does not propagate — the caller is already handling an exception, and a
    second one there would lose the original.
    """
    job = _job(heartbeat_at=job_state.utcnow())
    db_session.add(job)
    await db_session.flush()

    async def boom() -> None:
        raise RuntimeError("connection is closed")

    monkeypatch.setattr(db_session, "rollback", boom)
    pipeline = Pipeline(db_session)
    # Must not raise, even though both the primary path and (in this test
    # environment) the fresh-session fallback fail.
    await pipeline._record_failure(job.id, RuntimeError("original failure"))


async def test_record_failure_on_a_missing_job_is_silent(db_session):
    """A job deleted mid-run is not an error worth raising from a handler."""
    pipeline = Pipeline(db_session)
    await pipeline._record_failure("does-not-exist", RuntimeError("boom"))


async def test_empty_error_message_falls_back_to_the_exception_type(db_session):
    """`str(exc)` is empty for plenty of exceptions, and "FAILED" with no reason
    is the least useful thing the UI can show."""
    job = _job(heartbeat_at=job_state.utcnow())
    db_session.add(job)
    await db_session.commit()

    pipeline = Pipeline(db_session)
    await pipeline._record_failure(job.id, TimeoutError())

    refreshed = await db_session.get(JobDescription, job.id)
    assert refreshed is not None
    assert refreshed.error_message == "TimeoutError"


# --- services must not commit sessions they do not own -----------------------


async def test_ensure_default_cards_does_not_commit(db_session):
    """`classify_profile` calls this from inside the pipeline, per candidate.

    Committing here ended the orchestrator's transaction from the middle of a
    service: every partial write for the current candidate became permanent at an
    arbitrary point, so a failure a moment later could no longer be rolled back —
    which is exactly what `_record_failure` depends on.
    """
    from app.models import CandidateProfile
    from app.services import talent_pool

    db_session.add(CandidateProfile(full_name="Rolled Back", dedupe_key="li:rolled-back"))
    await db_session.flush()

    cards = await talent_pool.ensure_default_cards(db_session)
    assert cards, "the default card set must still be created"

    # The marker is still pending, i.e. the transaction is intact. Had
    # ensure_default_cards committed, this rollback would not reach it.
    await db_session.rollback()
    survivors = (await db_session.execute(select(CandidateProfile))).scalars().all()
    assert survivors == []


async def test_classify_profile_leaves_the_transaction_open(db_session):
    """The same guarantee through the path the pipeline actually takes."""
    from app.models import CandidateProfile
    from app.services import talent_pool

    profile = CandidateProfile(
        full_name="Priya Nair",
        dedupe_key="li:priya-nair",
        raw_bio="Machine learning engineer working on PyTorch and LLM fine-tuning.",
    )
    db_session.add(profile)
    await db_session.flush()

    await talent_pool.classify_profile(db_session, profile)

    await db_session.rollback()
    survivors = (await db_session.execute(select(CandidateProfile))).scalars().all()
    assert survivors == []


# --- the trigger endpoint ----------------------------------------------------
#
# Driven as plain functions rather than over HTTP: the interesting logic is the
# 409 decision, and the auth suite already covers the routing and the wiring.


async def test_a_live_run_is_still_refused(db_session):
    """Double-clicking Run must not start two pipelines against one job."""
    from fastapi import BackgroundTasks, HTTPException

    from app.api.v1.endpoints.sourcing import trigger_sourcing

    job = _job(heartbeat_at=job_state.utcnow())
    db_session.add(job)
    await db_session.commit()

    with pytest.raises(HTTPException) as err:
        await trigger_sourcing(job.id, BackgroundTasks(), db_session)
    assert err.value.status_code == 409


async def test_a_stuck_run_can_be_restarted(db_session):
    """The bug this task exists for.

    Before the heartbeat there was no way to tell a dead run from a slow one, so
    this returned 409 forever and the job could only be rescued by editing the
    database by hand.
    """
    from fastapi import BackgroundTasks

    from app.api.v1.endpoints.sourcing import trigger_sourcing

    job = _job(heartbeat_at=job_state.utcnow() - timedelta(hours=3), progress=42)
    job.error_message = "something from last time"
    db_session.add(job)
    await db_session.commit()

    tasks = BackgroundTasks()
    out = await trigger_sourcing(job.id, tasks, db_session)

    assert out["status"] == "QUEUED"
    assert out["progress"] == 0
    assert len(tasks.tasks) == 1, "the pipeline must actually be scheduled"

    refreshed = await db_session.get(JobDescription, job.id)
    assert refreshed is not None
    assert refreshed.error_message is None, "a restart starts clean"
    # Stamped immediately, not left NULL: between this commit and the pipeline's
    # first heartbeat the run is alive but silent, and NULL reads as stale — which
    # would let a second click through.
    assert refreshed.heartbeat_at is not None
    assert job_state.is_running(refreshed)


async def test_status_reports_stalled_so_the_ui_can_say_so(db_session):
    """Otherwise the frontend shows a progress bar that never moves, with nothing
    telling the user that pressing Run again is the fix."""
    from app.api.v1.endpoints.sourcing import sourcing_status

    stuck = _job(heartbeat_at=job_state.utcnow() - timedelta(hours=1), progress=60)
    live = _job(heartbeat_at=job_state.utcnow(), progress=60)
    db_session.add_all([stuck, live])
    await db_session.commit()

    assert (await sourcing_status(stuck.id, db_session))["stalled"] is True
    assert (await sourcing_status(live.id, db_session))["stalled"] is False


async def test_a_finished_job_can_always_be_re_run(db_session):
    from fastapi import BackgroundTasks

    from app.api.v1.endpoints.sourcing import trigger_sourcing

    for status in ("COMPLETE", "FAILED", "DRAFT"):
        job = _job(status)
        db_session.add(job)
        await db_session.commit()
        out = await trigger_sourcing(job.id, BackgroundTasks(), db_session)
        assert out["status"] == "QUEUED", status
