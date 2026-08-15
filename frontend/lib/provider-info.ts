import type { InfoTooltipContent } from "@/components/ui/info-tooltip";

export const API_KEY_INFO: Record<string, InfoTooltipContent> = {
  exa: {
    title: "EXA API",
    purpose:
      "AI-native semantic search engine that finds high-quality, relevant web pages and documents for the research pipeline.",
    stage:
      "Deep Web Sourcing, LinkedIn profile resolution, and content enrichment.",
    getKey: {
      label: "Sign up at exa.ai → Settings → API keys, then copy a key.",
      url: "https://exa.ai",
    },
    quota:
      "A free tier is included on signup; usage above it is billed per search.",
  },
  serper: {
    title: "Serper.dev API",
    purpose:
      "Fast Google Search API used to run site-scoped X-Ray queries and fallback web lookups.",
    stage: "X-Ray search across site:linkedin.com/in and site:github.com queries.",
    getKey: {
      label: "Sign up at serper.dev and copy the API key from the dashboard.",
      url: "https://serper.dev",
    },
    quota: "A free tier is included on signup.",
  },
  hunter: {
    title: "Hunter.io API",
    purpose: "Finds and verifies email addresses for a person or domain.",
    stage: "Contact discovery during the sourcing stage.",
    getKey: {
      label: "Sign up at hunter.io → API & Integrations → copy your key.",
      url: "https://hunter.io",
    },
    quota: "A free tier is included on signup.",
  },
  github: {
    title: "GitHub token",
    purpose:
      "Personal access token that lets the pipeline search GitHub profiles, repos and commit history.",
    stage: "GitHub sourcing for engineering candidates.",
    getKey: {
      label:
        "Create a token at GitHub → Settings → Developer settings → Tokens. A fine-grained token with public repo read access is enough.",
      url: "https://github.com/settings/tokens",
    },
    quota: "Free — no billing impact.",
  },
  openai: {
    title: "OpenAI-compatible LLM",
    purpose:
      "AI summarization and extraction — generates candidate summaries, scores profiles and parses unstructured pages.",
    stage: "AI summaries, scoring, and enrichment.",
    getKey: {
      label: "Sign up at platform.openai.com → API keys → Create new key.",
      url: "https://platform.openai.com",
    },
    quota:
      "Can also point at a local OpenAI-compatible server (Ollama, LM Studio, llama.cpp) — set the base URL in the AI / LLM provider section above. Pay-as-you-go on the real OpenAI API with no free tier.",
  },
  apollo: {
    title: "Apollo.io API",
    purpose: "Contact and company database used for people enrichment.",
    stage: "Candidate enrichment (free-tier pool).",
    getKey: {
      label: "Sign up at apollo.io → Settings → API → copy the key.",
      url: "https://www.apollo.io",
    },
    quota:
      "Free tier is pooled with PDL and Coresignal — the pipeline rotates between them automatically.",
  },
  pdl: {
    title: "People Data Labs",
    purpose: "People and company data API used to enrich candidate profiles.",
    stage: "Candidate enrichment (free-tier pool).",
    getKey: {
      label: "Sign up at peopledatalabs.com → Dashboard → API keys.",
      url: "https://www.peopledatalabs.com",
    },
    quota:
      "Free tier is pooled with Apollo and Coresignal — the pipeline rotates between them automatically.",
  },
  coresignal: {
    title: "Coresignal",
    purpose: "Company, employee and skills data used to enrich candidates.",
    stage: "Candidate enrichment (free-tier pool).",
    getKey: {
      label: "Sign up at coresignal.com → API access → copy the key.",
      url: "https://coresignal.com",
    },
    quota:
      "Free tier is pooled with Apollo and PDL — the pipeline rotates between them automatically.",
  },
  quickemailverify: {
    title: "QuickEmailVerification",
    purpose: "Real-time email verification with syntax, MX and SMTP checks.",
    stage: "Email verification (free-tier pool).",
    getKey: {
      label:
        "Sign up at quickemailverification.com → API section → copy the key.",
      url: "https://quickemailverification.com",
    },
    quota:
      "Free tier is pooled with the other email verifiers — the pipeline fails over between them automatically.",
  },
  myemailverifier: {
    title: "MyEmailVerifier",
    purpose: "Email verification with SMTP / MX checks before surfacing addresses.",
    stage: "Email verification (free-tier pool).",
    getKey: {
      label: "Sign up at myemailverifier.com → API → copy the key.",
      url: "https://myemailverifier.com",
    },
    quota:
      "Free tier is pooled with the other email verifiers — the pipeline fails over between them automatically.",
  },
  zerobounce: {
    title: "ZeroBounce",
    purpose: "Email validation and deliverability checks.",
    stage: "Email verification (free-tier pool).",
    getKey: {
      label: "Sign up at zerobounce.net → API → copy the key.",
      url: "https://www.zerobounce.net",
    },
    quota:
      "Free tier is pooled with the other email verifiers — the pipeline fails over between them automatically.",
  },
  billionverify: {
    title: "BillionVerify",
    purpose: "Bulk email verification service for validation at scale.",
    stage: "Email verification (free-tier pool).",
    getKey: {
      label: "Sign up at billionverify.com → API → copy the key.",
      url: "https://billionverify.com",
    },
    quota:
      "Free tier is pooled with the other email verifiers — the pipeline fails over between them automatically.",
  },
  brightdata: {
    title: "Bright Data",
    purpose:
      "Proxy and scraping infrastructure for sites that block automated access.",
    stage: "Anti-bot bypass for protected profile pages (Premium fallback).",
    getKey: {
      label: "Sign up at brightdata.com → Account → API → copy the key.",
      url: "https://brightdata.com",
    },
    quota:
      "Pay-as-you-go; only consumed when Premium fallback is enabled and free sources run dry.",
  },
  resend: {
    title: "Resend",
    purpose:
      "Sends the outreach email to candidates and reports whether it was delivered, opened or bounced.",
    stage: "Outreach — the message that actually reaches the candidate.",
    getKey: {
      label:
        "Sign up at resend.com → API Keys → Create API key. You must also add your domain under Domains and complete the DNS records, or sends will be rejected.",
      url: "https://resend.com",
    },
    quota:
      "Free tier covers 3,000 emails a month (100 a day). Mail goes out from your verified domain, not a personal Gmail address.",
  },
};

export interface ServiceInfo {
  title: string;
  critical: boolean;
  content: InfoTooltipContent;
}

export const SERVICE_INFO: Record<string, ServiceInfo> = {
  xraySearch: {
    title: "X-Ray search",
    critical: true,
    content: {
      title: "X-Ray search",
      purpose:
        "Generates and runs site-scoped queries (site:linkedin.com/in, site:github.com) to surface candidates a plain search would miss.",
      stage: "Core discovery stage of the pipeline.",
      dependencies: "Serper or Exa API key.",
      warning:
        "This is a core sourcing stage. With it off, the pipeline cannot run X-Ray discovery and candidate volume will drop sharply.",
    },
  },
  githubSourcing: {
    title: "GitHub sourcing",
    critical: true,
    content: {
      title: "GitHub sourcing",
      purpose: "Mines GitHub profiles, repos and commit history for engineering candidates.",
      stage: "Engineering candidate discovery.",
      dependencies: "GitHub token.",
      warning:
        "Core sourcing for engineering roles. With it off, the pipeline skips GitHub entirely.",
    },
  },
  linkedinViaExa: {
    title: "LinkedIn via Exa",
    critical: true,
    content: {
      title: "LinkedIn via Exa",
      purpose: "Resolves and enriches LinkedIn profiles using Exa semantic search.",
      stage: "Profile resolution and enrichment.",
      dependencies: "EXA API key.",
      warning:
        "Core enrichment stage. With it off, profiles are not resolved and contact data quality drops.",
    },
  },
  crawl4ai: {
    title: "crawl4ai",
    critical: false,
    content: {
      title: "crawl4ai",
      purpose: "Deep-crawls company and personal pages with AI-assisted extraction.",
      stage: "Optional deep-web pass over discovered links.",
      dependencies: "Runs locally — no API key required.",
    },
  },
  camoufox: {
    title: "Camoufox browser",
    critical: false,
    content: {
      title: "Camoufox browser",
      purpose: "Headless browser for JavaScript-heavy profile pages and CAPTCHA resistance.",
      stage: "Optional — used when simple fetches are blocked.",
      dependencies: "Local browser binary. Installed with the backend.",
    },
  },
  emailVerification: {
    title: "Email verification",
    critical: true,
    content: {
      title: "Email verification",
      purpose:
        "Verifies discovered emails via SMTP / MX checks before they are surfaced to you.",
      stage: "Quality gate after contact discovery.",
      dependencies: "One of the email verifier API keys (pooled).",
      warning:
        "Core quality gate. With it off, unverified and potentially invalid addresses are shown.",
    },
  },
  premiumFallback: {
    title: "Premium fallback",
    critical: false,
    content: {
      title: "Premium fallback",
      purpose:
        "Falls back to paid data sources (e.g. Bright Data) when free sources run dry.",
      stage: "Last-resort enrichment when free tiers are exhausted.",
      dependencies: "Bright Data API key.",
      warning:
        "With it off, sourcing simply stops when free tiers run out — coverage may drop but you incur no paid usage.",
    },
  },
};
