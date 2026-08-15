"""Tests for URL canonicalisation and the candidate identity key (0.4 + B5).

The four-URL problem is the reason this module exists: the same LinkedIn profile
comes back from search engines in several shapes, and every shape that survives
deduping costs a profile fetch, an enrichment waterfall and a verifier credit.
"""

from app.core.urls import canonical_url, dedupe_key, dedupe_keys, github_username, linkedin_slug

# The four shapes actually observed coming back from Serper/Bing/Exa for one
# profile, plus a couple of variations on the same theme.
SAME_PROFILE = (
    "https://linkedin.com/in/jane-doe",
    "https://linkedin.com/in/jane-doe/",
    "https://www.linkedin.com/in/jane-doe",
    "https://www.linkedin.com/in/jane-doe/?originalSubdomain=in",
    "http://linkedin.com/in/jane-doe",
    "https://LinkedIn.com/in/Jane-Doe",
    "https://linkedin.com/in/jane-doe#experience",
    "linkedin.com/in/jane-doe",
    # LinkedIn serves the same profile from a regional subdomain depending on
    # where the search engine answering the query sits. Indian-market X-Ray
    # searches return the `in.` form constantly, so this shape is not exotic.
    "https://in.linkedin.com/in/jane-doe",
    "https://uk.linkedin.com/in/jane-doe/",
)


def test_a_regional_subdomain_is_the_same_profile():
    """Found while testing the X-Ray runner: `in.linkedin.com/in/x` survived
    deduping as a separate person from `linkedin.com/in/x`, which is one extra
    paid profile fetch for somebody already fetched — on the single most common
    result shape for an India-based search.
    """
    assert canonical_url("https://in.linkedin.com/in/jane-doe") == (
        "https://linkedin.com/in/jane-doe"
    )


def test_a_subdomain_that_is_not_a_region_is_left_alone():
    """Not generalised to every host: a subdomain usually means a different
    service, and `gist.github.com` is genuinely not `github.com`.
    """
    assert canonical_url("https://gist.github.com/jane") == "https://gist.github.com/jane"


def test_all_observed_shapes_collapse_to_one():
    """One person, one string — this is the whole point of the module."""
    assert len({canonical_url(u) for u in SAME_PROFILE}) == 1


def test_canonical_form_is_what_we_expect():
    assert canonical_url("https://www.linkedin.com/in/jane-doe/?trk=public") == (
        "https://linkedin.com/in/jane-doe"
    )


def test_different_people_stay_different():
    assert canonical_url("https://linkedin.com/in/jane-doe") != canonical_url(
        "https://linkedin.com/in/jane-doe-2"
    )


def test_empty_and_missing_urls():
    assert canonical_url(None) is None
    assert canonical_url("") is None
    assert canonical_url("   ") is None


def test_non_linkedin_path_case_is_preserved():
    """Most hosts treat paths as case-sensitive, so only the known-insensitive
    two (LinkedIn, GitHub) get their path lowercased."""
    assert canonical_url("https://example.com/People/JaneDoe") == (
        "https://example.com/People/JaneDoe"
    )


def test_non_default_port_is_kept():
    assert canonical_url("http://example.com:8080/jane") == "http://example.com:8080/jane"


def test_default_ports_are_dropped():
    assert canonical_url("https://example.com:443/jane") == "https://example.com/jane"
    assert canonical_url("http://example.com:80/jane") == "http://example.com/jane"


# --------------------------------------------------------------------------
# Slug / username extraction
# --------------------------------------------------------------------------


def test_linkedin_slug_from_every_shape():
    assert {linkedin_slug(u) for u in SAME_PROFILE} == {"jane-doe"}


def test_linkedin_slug_is_none_for_other_hosts():
    assert linkedin_slug("https://github.com/janedoe") is None
    assert linkedin_slug(None) is None


def test_github_username_is_extracted():
    assert github_username("https://github.com/JaneDoe") == "janedoe"
    assert github_username("https://www.github.com/janedoe/") == "janedoe"


def test_github_repo_url_is_not_an_identity():
    """`github.com/jane/project` matches the pattern but is not a person."""
    assert github_username("https://github.com/janedoe/my-project") is None


def test_github_username_is_none_for_other_hosts():
    assert github_username("https://linkedin.com/in/jane-doe") is None
    assert github_username(None) is None


# --------------------------------------------------------------------------
# The identity key — this is what the upsert matches on
# --------------------------------------------------------------------------


def test_linkedin_wins_over_github():
    key = dedupe_key(
        {
            "linkedin_url": "https://linkedin.com/in/jane-doe",
            "github_url": "https://github.com/janedoe",
            "emails_found": ["jane@acme.com"],
        }
    )
    assert key == "li:jane-doe"


def test_github_used_when_no_linkedin():
    key = dedupe_key({"github_url": "https://github.com/JaneDoe", "emails_found": []})
    assert key == "gh:janedoe"


def test_email_used_when_no_profile_url():
    key = dedupe_key({"full_name": "Jane Doe", "emails_found": ["Jane@Acme.com"]})
    assert key == "em:jane@acme.com"


def test_every_url_shape_yields_the_same_key():
    """Otherwise the unique constraint would not stop four rows for one person."""
    keys = {dedupe_key({"linkedin_url": u}) for u in SAME_PROFILE}
    assert keys == {"li:jane-doe"}


def test_no_key_when_there_is_nothing_unique():
    """A name is not an identity, and this returning None is what stops two
    different people called Rahul Sharma from merging into one record."""
    assert dedupe_key({"full_name": "Rahul Sharma"}) is None
    assert dedupe_key({"full_name": "Rahul Sharma", "emails_found": []}) is None
    assert dedupe_key({"full_name": "Rahul Sharma", "github_url": None}) is None


def test_malformed_email_list_is_ignored():
    assert dedupe_key({"full_name": "Jane", "emails_found": ["not-an-email"]}) is None
    assert dedupe_key({"full_name": "Jane", "emails_found": "jane@acme.com"}) is None


def test_non_string_urls_do_not_crash():
    assert dedupe_key({"linkedin_url": 42, "github_url": ["x"]}) is None


# --------------------------------------------------------------------------
# The full key list — why lookup cannot use only the strongest key
# --------------------------------------------------------------------------


def test_all_keys_are_returned_strongest_first():
    keys = dedupe_keys(
        {
            "linkedin_url": "https://linkedin.com/in/jane-doe",
            "github_url": "https://github.com/janedoe",
            "emails_found": ["jane@acme.com"],
        }
    )
    assert keys == ["li:jane-doe", "gh:janedoe", "em:jane@acme.com"]


def test_only_the_first_email_becomes_a_key():
    """A profile page can mention several addresses; the first found is enough of
    an identity and the rest would multiply the lookups for nothing."""
    keys = dedupe_keys({"emails_found": ["jane@acme.com", "jane.doe@personal.com"]})
    assert keys == ["em:jane@acme.com"]


def test_key_list_is_empty_without_anything_unique():
    assert dedupe_keys({"full_name": "Rahul Sharma"}) == []


def test_stored_key_is_the_strongest_of_the_list():
    candidate = {"github_url": "https://github.com/janedoe", "emails_found": ["j@a.com"]}
    assert dedupe_key(candidate) == dedupe_keys(candidate)[0] == "gh:janedoe"

