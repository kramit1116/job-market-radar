import pytest

from radar import dedup, location, seniority

TITLES = [
    ("Senior Backend Engineer", "senior"),
    ("Sr. Data Scientist", "senior"),
    ("Staff Software Engineer", "staff"),
    ("Principal Engineer", "principal"),
    ("Engineering Manager, Platform", "manager"),
    ("Software Engineering Intern", "intern"),
    ("Junior QA Analyst", "junior"),
    ("Graduate Software Developer", "junior"),
    ("Tech Lead", "lead"),
    ("Director of Engineering", "director"),
    ("VP Engineering", "executive"),
    ("Software Engineer II", "mid"),
    ("Software Engineer", "unknown"),
]


@pytest.mark.parametrize(("title", "level"), TITLES)
def test_seniority_from_titles(title: str, level: str) -> None:
    assert seniority.classify(title).level == level


def test_seniority_falls_back_to_years_and_otherwise_is_unknown() -> None:
    assert seniority.classify("Software Engineer", "We need 6+ years of professional experience") == seniority.Seniority("senior", "years")
    assert seniority.classify("Software Engineer", "At least 1 year of experience with Python").level == "junior"
    assert seniority.classify("Software Engineer", "Join our team of 5 years old startup").level == "unknown"
    assert seniority.classify("Senior Engineer", "1 year of experience").basis == "title"  # the title wins


@pytest.mark.parametrize(
    ("loc", "title", "text", "mode", "country"),
    [
        ("Remote - Europe", "", "", "remote", ""),
        ("Berlin, Germany", "", "", "onsite", "DE"),
        ("London (Hybrid)", "", "", "hybrid", "GB"),
        ("Bengaluru", "", "", "onsite", "IN"),
        ("", "Backend Engineer", "Fully remote team across Europe", "remote", ""),
        ("Austin, TX", "", "This role is onsite only", "onsite", "US"),
        ("", "", "", "unknown", ""),
        ("Remote", "", "No remote option for this role", "onsite", ""),
    ],
)
def test_location(loc: str, title: str, text: str, mode: str, country: str) -> None:
    assert location.classify(loc, title, text) == location.Place(mode, country)


BASE = "We are looking for a backend engineer to build services in Python and Postgres. You will design APIs, review code and mentor others on a team of ten."


def test_near_duplicates_cluster_only_within_the_same_company() -> None:
    docs = [
        dedup.Doc("a1", "Acme Inc.", BASE),
        dedup.Doc("a2", "ACME", BASE + " Apply today."),  # re-posted with a tiny edit on another board
        dedup.Doc("b1", "Beta GmbH", BASE),  # the same text from another company is not a duplicate
        dedup.Doc("a3", "Acme", "Completely different: we need a data analyst to build dashboards in SQL for finance, including month-end reporting and forecasts."),
    ]
    groups = sorted(sorted(g) for g in dedup.clusters(docs))
    assert groups == [["a1", "a2"], ["a3"], ["b1"]]


def test_clustering_is_transitive_and_deterministic() -> None:
    docs = [dedup.Doc(f"p{i}", "Acme", BASE + f" Reference {i}.") for i in range(5)]
    assert sorted(len(g) for g in dedup.clusters(docs)) == [5]
    assert dedup.clusters(docs) == dedup.clusters(docs)


def test_jaccard_and_short_texts() -> None:
    assert dedup.jaccard(dedup.shingles("a b c d"), dedup.shingles("a b c d")) == 1.0
    assert dedup.shingles("") == frozenset()
    assert dedup.normalise_company("The Acme, Inc.") == "acme"
