import pytest

from radar.skills import extract


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("We use Python, PostgreSQL and Kubernetes.", {"Python", "PostgreSQL", "Kubernetes"}),
        ("Strong C++ and C# skills, some Java.", {"C++", "C#", "Java"}),
        ("JavaScript or TypeScript on Node.js", {"JavaScript", "TypeScript", "Node.js"}),
        ("Experience with k8s, Docker and CI/CD", {"Kubernetes", "Docker", "CI/CD"}),
        ("ASP.NET services on Azure", {".NET", "Azure"}),
        ("We are a NoSQL shop", set()),
        ("Java and JavaScript", {"Java", "JavaScript"}),
    ],
)
def test_plain_aliases(text: str, expected: set[str]) -> None:
    assert set(extract(text)) == expected


@pytest.mark.parametrize(
    ("text", "skill", "found"),
    [
        ("Backend services in Go with Kubernetes and gRPC", "Go", True),
        ("Our go-to-market strategy and Go live in Q3", "Go", False),
        ("We want people who go above and beyond", "Go", False),
        ("Experience in Golang", "Go", True),
        ("Statistical analysis in R and Python for data science", "R", True),
        ("R&D team of 40, plus Series C funding", "R", False),
        ("C-level stakeholders and a Series C round", "C", False),
        ("Embedded firmware written in C and C++", "C", True),
        ("Systems programming in Rust with tokio", "Rust", True),
        ("Remove the rust from the machines in the plant", "Rust", False),
        ("iOS app in Swift and SwiftUI, Xcode", "Swift", True),
        ("A swift response is expected from the team", "Swift", False),
        ("Data pipelines in Spark and Scala on Databricks", "Spark", True),
        ("Bring a spark of curiosity", "Spark", False),
        ("Spark joy in our customers", "Spark", False),
        ("Frontend in React and TypeScript", "React", True),
        ("You will react quickly to incidents", "React", False),
        ("Python, pandas and numpy for analysis", "pandas", True),
        ("Version control with Git and GitHub workflow", "Git", True),
    ],
)
def test_ambiguous_names_need_context(text: str, skill: str, found: bool) -> None:
    assert (skill in extract(text)) is found, extract(text)


def test_each_skill_once_in_taxonomy_order() -> None:
    assert extract("Docker, python, DOCKER, Python 3") == ["Python", "Docker"]


def test_taxonomy_is_consistent() -> None:
    from radar.skills import default_taxonomy

    tax = default_taxonomy()
    assert tax.version == 1 and len(tax.skills) >= 60
    assert all(s.aliases or s.ambiguous for s in tax.skills)
    assert all(s.context for s in tax.skills if s.ambiguous)


def test_a_letter_inside_an_accented_word_is_not_the_language_r() -> None:
    assert "R" not in extract("Résumé: développeur Python, Kubernetes, data analysis")
    assert "R" in extract("Statistics, R and ggplot2 for analysis")
