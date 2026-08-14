"""Smoke tests for the database fixtures themselves.

If these fail, every other database-backed test is untrustworthy.
"""

from sqlalchemy import select, text

from app.models import CandidateProfile


async def test_vector_extension_is_installed(db_session):
    installed = await db_session.scalar(
        text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
    )
    assert installed == 1


async def test_schema_has_a_real_vector_column(db_session):
    udt = await db_session.scalar(
        text(
            "SELECT udt_name FROM information_schema.columns "
            "WHERE table_name = 'candidate_profiles' AND column_name = 'embedding'"
        )
    )
    assert udt == "vector"


async def test_writes_roll_back_between_tests(db_session):
    """Guards the fixture's isolation contract.

    Together with the test below, this proves a row written here is not visible
    to the next test — otherwise tests would pass or fail depending on order.
    """
    db_session.add(CandidateProfile(full_name="Fixture Leak Canary"))
    await db_session.flush()
    found = await db_session.scalars(
        select(CandidateProfile).where(CandidateProfile.full_name == "Fixture Leak Canary")
    )
    assert found.all()


async def test_previous_tests_writes_are_gone(db_session):
    found = await db_session.scalars(
        select(CandidateProfile).where(CandidateProfile.full_name == "Fixture Leak Canary")
    )
    assert found.all() == []
