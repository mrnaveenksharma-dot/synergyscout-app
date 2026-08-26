"""How discovery spends its provider calls (A4 + A5).

Two habits are pinned here, both about asking providers a question they can
actually answer.

A4. The people providers were handed `" ".join(skills[:6])` — one keyword string
like "Python FastAPI Django AWS Docker Kubernetes". That asks Apollo for somebody
who matches all six at once, which is a description of almost nobody, and it spent
the entire per-run people allowance finding that out. The JD's skill matrix
already groups interchangeable skills together, so each group plus the role title
is a query describing a real person.

A5. Every GitHub search hit needs a second call to become usable — the search API
returns login and html_url and nothing else. That was one REST request per user,
inside the profiling loop. It is now one GraphQL request for the whole run, taken
before the loop starts.
"""

import pytest
from sqlalchemy import select

from app.models import CandidateProfile, JobDescription
from app.services import github_source
from app.services import pipeline as pipeline_module
from app.services.jd_parser import ParsedJob
from app.services.pipeline import Pipeline

PROFILE_TEXT = "Backend Engineer at Acme. Python, FastAPI, AWS, Docker."


@pytest.fixture
def parsed() -> ParsedJob:
    return ParsedJob(
        title="Backend Engineer",
        skills={
            "backend": ["Python", "FastAPI", "Django"],
            "cloud": ["AWS", "Docker", "Kubernetes"],
        },
        location_constraints="Bangalore",
    )


# --------------------------------------------------------------------------
# A4 — one query per skill cluster.
# --------------------------------------------------------------------------


def test_each_skill_cluster_becomes_its_own_query(parsed):
    queries = Pipeline._people_queries(parsed, ["Python", "FastAPI"])
    assert len(queries) == 2
    assert any("Python" in q and "Kubernetes" not in q for q in queries)
    assert any("AWS" in q and "Django" not in q for q in queries)


def test_the_role_title_leads_every_query(parsed):
    """A people provider matches on job title far better than on a pile of
    technologies, and the title was not in the old keyword blob at all.
    """
    for query in Pipeline._people_queries(parsed, []):
        assert query.startswith("Backend Engineer")


def test_a_cluster_contributes_at_most_three_skills(parsed):
    parsed.skills = {"everything": ["A", "B", "C", "D", "E", "F"]}
    query = Pipeline._people_queries(parsed, [])[0]
    assert query == "Backend Engineer A B C"


def test_the_query_count_is_capped(parsed):
    """The per-run people limit is 25; more than four queries leaves too few
    slots each to be worth a request.
    """
    parsed.skills = {f"g{i}": [f"skill{i}"] for i in range(9)}
    assert len(Pipeline._people_queries(parsed, [])) <= 4


def test_a_job_with_no_skill_matrix_still_produces_queries(parsed):
    """A thin JD parses to keywords and no matrix. Pairing them keeps each query
    narrow enough to describe someone, rather than falling back to one blob.
    """
    parsed.skills = {}
    queries = Pipeline._people_queries(parsed, ["Python", "FastAPI", "AWS", "Docker"])
    assert len(queries) == 2
    assert all(q.startswith("Backend Engineer") for q in queries)


def test_a_job_with_nothing_but_a_title_still_searches(parsed):
    parsed.skills = {}
    assert Pipeline._people_queries(parsed, []) == ["Backend Engineer"]


def test_no_title_is_not_an_error(parsed):
    parsed.title = ""
    queries = Pipeline._people_queries(parsed, ["Python"])
    assert queries and all(q.strip() for q in queries)


def test_duplicate_clusters_do_not_duplicate_requests(parsed):
    parsed.skills = {"a": ["Python"], "b": ["Python"]}
    assert Pipeline._people_queries(parsed, []) == ["Backend Engineer Python"]


async def test_discovery_runs_every_people_query(db_session, parsed, monkeypatch):
    asked: list[str] = []

    async def fake_people_search(keywords, *, location=None, limit=10):
        asked.append(keywords)
        return []

    async def no_xray(queries, *, scope="linkedin", limit=5, paid=False):
        return []

    monkeypatch.setattr(pipeline_module, "people_search", fake_people_search)
    monkeypatch.setattr(pipeline_module.xray, "run_xray_queries", no_xray)
    monkeypatch.setattr(pipeline_module.github_source, "build_github_queries", lambda *a: [])

    await Pipeline(db_session)._discover_candidates(parsed, paid=True)

    assert len(asked) == 2, "one request per skill cluster"


async def test_the_same_person_from_two_queries_is_one_record(
    db_session, parsed, monkeypatch
):
    """Two overlapping queries returning the same person is the normal case, and
    each survivor costs a candidate slot downstream.
    """
    async def fake_people_search(keywords, *, location=None, limit=10):
        return [{"full_name": "Jane Doe", "linkedin_url": "https://linkedin.com/in/jane-doe/"}]

    async def no_xray(queries, *, scope="linkedin", limit=5, paid=False):
        return []

    monkeypatch.setattr(pipeline_module, "people_search", fake_people_search)
    monkeypatch.setattr(pipeline_module.xray, "run_xray_queries", no_xray)
    monkeypatch.setattr(pipeline_module.github_source, "build_github_queries", lambda *a: [])

    records = await Pipeline(db_session)._discover_candidates(parsed, paid=True)

    assert len(records) == 1


async def test_the_people_limit_is_still_respected(db_session, parsed, monkeypatch):
    """Splitting one request into four must not quadruple the number of
    candidates the run pays to profile.
    """
    async def fake_people_search(keywords, *, location=None, limit=10):
        return [
            {"full_name": f"P{keywords[-1]}{i}", "linkedin_url": f"https://linkedin.com/in/{keywords[-1]}-{i}"}
            for i in range(50)
        ]

    async def no_xray(queries, *, scope="linkedin", limit=5, paid=False):
        return []

    monkeypatch.setattr(pipeline_module, "people_search", fake_people_search)
    monkeypatch.setattr(pipeline_module.xray, "run_xray_queries", no_xray)
    monkeypatch.setattr(pipeline_module.github_source, "build_github_queries", lambda *a: [])
    monkeypatch.setattr(pipeline_module.settings, "people_max_results", 25)

    records = await Pipeline(db_session)._discover_candidates(parsed, paid=True)

    assert len(records) == 25


async def test_one_failing_query_does_not_lose_the_others(
    db_session, parsed, monkeypatch, caplog
):
    """The old code wrapped the single call in one try/except, so any provider
    error meant no people at all. With several queries, one failure must not take
    the rest with it.
    """
    calls = {"n": 0}

    async def flaky(keywords, *, location=None, limit=10):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("provider 500")
        return [{"full_name": "Jane", "linkedin_url": "https://linkedin.com/in/jane"}]

    async def no_xray(queries, *, scope="linkedin", limit=5, paid=False):
        return []

    monkeypatch.setattr(pipeline_module, "people_search", flaky)
    monkeypatch.setattr(pipeline_module.xray, "run_xray_queries", no_xray)
    monkeypatch.setattr(pipeline_module.github_source, "build_github_queries", lambda *a: [])
    caplog.set_level("WARNING", logger="app.services.pipeline")

    records = await Pipeline(db_session)._discover_candidates(parsed, paid=True)

    assert len(records) == 1
    assert "people-provider sourcing failed" in caplog.text


# --------------------------------------------------------------------------
# A5 — the GitHub enrichment happens once for the whole run.
# --------------------------------------------------------------------------


@pytest.fixture
def job() -> JobDescription:
    return JobDescription(
        title="Backend Engineer", raw_text="We need a backend engineer.", status="SOURCING"
    )


@pytest.fixture
async def pipeline(db_session, job):
    db_session.add(job)
    await db_session.commit()
    pipe = Pipeline(db_session)

    async def no_contact_lookup(**_kwargs):
        return {"status": "UNRESOLVED", "email": None, "confidence": 0.0}

    pipe.enricher.execute_waterfall = no_contact_lookup  # type: ignore[method-assign]
    return pipe


def gh(login: str) -> dict:
    """A GitHub search hit: login and URL, and nothing usable yet."""
    return {
        "url": f"https://github.com/{login}",
        "source": "GITHUB",
        "github_profile": {"login": login, "html_url": f"https://github.com/{login}", "type": "User"},
    }


async def test_every_github_hit_is_enriched_in_one_batch(
    pipeline, db_session, job, parsed, monkeypatch
):
    batches: list[list[str]] = []

    async def fake_fetch_users(logins):
        batches.append(list(logins))
        return {
            login: {
                "login": login,
                "name": login.title(),
                "bio": PROFILE_TEXT,
                "location": "Bengaluru, India",
                "html_url": f"https://github.com/{login}",
            }
            for login in logins
        }

    monkeypatch.setattr(github_source, "fetch_users", fake_fetch_users)

    await pipeline._profile_candidates(job, parsed, [gh(f"dev{i}") for i in range(20)])

    assert len(batches) == 1, "one request for the whole run, not one per user"
    assert len(batches[0]) == 20
    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert len(rows) == 20


async def test_the_batch_only_covers_what_the_ceiling_can_reach(
    pipeline, db_session, job, parsed, monkeypatch
):
    """A run that will profile 5 of 40 must not enrich all 40 — the ceiling is
    there to stop work, and pre-fetching past it does the work anyway.
    """
    batches: list[list[str]] = []

    async def fake_fetch_users(logins):
        batches.append(list(logins))
        return {login: {"login": login, "name": login, "bio": PROFILE_TEXT} for login in logins}

    monkeypatch.setattr(github_source, "fetch_users", fake_fetch_users)
    monkeypatch.setattr(pipeline_module.settings, "max_candidates_per_run", 5)

    await pipeline._profile_candidates(job, parsed, [gh(f"dev{i}") for i in range(40)])

    assert len(batches[0]) == 5


async def test_a_login_the_batch_missed_falls_back_to_one_call(
    pipeline, db_session, job, parsed, monkeypatch
):
    """A renamed account resolves to nothing in the batch. The per-user REST call
    remains as the fallback so that candidate is not silently thinned out.
    """
    async def fake_fetch_users(logins):
        return {}

    singles: list[str] = []

    async def fake_fetch_user(username):
        singles.append(username)
        return {"login": username, "name": "Jane Doe", "bio": PROFILE_TEXT}

    monkeypatch.setattr(github_source, "fetch_users", fake_fetch_users)
    monkeypatch.setattr(github_source, "fetch_user", fake_fetch_user)

    await pipeline._profile_candidates(job, parsed, [gh("janedoe")])

    assert singles == ["janedoe"]
    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert rows[0].full_name == "Jane Doe"


async def test_a_batch_failure_does_not_end_the_run(
    pipeline, db_session, job, parsed, monkeypatch
):
    async def exploding(logins):
        raise RuntimeError("graphql down")

    async def fake_fetch_user(username):
        return {"login": username, "name": "Jane Doe", "bio": PROFILE_TEXT}

    monkeypatch.setattr(github_source, "fetch_users", exploding)
    monkeypatch.setattr(github_source, "fetch_user", fake_fetch_user)

    await pipeline._profile_candidates(job, parsed, [gh("janedoe")])

    assert len((await db_session.scalars(select(CandidateProfile))).all()) == 1


async def test_a_run_with_no_github_records_makes_no_batch_request(
    pipeline, db_session, job, parsed, monkeypatch
):
    called = {"n": 0}

    async def fake_fetch_users(logins):
        called["n"] += 1
        return {}

    async def prefetched_fetch(url, record=None, crawler=None):
        return {"source": "EXA", "content": PROFILE_TEXT, "url": url, "ok": True}

    monkeypatch.setattr(github_source, "fetch_users", fake_fetch_users)
    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", prefetched_fetch)

    await pipeline._profile_candidates(
        job,
        parsed,
        [{"url": "https://linkedin.com/in/jane-doe", "source": "LINKEDIN", "title": "Jane Doe"}],
    )

    assert called["n"] == 0


# --------------------------------------------------------------------------
# A3, at the pipeline level — the text from `/search` is not bought twice.
# --------------------------------------------------------------------------


async def test_text_from_the_search_call_is_not_fetched_again(
    pipeline, db_session, job, parsed, monkeypatch
):
    fetches: list[str] = []

    async def counting_fetch(url, record=None, crawler=None):
        fetches.append(url)
        return {"source": "EXA", "content": PROFILE_TEXT, "url": url, "ok": True}

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", counting_fetch)

    await pipeline._profile_candidates(
        job,
        parsed,
        [
            {
                "url": "https://linkedin.com/in/jane-doe",
                "source": "LINKEDIN",
                "title": "Jane Doe - Backend Engineer",
                "snippet": PROFILE_TEXT[:100],
                "full_text": f"Jane Doe\n{PROFILE_TEXT}",
                "text_source": "EXA_SEARCH",
            }
        ],
    )

    # The router is still called — it is what decides no fetch is needed — but it
    # bills nothing, and the candidate is built from the text already in hand.
    assert fetches == ["https://linkedin.com/in/jane-doe"]
    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert len(rows) == 1


async def test_prefetched_text_does_not_spend_the_fetch_allowance(
    pipeline, db_session, job, parsed, monkeypatch, caplog
):
    """The allowance exists to cap what the run *pays* for. Counting a free
    reuse against it would shrink the budget for no reason and cut the run short.
    """
    async def free_reuse(url, record=None, crawler=None):
        return {"source": "EXA_SEARCH", "content": PROFILE_TEXT, "url": url, "ok": True}

    monkeypatch.setattr(pipeline_module, "route_and_fetch_profile", free_reuse)
    monkeypatch.setattr(pipeline_module.settings, "max_paid_fetches_per_run", 2)
    caplog.set_level("INFO", logger="app.services.pipeline")

    records = [
        {
            "url": f"https://linkedin.com/in/p{i}",
            "source": "LINKEDIN",
            "title": f"P{i} - Backend Engineer",
            "snippet": PROFILE_TEXT,
            "full_text": f"P{i}\n{PROFILE_TEXT}",
            "text_source": "EXA_SEARCH",
        }
        for i in range(6)
    ]

    await pipeline._profile_candidates(job, parsed, records)

    rows = (await db_session.scalars(select(CandidateProfile))).all()
    assert len(rows) == 6, "a fetch allowance of 2 must not cap 6 free records"
    assert "run budget reached" not in caplog.text
