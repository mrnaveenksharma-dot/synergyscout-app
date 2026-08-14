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

# Structured city -> aliases + country context, so the Boolean engine can
# build a Tier-1 city-scoped query AND a Tier-2 catch-all that never requires
# a specific city on the profile (silent-exclusion fix).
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

# Country -> profile-location markers used as Tier-2 negative exclusions.
# Every marker from OTHER countries is negated so Tier-2 stays region-relevant
# without demanding a city name.
COUNTRY_MARKERS: dict[str, list[str]] = {
    "United States": ["United States", "USA", "California", "New York", "San Francisco", "Texas", "Seattle", "Austin"],
    "United Kingdom": ["United Kingdom", "London", "England", "UK"],
    "Germany": ["Germany", "Berlin", "Munich", "Hamburg"],
    "Singapore": ["Singapore"],
    "UAE": ["Dubai", "Abu Dhabi"],
    "Canada": ["Canada", "Toronto", "Vancouver"],
    "Australia": ["Australia", "Sydney", "Melbourne"],
    "Netherlands": ["Netherlands", "Amsterdam"],
    "France": ["France", "Paris"],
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

# Terms that add no discriminating power to a Boolean query (dilute results).
GENERIC_ROLE_TERMS = {
    "engineer", "developer", "scientist", "architect", "designer",
    "manager", "analyst", "professional", "specialist", "engineers", "developer ",
}

# Job-board / irrelevant-result negatives that belong on every query so we do
# not surface LinkedIn *job listings* instead of candidate profiles. Kept tight
# to stay inside Google's ~32-word query budget.
JOB_BOARD_NEGATIVES = [
    '-intitle:"jobs"',
    '-inurl:"/jobs/"',
    '-intitle:"hiring"',
]


@dataclass
class ParsedJob:
    title: str
    seniority: str | None = None
    skills: dict[str, list[str]] = field(default_factory=dict)
    years_experience: int | None = None
    location_constraints: str | None = None
    location_strategy: dict[str, Any] = field(default_factory=dict)
    keywords: list[str] = field(default_factory=list)
    exclusions: list[str] = field(default_factory=list)
    xray_queries: list[str] = field(default_factory=list)
    xray_queries_tier2: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "seniority": self.seniority,
            "skills": self.skills,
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
            for name, terms in self.skills.items()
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
            r"(?:\s*(?:\(|·|,|\||\n|$| with | at | for | in ))"
        ),
    ):
        m = re.search(pattern, first_line)
        if m:
            parts = [p.strip() for p in m.groups() if p and p.strip()]
            title = " ".join(parts)
            return title[:80]

    # Fall back to the whole line, trimmed at a trailing clause.
    title = re.split(r"(?i)\s+(?:with|at|for|in|–|-)\s+", first_line, maxsplit=1)[0]
    return title[:80]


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
    to a country context ("India") for Tier-2's negative country exclusions.
    Remote/Hybrid/unknown resolve to an empty strategy (no location bucket).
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
    # A bare country or an unknown location: treat as a single target term with
    # no Tier-2 city fallback (there is no city to drop).
    return {
        "target_cities": [loc],
        "country_context": None,
        "allow_no_location_fallback": False,
    }


def _country_negatives(country: str) -> list[str]:
    """Negative country markers for Tier-2 catch-all queries.

    Negates every marker from countries OTHER than ``country`` so the query
    stays locally relevant without requiring a city name on the profile. Only
    the country-level marker per foreign country is used (city-level markers
    are skipped) to conserve Google's ~32-word query budget.
    """
    negs: list[str] = []
    for other, markers in COUNTRY_MARKERS.items():
        if other.lower() == country.lower():
            continue
        m = markers[0]
        term = f'-"{m}"' if " " in m else f"-{m}"
        if term not in negs:
            negs.append(term)
    return negs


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
        key = v.lower()
        if key not in seen:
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
    """
    skills = _dedupe_skills(parsed.skills)
    if not skills:
        skills = parsed.keywords

    # Title OR-group — the original plus synonym phrasings and industry titles.
    title_variants = _title_variants(parsed.title)
    title_group = "(" + " OR ".join(_escape_term(v) for v in title_variants) + ")"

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

    # Tier-2 country negatives (no city bucket, keep locally relevant).
    country_context = strategy.get("country_context")
    country_neg = ""
    if country_context and strategy.get("allow_no_location_fallback", True):
        negs = _country_negatives(country_context)
        if negs:
            country_neg = " " + " ".join(negs)

    # Negatives: JD exclusions (quoted when multi-word) + job-board noise.
    exclusions: list[str] = []
    for t in parsed.exclusions:
        if " " in t:
            exclusions.append(f'-"{t}"')
        else:
            exclusions.append(f"-{t}")
    neg_phrase = " " + " ".join([*exclusions, *JOB_BOARD_NEGATIVES])

    # Core Concepts bucket: categorized skill clusters, AND-joined. Falls back
    # to the flat keyword list when no categories were extracted.
    if isinstance(parsed.skills, dict) and parsed.skills:
        or_groups = _skill_or_groups(parsed.skills)
    else:
        or_groups = []
    if not or_groups:
        singles = [_escape_term(s) for s in skills]
        for i in range(0, min(len(singles), 12), 4):
            bucket = singles[i : i + 4]
            if len(bucket) >= 2:
                or_groups.append("(" + " OR ".join(bucket) + ")")
        if not or_groups and singles:
            or_groups.append("(" + " OR ".join(singles) + ")")

    # Core matrix (no location bucket): every combination the engine tries.
    cores: list[str] = []

    def add(*parts: str) -> None:
        expr = " AND ".join(p for p in parts if p)
        if expr and expr not in cores:
            cores.append(expr)

    # 1. Title + full skill matrix (all groups AND-ed) — the precision query.
    add(title_group, *or_groups, seniority)
    # 2. Title + each skill group separately (more recall, still scoped).
    for group in or_groups:
        add(title_group, group, seniority)
    # 3. Seniority + full skill matrix (title omitted — headline may differ).
    add(seniority, *or_groups)
    # 4. First skill group (broad net, no title).
    for group in or_groups[:1]:
        add(group)
    # 5. Title + seniority (broadest, title-scoped).
    add(title_group, seniority)
    # 6. Ask-flavoured variants: action verb + role noun, so bios describing
    #    the work match even when the exact title differs.
    ask_noun = " ".join(
        w for w in parsed.title.lower().split() if w.lower() not in GENERIC_ROLE_TERMS
    ).strip() or " ".join(singles[:2])
    for verb in ASK_VERBS[:4]:
        add(f'"{verb}"', _escape_term(ask_noun), seniority)

    def render(core: str, location: str) -> str:
        return f"{core} AND {location}" if location else core

    # Tier 1 (strict + localised): city bucket AND-ed in, capped at 8.
    tier1: list[str] = []
    for core in cores:
        expr = render(core, city_group)
        if expr and f"{expr}{neg_phrase}" not in tier1:
            tier1.append(f"{expr}{neg_phrase}")
        if len(tier1) >= 8:
            break

    # Tier 2 (catch-all): same core matrix, no city, country negatives injected.
    tier2: list[str] = []
    for core in cores:
        expr = render(core, "")
        if expr and f"{expr}{country_neg}{neg_phrase}" not in tier2:
            tier2.append(f"{expr}{country_neg}{neg_phrase}")
        if len(tier2) >= 4:
            break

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
        for marker in COUNTRY_MARKERS:
            if marker.lower() in lower:
                location = marker
                break

    parsed = ParsedJob(
        title=title,
        seniority=seniority,
        skills=skills,
        years_experience=years,
        location_constraints=location,
        location_strategy=_location_strategy(location),
        keywords=keywords,
        exclusions=exclusions,
    )
    parsed.xray_queries = _build_boolean_queries(parsed)
    return parsed


async def parse_job_description(raw_text: str) -> ParsedJob:
    """Parse a JD. Prefers LLM, falls back to the rule-based parser."""
    llm_result = await chat_json(_SYSTEM_PROMPT, raw_text[:12000])
    if llm_result and llm_result.get("title"):
        parsed = ParsedJob(
            title=str(llm_result["title"]),
            seniority=llm_result.get("seniority"),
            skills=llm_result.get("skills", {}),
            years_experience=llm_result.get("years_experience"),
            location_constraints=llm_result.get("location_constraints"),
            location_strategy=_location_strategy(llm_result.get("location_constraints")),
            keywords=[str(k) for k in llm_result.get("keywords", [])],
            exclusions=[str(e) for e in llm_result.get("exclusions", [])],
        )
        parsed.xray_queries = llm_result.get("boolean_queries") or _build_boolean_queries(parsed)
        if not parsed.xray_queries:
            parsed.xray_queries = _build_boolean_queries(parsed)
        return parsed

    logger.info("jd_parser: LLM unavailable or failed — using rule-based parser")
    parsed = _heuristic_parse(raw_text)
    parsed.xray_queries = _build_boolean_queries(parsed)
    return parsed
