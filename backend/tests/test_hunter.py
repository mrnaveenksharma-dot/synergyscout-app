"""Tests for the Hunter.io domain search and email finder.

The behaviour worth pinning down is not the happy path — it is the money. Every
call spends one of a 25-a-month allowance, so the cache, the free-mail rejection
and the "don't call at all without a key" guards are the tests that matter.
"""

import pytest
from httpx import Response

from app.core.config import get_settings
from app.services import hunter, providers


@pytest.fixture(autouse=True)
def _clean_cache():
    hunter.clear_domain_cache()
    yield
    hunter.clear_domain_cache()


@pytest.fixture
def _keyed(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "hunter_api_key", "hunter-key")
    monkeypatch.setattr(settings, "contact_discovery_enabled", True)


# --------------------------------------------------------------------------
# Company name -> domain
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_no_key_means_no_call(respx_mock, monkeypatch):
    """With no key configured nothing is requested — respx would raise if it were."""
    monkeypatch.setattr(get_settings(), "hunter_api_key", None)
    assert await hunter.find_company_domain("Razorpay") is None


@pytest.mark.asyncio
async def test_generic_employer_is_not_looked_up(respx_mock, _keyed):
    """"Freelance" is not a company; looking it up would waste a credit."""
    for name in ("Freelance", "self-employed", "Student", "N/A", "", None):
        assert await hunter.find_company_domain(name) is None


@pytest.mark.asyncio
async def test_domain_search_strips_legal_suffix(respx_mock, _keyed):
    route = respx_mock.get(url__startswith="https://api.hunter.io/v2/domain-search").mock(
        return_value=Response(200, json={"data": {"domain": "tcs.com"}})
    )
    result = await hunter.find_company_domain("Tata Consultancy Services Pvt Ltd")
    assert result == "tcs.com"
    assert route.calls[0].request.url.params["company"] == "tata consultancy"


@pytest.mark.asyncio
async def test_tagline_after_pipe_is_dropped(respx_mock, _keyed):
    route = respx_mock.get(url__startswith="https://api.hunter.io/v2/domain-search").mock(
        return_value=Response(200, json={"data": {"domain": "razorpay.com"}})
    )
    await hunter.find_company_domain("Razorpay | Payments for India")
    assert route.calls[0].request.url.params["company"] == "razorpay"


@pytest.mark.asyncio
async def test_freemail_domain_is_rejected(respx_mock, _keyed):
    """Hunter sometimes returns gmail.com for a one-person "company"."""
    respx_mock.get(url__startswith="https://api.hunter.io/v2/domain-search").mock(
        return_value=Response(200, json={"data": {"domain": "gmail.com"}})
    )
    assert await hunter.find_company_domain("Acme Consulting") is None


@pytest.mark.asyncio
async def test_result_is_cached_including_misses(respx_mock, _keyed):
    """A sourcing run sees the same employers repeatedly. One call, not twenty."""
    route = respx_mock.get(url__startswith="https://api.hunter.io/v2/domain-search").mock(
        return_value=Response(200, json={"data": {"domain": None}})
    )
    assert await hunter.find_company_domain("Obscure Startup") is None
    assert await hunter.find_company_domain("Obscure Startup Ltd") is None
    assert route.call_count == 1


@pytest.mark.asyncio
async def test_exhausted_allowance_skips_the_call(respx_mock, _keyed, tmp_path, monkeypatch):
    """Once the monthly searches allowance is spent, don't call and get a 429."""
    # Point the quota file at a temp path first: consuming credits persists to
    # disk, and the real file records the user's actual remaining allowance.
    monkeypatch.setattr(providers._store, "path", tmp_path / "quota.json")
    spec = next(s for s in providers._specs() if s.name == "hunter_find")
    assert spec.month_limit is not None
    for _ in range(spec.month_limit):
        providers._store.consume("hunter_find")
    assert providers._store.remaining(spec) == 0
    assert await hunter.find_company_domain("Razorpay") is None


@pytest.mark.asyncio
async def test_rejected_key_returns_none(respx_mock, _keyed):
    respx_mock.get(url__startswith="https://api.hunter.io/v2/domain-search").mock(
        return_value=Response(401, json={"errors": [{"details": "bad key"}]})
    )
    assert await hunter.find_company_domain("Razorpay") is None


# --------------------------------------------------------------------------
# Name + domain -> address
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_find_email_returns_score_and_verification(respx_mock, _keyed):
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-finder").mock(
        return_value=Response(
            200,
            json={
                "data": {
                    "email": "jane.doe@acme.com",
                    "score": 88,
                    "verification": {"status": "accept_all"},
                    "pattern": "{first}.{last}",
                }
            },
        )
    )
    found = await hunter.find_email("Jane Doe", "acme.com")
    assert found == {
        "email": "jane.doe@acme.com",
        "score": 88,
        "verified": True,
        "pattern": "{first}.{last}",
    }


@pytest.mark.asyncio
async def test_find_email_unverified_is_reported_as_such(respx_mock, _keyed):
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-finder").mock(
        return_value=Response(
            200,
            json={
                "data": {
                    "email": "jane@acme.com",
                    "score": 40,
                    "verification": {"status": "unknown"},
                }
            },
        )
    )
    found = await hunter.find_email("Jane Doe", "acme.com")
    assert found is not None
    assert found["verified"] is False
    assert found["score"] == 40


@pytest.mark.asyncio
async def test_find_email_no_result(respx_mock, _keyed):
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-finder").mock(
        return_value=Response(200, json={"data": {"email": None, "score": 0}})
    )
    assert await hunter.find_email("Nobody Here", "acme.com") is None


@pytest.mark.asyncio
async def test_find_email_needs_name_and_domain(respx_mock, _keyed):
    assert await hunter.find_email("", "acme.com") is None
    assert await hunter.find_email("Jane Doe", "") is None
