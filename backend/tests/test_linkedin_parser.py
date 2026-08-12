"""Tests for the LinkedIn markdown parser (Exa profile rendering)."""

import pytest

from app.services.linkedin_profile import parse_linkedin_markdown

SAMPLE = """# Harsha Vardhan

Sr Applied Scientist @ Amazon

Bengaluru, Karnataka, India (IN)

500 connections • 2,123 followers

## About

Building Machine Learning systems. Deep Learning for NLP and Computer Vision.
Graduated in Electrical Engineering from Indian Institute of Technology, Kanpur.

Total Experience: 9 years and 9 months

## Experience

### Senior Applied Scientist - [Amazon](https://www.linkedin.com/company/amazon) (Current)

May 2026 - Present (2 months) in Bengaluru, Karnataka, India

Department: Research • Level: Senior

Amazon (AMZN) is a Software Development company. Amazon is a company guided by
four principles: customer obsession rather than competitor focus.

### Senior Machine Learning Engineer - [Atlassian](https://www.linkedin.com/company/atlassian)

Nov 2025 - May 2026 (6 months) in Bengaluru, Karnataka, India

Department: Engineering and Technical • Level: Senior

- Built retrieval systems
- Shipped ranking models

Atlassian (TEAM) is a Software Development company.

## Education

### B.Tech-M.Tech Dual Degree Electrical Engineering at [Indian Institute of Technology, Kanpur](https://www.linkedin.com/school/indian-institute-of-technology-kanpur)

2009 - 2015 (6 years) in Kanpur, Uttar Pradesh, India

Indian Institute of Technology, Kanpur is a higher education institution.

## Skills

c • c++ • computer vision • deep learning • python • tensorflow

## Publications

Object Matching Using Speeded Up Robust Features
"""


def test_parse_header_fields():
    p = parse_linkedin_markdown(SAMPLE)
    assert p["name"] == "Harsha Vardhan"
    assert p["headline"] == "Sr Applied Scientist @ Amazon"
    assert p["location"] == "Bengaluru, Karnataka, India (IN)"
    assert p["connections"] == 500
    assert p["followers"] == 2123


def test_parse_about():
    p = parse_linkedin_markdown(SAMPLE)
    assert "Deep Learning for NLP" in p["about"]


def test_parse_experience():
    p = parse_linkedin_markdown(SAMPLE)
    assert len(p["experience"]) == 2

    current = p["experience"][0]
    assert current["role"] == "Senior Applied Scientist"
    assert current["company"] == "Amazon"
    assert current["company_url"] == "https://www.linkedin.com/company/amazon"
    assert current["is_current"] is True
    assert "May 2026 - Present" in current["period"]
    assert "Bengaluru" in current["location"]

    past = p["experience"][1]
    assert past["role"] == "Senior Machine Learning Engineer"
    assert past["company"] == "Atlassian"
    assert past["is_current"] is False
    # Bullets survive; the company blurb ("Atlassian (TEAM) is a…") is dropped.
    assert "Built retrieval systems" in past["description"]
    assert "Shipped ranking models" in past["description"]
    assert "TEAM" not in past["description"]


def test_parse_education():
    p = parse_linkedin_markdown(SAMPLE)
    assert len(p["education"]) == 1
    edu = p["education"][0]
    assert "Electrical Engineering" in edu["degree"]
    assert edu["school"] == "Indian Institute of Technology, Kanpur"
    assert edu["school_url"].endswith("indian-institute-of-technology-kanpur")
    assert "2009 - 2015" in edu["period"]
    # Education blurb must not bleed into the period.
    assert "higher education institution" not in edu["period"]


def test_parse_skills():
    p = parse_linkedin_markdown(SAMPLE)
    assert "python" in p["skills"]
    assert "tensorflow" in p["skills"]
    # Deduped.
    assert len(p["skills"]) == len(set(p["skills"]))


def test_empty_input():
    assert parse_linkedin_markdown("") == {}
    assert parse_linkedin_markdown(None) == {}


def test_nested_roles_one_company():
    """### Company followed by multiple #### Role entries."""
    body = """## Experience

### [Dell Technologies](https://www.linkedin.com/company/delltechnologies)

#### Lead ML Engineer

Apr 2024 - Oct 2024 (6 months) in Bengaluru, Karnataka, India

Department: Engineering and Technical • Level: Head

#### Senior ML Engineer

Jul 2021 - Apr 2024 (2 years and 9 months) in Bengaluru, Karnataka, India

Department: Engineering and Technical • Level: Senior
"""
    p = parse_linkedin_markdown("# Jane Doe\n\n## Experience\n" + body.split("## Experience\n", 1)[1])
    assert len(p["experience"]) == 2
    assert p["experience"][0]["role"] == "Lead ML Engineer"
    assert p["experience"][0]["company"] == "Dell Technologies"
    assert p["experience"][1]["role"] == "Senior ML Engineer"
    assert p["experience"][1]["company"] == "Dell Technologies"
