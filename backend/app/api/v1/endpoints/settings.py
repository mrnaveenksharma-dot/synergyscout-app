"""Settings endpoints: read/update runtime config, test API keys, list models."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.runtime_settings import get_overlay, persist_override
from app.services.key_tester import run_connection_checks, test_key, verify_model_connection

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/settings", tags=["settings"])


class TestKeyRequest(BaseModel):
    provider: str = Field(..., description="Provider id, e.g. 'openai' or 'serper'")
    api_key: str = Field(..., description="The API key to validate")
    base_url: str | None = Field(
        default=None,
        description="Optional base URL for the 'openai' provider to test against a local "
        "OpenAI-compatible server (e.g. http://localhost:11434/v1)",
    )


class TestModelRequest(BaseModel):
    base_url: str = Field(default="", description="OpenAI-compatible base URL")
    api_key: str = Field(default="", description="API key for the endpoint")
    model: str = Field(..., min_length=1, description="Model name to verify")


class ApiKeyUpdate(BaseModel):
    """A single API-key override. Empty string clears the override (back to .env)."""

    value: str = ""


class UpdateSettingsRequest(BaseModel):
    """Runtime settings the Settings UI can persist to the backend.

    Keys are the Settings field names (e.g. ``exa_api_key``). Only fields present
    in the request are touched; absent fields keep their current value.
    """

    values: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of Settings field name -> value. Empty string clears an override.",
    )


def _mask(secret: str) -> str:
    if not secret:
        return ""
    if len(secret) <= 6:
        return "••••"
    return f"{secret[:4]}••••{secret[-4:]}"


#: Provider credentials. Reported as set/unset with a masked preview, never raw.
SECRET_FIELDS = frozenset(
    {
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
    }
)

#: Non-secret runtime values the UI may read back in full.
PLAIN_FIELDS = frozenset(
    {
        "openai_base_url",
        "openai_chat_model",
        # Email addresses, not secrets — the user needs to see them to check them.
        "resend_from_email",
        "resend_reply_to",
    }
)

#: The only keys this endpoint may write. `persist_override` can write any
#: Settings field, so without an allowlist this endpoint could reach
#: `auth_password_hash` and lock the account out of its own API — or clear it and
#: force the app back to the unclaimed state. Authentication changes belong to
#: `/auth/change-password`, which requires the current password.
WRITABLE_FIELDS = SECRET_FIELDS | PLAIN_FIELDS


@router.post("/test-key")
async def test_api_key(req: TestKeyRequest) -> dict:
    """Validate a single provider API key. For 'openai' also returns the
    list of models the key has access to."""
    result = await test_key(req.provider, req.api_key, base_url=req.base_url)
    result["provider"] = req.provider
    return result


@router.post("/test-model")
async def test_model(req: TestModelRequest) -> dict:
    """Verify a specific model is usable by sending a tiny chat completion."""
    result = await verify_model_connection(req.base_url, req.api_key, req.model)
    result["model"] = req.model
    return result


@router.get("/connection-status")
async def connection_status() -> dict:
    """Probe every configured provider API and report health.

    Each provider reports ``{configured, ok, message}`` so the UI can render
    green (working), red (configured but failing) or amber (not configured).
    """
    return {"checks": await run_connection_checks()}


@router.get("")
async def get_runtime_settings(db: AsyncSession = Depends(get_db)) -> dict:
    """Return the effective runtime configuration, secrets masked.

    Each override field reports whether it is set and, if so, a masked preview
    (never the raw secret). Fallback values from ``.env`` are reported as set
    too, so the UI shows the truth about what the pipeline will actually use.
    """
    from app.core.config import get_settings

    s = get_settings()
    overlay = get_overlay()

    secrets: dict[str, dict] = {}
    for field in sorted(SECRET_FIELDS):
        value = overlay.get(field) or getattr(s, field, None) or ""
        secrets[field] = {"set": bool(value), "masked": _mask(value) if value else ""}

    plain: dict[str, str] = {}
    for field in sorted(PLAIN_FIELDS):
        plain[field] = overlay.get(field) or getattr(s, field, None) or ""

    return {"secrets": secrets, "plain": plain}


@router.put("")
async def update_runtime_settings(
    req: UpdateSettingsRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Persist runtime overrides and apply them immediately.

    Only the fields in ``WRITABLE_FIELDS`` are accepted; anything else is
    rejected rather than silently ignored, so a typo in a field name surfaces
    instead of looking like it saved. Empty-string values clear the override so
    the ``.env`` value applies again.
    """
    unknown = sorted(set(req.values) - WRITABLE_FIELDS)
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Not settable here: {', '.join(unknown)}",
        )

    for field, value in req.values.items():
        await persist_override(db, field, value.strip())
    await db.commit()
    return await get_runtime_settings(db)
