"""Location constraint matching for sourcing.

The rule: a candidate is acceptable only if they are based in the same
*country* as the requested location (Bangalore -> India), or in the exact
city when the constraint is more specific. Remote/Hybrid constraints never
filter. Unknown candidate locations are kept but de-prioritized rather than
hard-dropped.
"""

from __future__ import annotations

import re

# Major Indian cities -> country. Everything here resolves to India.
INDIAN_CITIES = {
    "bangalore", "bengaluru", "mumbai", "bombay", "delhi", "new delhi",
    "gurgaon", "gurugram", "noida", "pune", "chennai", "madras", "hyderabad",
    "secunderabad", "kolkata", "calcutta", "ahmedabad", "jaipur", "coimbatore",
    "kochi", "thiruvananthapuram", "indore", "lucknow", "chandigarh",
    "nagpur", "surat", "kanpur", "bhopal", "patna", "visakhapatnam",
    "vadodara", "bhubaneswar", "dehradun", "mysore", "mysuru", "gandhinagar",
    "nashik", "amritsar", "varanasi", "ahemdabad",
}

# Major non-Indian cities -> country.
CITY_TO_COUNTRY: dict[str, str] = {
    "london": "United Kingdom", "manchester": "United Kingdom",
    "new york": "United States", "nyc": "United States", "san francisco": "United States",
    "sf": "United States", "bay area": "United States", "los angeles": "United States",
    "seattle": "United States", "austin": "United States", "chicago": "United States",
    "boston": "United States", "denver": "United States", "dallas": "United States",
    "atlanta": "United States", "boulder": "United States", "mountain view": "United States",
    "palo alto": "United States", "redmond": "United States", "berlin": "Germany",
    "munich": "Germany", "hamburg": "Germany", "paris": "France", "amsterdam": "Netherlands",
    "zurich": "Switzerland", "geneva": "Switzerland", "stockholm": "Sweden",
    "helsinki": "Finland", "oslo": "Norway", "copenhagen": "Denmark",
    "dublin": "Ireland", "madrid": "Spain", "barcelona": "Spain",
    "milan": "Italy", "rome": "Italy", "warsaw": "Poland", "prague": "Czech Republic",
    "singapore": "Singapore", "tokyo": "Japan", "sydney": "Australia",
    "melbourne": "Australia", "toronto": "Canada", "vancouver": "Canada",
    "montreal": "Canada", "dubai": "United Arab Emirates", "abu dhabi": "United Arab Emirates",
    "tel aviv": "Israel", "seoul": "South Korea", "shanghai": "China", "beijing": "China",
}

# Country aliases / demonyms -> canonical country name.
COUNTRY_ALIASES: dict[str, str] = {
    "india": "India", "in": "India", "indian": "India",
    "united states": "United States", "usa": "United States", "us": "United States",
    "u.s.": "United States", "america": "United States", "united states of america": "United States",
    "united kingdom": "United Kingdom", "uk": "United Kingdom", "u.k.": "United Kingdom",
    "england": "United Kingdom", "britain": "United Kingdom", "great britain": "United Kingdom",
    "germany": "Germany", "deutschland": "Germany", "france": "France",
    "netherlands": "Netherlands", "holland": "Netherlands", "switzerland": "Switzerland",
    "sweden": "Sweden", "finland": "Finland", "norway": "Norway", "denmark": "Denmark",
    "ireland": "Ireland", "spain": "Spain", "italy": "Italy", "poland": "Poland",
    "czech republic": "Czech Republic", "czechia": "Czech Republic",
    "singapore": "Singapore", "japan": "Japan", "australia": "Australia",
    "canada": "Canada", "uae": "United Arab Emirates", "united arab emirates": "United Arab Emirates",
    "israel": "Israel", "south korea": "South Korea", "china": "China",
    "portugal": "Portugal", "belgium": "Belgium", "austria": "Austria",
    "brazil": "Brazil", "mexico": "Mexico", "nigeria": "Nigeria", "kenya": "Kenya",
    "south africa": "South Africa", "philippines": "Philippines", "vietnam": "Vietnam",
    "indonesia": "Indonesia", "thailand": "Thailand", "malaysia": "Malaysia",
    "hong kong": "China", "taiwan": "Taiwan", "turkey": "Turkey", "russia": "Russia",
    "ukraine": "Ukraine", "romania": "Romania", "greece": "Greece", "croatia": "Croatia",
    "serbia": "Serbia", "bulgaria": "Bulgaria", "hungary": "Hungary",
}


def _normalize(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value.strip().lower()).strip().strip(",")


def country_of(location: str | None) -> str | None:
    """Resolve a location string to a canonical country name, or None."""
    loc = _normalize(location)
    if not loc:
        return None

    # Exact/partial country alias hit anywhere in the string.
    for alias, country in COUNTRY_ALIASES.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", loc):
            return country

    # City hit (Indian cities map to India, others to their country).
    for city, country in CITY_TO_COUNTRY.items():
        if re.search(rf"(?<![a-z0-9]){re.escape(city)}(?![a-z0-9])", loc):
            return country
    if any(re.search(rf"(?<![a-z0-9]){re.escape(c)}(?![a-z0-9])", loc) for c in INDIAN_CITIES):
        return "India"

    return None


def constraint_country(constraint: str | None) -> str | None:
    """Country implied by the user's location constraint (Bangalore -> India)."""
    return country_of(constraint)


def matches_location(candidate_location: str | None, constraint: str | None) -> bool:
    """True when a candidate is in the constraint's country (or the exact city).

    Unknown candidate location -> True (kept, but callers may de-prioritize).
    Remote/Hybrid constraint -> always True.
    """
    if not constraint:
        return True
    c = _normalize(constraint)
    if c in ("remote", "hybrid", "anywhere"):
        return True
    if not candidate_location:
        return True

    cand_loc = _normalize(candidate_location)
    # Exact city/country match first.
    if constraint.lower() in cand_loc:
        return True

    cand_country = country_of(candidate_location)
    req_country = country_of(constraint)
    if cand_country and req_country:
        return cand_country == req_country
    return True  # cannot determine -> keep, caller can de-prioritize
