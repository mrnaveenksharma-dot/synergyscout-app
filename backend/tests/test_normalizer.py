
from app.services import normalizer


def test_normalize_github_profile():
    normalized = normalizer.normalize_candidate(
        raw_content="",
        source="GITHUB",
        url="https://github.com/janedoe",
        github_profile={
            "login": "janedoe",
            "name": "Jane Doe",
            "bio": "Backend engineer, Python",
            "location": "Bangalore, India",
            "company": "@acme",
            "html_url": "https://github.com/janedoe",
        },
    )
    assert normalized["full_name"] == "Jane Doe"
    assert normalized["current_company"] == "acme"
    assert normalized["github_url"] == "https://github.com/janedoe"
    assert normalized["location"] == "Bangalore, India"


def test_normalize_extracts_emails_from_bio():
    normalized = normalizer.normalize_candidate(
        raw_content="Senior engineer at Acme. Contact: jane@acme.io",
        source="EXA",
        url="https://linkedin.com/in/janedoe",
        github_profile=None,
    )
    assert normalized["emails_found"] == ["jane@acme.io"]
    assert normalized["linkedin_url"] == "https://linkedin.com/in/janedoe"
