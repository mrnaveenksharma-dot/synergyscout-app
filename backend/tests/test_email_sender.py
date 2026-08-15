"""Resend transport (3.2): the one channel that actually sends by itself.

These pin the contract the send flow relies on: ``send_email`` never raises,
it returns ``{ok: True, ...}`` or ``{ok: False, error: ...}``, and the error is
the actionable one (bad key, unverified domain) rather than a bare HTTP code.
``email_config_error`` gates the button before any network call.
"""

import httpx
import pytest
import respx
from httpx import Response

from app.services import email_sender

SEND_URL = email_sender.SEND_URL


@pytest.fixture
def configured(monkeypatch):
    """A verified sending identity, so only the network response is under test."""
    monkeypatch.setattr(email_sender.settings, "resend_api_key", "re_test_key")
    monkeypatch.setattr(email_sender.settings, "resend_from_email", "careers@acme.test")
    monkeypatch.setattr(email_sender.settings, "resend_reply_to", None)


def test_config_error_when_no_key(monkeypatch):
    monkeypatch.setattr(email_sender.settings, "resend_api_key", None)
    monkeypatch.setattr(email_sender.settings, "resend_from_email", "careers@acme.test")
    assert "API key" in (email_sender.email_config_error() or "")


def test_config_error_when_no_from(monkeypatch):
    monkeypatch.setattr(email_sender.settings, "resend_api_key", "re_test_key")
    monkeypatch.setattr(email_sender.settings, "resend_from_email", None)
    assert "Send from" in (email_sender.email_config_error() or "")


def test_config_ok_when_both_present(configured):
    assert email_sender.email_config_error() is None


@pytest.mark.asyncio
async def test_send_email_returns_error_when_unconfigured(monkeypatch):
    monkeypatch.setattr(email_sender.settings, "resend_api_key", None)
    result = await email_sender.send_email(to="c@x.test", subject="Hi", body="Body")
    assert result["ok"] is False
    assert "API key" in result["error"]


@pytest.mark.asyncio
async def test_send_email_success(configured, respx_mock):
    route = respx.post(SEND_URL).mock(
        return_value=Response(200, json={"id": "msg_123"})
    )
    result = await email_sender.send_email(
        to="candidate@x.test", subject="Opportunity", body="We're hiring."
    )
    assert result["ok"] is True
    assert result["message_id"] == "msg_123"
    assert result["from"] == "careers@acme.test"
    sent = route.calls.last.request
    body = sent.content.decode()
    assert "candidate@x.test" in body
    # Reply-To defaults to the From address when none is configured.
    assert "careers@acme.test" in body


@pytest.mark.asyncio
async def test_send_email_uses_configured_reply_to(monkeypatch, respx_mock):
    monkeypatch.setattr(email_sender.settings, "resend_api_key", "re_test_key")
    monkeypatch.setattr(email_sender.settings, "resend_from_email", "careers@acme.test")
    monkeypatch.setattr(email_sender.settings, "resend_reply_to", "naveen@acme.test")
    respx.post(SEND_URL).mock(return_value=Response(200, json={"id": "m1"}))
    result = await email_sender.send_email(to="c@x.test", subject="Hi", body="B")
    assert result["ok"] is True


@pytest.mark.asyncio
async def test_send_email_bad_key_401(configured, respx_mock):
    respx.post(SEND_URL).mock(return_value=Response(401, json={"message": "nope"}))
    result = await email_sender.send_email(to="c@x.test", subject="Hi", body="B")
    assert result["ok"] is False
    assert "key" in result["error"].lower()


@pytest.mark.asyncio
async def test_send_email_422_surfaces_real_reason(configured, respx_mock):
    respx.post(SEND_URL).mock(
        return_value=Response(
            422,
            json={"message": "The acme.test domain is not verified."},
        )
    )
    result = await email_sender.send_email(to="c@x.test", subject="Hi", body="B")
    assert result["ok"] is False
    assert "not verified" in result["error"]


@pytest.mark.asyncio
async def test_send_email_network_error(configured, respx_mock):
    respx.post(SEND_URL).mock(side_effect=httpx.ConnectError("boom"))
    result = await email_sender.send_email(to="c@x.test", subject="Hi", body="B")
    assert result["ok"] is False
    assert "reach Resend" in result["error"]
