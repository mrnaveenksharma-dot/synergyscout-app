import pytest
import respx
from httpx import Response

from app.services.waterfall import WaterfallEnricher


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
    """Hunter.io verifies guessed first.last@domain email via the federation."""
    from app.core.config import get_settings

    get_settings().hunter_api_key = "hunter-key"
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
