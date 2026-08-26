"""Step 1 of the pipeline: parse a JD into a structured search matrix.

Uses the LLM when available (OPENAI_API_KEY set), otherwise falls back to a
deterministic rule-based parser so the system always works offline.

The parsed output feeds two discovery channels:
- LinkedIn-first X-Ray (Boolean web search scoped to linkedin.com/in/)
- Open-web + GitHub fallback

The Boolean query builder turns role title, seniority, skills, location and the
job's actual ask into precise ``(...) AND (... OR ...)`` expressions that a SERP
can execute — not naive ``"skill" AND "location"`` pairs.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from app.services.xray import LINKEDIN_SUFFIX
from app.utils.llm import chat_json

logger = logging.getLogger(__name__)

# (label, canonical keyword list) — used by the heuristic fallback and as a
# safety net for skill extraction.
SKILL_LEXICON: dict[str, list[str]] = {
    "python": ["python", "django", "fastapi", "flask", "pydantic"],
    "javascript": ["javascript", "js", "typescript", "react", "node.js", "nodejs", "next.js"],
    "data_science": [
        "machine learning", "ml", "data science", "nlp", "tensorflow", "pytorch",
        "pandas", "llm", "ai", "artificial intelligence", "generative ai", "genai",
        "gpt", "large language models", "rag", "langchain", "transformers",
        "deep learning", "diffusion", "embeddings", "vector database", "fine-tuning",
        "huggingface", "scikit-learn", "prompt engineering",
        "computer vision", "opencv", "yolo", "cnn", "object detection",
        "image processing", "numpy", "image segmentation", "stablediffusion",
    ],
    "backend": ["backend", "api", "microservices", "rest", "graphql", "postgresql", "mysql", "sql", "redis", "kafka"],
    "cloud": ["aws", "gcp", "azure", "docker", "kubernetes", "k8s", "terraform"],
    "devops": ["ci/cd", "devops", "jenkins", "gitlab", "monitoring", "observability", "sre"],
    "mobile": ["ios", "android", "swift", "kotlin", "react native", "flutter"],
    "leadership": ["lead", "manager", "head of", "director", "vp", "cto", "principal"],
    "frontend": ["frontend", "ui", "ux", "css", "html", "tailwind", "figma"],
    "security": [
        "application security", "appsec", "penetration testing", "pentest", "ethical hacking",
        "sast", "dast", "sca", "threat modeling", "secure sdlc", "owasp", "snyk",
        "sonarqube", "burp suite", "metasploit", "vulnerability management",
        "incident response", "cissp", "oscp", "ceh", "cissp", "zero trust",
        "iam", "authentication", "oauth", "jwt", "encryption", "tls", "devsecops",
        "cloud security", "security testing", "code review", "red team", "bug bounty",
    ],
}

# Cities that get full alias expansion and a Tier-1 city-scoped bucket. Kept to
# the handful where the aliases genuinely matter (Bangalore/Bengaluru,
# Mumbai/Bombay, the Delhi NCR sprawl) — every other city is still handled, via
# CITY_COUNTRY_HINTS below, it just searches on its own name.
CITY_LOCATIONS: dict[str, dict[str, Any]] = {
    "Bangalore": {"aliases": ["bangalore", "bengaluru", "greater bangaluru"], "country": "India"},
    "Mumbai": {"aliases": ["mumbai", "bombay"], "country": "India"},
    "Delhi": {"aliases": ["delhi", "new delhi", "gurgaon", "gurugram", "noida", "ncr"], "country": "India"},
    "Pune": {"aliases": ["pune"], "country": "India"},
    "Chennai": {"aliases": ["chennai", "madras"], "country": "India"},
    "Hyderabad": {"aliases": ["hyderabad"], "country": "India"},
    "Kolkata": {"aliases": ["kolkata", "calcutta"], "country": "India"},
    "London": {"aliases": ["london"], "country": "United Kingdom"},
    "New York": {"aliases": ["new york", "nyc", "manhattan"], "country": "United States"},
    "San Francisco": {"aliases": ["san francisco", "sf", "bay area"], "country": "United States"},
    "Austin": {"aliases": ["austin"], "country": "United States"},
    "Seattle": {"aliases": ["seattle"], "country": "United States"},
    "Berlin": {"aliases": ["berlin"], "country": "Germany"},
    "Singapore": {"aliases": ["singapore"], "country": "Singapore"},
    "Dubai": {"aliases": ["dubai"], "country": "UAE"},
    "Toronto": {"aliases": ["toronto"], "country": "Canada"},
}

# City -> country for cities that are NOT in CITY_LOCATIONS (E6). Without this,
# a JD for Ahmedabad or Coimbatore or Kochi got no country context at all, so the
# Tier-2 fallback had nothing region-relevant to search on and the single Tier-1
# query demanded the literal city string on the profile — which silently excluded
# every candidate who writes only "India" or a neighbouring city in their
# location field. These need no alias expansion; they just need to know where
# they are.
CITY_COUNTRY_HINTS: dict[str, str] = {
    # India — the widest coverage, since this is the primary hiring market.
    "ahmedabad": "India", "jaipur": "India", "coimbatore": "India",
    "kochi": "India", "cochin": "India", "trivandrum": "India",
    "thiruvananthapuram": "India", "indore": "India", "bhopal": "India",
    "nagpur": "India", "lucknow": "India", "kanpur": "India",
    "chandigarh": "India", "mohali": "India", "mysore": "India",
    "mysuru": "India", "mangalore": "India", "vizag": "India",
    "visakhapatnam": "India", "vadodara": "India", "baroda": "India",
    "surat": "India", "nashik": "India", "thane": "India",
    "navi mumbai": "India", "faridabad": "India", "ghaziabad": "India",
    "bhubaneswar": "India", "patna": "India", "guwahati": "India",
    "dehradun": "India", "raipur": "India", "madurai": "India",
    "tiruchirappalli": "India", "trichy": "India", "salem": "India",
    "vijayawada": "India", "warangal": "India", "goa": "India",
    "panaji": "India", "udaipur": "India", "jodhpur": "India",
    "amritsar": "India", "ludhiana": "India", "jalandhar": "India",
    "rajkot": "India", "aurangabad": "India", "kolhapur": "India",
    "hubli": "India", "belgaum": "India", "pondicherry": "India",
    "puducherry": "India", "shimla": "India", "srinagar": "India",
    "jammu": "India", "ranchi": "India", "jamshedpur": "India",
    "siliguri": "India", "durgapur": "India", "asansol": "India",
    "gandhinagar": "India", "noida extension": "India", "greater noida": "India",
    # Elsewhere — the cities most likely to appear in a JD this tool sees.
    "boston": "United States", "chicago": "United States",
    "los angeles": "United States", "san jose": "United States",
    "denver": "United States", "atlanta": "United States",
    "washington": "United States", "portland": "United States",
    "san diego": "United States", "dallas": "United States",
    "houston": "United States", "miami": "United States",
    "phoenix": "United States", "philadelphia": "United States",
    "manchester": "United Kingdom", "birmingham": "United Kingdom",
    "edinburgh": "United Kingdom", "glasgow": "United Kingdom",
    "bristol": "United Kingdom", "leeds": "United Kingdom",
    "cambridge": "United Kingdom", "oxford": "United Kingdom",
    "munich": "Germany", "hamburg": "Germany", "frankfurt": "Germany",
    "cologne": "Germany", "stuttgart": "Germany",
    "amsterdam": "Netherlands", "rotterdam": "Netherlands",
    "utrecht": "Netherlands", "eindhoven": "Netherlands",
    "paris": "France", "lyon": "France", "toulouse": "France",
    "vancouver": "Canada", "montreal": "Canada", "ottawa": "Canada",
    "calgary": "Canada", "waterloo": "Canada",
    "sydney": "Australia", "melbourne": "Australia", "brisbane": "Australia",
    "perth": "Australia", "canberra": "Australia",
    "abu dhabi": "UAE", "sharjah": "UAE", "riyadh": "Saudi Arabia",
    "jeddah": "Saudi Arabia", "doha": "Qatar", "manama": "Bahrain",
    "kuala lumpur": "Malaysia", "jakarta": "Indonesia",
    "manila": "Philippines", "bangkok": "Thailand",
    "ho chi minh city": "Vietnam", "hanoi": "Vietnam",
    "tokyo": "Japan", "osaka": "Japan", "seoul": "South Korea",
    "hong kong": "Hong Kong", "shanghai": "China", "beijing": "China",
    "tel aviv": "Israel", "dublin": "Ireland", "zurich": "Switzerland",
    "geneva": "Switzerland", "vienna": "Austria", "stockholm": "Sweden",
    "oslo": "Norway", "copenhagen": "Denmark", "helsinki": "Finland",
    "warsaw": "Poland", "krakow": "Poland", "prague": "Czechia",
    "lisbon": "Portugal", "madrid": "Spain", "barcelona": "Spain",
    "milan": "Italy", "rome": "Italy", "istanbul": "Turkey",
    "cairo": "Egypt", "lagos": "Nigeria", "nairobi": "Kenya",
    "cape town": "South Africa", "johannesburg": "South Africa",
    "sao paulo": "Brazil", "mexico city": "Mexico",
    "buenos aires": "Argentina", "santiago": "Chile", "bogota": "Colombia",
    "auckland": "New Zealand", "wellington": "New Zealand",
    "colombo": "Sri Lanka", "dhaka": "Bangladesh", "kathmandu": "Nepal",
    "karachi": "Pakistan", "lahore": "Pakistan", "islamabad": "Pakistan",
}

# Country -> the location strings a profile in that country actually shows (E7).
# Used as a POSITIVE OR-group in the Tier-2 catch-all: "somewhere in India"
# rather than "not in any of nine other countries". The old negative form was
# self-defeating — a Bangalore engineer who did a US master's, lists a US
# employer, or writes "distributed teams across the United States" was excluded
# by -"United States" — and it spent ~11 words of the 32-word budget to do it.
COUNTRY_MARKERS: dict[str, list[str]] = {
    "India": ["India", "Bengaluru", "Bangalore", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"],
    "United States": ["United States", "USA", "California", "New York", "San Francisco", "Texas", "Seattle", "Austin"],
    "United Kingdom": ["United Kingdom", "London", "England", "UK"],
    "Germany": ["Germany", "Berlin", "Munich", "Hamburg"],
    "Singapore": ["Singapore"],
    "UAE": ["Dubai", "Abu Dhabi", "United Arab Emirates"],
    "Canada": ["Canada", "Toronto", "Vancouver", "Montreal"],
    "Australia": ["Australia", "Sydney", "Melbourne"],
    "Netherlands": ["Netherlands", "Amsterdam"],
    "France": ["France", "Paris"],
    "Ireland": ["Ireland", "Dublin"],
    "Switzerland": ["Switzerland", "Zurich", "Geneva"],
    "Japan": ["Japan", "Tokyo"],
    "South Korea": ["South Korea", "Seoul"],
    "Israel": ["Israel", "Tel Aviv"],
    "Poland": ["Poland", "Warsaw", "Krakow"],
    "Spain": ["Spain", "Madrid", "Barcelona"],
    "Brazil": ["Brazil", "Sao Paulo"],
    "Mexico": ["Mexico", "Mexico City", "Guadalajara"],
    "Philippines": ["Philippines", "Manila"],
    "Malaysia": ["Malaysia", "Kuala Lumpur"],
    "Indonesia": ["Indonesia", "Jakarta"],
    "Vietnam": ["Vietnam", "Ho Chi Minh City", "Hanoi"],
    "Pakistan": ["Pakistan", "Karachi", "Lahore"],
    "Sri Lanka": ["Sri Lanka", "Colombo"],
    "Bangladesh": ["Bangladesh", "Dhaka"],
    "Saudi Arabia": ["Saudi Arabia", "Riyadh"],
    "Qatar": ["Qatar", "Doha"],
    "Nigeria": ["Nigeria", "Lagos"],
    "Kenya": ["Kenya", "Nairobi"],
    "South Africa": ["South Africa", "Cape Town", "Johannesburg"],
    "New Zealand": ["New Zealand", "Auckland"],
}

# Common noise that should never match a real hire for a professional role.
# Kept short — every negative term consumes Google's ~32-word query budget, and
# the tail of a long query gets silently truncated.
DEFAULT_EXCLUSIONS = [
    "intern", "student", "fresher", "trainee",
]

# Action verbs signalling the actual "ask" of the role — used to build
# responsibility-flavoured query variants.
ASK_VERBS = [
    "build", "design", "develop", "scale", "architect", "lead", "own",
    "implement", "ship", "launch", "improve", "optimize", "drive",
]

# Role-title synonyms: canonical term -> alternative phrasings a candidate's
# LinkedIn headline may use. Keeps title OR-groups honest without exploding
# query size (each expands to at most a handful of phrasings).
TITLE_SYNONYMS: dict[str, list[str]] = {
    "machine learning": ["Machine Learning", "ML", "AI", "Artificial Intelligence", "Deep Learning"],
    "generative ai": ["Generative AI", "GenAI", "LLM", "Large Language Models", "AI", "Machine Learning"],
    "artificial intelligence": ["AI", "Machine Learning", "ML", "Deep Learning"],
    "deep learning": ["Deep Learning", "Machine Learning", "ML", "AI"],
    "data scientist": ["Data Scientist", "Data Science", "Machine Learning Scientist", "ML Scientist"],
    "ai": ["AI", "ML", "Machine Learning", "Artificial Intelligence"],
    "ml": ["ML", "Machine Learning", "AI", "Deep Learning"],
    "genai": ["GenAI", "Generative AI", "LLM", "Large Language Models", "AI"],
    "llm": ["LLM", "Large Language Models", "Generative AI", "GenAI"],
    "generative": ["Generative", "GenAI", "AI"],
    "devops": ["DevOps", "Site Reliability", "SRE", "Cloud Engineer", "Platform Engineer"],
    "react native": ["React Native", "Mobile Developer", "Flutter Developer", "Cross-Platform Developer"],
    "computer vision": ["Computer Vision", "Vision Engineer", "AI Vision", "CV Engineer"],
    "backend": ["Backend", "Back-End", "Back End"],
}

# Hierarchical title expansion matrix: baseline title -> standard industry
# equivalents used by specific companies. Fixes the title-vocabulary bottleneck
# so a "Data Scientist" search also matches "Applied Scientist" (Amazon),
# "Research Scientist" (OpenAI/Meta) and "Machine Learning Scientist". Keys are
# matched against the full (prefix-stripped) title, longest key first.
INDUSTRY_TITLE_MAP: dict[str, list[str]] = {
    "data scientist": [
        "Applied Scientist", "Research Scientist", "Machine Learning Scientist",
        "ML Scientist", "Research Engineer",
    ],
    "machine learning engineer": [
        "ML Engineer", "Applied Scientist", "Research Engineer", "AI Engineer",
    ],
    "data engineer": ["Analytics Engineer", "Big Data Engineer", "ETL Engineer", "Data Infrastructure Engineer"],
    "devops engineer": [
        "Site Reliability Engineer", "SRE", "Platform Engineer", "Cloud Engineer",
        "Infrastructure Engineer", "Reliability Engineer",
    ],
    "react native developer": ["Mobile Developer", "Flutter Developer", "Cross-Platform Developer"],
    "frontend developer": ["UI Engineer", "Web Developer", "JavaScript Engineer", "Frontend Engineer"],
    "backend engineer": ["Backend Developer", "Server-Side Engineer", "API Engineer"],
    "software engineer": ["Software Developer", "Application Engineer", "Full-Stack Engineer", "SWE"],
    "product designer": ["UX Designer", "UI Designer", "Interaction Designer", "Product Designer"],
    "data analyst": ["Business Intelligence Analyst", "BI Analyst", "Analytics Engineer"],
    "application security engineer": [
        "Application Security Engineer", "AppSec Engineer", "Security Engineer",
        "Application Security Specialist", "Product Security Engineer",
    ],
    "security engineer": [
        "Security Engineer", "Application Security Engineer", "AppSec Engineer",
        "Offensive Security Engineer", "Security Researcher",
    ],
    "devsecops engineer": [
        "DevSecOps Engineer", "Security Engineer", "Cloud Security Engineer",
        "Application Security Engineer",
    ],
}

# Role nouns that combine with a domain qualifier to form a headline.
ROLE_NOUNS = [
    "Engineer", "Developer", "Scientist", "Architect", "Designer",
    "Researcher", "Analyst", "Specialist",
]

# Seniority prefixes kept at the front of every title variant.
SENIORITY_PREFIXES = ["Senior", "Staff", "Principal", "Lead", "Head of", "Director"]

# Filler adjectives a JD wraps around the real title ("we are looking for an
# experienced Senior ML Engineer"). Stripped from the front of the parsed title
# so "Senior" leads the phrase and stays a detectable seniority prefix — see
# _strip_title_noise for why leaving them in fills the search with junior hits.
TITLE_NOISE_ADJECTIVES = {
    "experienced", "passionate", "talented", "seasoned", "skilled",
    "motivated", "dynamic", "dedicated", "enthusiastic", "exceptional",
    "highly", "proven", "accomplished", "results-driven", "hands-on",
    "an", "a", "the",
}

# Terms that add no discriminating power to a Boolean query (dilute results).
GENERIC_ROLE_TERMS = {
    "engineer", "developer", "scientist", "architect", "designer",
    "manager", "analyst", "professional", "specialist", "engineers", "developer ",
}

# Offline JD completion (Level B). When a JD is thin — the recruiter typed
# "Senior ML Engineer, Python" and little else — the AI infers the tools a role
# like that obviously implies. This map is the no-key fallback that runs when no
# LLM key is set (the LLM path does its own, richer inference). Keyed by a role
# phrase matched anywhere in the title; the value is the {category: [skills]} the
# role typically requires. Inference NEVER overwrites a stated skill — anything
# the JD already names is subtracted before these are offered (see _infer_skills)
# — and the recruiter can strike any wrong guess before the search runs.
ROLE_SKILL_HINTS: list[tuple[tuple[str, ...], dict[str, list[str]]]] = [
    (
        ("machine learning", "ml engineer", "ml scientist", "ai engineer"),
        {
            "data_science": ["machine learning", "pytorch", "tensorflow", "deep learning"],
            "python": ["python"],
            "cloud": ["aws", "docker"],
        },
    ),
    (
        ("generative ai", "genai", "llm", "nlp"),
        {
            "data_science": [
                "llm", "large language models", "rag", "langchain",
                "transformers", "fine-tuning", "prompt engineering",
            ],
            "python": ["python"],
        },
    ),
    (
        ("data scientist", "data science"),
        {
            "data_science": ["machine learning", "pandas", "scikit-learn", "numpy"],
            "python": ["python"],
            "backend": ["sql"],
        },
    ),
    (
        ("computer vision", "cv engineer"),
        {
            "data_science": ["computer vision", "opencv", "pytorch", "object detection"],
            "python": ["python"],
        },
    ),
    (
        ("backend", "back-end", "back end"),
        {
            "python": ["python"],
            "backend": ["api", "rest", "postgresql", "microservices"],
            "cloud": ["docker", "aws"],
        },
    ),
    (
        ("frontend", "front-end", "front end"),
        {
            "javascript": ["javascript", "typescript", "react"],
            "frontend": ["html", "css"],
        },
    ),
    (
        ("full stack", "fullstack", "full-stack"),
        {
            "javascript": ["javascript", "typescript", "react", "node.js"],
            "backend": ["api", "rest", "postgresql"],
            "cloud": ["docker"],
        },
    ),
    (
        ("devops", "sre", "site reliability", "platform engineer"),
        {
            "cloud": ["aws", "kubernetes", "docker", "terraform"],
            "devops": ["ci/cd", "monitoring", "observability"],
        },
    ),
    (
        ("mobile", "ios engineer", "android engineer"),
        {
            "mobile": ["swift", "kotlin", "react native"],
        },
    ),
    (
        ("security", "appsec", "penetration"),
        {
            "security": ["owasp", "penetration testing", "threat modeling", "sast"],
        },
    ),
]

# A JD with at least this many stated skills is treated as complete — no
# inference is offered. Only genuinely thin JDs get completed, so a fully-written
# JD is left exactly as the recruiter wrote it.
INFERENCE_SKILL_THRESHOLD = 4

# Job-board / irrelevant-result negatives that belong on every query so we do
# not surface LinkedIn *job listings* instead of candidate profiles. Kept tight
# to stay inside Google's ~32-word query budget.
JOB_BOARD_NEGATIVES = [
    '-intitle:"jobs"',
    '-inurl:"/jobs/"',
    '-intitle:"hiring"',
]

# --------------------------------------------------------------------------
# Google's query word budget (E1).
#
# Google reads about the first 32 words of a query and silently discards the
# rest — no error, no warning, just a narrower search than the one we wrote.
# Several caps in this module were chosen "to stay inside the budget" but
# nothing ever added them up, so the flagship query was 66 words: the location
# bucket, every negative and three of four skill groups sat in the discarded
# tail. Enforced now by _fit_to_budget, which drops whole buckets by priority
# until the query fits, and by a test that asserts the invariant.
# --------------------------------------------------------------------------
QUERY_WORD_BUDGET = 32
# xray_search prepends "site:linkedin.com/in/" to every query it runs, and that
# operator counts against the same budget. Reserve it here so the builder's
# output is measured the way Google will measure it.
SCOPE_RESERVE_WORDS = 1
QUERY_BODY_BUDGET = QUERY_WORD_BUDGET - SCOPE_RESERVE_WORDS

# Drop order once a query overflows: the higher the rank, the sooner that bucket
# is sacrificed. RANK_HEAD is the bucket that gives the query its identity (the
# title group, or whatever leads a title-less variant) and is never dropped.
# Location and the job-board negative outrank the secondary skill groups on
# purpose — a query that reaches Google with a fourth skill group but no city
# and no -intitle:"jobs" is not the query we meant to ask. Ranks are spaced so
# repeated buckets (the 2nd, 3rd, 4th skill group) can be ordered among
# themselves without colliding with the next category.
RANK_HEAD = 0
RANK_LOCATION = 10
# Tier-2's positive country group is that tier's location bucket — there is no
# city in Tier-2, so this is the only thing keeping the search locally relevant.
# It ranks beside RANK_LOCATION for the same reason: a catch-all query that
# reaches Google with a fourth skill group but nothing tying it to the country
# is not the query we meant to ask. (It replaced nine country negatives, which
# ranked last of all and cost ~11 words — E7.)
RANK_COUNTRY_POS = 15
RANK_PRIMARY_SKILLS = 20
RANK_JOB_BOARD_NEG = 30
# Seniority is one word and does the same work as -intern -student -fresher put
# together, so it outranks the JD exclusions.
RANK_SENIORITY = 40
RANK_JD_NEG = 50
RANK_SECONDARY_SKILLS = 60
RANK_EXTRA_JOB_BOARD_NEG = 80
RANK_EXTRA_JD_NEG = 90

# The title OR-group is narrowed rather than dropped when a query overruns (see
# _fit_to_budget). Two phrasings is the floor: one is the literal JD title, the
# second is the most common alternative headline for the same role, and below
# that the OR-group stops earning its parentheses.
HEAD_MIN_OR_TERMS = 2

# How many searches each tier is allowed to spend. Every slot is a paid SERP
# call, so a slot filled by a duplicate is money for nothing (E3).
TIER1_QUERY_LIMIT = 8
TIER2_QUERY_LIMIT = 4
# Slots held back for the ask-verb variants ("hiring" + role noun and friends).
# They used to be generated and then never reach a SERP: the structured cores
# filled all eight slots first whenever the JD had three or more skill groups,
# which is most JDs (E4). Two, not four — the ask phrasing is a recall bet, and
# the structured queries are still where the precision lives.
ASK_RESERVED_SLOTS = 2


@dataclass
class ParsedJob:
    title: str
    seniority: str | None = None
    skills: dict[str, list[str]] = field(default_factory=dict)
    # Skills the AI added to complete a thin JD. Kept apart from ``skills`` (what
    # the JD actually stated) so the UI can show provenance and the recruiter can
    # strike any wrong guess. The Boolean builder searches on stated + inferred
    # together (see ``all_skills``), but the split is preserved everywhere else.
    inferred_skills: dict[str, list[str]] = field(default_factory=dict)
    years_experience: int | None = None
    location_constraints: str | None = None
    location_strategy: dict[str, Any] = field(default_factory=dict)
    keywords: list[str] = field(default_factory=list)
    exclusions: list[str] = field(default_factory=list)
    xray_queries: list[str] = field(default_factory=list)
    xray_queries_tier2: list[str] = field(default_factory=list)

    def all_skills(self) -> dict[str, list[str]]:
        """Stated + inferred skills merged for the Boolean builder.

        The builder searches on both, but ``skills`` and ``inferred_skills`` stay
        separate in storage and in the UI. Merge is per-category, de-duplicated,
        stated-first so a term written in the JD is never dropped for an inferred
        duplicate.
        """
        merged: dict[str, list[str]] = {
            cat: list(terms) for cat, terms in self.skills.items()
        }
        for cat, terms in self.inferred_skills.items():
            bucket = merged.setdefault(cat, [])
            for term in terms:
                if term not in bucket:
                    bucket.append(term)
        return merged

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "seniority": self.seniority,
            "skills": self.skills,
            "inferred_skills": self.inferred_skills,
            "years_experience": self.years_experience,
            "location_constraints": self.location_constraints,
            "location_strategy": self.location_strategy,
            "keywords": self.keywords,
            "exclusions": self.exclusions,
            "xray_queries": self.xray_queries,
            "xray_queries_tier2": self.xray_queries_tier2,
        }

    def bucket_breakdown(self) -> dict[str, Any]:
        """Return the v2 4-bucket structure of the Boolean engine.

        Mirrors the updated JSON schema: ``platform`` (target site),
        ``job_titles`` (primary + industry synonyms + abbreviations),
        ``location_strategy`` (two-tier cascade control), ``skill_groups``
        (AND-joined categories with OR'ed keywords), and ``exclusions``
        (system filters + JD-derived negatives).
        """
        variants = _title_variants(self.title)
        synonyms, abbreviations = _split_title_variants(self.title, variants)
        skill_groups = [
            {"group_name": name, "keywords": terms}
            for name, terms in self.all_skills().items()
            if terms
        ]
        negative_keywords = [
            f'-"{t}"' if " " in t else f"-{t}" for t in self.exclusions
        ]
        return {
            "platform": {"target_site": LINKEDIN_SUFFIX.strip()},
            "job_titles": {
                "primary_title": self.title,
                "industry_synonyms": synonyms,
                "abbreviations": abbreviations,
            },
            "location_strategy": self.location_strategy,
            "skill_groups": skill_groups,
            "exclusions": {
                "system_filters": JOB_BOARD_NEGATIVES,
                "negative_keywords": negative_keywords,
            },
        }


_SYSTEM_PROMPT = """You are an expert technical recruiter parsing job descriptions
into a search matrix for LinkedIn and web sourcing.

Return a JSON object with exactly these keys:
- "title": the exact job title (string)
- "seniority": seniority level, one of "Senior"|"Staff"|"Principal"|"Lead"|"Head of"|"Director"|"Junior"|null
- "skills": object mapping skill category -> list of specific skills
  (e.g. {"backend": ["FastAPI", "PostgreSQL"], "data_science": ["PyTorch"]})
  Include ONLY skills actually stated or clearly required in the JD text.
- "inferred_skills": object in the SAME shape as "skills", listing closely-related
  skills you are INFERRING to complete a thin job description. Rules:
    * Only infer when the JD is sparse. If the JD already lists many concrete
      skills, return an empty object {} here.
    * Infer only skills that a role with this title and these stated skills would
      almost certainly require (e.g. a "Senior ML Engineer" JD that names only
      "Python" plausibly implies PyTorch/TensorFlow, deep learning, Docker).
    * NEVER repeat a skill already present in "skills". Keep the two disjoint.
    * Be conservative — 3 to 8 inferred skills total. Do not pad.
- "years_experience": minimum years of experience required (integer or null)
- "location_constraints": required location string, or "Remote"/"Hybrid", or null
- "keywords": flat list of 10-18 high-signal search keywords (role terms, must-have
  tech, domain words). Prefer specific technologies over generic words like "engineer".
- "exclusions": list of terms to NEGATE (e.g. ["intern", "student", "fresher", "entry level"])
- "boolean_queries": exactly 8 precise Boolean X-Ray queries, each shaped for
  LinkedIn profile search. Rules:
    * Quote role titles and multi-word skills: "Machine Learning Engineer", "Large Language Models"
    * Group related skills with OR inside parentheses: (PyTorch OR TensorFlow OR "Deep Learning")
    * Add seniority when present: Senior, Staff, Principal, Lead, "Head of"
    * Add location in quotes when it is a city/country (NOT for Remote/Hybrid)
    * Add 2-4 negative terms with minus prefix: -intern -student
    * Vary the combination across the 8 queries: role+skill, skill-group+seniority,
      role+location, skill-group+location, seniority+skill-group
Return ONLY valid JSON."""


def _normalize_skills(text: str) -> dict[str, list[str]]:
    """Word-boundary skill matching — avoids ``ui`` matching inside ``suitable``."""
    lower = text.lower()
    matched: dict[str, list[str]] = {}
    for category, terms in SKILL_LEXICON.items():
        hits = [
            t
            for t in terms
            if re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", lower)
        ]
        if hits:
            matched[category] = hits
    return matched


def _skill_count(skills: dict[str, list[str]]) -> int:
    """Total distinct skills across all categories."""
    return sum(len(terms) for terms in skills.values())


def _coerce_skill_map(raw: Any) -> dict[str, list[str]]:
    """Normalise an LLM/JSON skills object into ``{category: [str, ...]}``.

    The model mostly returns the right shape, but not always — a category may
    come back as a bare string, a value may be a number, or the whole thing may
    be a flat list. Anything unusable is dropped rather than trusted, so a
    malformed field can never crash the builder downstream.
    """
    if not isinstance(raw, dict):
        return {}
    out: dict[str, list[str]] = {}
    for category, terms in raw.items():
        if not isinstance(category, str):
            continue
        if isinstance(terms, str):
            values = [terms]
        elif isinstance(terms, (list, tuple)):
            values = [str(t).strip() for t in terms if str(t).strip()]
        else:
            continue
        values = [v for v in values if v]
        if values:
            out[category] = values
    return out


def _dedupe_inferred(
    stated: dict[str, list[str]], inferred: dict[str, list[str]]
) -> dict[str, list[str]]:
    """Drop from ``inferred`` anything already stated, and de-duplicate.

    Inference exists to *widen* a thin JD, never to restate it, so a skill the
    recruiter already wrote must never resurface labelled "Added by Synergy
    Scout". Comparison is case-insensitive across every stated category — a
    stated ``python`` suppresses an inferred ``Python`` no matter which bucket
    each landed in.
    """
    stated_flat = {
        t.lower().strip() for terms in stated.values() for t in terms
    }
    cleaned: dict[str, list[str]] = {}
    for category, terms in inferred.items():
        seen: set[str] = set()
        kept: list[str] = []
        for term in terms:
            key = term.lower().strip()
            if not key or key in stated_flat or key in seen:
                continue
            seen.add(key)
            kept.append(term)
        if kept:
            cleaned[category] = kept
    return cleaned


def _infer_skills(
    title: str, stated: dict[str, list[str]]
) -> dict[str, list[str]]:
    """Offline JD completion (Level B) — the no-LLM-key fallback.

    A thin JD (fewer than ``INFERENCE_SKILL_THRESHOLD`` stated skills) gets the
    tools its role obviously implies, drawn from ``ROLE_SKILL_HINTS`` and matched
    on the title. A JD that already lists plenty of skills is left untouched.
    Anything already stated is subtracted, so the result is purely additive.
    """
    if _skill_count(stated) >= INFERENCE_SKILL_THRESHOLD:
        return {}
    lower_title = title.lower()
    merged: dict[str, list[str]] = {}
    for phrases, hint in ROLE_SKILL_HINTS:
        if not any(p in lower_title for p in phrases):
            continue
        for category, terms in hint.items():
            bucket = merged.setdefault(category, [])
            for term in terms:
                if term not in bucket:
                    bucket.append(term)
    return _dedupe_inferred(stated, merged)


def _extract_seniority(text: str, title: str) -> str | None:
    combined = f"{title} {text}".lower()
    for level in ["principal", "staff", "head of", "director", "senior", "lead"]:
        if level in combined:
            return level.title()
    return None


def _extract_exclusions(text: str) -> list[str]:
    lower = text.lower()
    extra = [
        term
        for term in ["entry level", "graduate", "junior"]
        if term in lower
    ]
    return list(dict.fromkeys([*DEFAULT_EXCLUSIONS, *extra]))


def _strip_title_noise(title: str) -> str:
    """Drop leading filler adjectives a JD wraps around the real role title.

    "experienced Senior Machine Learning Engineer" -> "Senior Machine Learning
    Engineer". JDs open with "We are looking for an experienced/passionate/
    talented …", and the intro-phrase regex below captures that adjective into
    the title because it sits before the seniority word. Left in, it becomes a
    quoted OR-variant nobody's headline contains and — worse — it pushes "Senior"
    out of the middle of the phrase, so the synonym-swapped variants silently
    drop the seniority lock and the search fills with mid/junior profiles. This
    is the single biggest contributor to the junk the user flagged, so the fix
    lives at the canonical title and both the heuristic and LLM paths run it.
    """
    words = title.split()
    while words and words[0].lower().strip(",.-") in TITLE_NOISE_ADJECTIVES:
        words.pop(0)
    return " ".join(words) or title


def _extract_role_title(raw_text: str) -> str:
    """Best-effort role title from the first meaningful line of the JD."""
    first_line = ""
    for line in raw_text.splitlines():
        line = line.strip()
        if not line:
            continue
        # Skip boilerplate lines that are clearly not the title.
        if re.search(
            r"(?i)^(key responsibilities|responsibilities|requirements|"
            r"preferred skills|what we offer|about us|location|experience|"
            r"salary|qualifications|job description|role description|"
            r"the role|you will|as a member|we will)\b",
            line,
        ):
            continue
        first_line = line
        break
    if not first_line:
        return "Untitled Role"

    # Prefer an explicit role pattern anywhere in the first line, including
    # intro phrasing like "We are seeking a Senior Application Security
    # Engineer to secure..." — the title is the role phrase right after the
    # opening filler, not the boilerplate heading line.
    for pattern in (
        # "We are seeking a Senior X Engineer to..." / "hiring an X Developer"
        (
            r"(?i)(?:seeking|hiring|looking for|recruiting|need|want|for a|for an|"
            r"we are|we're)\s+(?:a|an)\s+"
            r"(senior|staff|lead|principal|junior|head of|director)?\s*"
            r"([a-z][\w\s&\-/+.]*?)\s*"
            r"(engineer|developer|scientist|architect|designer|manager|analyst|researcher|consultant)"
            r"(?=\s*(?:,|\.|;|\(|·|–|-| to | at | for | in | with ))"
        ),
        # Plain title line: "Senior Application Security Engineer"
        (
            r"(?i)(senior|staff|lead|principal|junior|head of|director)?\s*"
            r"([a-z][\w\s&\-/+.]*?)\s*"
            r"(engineer|developer|scientist|architect|designer|manager|analyst|researcher|consultant)"
            r"(?:\s*(?:\(|·|,|\||\n|—|–|$| with | at | for | in ))"
        ),
    ):
        m = re.search(pattern, first_line)
        if m:
            parts = [p.strip() for p in m.groups() if p and p.strip()]
            title = " ".join(parts)
            return _strip_title_noise(title[:80])

    # Fall back to the whole line, trimmed at a trailing clause. Em dash and
    # pipe are here alongside the en dash because a headline like
    # "Senior ML Engineer — Ahmedabad, Gujarat" is extremely common, and without
    # them the city ended up inside the title — which then reached Google as a
    # quoted phrase nobody's profile contains, and cost ~5 words of the 32-word
    # budget to do it.
    title = re.split(r"(?i)\s+(?:with|at|for|in|—|–|\||·|-)\s+", first_line, maxsplit=1)[0]
    return _strip_title_noise(title[:80])


def _escape_term(term: str) -> str:
    """Quote multi-word terms, keep single-word bare unless it collides with
    SERP operators (AND/OR/NOT/site:)."""
    term = term.strip()
    if not term:
        return ""
    if " " in term:
        return f'"{term}"'
    if term.upper() in ("AND", "OR", "NOT"):
        return f'"{term}"'
    return term


def _location_strategy(loc: str | None) -> dict[str, Any]:
    """Resolve a parsed location into the two-tier cascade strategy.

    Returns ``{"target_cities": [...], "country_context": "India", ...}``.
    A city like "Bangalore" expands to its alias OR-group for Tier-1 and maps
    to a country context ("India") that Tier-2 searches on positively.
    Remote/Hybrid/unknown resolve to an empty strategy (no location bucket).

    Four cases, in order of how much the code knows about the place (E6):

    1. A city in ``CITY_LOCATIONS`` — full alias expansion plus its country.
    2. A city in ``CITY_COUNTRY_HINTS`` — its own name, plus its country. This
       is the case that used to fail: an unlisted city (Ahmedabad, Coimbatore,
       Kochi — most of the world) got no country context, so Tier-2 never fired
       and the one Tier-1 query demanded that exact city string on the profile.
       Anyone whose location field says only "India", or a neighbouring city,
       was silently excluded.
    3. A bare country name — no city bucket to build, but the country is known,
       so Tier-2 has something to search on.
    4. Genuinely unrecognised — search the literal string, no fallback. There is
       nothing honest to widen to.
    """
    if not loc:
        return {
            "target_cities": [],
            "country_context": None,
            "allow_no_location_fallback": True,
        }
    l = loc.strip().lower()
    if l in ("remote", "hybrid"):
        return {
            "target_cities": [],
            "country_context": None,
            "allow_no_location_fallback": True,
        }
    for city, info in CITY_LOCATIONS.items():
        if l == city.lower() or l in [a.lower() for a in info["aliases"]]:
            aliases = [a.title() for a in info["aliases"]]
            if l != city.lower() and city not in aliases:
                aliases.insert(0, city.title())
            return {
                "target_cities": aliases,
                "country_context": info["country"],
                "allow_no_location_fallback": True,
            }

    # A bare country name: no city to search on, but Tier-2 can still work.
    for country in COUNTRY_MARKERS:
        if l == country.lower():
            return {
                "target_cities": [country],
                "country_context": country,
                "allow_no_location_fallback": True,
            }

    # An unlisted city we can still place on a map. "Kochi, Kerala, India" and
    # "Ahmedabad (Hybrid)" both arrive here, so match on containment with a word
    # boundary rather than equality — but only after the exact-match passes
    # above, so a listed city is never shadowed by a substring.
    hint = _country_for_city(l)
    if hint:
        return {
            "target_cities": [loc.strip()],
            "country_context": hint,
            "allow_no_location_fallback": True,
        }

    # Genuinely unknown: the literal string, and no Tier-2 to widen into.
    return {
        "target_cities": [loc],
        "country_context": None,
        "allow_no_location_fallback": False,
    }


def _country_for_city(lowered_loc: str) -> str | None:
    """Look up the country for an unlisted city mentioned in ``lowered_loc``.

    Longest key first, so "navi mumbai" is not resolved by "mumbai" and
    "greater noida" is not resolved by "noida". Word-boundary matched, so
    "goa" does not fire on "Goalpara".
    """
    for city in sorted(CITY_COUNTRY_HINTS, key=len, reverse=True):
        if re.search(rf"(?<![a-z]){re.escape(city)}(?![a-z])", lowered_loc):
            return CITY_COUNTRY_HINTS[city]
    for country in sorted(COUNTRY_MARKERS, key=len, reverse=True):
        if re.search(rf"(?<![a-z]){re.escape(country.lower())}(?![a-z])", lowered_loc):
            return country
    return None


def _country_positive_group(country: str, *, max_terms: int = 4) -> str:
    """A positive OR-group of location markers for the Tier-2 catch-all (E7).

    Replaces the old ``_country_negatives``, which negated one marker per
    *other* country: nine terms, ~11 words of the 32-word budget, and
    self-defeating. ``-"United States"`` excludes a Bangalore engineer who did a
    US master's, lists a US employer, or writes "distributed teams across the
    United States" — all common, none of them evidence about where the person
    lives. Negating nine countries is a weak proxy for "in India"; asking for
    India is the direct question, and costs a third of the words.

    Capped at ``max_terms``: the country name plus its largest metros is where
    the signal is, and Tier-2 still has to leave room for the skill groups.
    """
    markers = COUNTRY_MARKERS.get(country)
    if not markers:
        for name, terms in COUNTRY_MARKERS.items():
            if name.lower() == country.lower():
                markers = terms
                break
    if not markers:
        return ""
    kept = [_escape_term(m) for m in markers[:max_terms] if m]
    if not kept:
        return ""
    return kept[0] if len(kept) == 1 else "(" + " OR ".join(kept) + ")"


def _split_title_variants(
    primary: str, variants: list[str]
) -> tuple[list[str], list[str]]:
    """Split expanded titles into industry synonyms vs abbreviations.

    A variant is an *abbreviation* when it is strictly shorter than the primary
    (e.g. "ML Engineer" for "Machine Learning Engineer", "SRE" for "Site
    Reliability Engineer") or swaps in acronym tokens (AI, ML, CV, SRE, LLM).
    Everything else — complete industry-equivalent titles like "Applied
    Scientist" — is an industry synonym.
    """
    acronyms = {"ai", "ml", "sre", "llm", "cv", "genai", "bi", "ui", "ux", "swe", "nlp"}
    synonyms: list[str] = []
    abbreviations: list[str] = []
    for v in variants[1:]:
        words = v.split()
        tokens = {w.lower() for w in words}
        if len(words) < len(primary.split()) or tokens & acronyms:
            abbreviations.append(v)
        else:
            synonyms.append(v)
    return synonyms, abbreviations


def _title_variants(title: str) -> list[str]:
    """Expand a role title into an OR-set of realistic headline phrasings.

    ``Senior Data Scientist`` -> ["Senior Data Scientist", "Senior Applied
    Scientist", "Senior Research Scientist", "Senior Machine Learning Scientist",
    "Senior ML Scientist", ...]

    Two layers of expansion:
    1. Qualifier synonym swaps (TITLE_SYNONYMS): "Machine Learning" -> "ML",
       "AI", "Deep Learning", so "Senior ML Engineer" catches "Senior Machine
       Learning Engineer".
    2. Industry equivalents (INDUSTRY_TITLE_MAP): a "Data Scientist" also
       matches "Applied Scientist" (Amazon), "Research Scientist" (OpenAI/Meta)
       and "Machine Learning Scientist" — the company-specific titling variants
       a bare keyword search would miss.

    The seniority prefix is detected and reapplied to every variant, so the
    OR-group stays seniority-aware but a headline that omits the prefix still
    matches.
    """
    title = title.strip()
    prefix = ""
    for p in SENIORITY_PREFIXES:
        if title.lower().startswith(p.lower() + " "):
            prefix = p
            title = title[len(p) :].strip()
            break

    # Identify the role noun (e.g. Engineer) and the domain qualifier(s).
    role_noun = ""
    qualifier = title
    for noun in ROLE_NOUNS:
        idx = title.rfind(noun)
        if idx != -1 and (idx == 0 or title[idx - 1] in " -"):
            role_noun = noun
            qualifier = title[:idx].strip(" -")
            break

    # Swap the qualifier's domain terms with synonyms to catch headline aliases.
    domains: list[str] = [qualifier]
    ql = qualifier.lower()
    for src, alts in sorted(TITLE_SYNONYMS.items(), key=lambda kv: len(kv[0]), reverse=True):
        if src in ql:
            for alt in alts:
                if alt.lower() != ql and alt not in domains:
                    domains.append(alt)
                    if len(domains) >= 6:
                        break
        if len(domains) >= 6:
            break
    if len(domains) >= 2 and qualifier not in domains:
        domains[0] = qualifier  # keep the exact qualifier first

    variants: list[str] = []
    for d in domains[:6]:
        if role_noun:
            if d.lower().endswith(role_noun.lower()) or d.lower().endswith(
                role_noun.lower() + "s"
            ):
                # The swapped qualifier is already a complete title
                # (e.g. "Mobile Developer" for "React Native Developer").
                variants.append(f"{prefix} {d}".strip() if prefix else d)
            else:
                variants.append(f"{prefix} {d} {role_noun}".strip() if prefix else f"{d} {role_noun}")
        else:
            variants.append(f"{prefix} {d}".strip() if prefix else d)

    # Layer 2: industry-equivalent complete titles (Applied/Research Scientist,
    # SRE, Platform Engineer, ...). Full-title additions, so no role-noun merge.
    stripped = title.lower()
    for src, equivalents in sorted(
        INDUSTRY_TITLE_MAP.items(), key=lambda kv: len(kv[0]), reverse=True
    ):
        if src in stripped:
            has_multi = any(" " in eq for eq in equivalents)
            for eq in equivalents:
                # Drop bare single-token abbreviations (SRE, SWE) when a longer
                # equivalent already carries the meaning — avoids "Staff SRE"
                # duplicating "Staff SRE Engineer".
                if has_multi and " " not in eq:
                    continue
                if eq.lower() != stripped and f"{prefix} {eq}".strip() not in variants:
                    variants.append(f"{prefix} {eq}".strip() if prefix else eq)
            break  # one matching taxonomy entry is enough

    # Always lead with the original title.
    original = title if not prefix else f"{prefix} {title}"
    seen: set[str] = set()
    out: list[str] = []
    for v in [original, *variants]:
        # Collapse internal whitespace before deduping. A bare role noun like
        # "Engineer" has an empty qualifier, which produced " Engineer" — a
        # different dict key from "Engineer", so the OR-group came out as
        # "(Engineer OR Engineer)": a wasted term inside the tightest budget in
        # the module.
        v = " ".join(v.split())
        key = v.lower()
        if v and key not in seen:
            seen.add(key)
            out.append(v)
    # Cap at 5 variants: each quoted multi-word title consumes ~3 words of
    # Google's ~32-word budget, and a 6-title OR-group alone blows it.
    return out[:5]


def _dedupe_skills(skills: dict[str, list[str]]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for group in skills.values():
        for s in group:
            if s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
    return out


def _skill_or_groups(
    skills: dict[str, list[str]],
    *,
    max_groups: int = 4,
    per_group: int = 4,
) -> list[str]:
    """Build AND-joined OR-groups from the categorized skill matrix.

    Mirrors the ``skill_groups`` bucket of the Boolean engine: every category
    (e.g. "Generative AI Concepts", "Tech Stack") becomes its own parenthesised
    OR-group, and categories are joined with AND — a candidate must touch the
    role AND at least one term from each required cluster. Interchangeable
    skills (PyTorch vs TensorFlow) live in the same group; distinct domains
    (LLM concepts vs cloud tooling) stay in separate groups.

    Single-skill categories are must-haves, so they are folded into the last
    group as extra OR terms rather than being dropped.
    """
    categories = [list(dict.fromkeys(terms)) for terms in skills.values() if terms]
    groups: list[str] = []
    leftovers: list[str] = []
    for terms in categories:
        if len(terms) < 2:
            leftovers.append(_escape_term(terms[0]))
            continue
        if len(groups) >= max_groups:
            leftovers.extend(_escape_term(s) for s in terms)
            continue
        for i in range(0, min(len(terms), per_group * 2), per_group):
            bucket = terms[i : i + per_group]
            if len(bucket) >= 2:
                groups.append("(" + " OR ".join(_escape_term(s) for s in bucket) + ")")
            if len(groups) >= max_groups:
                break
    if leftovers:
        if groups:
            terms = [t for t in groups[-1][1:-1].split(" OR ") if t] + leftovers
            groups[-1] = "(" + " OR ".join(terms[: per_group + 1]) + ")"
        else:
            groups.append("(" + " OR ".join(leftovers[:per_group]) + ")")
    return groups


def count_query_words(query: str) -> int:
    """Count the query the way a SERP does: whitespace-separated tokens.

    Operators, parentheses and negatives all count — Google does not give
    ``-intitle:"jobs"`` a discount for being punctuation. A quoted phrase is
    the one case where the count is arguable; each word inside the quotes is
    counted separately, which is the conservative reading and the one the
    caps elsewhere in this module were written against.
    """
    return len(query.split())


def _or_terms(group: str) -> list[str]:
    """Split a parenthesised OR-group back into its terms, or [] if not one."""
    if not (group.startswith("(") and group.endswith(")") and " OR " in group):
        return []
    return [t for t in group[1:-1].split(" OR ") if t]


def _narrow_or_group(group: str, keep: int) -> str:
    """Return ``group`` with only its first ``keep`` OR terms.

    Narrowing to one term drops the parentheses — ``(Engineer)`` and
    ``Engineer`` search identically, and the two brackets are two characters of
    noise in the tightest budget in the module.
    """
    terms = _or_terms(group)
    if not terms or keep >= len(terms):
        return group
    kept = terms[: max(keep, 1)]
    return kept[0] if len(kept) == 1 else "(" + " OR ".join(kept) + ")"


def _fit_to_budget(buckets: list[tuple[int, str]], budget: int = QUERY_BODY_BUDGET) -> str:
    """Assemble ``buckets`` into a query that fits inside ``budget`` words.

    Each bucket is ``(rank, text)``. Whole buckets are dropped — highest rank
    first — until the rendered string fits, because half a bucket is usually
    worse than none: an OR-group with two of its four skills removed quietly
    changes what the query requires, while a dropped group is a known trade.

    The head is the exception, and it has to be. A 5-variant title group like
    ``("Senior Machine Learning Engineer" OR "Senior ML Engineer" OR ...)`` is
    25 words on its own, so dropping buckets around it leaves a query with a
    title and nothing else — no skills, which is not a search for this job, and
    byte-identical to the deliberately-broad title-only query further down the
    matrix. Its variants are all names for the same role, so narrowing it to the
    two closest phrasings costs far less than losing the primary skill group.
    That is why the head is narrowed first, down to
    ``HEAD_MIN_OR_TERMS``, before anything is dropped.

    A head that still overruns the budget alone is narrowed to a single term and
    then returned over-length rather than empty: a long query still searches for
    the right thing in its first 32 words, an empty one searches for nothing.
    """
    kept = list(buckets)

    def rendered() -> str:
        return _render_buckets(kept)

    # Stage 1: narrow the head OR-group before sacrificing whole buckets.
    for i, (rank, text) in enumerate(kept):
        if rank != RANK_HEAD or not _or_terms(text):
            continue
        total = len(_or_terms(text))
        for keep in range(total - 1, HEAD_MIN_OR_TERMS - 1, -1):
            if count_query_words(rendered()) <= budget:
                break
            kept[i] = (rank, _narrow_or_group(text, keep))
        break

    # Stage 2: drop buckets, worst rank first. The head never goes.
    while kept and count_query_words(rendered()) > budget:
        droppable = [b for b in kept if b[0] != RANK_HEAD]
        if not droppable:
            break
        kept.remove(max(droppable, key=lambda b: b[0]))

    # Stage 3: the head alone is over budget — narrow it as far as it goes.
    if count_query_words(rendered()) > budget:
        for i, (rank, text) in enumerate(kept):
            if rank == RANK_HEAD and _or_terms(text):
                kept[i] = (rank, _narrow_or_group(text, 1))
                break

    return rendered()


def _render_buckets(buckets: list[tuple[int, str]]) -> str:
    """Render buckets in their original order, preserving each one's joiner."""
    parts: list[str] = []
    for _rank, text in buckets:
        text = text.strip()
        if not text:
            continue
        if text.startswith(("AND ", "-")):
            # Already carries its own joiner, or is a negative (bare, no AND).
            parts.append(text)
        else:
            parts.append(f"AND {text}" if parts else text)
    rendered = " ".join(parts)
    # A dropped head-adjacent bucket can leave the string starting with AND.
    while rendered.startswith("AND "):
        rendered = rendered[4:]
    return rendered.strip()


def _build_boolean_queries(parsed: ParsedJob) -> list[str]:
    """Build precise Boolean X-Ray queries from the parsed job matrix.

    Follows the proven recruiter format:
      (Title Variant A OR Title Variant B OR ...)
        AND (Skill A OR Skill B OR ...)
        AND (Skill C OR Skill D OR ...)
        -negatives  -intitle:"jobs" -inurl:"/jobs/"

    Title variants (OR-group) catch headline phrasings like "Senior ML
    Engineer" vs "Senior Machine Learning Engineer" plus company-specific
    equivalents ("Applied Scientist", "SRE", ...). Each skill OR-group is
    AND-ed so a candidate must touch the role AND at least one term from each
    group — this is what keeps GenAI roles from returning cloud profiles.

    Two-tier location cascade (silent-exclusion fix):
      * Tier 1 (strict + localised): AND-ed city alias group — e.g.
        ("Bangalore" OR "Bengaluru"). Run first to surface explicit matches.
      * Tier 2 (catch-all fallback): NO city bucket, but negative country
        markers (e.g. -"United States" -"London") injected so results stay
        locally relevant without requiring a city name on the profile.
        Stored separately on ``ParsedJob.xray_queries_tier2`` so the caller
        can run Tier 1 first and only fall back when it comes up short.

    Every query is assembled as a list of ranked buckets and passed through
    ``_fit_to_budget``, so what leaves this function is what Google will
    actually read (E1). Buckets are dropped whole, worst-ranked first; see
    ``QUERY_WORD_BUDGET`` for why and ``RANK_*`` for the order.
    """
    # Stated + inferred skills together — inference is meant to widen a thin JD's
    # recall, so the completed set is what the search runs on.
    merged_skills = parsed.all_skills()
    skills = _dedupe_skills(merged_skills)
    if not skills:
        skills = parsed.keywords

    # Title OR-group — the original plus synonym phrasings and industry titles.
    # A single variant needs no OR-group; the parentheses would just be noise.
    title_variants = _title_variants(parsed.title)
    escaped_titles = [_escape_term(v) for v in title_variants if v]
    if len(escaped_titles) > 1:
        title_group = "(" + " OR ".join(escaped_titles) + ")"
    else:
        title_group = escaped_titles[0] if escaped_titles else ""

    # Seniority AND term (skip when the title already carries it).
    if parsed.seniority and parsed.seniority.lower() in parsed.title.lower():
        seniority = ""
    else:
        seniority = _escape_term(parsed.seniority) if parsed.seniority else ""

    # Two-tier location strategy.
    strategy = parsed.location_strategy or _location_strategy(parsed.location_constraints)
    target_cities = strategy.get("target_cities") or []
    city_group = ""
    if target_cities:
        city_group = "(" + " OR ".join(_escape_term(c) for c in target_cities[:6]) + ")"
    location_buckets = [(RANK_LOCATION, city_group)] if city_group else []

    # Tier-2's location bucket: a positive country group instead of a city (E7).
    # One bucket, ~5 words, and it asks the question we actually mean ("is this
    # person in India?") rather than nine separate denials about other places.
    country_context = strategy.get("country_context")
    country_pos_buckets: list[tuple[int, str]] = []
    if country_context and strategy.get("allow_no_location_fallback", True):
        country_group = _country_positive_group(country_context)
        if country_group:
            country_pos_buckets.append((RANK_COUNTRY_POS, country_group))

    # Negatives: JD exclusions (quoted when multi-word) + job-board noise.
    # The first two JD exclusions and the first job-board negative are the ones
    # that earn their words; the rest are the first things to go.
    neg_buckets: list[tuple[int, str]] = []
    for i, t in enumerate(parsed.exclusions):
        term = f'-"{t}"' if " " in t else f"-{t}"
        neg_buckets.append(((RANK_JD_NEG + i) if i < 2 else (RANK_EXTRA_JD_NEG + i), term))
    for i, term in enumerate(JOB_BOARD_NEGATIVES):
        rank = RANK_JOB_BOARD_NEG if i == 0 else RANK_EXTRA_JOB_BOARD_NEG + i
        neg_buckets.append((rank, term))

    # Core Concepts bucket: categorized skill clusters, AND-joined. Falls back
    # to the flat keyword list when no categories were extracted.
    #
    # ``singles`` is bound unconditionally (E5): it used to be assigned only
    # inside the ``if not or_groups`` branch below, and the ask-verb section
    # further down reads it either way — so a generic title plus categorised
    # skills raised UnboundLocalError, which Pipeline.run turned into a job
    # marked FAILED with no candidates.
    singles = [_escape_term(s) for s in skills]
    if merged_skills:
        or_groups = _skill_or_groups(merged_skills)
    else:
        or_groups = []
    if not or_groups:
        for i in range(0, min(len(singles), 12), 4):
            bucket = singles[i : i + 4]
            if len(bucket) >= 2:
                or_groups.append("(" + " OR ".join(bucket) + ")")
        if not or_groups and singles:
            or_groups.append("(" + " OR ".join(singles) + ")")

    # Core matrix: each entry is a ranked bucket list, not a finished string,
    # because the location and negative buckets have to compete with the skill
    # groups for the same 32 words.
    cores: list[list[tuple[int, str]]] = []
    # Ask-flavoured cores are kept in their own list so they can be guaranteed
    # slots (E4). Appended to the same matrix, they were generated and then
    # never used: the structured cores already filled all eight Tier-1 slots
    # whenever the JD had three or more skill groups, which is most JDs.
    ask_cores: list[list[tuple[int, str]]] = []
    seen_cores: set[str] = set()

    def add(
        head: list[str],
        groups: list[str] | None = None,
        sen: str = "",
        *,
        into: list[list[tuple[int, str]]] | None = None,
    ) -> None:
        """Register one core combination.

        ``head`` holds the buckets that give the query its identity (title
        group, or the verb + role noun of an ask variant) and are never
        dropped. ``groups`` are skill OR-groups in priority order: the first
        survives longer than the rest. ``into`` selects which matrix the core
        joins; dedupe is shared across both.
        """
        buckets: list[tuple[int, str]] = [(RANK_HEAD, h) for h in head if h]
        primary_taken = False
        for i, group in enumerate(g for g in (groups or []) if g):
            if not buckets:
                buckets.append((RANK_HEAD, group))
            elif not primary_taken:
                buckets.append((RANK_PRIMARY_SKILLS, group))
                primary_taken = True
            else:
                buckets.append((RANK_SECONDARY_SKILLS + i, group))
        if sen:
            buckets.append((RANK_SENIORITY, sen))
        key = _render_buckets(buckets)
        if key and key not in seen_cores:
            seen_cores.add(key)
            (cores if into is None else into).append(buckets)

    # A "distinctive" title is one that carries a real role noun beyond the
    # generic word ("Machine Learning Engineer", not bare "Engineer"). When we
    # have one, every query should stay title-scoped — that is what the user's
    # gold-standard query does, and dropping the title is the single biggest
    # source of junk (a PyTorch-using junior analyst matches a title-less
    # skills+location query). The title-less recall cores below are therefore
    # gated: they run only for generic titles, where the title cannot carry the
    # query on its own and recall would otherwise collapse.
    title_is_distinctive = bool(title_group) and bool(
        " ".join(
            w for w in parsed.title.lower().split() if w.lower() not in GENERIC_ROLE_TERMS
        ).strip()
    )

    # 1. Title + full skill matrix (all groups AND-ed) — the precision query.
    add([title_group], or_groups, seniority)
    # 2. Title + each skill group separately (more recall, still scoped).
    for group in or_groups:
        add([title_group], [group], seniority)
    # 3. Seniority + full skill matrix (title omitted — headline may differ).
    #    Only when the title is generic: with a distinctive title, a bare
    #    "Senior AND <skills>" query matches senior people in adjacent roles.
    if not title_is_distinctive:
        add([seniority] if seniority else [], or_groups)
    # 4. First skill group (broad net, no title). Same gate — a title-less
    #    skills+location query is the classic false-positive generator, so it is
    #    reserved for generic titles that have nothing else to search on.
    if not title_is_distinctive:
        for group in or_groups[:1]:
            add([], [group])
    # 5. Title + seniority (broadest, title-scoped).
    add([title_group], [], seniority)
    # 6. Ask-flavoured variants: action verb + role noun, so bios describing
    #    the work match even when the exact title differs. These are a RECALL
    #    bet, and they only pay off when the title is generic ("Engineer") and
    #    the structured title queries have little to grip. For a distinctive
    #    title like "Senior Machine Learning Engineer" they produced actively
    #    harmful queries — ``"build" AND "senior machine learning"`` matches any
    #    profile that happens to contain both fragments, with no seniority lock,
    #    no skill filter and no role noun. That is exactly the junk the user's
    #    own gold-standard query avoids, so we skip ask-cores whenever the title
    #    already carries a distinctive (non-generic) noun.
    ask_noun = " ".join(
        w for w in parsed.title.lower().split() if w.lower() not in GENERIC_ROLE_TERMS
    ).strip()
    if not ask_noun:
        ask_term = singles[0] if singles else ""
        if ask_term:
            for verb in ASK_VERBS[:4]:
                add([f'"{verb}"', ask_term], [], seniority, into=ask_cores)

    def assemble(extra: list[tuple[int, str]], limit: int) -> list[str]:
        """Fit each core against ``extra`` and keep the first ``limit`` distinct.

        Dedupe happens on the *fitted* string (E3): two cores that differ only
        in a clause the budget removes are the same search, and paying a SERP
        provider twice for it is the whole of that finding. The structured
        cores go first, minus a reservation for the ask variants, and anything
        the reservation does not use falls back to the structured list — so no
        slot is wasted and none of the eight is a duplicate.
        """
        out: list[str] = []
        seen: set[str] = set()

        def take(source: list[list[tuple[int, str]]], room: int) -> None:
            for core in source:
                if room <= 0:
                    return
                query = _fit_to_budget([*core, *extra])
                if query and query not in seen:
                    seen.add(query)
                    out.append(query)
                    room -= 1

        reserved = ASK_RESERVED_SLOTS if ask_cores else 0
        take(cores, max(limit - reserved, 1))
        take(ask_cores, limit - len(out))
        take(cores, limit - len(out))
        return out

    # Tier 1 (strict + localised): the city bucket competes for the budget.
    tier1 = assemble([*location_buckets, *neg_buckets], TIER1_QUERY_LIMIT)
    # Tier 2 (catch-all): same cores, no city, positive country group instead.
    tier2 = assemble([*country_pos_buckets, *neg_buckets], TIER2_QUERY_LIMIT)

    parsed.xray_queries_tier2 = tier2
    return tier1


def _heuristic_parse(raw_text: str) -> ParsedJob:
    lower = raw_text.lower()

    title = _extract_role_title(raw_text)
    skills = _normalize_skills(raw_text)
    keywords = _dedupe_skills(skills)
    seniority = _extract_seniority(raw_text, title)
    exclusions = _extract_exclusions(raw_text)

    exp_match = re.search(r"(\d{1,2})\s*\+?\s*years?", lower)
    years = int(exp_match.group(1)) if exp_match else None

    location = None
    for city, info in CITY_LOCATIONS.items():
        if any(a in lower for a in [city.lower(), *info["aliases"]]):
            location = city
            break
    if location is None:
        # An unlisted city named in the JD body (E6). Longest-first, word-bounded
        # match, so a JD for Ahmedabad or Coimbatore resolves to that city rather
        # than falling through to no location at all — which is what used to
        # happen, and it cost the run its whole Tier-2 cascade.
        for city in sorted(CITY_COUNTRY_HINTS, key=len, reverse=True):
            if re.search(rf"(?<![a-z]){re.escape(city)}(?![a-z])", lower):
                location = city.title()
                break
    if location is None:
        for marker in COUNTRY_MARKERS:
            if marker.lower() in lower:
                location = marker
                break

    parsed = ParsedJob(
        title=title,
        seniority=seniority,
        skills=skills,
        inferred_skills=_infer_skills(title, skills),
        years_experience=years,
        location_constraints=location,
        location_strategy=_location_strategy(location),
        keywords=keywords,
        exclusions=exclusions,
    )
    parsed.xray_queries = _build_boolean_queries(parsed)
    return parsed


def _split_top_level(query: str) -> list[str]:
    """Split a Boolean string on top-level ``AND`` and trailing negatives.

    Parenthesis-aware, so ``(A OR B) AND (C OR D) -intern`` yields three parts
    and an ``AND`` inside a group is left alone.
    """
    parts: list[str] = []
    depth = 0
    current: list[str] = []

    def flush() -> None:
        text = " ".join(current).strip()
        if text:
            parts.append(text)
        current.clear()

    for token in query.split():
        if depth == 0 and token.upper() == "AND":
            flush()
            continue
        if depth == 0 and token.startswith("-") and current:
            flush()
        current.append(token)
        depth = max(depth + token.count("(") - token.count(")"), 0)
        if depth == 0 and token.startswith("-"):
            flush()
    flush()
    return parts


def fit_external_query(query: str, budget: int = QUERY_BODY_BUDGET) -> str:
    """Bring a query this module did not build inside the word budget.

    The LLM path (``parse_job_description``) prefers the model's own
    ``boolean_queries`` over the builder's, and the model does not count words —
    so without this, turning on an LLM key reintroduced the exact truncation
    E1 fixed. Clauses are ranked by position: the first is the head, later
    ``AND`` clauses are the first to go, and negatives sit in between.
    """
    if count_query_words(query) <= budget:
        return query.strip()
    buckets: list[tuple[int, str]] = []
    clause_index = 0
    for part in _split_top_level(query):
        if part.startswith("-"):
            buckets.append((RANK_JD_NEG + len(buckets), part))
        elif clause_index == 0:
            buckets.append((RANK_HEAD, part))
            clause_index += 1
        elif clause_index == 1:
            buckets.append((RANK_PRIMARY_SKILLS, part))
            clause_index += 1
        else:
            buckets.append((RANK_SECONDARY_SKILLS + clause_index, part))
            clause_index += 1
    return _fit_to_budget(buckets, budget)


async def parse_job_description(raw_text: str) -> ParsedJob:
    """Parse a JD. Prefers LLM, falls back to the rule-based parser."""
    llm_result = await chat_json(_SYSTEM_PROMPT, raw_text[:12000])
    if llm_result and llm_result.get("title"):
        title = _strip_title_noise(str(llm_result["title"]))
        stated = _coerce_skill_map(llm_result.get("skills", {}))
        # The LLM is asked to complete a thin JD via "inferred_skills". Trust it
        # when it does, but never let inference restate a stated skill, and fall
        # back to the offline role hints if the model returned nothing for a JD
        # that is genuinely thin — so completion happens on either path.
        inferred = _dedupe_inferred(
            stated, _coerce_skill_map(llm_result.get("inferred_skills", {}))
        )
        if not inferred:
            inferred = _infer_skills(title, stated)
        parsed = ParsedJob(
            # Strip filler adjectives here too: the LLM echoes the JD's phrasing,
            # so "an experienced Senior ML Engineer" comes back with the same
            # leading noise the heuristic path fixes. Both paths must produce the
            # same clean, seniority-led title or the builder's variants diverge.
            title=title,
            seniority=llm_result.get("seniority"),
            skills=stated,
            inferred_skills=inferred,
            years_experience=llm_result.get("years_experience"),
            location_constraints=llm_result.get("location_constraints"),
            location_strategy=_location_strategy(llm_result.get("location_constraints")),
            keywords=[str(k) for k in llm_result.get("keywords", [])],
            exclusions=[str(e) for e in llm_result.get("exclusions", [])],
        )
        # Query ASSEMBLY stays with the deterministic builder even when the LLM
        # parsed the JD. The model reliably extracts the *fields* (title, skills,
        # seniority, location), but its hand-written Boolean strings are the
        # source of the "60% junk": query to query it drops the seniority prefix
        # ("Machine Learning Engineer" instead of "Senior Machine Learning
        # Engineer", so mid/junior profiles flood in), omits the location bucket,
        # and forgets the -intitle:"jobs" guard that keeps job *listings* out of
        # a people search. The builder's output is seniority-locked, location-
        # cascaded, budget-fitted and unit-tested — so it, not the LLM's prose,
        # is what reaches Google. (The LLM's own ``boolean_queries`` are parsed
        # but intentionally not served; ``fit_external_query`` remains for any
        # caller that opts back into external strings.)
        parsed.xray_queries = _build_boolean_queries(parsed)
        return parsed

    logger.info("jd_parser: LLM unavailable or failed — using rule-based parser")
    parsed = _heuristic_parse(raw_text)
    parsed.xray_queries = _build_boolean_queries(parsed)
    return parsed
