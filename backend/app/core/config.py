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

    # Embeddings
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536
    embedding_fallback_dim: int = 384

    # Sourcing tuning
    xray_max_results: int = 10
    github_max_results: int = 20
    fit_score_top_p: int = 25  # top N candidates kept for premium waterfall step
    people_max_results: int = 10
    linkedin_min_target: int = 20  # LinkedIn candidates needed before fallback kicks in
    linkedin_xray_queries: int = 5  # how many Boolean queries run on LinkedIn scope
    fallback_xray_queries: int = 3  # how many run on open-web scope as fallback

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
