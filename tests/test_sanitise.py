import pytest

from radar.sanitise import sanitise

CASES = [
    ("Mail jobs@acme.example or jane.doe+hiring@acme.example", ["jobs@acme", "jane.doe", "+hiring"], "email"),
    ("write to jane dot doe at acme dot example", ["jane dot doe at acme"], None),
    ("Send CV to hiring (at) acme (dot) io", ["hiring (at)"], "email"),
    ("Call +1 415 555 0134 or (020) 7946 0958", ["555 0134", "7946 0958"], "phone"),
    ("LinkedIn: https://www.linkedin.com/in/jane-doe-12345/ thanks", ["jane-doe"], "profile_link"),
    ("Find me at https://twitter.com/janedoe and https://github.com/janedoe", ["janedoe"], "profile_link"),
    ("See linkedin.com/in/jane-doe-77 or x.com/janedoe", ["jane-doe-77", "janedoe"], "profile_link"),
    ("Ping @janedoe on the fediverse", ["@janedoe"], "handle"),
    ("Contact Jane Doe about this role", ["Jane Doe"], "name"),
    ("Recruiter: John O'Neil, Berlin", ["John O'Neil"], "name"),
    ("Please ask for Priya Raman at the front desk", ["Priya Raman"], "name"),
]


@pytest.mark.parametrize(("raw", "gone", "label"), CASES)
def test_personal_data_is_removed(raw: str, gone: list[str], label: str | None) -> None:
    out = sanitise(raw)
    for g in gone:
        assert g not in out.text, (g, out.text)
    if label:
        assert out.removed[label] >= 1


def test_job_content_survives() -> None:
    raw = (
        "<p>Acme Robotics (Berlin, remote OK) is hiring a <b>Senior Backend Engineer</b>.</p>"
        "<p>Stack: Python, PostgreSQL, Kubernetes. Salary &euro;90-120k. Apply at https://acme.example/careers/backend "
        "or see https://github.com/acme-robotics/hiring-guide</p>"
    )
    out = sanitise(raw)
    assert "Senior Backend Engineer" in out.text
    assert "Python, PostgreSQL, Kubernetes" in out.text
    assert "€90-120k" in out.text
    assert "https://acme.example/careers/backend" in out.text  # a company URL is kept
    assert "<" not in out.text
    assert out.removed["profile_link"] == 0  # github.com/<org>/<repo> is not a profile
    assert "github.com/acme-robotics/hiring-guide" in out.text


def test_markup_is_text_after_unescaping_and_lines_are_kept() -> None:
    out = sanitise("Line one<br>Line two<p>Line &lt;three&gt;</p>")
    assert out.text.split("\n")[:2] == ["Line one", "Line two"]
    assert "<three>" in out.text


def test_contact_us_and_the_team_are_not_names() -> None:
    out = sanitise("Contact us at the office. Contact the team. Ask Me anything.")
    assert out.removed["name"] == 0


def test_ordinary_numbers_are_not_phones() -> None:
    out = sanitise("We have 120 engineers, founded in 2015, raised $25,000,000 and ship v2.4.1 weekly. Salary 90000-120000.")
    assert out.removed["phone"] == 0
    assert "2015" in out.text and "v2.4.1" in out.text


def test_known_limit_a_name_without_a_cue_is_kept() -> None:
    # Stated in the module docstring and in the README: only cued names are removed.
    assert "Jane Doe" in sanitise("Our CTO Jane Doe founded the company.").text


def test_places_after_ordinary_words_are_kept() -> None:
    out = sanitise("Based from Berlin, relocating from Lisbon. Call Python services from Go.")
    assert out.removed["name"] == 0 and "Berlin" in out.text and "Lisbon" in out.text
