"""Tests for per-provider API key validation (Settings → Test connection)."""

import httpx
import pytest
import respx
from httpx import Response

from app.services.key_tester import run_connection_checks, verify_model_connection
from app.services.key_tester import test_key as validate_key


@pytest.mark.asyncio
async def test_unknown_provider():
    result = await validate_key("nonexistent", "key")
    assert result["ok"] is False
    assert "Unknown provider" in result["message"]


@pytest.mark.asyncio
async def test_empty_key_rejected_for_keyed_providers():
    result = await validate_key("hunter", "  ")
    assert result["ok"] is False
    assert "Enter an API key first" in result["message"]


@pytest.mark.asyncio
async def test_openai_probe_without_key_hits_endpoint(respx_mock):
    """OpenAI-compatible probes may run without a key (local gateways)."""
    respx.get("https://api.openai.com/v1/models").mock(
        return_value=Response(
            200,
            json={"data": [{"id": "gpt-4o-mini"}, {"id": "gpt-4o"}]},
        )
    )
    result = await validate_key("openai", "", base_url="https://api.openai.com/v1")
    assert result["ok"] is True
    assert result["detail"]["models"] == ["gpt-4o", "gpt-4o-mini"]


@pytest.mark.asyncio
async def test_openai_returns_accessible_models(respx_mock):
    respx.get("https://api.openai.com/v1/models").mock(
        return_value=Response(
            200,
            json={"data": [{"id": "gpt-4o"}, {"id": "gpt-4o-mini"}, {"id": "gpt-4o"}]},
        )
    )
    result = await validate_key("openai", "sk-test", base_url="https://api.openai.com/v1")
    assert result["ok"] is True
    assert result["detail"]["models"] == ["gpt-4o", "gpt-4o-mini"]


@pytest.mark.asyncio
async def test_openai_local_base_url_used(respx_mock):
    """A custom base_url (e.g. local Ollama) is honoured and hit directly."""
    respx.get("http://localhost:11434/v1/models").mock(
        return_value=Response(
            200,
            json={"data": [{"id": "llama3.2:1b"}]},
        )
    )
    result = await validate_key("openai", "ollama", base_url="http://localhost:11434/v1")
    assert result["ok"] is True
    assert result["detail"]["models"] == ["llama3.2:1b"]


@pytest.mark.asyncio
async def test_openai_invalid_key(respx_mock):
    respx.get("https://api.openai.com/v1/models").mock(return_value=Response(401))
    result = await validate_key("openai", "sk-bad", base_url="https://api.openai.com/v1")
    assert result["ok"] is False
    assert "401" in result["message"]


@pytest.mark.asyncio
async def test_zerobounce_credits_and_valid(respx_mock):
    respx.get("https://api.zerobounce.net/v2/getcredits").mock(
        return_value=Response(200, json={"Credits": 250})
    )
    result = await validate_key("zerobounce", "zb-key")
    assert result["ok"] is True
    assert result["detail"]["credits_remaining"] == 250


@pytest.mark.asyncio
async def test_zerobounce_invalid_key(respx_mock):
    respx.get("https://api.zerobounce.net/v2/getcredits").mock(
        return_value=Response(200, json={"Credits": -1})
    )
    result = await validate_key("zerobounce", "zb-bad")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_apollo_health_check(respx_mock):
    respx.get("https://api.apollo.io/v1/auth/health_check").mock(
        return_value=Response(200, json={"healthy": True})
    )
    result = await validate_key("apollo", "ap-key")
    assert result["ok"] is True


@pytest.mark.asyncio
async def test_hunter_account_reports_usage(respx_mock):
    respx.get("https://api.hunter.io/v2/account").mock(
        return_value=Response(
            200,
            json={"data": {"plan_name": "Starter", "requests_used": 10, "requests_total": 100}},
        )
    )
    result = await validate_key("hunter", "h-key")
    assert result["ok"] is True
    assert result["detail"]["credits_remaining"] == 90


@pytest.mark.asyncio
async def test_request_failure_is_reported(respx_mock):
    respx.post("https://google.serper.dev/search").mock(
        side_effect=httpx.ConnectError("connection refused")
    )
    result = await validate_key("serper", "s-key")
    assert result["ok"] is False
    assert "Request failed" in result["message"]


# ---------------------------------------------------------------------------
# Model connection probe (Settings → LLM → select a model)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_model_probe_empty_name_fails():
    result = await verify_model_connection("http://localhost:9999/v1", "", "  ")
    assert result["ok"] is False
    assert "Enter a model name" in result["message"]


@pytest.mark.asyncio
async def test_model_probe_success(respx_mock):
    respx.post("http://localhost:9999/v1/chat/completions").mock(
        return_value=Response(
            200,
            json={"choices": [{"message": {"content": "OK"}}], "usage": {"total_tokens": 12}},
        )
    )
    result = await verify_model_connection("http://localhost:9999/v1", "key", "my-model")
    assert result["ok"] is True
    assert "my-model" in result["message"]


@pytest.mark.asyncio
async def test_model_probe_404_reports_model_not_found(respx_mock):
    respx.post("http://localhost:9999/v1/chat/completions").mock(return_value=Response(404))
    result = await verify_model_connection("http://localhost:9999/v1", "key", "nope")
    assert result["ok"] is False
    assert "not found" in result["message"]


@pytest.mark.asyncio
async def test_model_probe_401_reports_key_rejected(respx_mock):
    respx.post("http://localhost:9999/v1/chat/completions").mock(return_value=Response(401))
    result = await verify_model_connection("http://localhost:9999/v1", "bad", "my-model")
    assert result["ok"] is False
    assert "rejected" in result["message"]


@pytest.mark.asyncio
async def test_model_probe_connect_error_reported(respx_mock):
    respx.post("http://localhost:9999/v1/chat/completions").mock(
        side_effect=httpx.ConnectError("connection refused")
    )
    result = await verify_model_connection("http://localhost:9999/v1", "key", "my-model")
    assert result["ok"] is False
    assert "Request failed" in result["message"]


# ---------------------------------------------------------------------------
# SSRF guard on the caller-supplied base URL (0.2)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_model_probe_refuses_cloud_metadata(respx_mock):
    """No request is made at all — respx would raise if one were."""
    result = await verify_model_connection("http://169.254.169.254/latest", "", "my-model")
    assert result["ok"] is False
    assert "link-local" in result["message"]


@pytest.mark.asyncio
async def test_model_probe_refuses_non_http_scheme(respx_mock):
    result = await verify_model_connection("file:///etc/passwd", "", "my-model")
    assert result["ok"] is False
    assert "http and https" in result["message"]


@pytest.mark.asyncio
async def test_key_probe_refuses_cloud_metadata(respx_mock):
    result = await validate_key("openai", "", base_url="http://169.254.169.254/latest")
    assert result["ok"] is False
    assert "link-local" in result["message"]


@pytest.mark.asyncio
async def test_model_probe_does_not_echo_response_body(respx_mock):
    """A failing probe reports the status code but never the body — echoing it
    would turn this into a way to read whatever the server can reach."""
    respx.post("http://localhost:9999/v1/chat/completions").mock(
        return_value=Response(500, text="ssh-rsa AAAAB3NzaC1yc2E internal-secret")
    )
    result = await verify_model_connection("http://localhost:9999/v1", "key", "my-model")
    assert result["ok"] is False
    assert "500" in result["message"]
    assert "internal-secret" not in result["message"]


@pytest.mark.asyncio
async def test_model_probe_does_not_follow_redirects(respx_mock):
    """An allowed host must not be able to bounce the request to a refused one."""
    respx.post("http://localhost:9999/v1/chat/completions").mock(
        return_value=Response(302, headers={"Location": "http://169.254.169.254/latest/meta-data/"})
    )
    result = await verify_model_connection("http://localhost:9999/v1", "key", "my-model")
    assert result["ok"] is False
    assert "redirected" in result["message"]


# ---------------------------------------------------------------------------
# Connection status (Settings → "Check all")
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_connection_checks_marks_unconfigured(respx_mock, monkeypatch):
    """Providers without a key report configured=False and are never probed."""
    from app.core.config import get_settings

    async def _no_keys(*_a, **_k):
        return None

    for field in (
        "exa_api_key",
        "serper_api_key",
        "hunter_api_key",
        "github_token",
        "openai_api_key",
        "apollo_api_key",
        "pdl_api_key",
        "coresignal_api_key",
        "quickemailverify_api_key",
        "myemailverifier_api_key",
        "zerobounce_api_key",
        "billionverify_api_key",
        "brightdata_api_key",
        "resend_api_key",
    ):
        monkeypatch.setattr(get_settings(), field, None)
    checks = await run_connection_checks()
    assert checks["exa"] == {"configured": False, "ok": None, "message": "Not configured"}
    assert all(not c["configured"] for c in checks.values())


@pytest.mark.asyncio
async def test_run_connection_checks_probes_configured(respx_mock, monkeypatch):
    from app.core.config import get_settings

    for field in (
        "exa_api_key",
        "serper_api_key",
        "hunter_api_key",
        "github_token",
        "openai_api_key",
        "apollo_api_key",
        "pdl_api_key",
        "coresignal_api_key",
        "quickemailverify_api_key",
        "myemailverifier_api_key",
        "zerobounce_api_key",
        "billionverify_api_key",
        "brightdata_api_key",
        "resend_api_key",
    ):
        monkeypatch.setattr(get_settings(), field, None)
    monkeypatch.setattr(get_settings(), "serper_api_key", "s-key")
    respx.post("https://google.serper.dev/search").mock(
        return_value=Response(200, json={"organic": []})
    )
    checks = await run_connection_checks()
    assert checks["serper"]["configured"] is True
    assert checks["serper"]["ok"] is True
    assert checks["exa"]["configured"] is False
    assert checks["openai"]["configured"] is False


# --------------------------------------------------------------------------
# Resend — a valid key is not enough; a verified sending domain is required
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_resend_rejects_bad_key(respx_mock):
    respx.get("https://api.resend.com/domains").mock(return_value=Response(401))
    result = await validate_key("resend", "re_bad")
    assert result["ok"] is False
    assert "rejected" in result["message"]


@pytest.mark.asyncio
async def test_resend_key_works_but_no_domain(respx_mock):
    """The distinction that matters: connected, but nothing will send yet."""
    respx.get("https://api.resend.com/domains").mock(
        return_value=Response(200, json={"data": []})
    )
    result = await validate_key("resend", "re_good")
    assert result["ok"] is True
    assert "no sending domain" in result["message"]
    assert result["detail"]["domains"] == []


@pytest.mark.asyncio
async def test_resend_domain_pending_verification(respx_mock):
    respx.get("https://api.resend.com/domains").mock(
        return_value=Response(
            200,
            json={"data": [{"name": "synergyscout.in", "status": "pending"}]},
        )
    )
    result = await validate_key("resend", "re_good")
    assert result["ok"] is True
    assert "no domain is verified yet" in result["message"]
    assert "synergyscout.in" in result["message"]
    assert result["detail"]["domains"] == []


@pytest.mark.asyncio
async def test_resend_verified_domain(respx_mock):
    respx.get("https://api.resend.com/domains").mock(
        return_value=Response(
            200,
            json={"data": [{"name": "synergyscout.in", "status": "verified"}]},
        )
    )
    result = await validate_key("resend", "re_good")
    assert result["ok"] is True
    assert "synergyscout.in" in result["message"]
    assert result["detail"]["domains"] == ["synergyscout.in"]
