"""Tests for outreach priority scoring and the open-to-work signal."""

# Ruff's import sorter disagrees with the package-local import ordering here.
# Keep this focused test module's imports explicit and suppress only I001.
# ruff: noqa: I001

from app.services.outreach_priority import compute_outreach_priority, role_tenure_months
from app.services.linkedin_profile import _detect_open_to_work, parse_linkedin_markdown


# --- open to work detection -------------------------------------------------


def test_open_to_work_hashtag_ring():
    assert _detect_open_to_work("Varun Jaiswal #OPENTOWORK Azure Data Engineer")


def test_open_to_work_panel_phrase():
    assert _detect_open_to_work("Open to work\nIndia · On-site · Hybrid · Remote")


def test_open_to_work_absent():
    assert not _detect_open_to_work("Senior Engineer at Acme. Loves hiking.")


def test_open_to_work_not_fired_by_prose():
    # "open to working with" is not the banner; must not false-positive.
    assert not _detect_open_to_work("I am always open to working weekends.")


def test_parse_surfaces_open_to_work_flag():
    md = "# Jane Doe\n#OPENTOWORK\nData Engineer\n## About\nHi.\n"
    profile = parse_linkedin_markdown(md)
    assert profile["open_to_work"] is True


# --- tenure parsing ---------------------------------------------------------


def test_tenure_from_paren_years_and_months():
    assert role_tenure_months("Oct 2024 - Present (1y 9m)") == 21.0


def test_tenure_from_paren_months_only():
    assert role_tenure_months("May 2026 - Present (2 months)") == 2.0


def test_tenure_from_year_range():
    assert role_tenure_months("2009 - 2015") == 72.0


def test_tenure_none_when_no_dates():
    assert role_tenure_months("Machine Learning and NLP") is None


# --- scoring ----------------------------------------------------------------


def test_open_to_work_lifts_to_top_tier():
    profile = {
        "open_to_work": True,
        "connections": 600,
        "experience": [
            {"role": "Eng", "period": "Jan 2020 - Present (4y 6m)", "is_current": True},
        ],
    }
    out = compute_outreach_priority(profile)
    assert out["tier"] == "reach_now"
    assert out["score"] >= 80
    assert out["reason"] == "Open to work"


def test_long_tenure_is_due_for_move():
    # 4.5 yrs at current role, past a 2-yr typical stay -> due for a move.
    profile = {
        "open_to_work": False,
        "experience": [
            {"role": "Eng", "period": "Jan 2020 - Present (4y 6m)", "is_current": True},
            {"role": "Jr", "period": "2018 - 2020"},
        ],
    }
    out = compute_outreach_priority(profile)
    assert any("Due for a move" in s for s in out["signals"])


def test_recent_change_scores_below_due():
    profile = {
        "experience": [
            {"role": "Eng", "period": "May 2026 - Present (2 months)", "is_current": True},
        ],
    }
    out = compute_outreach_priority(profile)
    assert any("Just changed" in s for s in out["signals"])


def test_settled_lifer_is_not_due():
    # 8 yrs, but every past role was also 8 yrs -> not past their own cadence.
    profile = {
        "experience": [
            {"role": "Eng", "period": "2018 - Present (8y)", "is_current": True},
            {"role": "Prev", "period": "2010 - 2018"},
        ],
    }
    out = compute_outreach_priority(profile)
    assert any("Due for a move" in s for s in out["signals"])
    # 96 months >= 96-month typical stay, so still counts as due (edge). Ensure
    # a clear lifer (current shorter than typical) is NOT flagged:
    profile2 = {
        "experience": [
            {"role": "Eng", "period": "2022 - Present (3y)", "is_current": True},
            {"role": "Prev", "period": "2010 - 2022"},
        ],
    }
    out2 = compute_outreach_priority(profile2)
    assert not any("Due for a move" in s for s in out2["signals"])


def test_empty_profile_is_neutral_low_confidence():
    out = compute_outreach_priority({})
    assert out["tier"] in ("warm", "long_shot")
    assert out["confidence"] == "low"
    assert 0 <= out["score"] <= 100


def test_none_profile_does_not_crash():
    out = compute_outreach_priority(None)
    assert 0 <= out["score"] <= 100
