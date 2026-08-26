from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Core
    app_name: str = "Synergy Scout Sourcing Engine"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Data layer
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/synergyscout"
    redis_url: str = "redis://localhost:6379/0"

    # --- Authentication (single account) ---
    # The password itself is never stored. `auth_password_hash` holds a scrypt
    # hash, normally set through the first-run setup screen (which persists it to
    # the app_settings table), but it can also be pinned in .env.
    auth_password_hash: str | None = None
    # How long a login lasts. Two weeks: long enough not to be a nuisance on a
    # personal machine, short enough that a stolen cookie expires.
    auth_session_ttl_seconds: int = 60 * 60 * 24 * 14
    # Set true when the API is served over HTTPS so the cookie is TLS-only.
    auth_cookie_secure: bool = False
    # Escape hatch for local development and tests. Leaving this true in a
    # deployment publishes every endpoint, including the one that writes API
    # keys, so it is refused at startup unless the host is loopback.
    auth_disabled: bool = False
    # Docker rewrites a forwarded request's source address to the bridge gateway,
    # so a browser on the host machine arrives as 172.x.x.x and the loopback-only
    # first-run setup would refuse its owner. Setting this widens *setup only* to
    # private ranges. Only safe when the published port is bound to loopback.
    auth_setup_allow_private_network: bool = False

    # --- Rate limiting ---
    # Applies per client IP. Login has its own much tighter limit below.
    rate_limit_requests: int = 300
    rate_limit_window_seconds: int = 60
    login_rate_limit_attempts: int = 10
    login_rate_limit_window_seconds: int = 300

    # External APIs (all optional; pipeline degrades gracefully)
    exa_api_key: str | None = None
    serper_api_key: str | None = None
    hunter_api_key: str | None = None
    github_token: str | None = None
    openai_api_key: str | None = None

    # OpenAI-compatible LLM endpoint. OPENAI_BASE_URL is optional — when unset
    # (empty or None) it defaults to https://api.openai.com/v1. Point it at any
    # OpenAI-compatible provider you hold a key for: a local gateway
    # (OmniRouter, LiteLLM, Ollama, LM Studio) or a hosted one (Groq, SambaNova,
    # Together, OpenRouter, …). OPENAI_API_KEY is that provider's key.
    openai_base_url: str | None = None
    openai_chat_model: str | None = None

    # The "test connection" probe fetches a URL the caller supplies, which is how
    # you point the app at a local LLM. Local means private addresses must be
    # reachable, so this defaults to true. Set it false on any deployment that is
    # not the user's own machine: it then refuses loopback and LAN addresses,
    # leaving only public endpoints. Cloud metadata and link-local addresses are
    # refused either way — see app/core/net.py.
    key_tester_allow_private_endpoints: bool = True

    # People-enrichment providers (free tiers, federated via providers.py)
    apollo_api_key: str | None = None
    pdl_api_key: str | None = None
    coresignal_api_key: str | None = None

    # Email-verification providers (fallback chain after Hunter)
    quickemailverify_api_key: str | None = None
    myemailverifier_api_key: str | None = None
    zerobounce_api_key: str | None = None
    billionverify_api_key: str | None = None

    # SERP fallback for X-Ray when Serper quota is exhausted
    brightdata_api_key: str | None = None

    # --- Contact discovery master switch ---
    # Turns OFF all email/phone discovery: the people-data brokers (Apollo, PDL,
    # Coresignal), Hunter's email finder, and the email-verification chain. When
    # false (the default), the sourcing pipeline still finds and enriches
    # candidates from LinkedIn (Exa), GitHub and the open web — it just never
    # tries to find or verify a contact email. Outreach happens on LinkedIn via
    # the browser extension instead. Flip to true to re-enable the old
    # email-grabbing waterfall without touching code.
    contact_discovery_enabled: bool = False

    # --- Outreach email (Resend) ---
    # Resend sends the outreach mail. It needs a domain you have verified in the
    # Resend dashboard: mail goes out as you@your-domain, not from a personal
    # Gmail mailbox, and replies land wherever that domain's MX points.
    resend_api_key: str | None = None
    # The From address. Must be on a domain verified in Resend, or every send is
    # rejected. Format: "Name <you@your-domain.com>" or just the bare address.
    resend_from_email: str | None = None
    # Where candidate replies should go, when that differs from the From address
    # (common: send from careers@company.com, read replies in your own inbox).
    resend_reply_to: str | None = None

    # --- WhatsApp (behind a flag until template + credentials land) ---
    # WhatsApp first contact needs a pre-approved template and Business API
    # credentials, which come later. Until then the tool only produces a
    # prefilled wa.me link the user sends by hand — this flag gates any future
    # automatic-send path so the UI can offer it without half-built plumbing.
    whatsapp_enabled: bool = False

    # --- Follow-up cadence (3.4) ---
    # Three follow-ups after the opener — that's where reply rates flatten. Each
    # delay is measured in hours from the previous send, anchored to the real
    # sent_at (never the draft time), so the whole sequence can't drift. Defaults:
    # +3 days, +1 week, +2 weeks. Tune per market without touching code.
    followup_delays_hours: str = "72,168,336"
    # Hard ceiling on follow-ups, independent of the delay list length — a guard
    # so a mis-set delay string can never chase someone more than intended.
    followup_max_steps: int = 3
    # After this many silent LinkedIn attempts, switch to email if a verified
    # address exists (LinkedIn is the door-opener; email carries the rest).
    followup_switch_to_email_after: int = 2
    # How often the Celery Beat cadence tick runs (seconds). Only bounds how late
    # a follow-up can fire; the real schedule lives in the enrollment rows.
    cadence_tick_seconds: int = 300

    # Embeddings
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536
    embedding_fallback_dim: int = 384

    # Sourcing tuning
    # Serper (and every other SERP) bills per *request*, not per result, and
    # accepts up to 100 results in one. At 10 this was throwing away 90% of every
    # search credit: the same 5 credits that returned ~50 URLs now return ~500.
    # Only safe alongside the snippet pre-screen and the per-run ceiling below —
    # without those, 10x the URLs is 10x the fetch bill.
    xray_max_results: int = 100
    github_max_results: int = 20
    fit_score_top_p: int = 25  # top N candidates kept for premium waterfall step
    people_max_results: int = 25

    # --- Per-run ceiling (B4) ---
    # Nothing used to cap a run: whatever discovery returned got the full
    # treatment — a paid fetch, a contact waterfall, an LLM summary and an
    # embedding each. With xray_max_results at 100 that is how a £2 run becomes a
    # £20 one. The pre-screen decides *which* candidates get profiled; this
    # decides *how many*.
    max_candidates_per_run: int = 60
    # Paid profile fetches allowed per run (Exa /contents or a browser launch).
    # Lower than the candidate ceiling because people-provider and GitHub records
    # cost nothing to fetch and should not consume this allowance.
    max_paid_fetches_per_run: int = 45
    # A snippet showing no overlap at all with the JD's skills demotes a record
    # to the back of the queue, where the ceiling above is what actually excludes
    # it. Kept at 0 by default: a truncated "500+ connections" snippet is a fact
    # about the snippet, not about the person, and this must not become a silent
    # filter. Raise it to spend the run's budget more aggressively.
    prescreen_min_score: float = 0.0
    # Demote records whose snippet points at a different country (B2). The old
    # location check ran after the fetch, the waterfall, the summary and the
    # embedding were all paid for.
    prescreen_location_filter: bool = True

    linkedin_min_target: int = 20  # LinkedIn candidates needed before fallback kicks in    # The parser is instructed to produce exactly 8 queries and is billed for all
    # 8 whether they run or not. This was 5, so three paid-for queries were
    # thrown away every run — and it took the first five, not the best five.
    linkedin_xray_queries: int = 8  # how many Boolean queries run on LinkedIn scope
    fallback_xray_queries: int = 3  # how many run on open-web scope as fallback

    # How many candidates the pipeline enriches at once. The per-candidate work is
    # almost entirely waiting on the network — a profile fetch, a contact
    # waterfall, an embedding, an LLM summary — so doing them one after another
    # left the run mostly idle. Candidates are processed in waves of this size:
    # the network-bound work in a wave runs concurrently, then the database writes
    # for that wave run one at a time (the async DB session is not safe to share
    # across concurrent tasks). 8 keeps provider rate limits comfortable while
    # cutting a run's wall-clock roughly to a fraction of the serial time.
    pipeline_concurrency: int = 8

    # --- Internal pool search (4.1) ---
    # Before any paid discovery, the pipeline vector-searches candidates it has
    # already found and profiled for free (their embeddings are stored). A hit is
    # kept only if its stored fit-relevant embedding is genuinely semantic and its
    # fit score against *this* job clears the floor.
    internal_pool_enabled: bool = True
    # How many stored candidates to pull as internal candidates for a run. Capped
    # so a large pool can't flood a single job with recycled profiles.
    internal_pool_max: int = 40
    # A stored candidate must score at least this against the current job to be
    # attached from the pool. Higher than 0 because recycling a weak match wastes
    # a slot that fresh discovery could fill better.
    internal_pool_min_fit: float = 55.0
    # The floor of fresh external discovery per run, regardless of how many people
    # the internal pool supplied. Without it a mature pool would satisfy every
    # target from cache, the pool would stop growing, and quality would plateau.
    # Expressed as a fraction of ``linkedin_min_target``.
    internal_pool_external_floor: float = 0.5

    # CORS
    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings():
    """Return a live settings view: DB overrides layered over ``.env``.

    The returned object is a :class:`RuntimeSettings` proxy so attribute reads
    resolve runtime overrides first (set from the Settings UI) and fall back to
    the ``.env``-based :class:`Settings`. Cached: the proxy itself is stable,
    but its attribute reads are always live.
    """
    from app.core.runtime_settings import RuntimeSettings

    return RuntimeSettings(Settings())
