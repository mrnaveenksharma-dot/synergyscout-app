import pytest
import respx
from httpx import Response

from app.services import waterfall
from app.services.waterfall import WaterfallEnricher


@pytest.fixture(autouse=True)
def _enable_contact_discovery_for_waterfall_tests(monkeypatch):
    """Exercise the waterfall while production's contact lookup stays opt-in."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "contact_discovery_enabled", True)


@pytest.mark.asyncio
async def test_regex_step_short_circuits(respx_mock):
    """Regex-mined email should resolve without hitting GitHub/Hunter."""
    respx_mock.get(url__startswith="https://www.gravatar.com/avatar/").mock(
        return_value=Response(404)
    )
    enricher = WaterfallEnricher(hunter_api_key="")
    result = await enricher.execute_waterfall(
        bio_text="Reach me at jane@acme.com for opportunities.",
        github_username="jane",
        full_name="Jane Doe",
        company_domain="acme.com",
    )
    assert result["status"] == "RESOLVED"
    assert result["email"] == "jane@acme.com"
    assert result["source_method"] == "REGEX"


@pytest.mark.asyncio
async def test_github_commit_step(respx_mock):
    """When no regex email, GitHub commit headers are parsed."""
    respx.get("https://api.github.com/users/ghuser/events/public").mock(
        return_value=Response(
            200,
            json=[
                {
                    "type": "PushEvent",
                    "payload": {
                        "commits": [
                            {"author": {"email": "gh.user@gmail.com"}},
                        ]
                    },
                }
            ],
        )
    )
    respx_mock.get(url__startswith="https://www.gravatar.com/avatar/").mock(
        return_value=Response(404)
    )
    enricher = WaterfallEnricher(hunter_api_key="")
    result = await enricher.execute_waterfall(
        bio_text=None,
        github_username="ghuser",
        full_name="Gh User",
        company_domain=None,
    )
    assert result["status"] == "RESOLVED"
    assert result["email"] == "gh.user@gmail.com"
    assert result["source_method"] == "GITHUB_COMMIT"


@pytest.mark.asyncio
async def test_github_noreply_emails_are_skipped(respx_mock):
    """noreply addresses (GitHub privacy) must be filtered out."""
    respx.get("https://api.github.com/users/ghuser/events/public").mock(
        return_value=Response(
            200,
            json=[
                {
                    "type": "PushEvent",
                    "payload": {
                        "commits": [
                            {"author": {"email": "123456+user@users.noreply.github.com"}},
                        ]
                    },
                }
            ],
        )
    )
    enricher = WaterfallEnricher(hunter_api_key="")
    result = await enricher.execute_waterfall(
        bio_text=None,
        github_username="ghuser",
        full_name="Gh User",
        company_domain=None,
    )
    assert result["status"] == "UNRESOLVED"


@pytest.mark.asyncio
async def test_hunter_pattern_step(respx_mock):
    """Hunter.io verifies guessed first.last@domain email via the federation.

    The finder runs first now, so it has to come up empty for the guess-and-verify
    fallback to be exercised at all.
    """
    from app.core.config import get_settings

    get_settings().hunter_api_key = "hunter-key"
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-finder").mock(
        return_value=Response(200, json={"data": {"email": None}})
    )
    respx.get(
        "https://api.hunter.io/v2/email-verifier"
        "?email=jane.doe@acme.com&api_key=hunter-key"
    ).mock(
        return_value=Response(
            200, json={"data": {"status": "valid"}}
        )
    )
    respx_mock.get(url__startswith="https://www.gravatar.com/avatar/").mock(
        return_value=Response(404)
    )
    enricher = WaterfallEnricher(hunter_api_key="hunter-key")
    result = await enricher.execute_waterfall(
        bio_text=None,
        github_username=None,
        full_name="Jane Doe",
        company_domain="acme.com",
    )
    assert result["status"] == "RESOLVED"
    assert result["email"] == "jane.doe@acme.com"
    assert result["source_method"] == "HUNTER_PATTERN"


@pytest.mark.asyncio
async def test_hunter_finder_step(respx_mock):
    """Hunter's own finder is preferred over guessing, and its domain search
    beats the caller's guessed domain."""
    from app.core.config import get_settings
    from app.services import hunter

    get_settings().hunter_api_key = "hunter-key"
    hunter.clear_domain_cache()
    respx_mock.get(url__startswith="https://api.hunter.io/v2/domain-search").mock(
        return_value=Response(200, json={"data": {"domain": "tcs.com"}})
    )
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-finder").mock(
        return_value=Response(
            200,
            json={
                "data": {
                    "email": "jane.doe@tcs.com",
                    "score": 92,
                    "verification": {"status": "valid"},
                    "pattern": "{first}.{last}",
                }
            },
        )
    )
    enricher = WaterfallEnricher(hunter_api_key="hunter-key")
    result = await enricher.execute_waterfall(
        bio_text=None,
        github_username=None,
        full_name="Jane Doe",
        company_domain="tataconsultancyservices.com",
        company_name="Tata Consultancy Services Ltd",
    )
    hunter.clear_domain_cache()
    assert result["status"] == "RESOLVED"
    assert result["email"] == "jane.doe@tcs.com"
    assert result["source_method"] == "HUNTER_FINDER"
    assert result["confidence"] == 0.95


@pytest.mark.asyncio
async def test_no_contact_returns_unresolved():
    enricher = WaterfallEnricher(hunter_api_key=None)
    result = await enricher.execute_waterfall(
        bio_text="No contact info here",
        github_username=None,
        full_name="No One",
        company_domain=None,
    )
    assert result["status"] == "UNRESOLVED"
    assert result["email"] is None
    assert result["verified"] is False


# --------------------------------------------------------------------------
# Confidence has to mean something (0.7). Anything at or above
# VERIFIED_THRESHOLD sets `is_verified` on the stored contact, which the
# dashboard counts as a verified contact and outreach will trust when it decides
# whether to send. Every test below pins one kind of evidence to one number.
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_self_published_address_is_strong_but_not_verified(respx_mock):
    """An address the candidate wrote in their own bio is good evidence, but
    nobody checked the mailbox still accepts mail."""
    respx_mock.get(url__startswith="https://www.gravatar.com/avatar/").mock(
        return_value=Response(404)
    )
    enricher = WaterfallEnricher(hunter_api_key="")
    result = await enricher.execute_waterfall(
        bio_text="Reach me at jane@acme.com",
        github_username=None,
        full_name="Jane Doe",
        company_domain=None,
    )
    assert result["confidence"] == waterfall.CONF_SELF_PUBLISHED
    assert result["verified"] is False
    assert result["confidence"] < waterfall.VERIFIED_THRESHOLD
    assert result["evidence"]


@pytest.mark.asyncio
async def test_gravatar_alone_cannot_reach_the_verified_bar(respx_mock):
    """The 0.7 bug. A Gravatar hit used to score 0.95 — above the verified line —
    on evidence that only says somebody once registered an avatar with that
    address, possibly years ago. It says nothing about deliverability today."""
    respx_mock.get(url__startswith="https://www.gravatar.com/avatar/").mock(
        return_value=Response(200)
    )
    enricher = WaterfallEnricher(hunter_api_key="")
    result = await enricher.execute_waterfall(
        bio_text="Reach me at jane@acme.com",
        github_username=None,
        full_name="Jane Doe",
        company_domain=None,
    )
    assert result["gravatar_url"] is not None
    assert result["confidence"] < waterfall.VERIFIED_THRESHOLD
    assert result["verified"] is False
    assert "avatar" in result["evidence"]


@pytest.mark.asyncio
async def test_commit_header_scores_below_a_self_published_address(respx_mock):
    """A commit email is real but often the address they used three jobs ago."""
    respx.get("https://api.github.com/users/ghuser/events/public").mock(
        return_value=Response(
            200,
            json=[
                {
                    "type": "PushEvent",
                    "payload": {"commits": [{"author": {"email": "gh.user@gmail.com"}}]},
                }
            ],
        )
    )
    respx_mock.get(url__startswith="https://www.gravatar.com/avatar/").mock(
        return_value=Response(404)
    )
    enricher = WaterfallEnricher(hunter_api_key="")
    result = await enricher.execute_waterfall(
        bio_text=None,
        github_username="ghuser",
        full_name="Gh User",
        company_domain=None,
    )
    assert result["confidence"] == waterfall.CONF_COMMIT_HEADER
    assert result["confidence"] < waterfall.CONF_SELF_PUBLISHED
    assert result["verified"] is False


@pytest.mark.asyncio
async def test_catch_all_domain_guess_is_not_a_verified_contact(respx_mock, monkeypatch):
    """The most expensive of the 0.7 inventions. ``accept_all`` means the domain
    accepts mail addressed to anything, so of course it accepted a guess. Scoring
    it the same as ``valid`` reported every employee of every catch-all domain as
    a confident verified contact, and outreach to most of them goes nowhere."""
    from app.core.config import get_settings
    from app.services import hunter

    monkeypatch.setattr(get_settings(), "hunter_api_key", "hunter-key")
    hunter.clear_domain_cache()
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-finder").mock(
        return_value=Response(200, json={"data": {"email": None}})
    )
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-verifier").mock(
        return_value=Response(200, json={"data": {"status": "accept_all"}})
    )
    enricher = WaterfallEnricher(hunter_api_key="hunter-key")
    result = await enricher.execute_waterfall(
        bio_text=None,
        github_username=None,
        full_name="Jane Doe",
        company_domain="acme.com",
    )
    hunter.clear_domain_cache()
    # Still returned — a plausible address beats none — but plainly a guess.
    assert result["status"] == "RESOLVED"
    assert result["email"] == "jane.doe@acme.com"
    assert result["source_method"] == "HUNTER_PATTERN"
    assert result["confidence"] == waterfall.CONF_CATCH_ALL
    assert result["verified"] is False
    assert "accepts all mail" in result["evidence"]


@pytest.mark.asyncio
async def test_confirmed_guess_is_a_verified_contact(respx_mock, monkeypatch):
    """The other side of the same fork: the verifier said the mailbox answers."""
    from app.core.config import get_settings
    from app.services import hunter

    monkeypatch.setattr(get_settings(), "hunter_api_key", "hunter-key")
    hunter.clear_domain_cache()
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-finder").mock(
        return_value=Response(200, json={"data": {"email": None}})
    )
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-verifier").mock(
        return_value=Response(200, json={"data": {"status": "valid"}})
    )
    enricher = WaterfallEnricher(hunter_api_key="hunter-key")
    result = await enricher.execute_waterfall(
        bio_text=None,
        github_username=None,
        full_name="Jane Doe",
        company_domain="acme.com",
    )
    hunter.clear_domain_cache()
    assert result["confidence"] == waterfall.CONF_VERIFIED_DELIVERABLE
    assert result["verified"] is True


@pytest.mark.asyncio
async def test_invalid_guess_stays_unresolved(respx_mock, monkeypatch):
    """A guess the verifier rejected is not a contact at any confidence."""
    from app.core.config import get_settings
    from app.services import hunter

    monkeypatch.setattr(get_settings(), "hunter_api_key", "hunter-key")
    hunter.clear_domain_cache()
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-finder").mock(
        return_value=Response(200, json={"data": {"email": None}})
    )
    respx_mock.get(url__startswith="https://api.hunter.io/v2/email-verifier").mock(
        return_value=Response(200, json={"data": {"status": "invalid"}})
    )
    enricher = WaterfallEnricher(hunter_api_key="hunter-key")
    result = await enricher.execute_waterfall(
        bio_text=None,
        github_username=None,
        full_name="Jane Doe",
        company_domain="acme.com",
    )
    hunter.clear_domain_cache()
    assert result["status"] == "UNRESOLVED"


def test_hunter_pattern_score_alone_cannot_reach_the_verified_bar():
    """Hunter's score describes the company's *pattern*, not this person's
    mailbox — they may have left, or never had one. It used to be allowed up to
    0.85, close enough to the line to read as certainty in the UI."""
    enricher = WaterfallEnricher(hunter_api_key="hunter-key")
    result = enricher._score_hunter_result(
        {"email": "jane.doe@acme.com", "score": 100, "verified": False}
    )
    assert result["confidence"] == 0.75
    assert result["verified"] is False
    assert result["confidence"] < waterfall.VERIFIED_THRESHOLD


def test_hunter_verified_result_is_the_strongest_evidence_there_is():
    enricher = WaterfallEnricher(hunter_api_key="hunter-key")
    result = enricher._score_hunter_result(
        {"email": "jane.doe@acme.com", "score": 92, "verified": True}
    )
    assert result["confidence"] == waterfall.CONF_VERIFIED_DELIVERABLE
    assert result["verified"] is True


def test_a_low_hunter_score_floors_at_the_unchecked_level():
    """A missing or zero score must not produce a nonsense number."""
    enricher = WaterfallEnricher(hunter_api_key="hunter-key")
    result = enricher._score_hunter_result({"email": "jane.doe@acme.com", "verified": False})
    assert result["confidence"] == waterfall.CONF_UNCHECKED


def test_only_confirmed_deliverability_clears_the_verified_threshold():
    """The contract the pipeline relies on: `verified` and the confidence number
    can never disagree about which side of the line a contact is on."""
    unverified = (
        waterfall.CONF_SELF_PUBLISHED,
        waterfall.CONF_COMMIT_HEADER,
        waterfall.CONF_CATCH_ALL,
        waterfall.CONF_UNCHECKED,
    )
    for value in unverified:
        assert value < waterfall.VERIFIED_THRESHOLD
    assert waterfall.CONF_VERIFIED_DELIVERABLE >= waterfall.VERIFIED_THRESHOLD
    # The strongest unverified level plus the avatar bump lands exactly on the
    # line, which is why `_resolve` caps rather than trusting the arithmetic: one
    # more tweak to either constant and a Gravatar would silently start minting
    # verified contacts again.
    assert waterfall.CONF_SELF_PUBLISHED + waterfall.GRAVATAR_BONUS >= (
        waterfall.VERIFIED_THRESHOLD
    )


@pytest.mark.asyncio
async def test_github_events_non_json_body_is_handled(respx_mock):
    """GitHub answers 200 with an HTML error page when it is rate limiting."""
    respx.get("https://api.github.com/users/ghuser/events/public").mock(
        return_value=Response(200, text="<html>abuse detection</html>")
    )
    enricher = WaterfallEnricher(hunter_api_key="")
    result = await enricher.execute_waterfall(
        bio_text=None,
        github_username="ghuser",
        full_name="Gh User",
        company_domain=None,
    )
    assert result["status"] == "UNRESOLVED"
