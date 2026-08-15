"""add candidate_profiles.dedupe_key, canonicalise existing profile URLs

Revision ID: 0007
Revises: 0006
Create Date: 2026-08-14 00:00:00

Two problems this closes, both of which corrupt data rather than merely waste
money (see docs/BUILD_PLAN.md 0.4 and B5).

Candidates arriving without a LinkedIn URL were matched on
``full_name == X AND github_url IS NULL``, so two different people with the same
name merged into a single row. ``dedupe_key`` gives the upsert something actually
unique to match on, with a real unique constraint behind it so a race cannot
produce two rows for one person either.

Existing ``linkedin_url`` / ``github_url`` values were stored in whatever shape
the search engine returned them — trailing slashes, ``www.``, and
``?originalSubdomain=in`` query strings all appear. Those are canonicalised here
so the backfilled keys collide correctly with keys computed by new code.

The backfill deliberately assigns a key only where a LinkedIn slug or GitHub
username exists. Rows with neither keep ``NULL``, which is correct: the unique
constraint ignores NULLs in PostgreSQL, so those rows stay separate instead of
being merged on a guess. Where the canonicalisation reveals two rows that were
always the same person, the older row (by ``created_at``) keeps the key and the
newer duplicates are left NULL rather than deleted — deleting would take their
contacts and job links with them, and the user can merge them from the UI.

The UNIQUE constraint on ``linkedin_url`` is dropped as part of this. It only ever
looked like an identity constraint: two shapes of one profile URL both satisfied
it, and after canonicalisation they collide. ``dedupe_key`` replaces it.
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "candidate_profiles",
        sa.Column("dedupe_key", sa.String(length=255), nullable=True),
    )

    # `linkedin_url` carried a UNIQUE constraint from 0001, and it has to go before
    # the canonicalisation below runs. That uniqueness was never real: the same
    # profile stored as ".../in/jane-doe" and ".../in/jane-doe/?originalSubdomain=in"
    # satisfied it happily. Canonicalising collapses those onto one string, so the
    # constraint would fire on exactly the historical duplicates this migration
    # exists to identify. `dedupe_key` is the identity constraint from here on; the
    # plain index on the column stays for lookups. Named form is what PostgreSQL
    # auto-generates for an unnamed UniqueConstraint, and IF EXISTS covers databases
    # created by `create_all` where the name may differ.
    op.execute(
        "ALTER TABLE candidate_profiles "
        "DROP CONSTRAINT IF EXISTS candidate_profiles_linkedin_url_key"
    )

    # Canonicalise the stored URLs first: strip the query string, the trailing
    # slash and the "www." prefix, and lowercase the host+path. Done in SQL so the
    # migration does not need the application code importable.
    op.execute(
        """
        UPDATE candidate_profiles
        SET linkedin_url = regexp_replace(
                lower(split_part(split_part(linkedin_url, '?', 1), '#', 1)),
                '^(https?://)?(www\\.)?', 'https://'
            )
        WHERE linkedin_url IS NOT NULL
        """
    )
    op.execute(
        "UPDATE candidate_profiles SET linkedin_url = rtrim(linkedin_url, '/') "
        "WHERE linkedin_url IS NOT NULL"
    )
    op.execute(
        """
        UPDATE candidate_profiles
        SET github_url = regexp_replace(
                lower(split_part(split_part(github_url, '?', 1), '#', 1)),
                '^(https?://)?(www\\.)?', 'https://'
            )
        WHERE github_url IS NOT NULL
        """
    )
    op.execute(
        "UPDATE candidate_profiles SET github_url = rtrim(github_url, '/') "
        "WHERE github_url IS NOT NULL"
    )

    # Backfill: LinkedIn slug wins over GitHub username, matching
    # app.core.urls.dedupe_key. `DISTINCT ON` keeps the oldest row per key so the
    # unique index below can be created without a conflict.
    op.execute(
        """
        WITH keyed AS (
            SELECT id,
                   created_at,
                   CASE
                       WHEN linkedin_url ~ 'linkedin\\.com/in/[^/]+'
                           THEN 'li:' || substring(linkedin_url from 'linkedin\\.com/in/([^/]+)')
                       WHEN github_url ~ 'github\\.com/[A-Za-z0-9-]+$'
                           THEN 'gh:' || substring(github_url from 'github\\.com/([A-Za-z0-9-]+)$')
                   END AS key
            FROM candidate_profiles
        ),
        winners AS (
            SELECT DISTINCT ON (key) id, key
            FROM keyed
            WHERE key IS NOT NULL
            ORDER BY key, created_at ASC, id ASC
        )
        UPDATE candidate_profiles p
        SET dedupe_key = w.key
        FROM winners w
        WHERE p.id = w.id
        """
    )

    op.create_index(
        "ix_candidate_profiles_dedupe_key",
        "candidate_profiles",
        ["dedupe_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_candidate_profiles_dedupe_key", table_name="candidate_profiles")
    op.drop_column("candidate_profiles", "dedupe_key")
    # The UNIQUE constraint on `linkedin_url` is not restored. Canonicalisation is
    # not reversible — the original strings are gone — so rows that were distinct
    # before this migration may now share a URL, and re-adding the constraint would
    # fail on exactly the databases that needed the fix. A downgrade is for backing
    # out a bad deploy, and it should not be the thing that raises.
