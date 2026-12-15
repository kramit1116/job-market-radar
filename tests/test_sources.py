import json
from dataclasses import asdict

import httpx
import pytest

from radar.http import PoliteClient, SourceError
from radar.sources import ashby, greenhouse, hn, lever


def client(handler, **kw) -> PoliteClient:  # type: ignore[no-untyped-def]
    slept: list[float] = []
    c = PoliteClient(min_gap=0, base_delay=1, transport=httpx.MockTransport(handler), sleep=slept.append, **kw)
    c.slept = slept  # type: ignore[attr-defined]
    return c


def test_retry_after_is_honoured_and_attempts_are_limited() -> None:
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.headers["user-agent"])
        return httpx.Response(429, headers={"Retry-After": "7"})

    c = client(handler, retries=2)
    with pytest.raises(SourceError, match="gave up after 3 attempts"):
        c.get_json("https://x.example/a")
    assert len(calls) == 3 and all("job-market-radar" in ua for ua in calls)
    assert [s for s in c.slept if s > 0] == [7.0, 7.0]  # waited what the server said, between attempts


def test_server_errors_are_retried_and_then_succeed() -> None:
    answers = iter([httpx.Response(503), httpx.Response(502), httpx.Response(200, json={"ok": True})])
    c = client(lambda req: next(answers), retries=3)
    assert c.get_json("https://x.example/a") == {"ok": True}
    assert [status for _, status, _ in c.attempts_log] == [503, 502]


def test_a_404_is_not_retried_and_non_json_is_an_error() -> None:
    n = []
    c = client(lambda req: (n.append(1), httpx.Response(404))[1], retries=3)
    with pytest.raises(SourceError, match="HTTP 404"):
        c.get_json("https://x.example/a")
    assert len(n) == 1
    with pytest.raises(SourceError, match="not JSON"):
        client(lambda req: httpx.Response(200, text="<html>")).get_json("https://x.example/a")


GREENHOUSE = {
    "jobs": [
        {
            "id": 101,
            "title": "Senior Backend Engineer",
            "absolute_url": "https://boards.greenhouse.io/acme/jobs/101",
            "updated_at": "2026-12-01T10:00:00-05:00",
            "location": {"name": "Remote - Europe"},
            "departments": [{"name": "Engineering"}],
            "content": "&lt;p&gt;Python, Postgres. Questions? Contact Jane Doe or mail jane@acme.example&lt;/p&gt;",
            "internal_job_id": 9,
            "metadata": None,
        },
        {
            "id": 102,
            "title": "Data Engineer",
            "absolute_url": "https://boards.greenhouse.io/acme/jobs/102",
            "content": "",
            "new_shiny_field": "linkedin.com/in/some-recruiter",
        },
        {"title": "No id", "absolute_url": "https://boards.greenhouse.io/acme/jobs/103"},
        "not an object",
    ]
}


def test_greenhouse_parses_sanitises_and_reports_schema_changes() -> None:
    r = greenhouse.fetch_board(client(lambda req: httpx.Response(200, json=GREENHOUSE)), "acme", "Acme")
    assert [p.external_id for p in r.postings] == ["acme:101", "acme:102"]
    p = r.postings[0]
    assert p.text == "Python, Postgres. Questions? Contact [name removed] or mail [email removed]"
    assert p.location == "Remote - Europe" and p.extra == {"department": "Engineering"}
    kinds = {(c.kind, c.field) for c in r.changes}
    assert kinds == {("unknown_field", "new_shiny_field"), ("missing_field", "id")}
    assert all("recruiter" not in c.example for c in r.changes)  # events carry sanitised excerpts only
    assert r.skipped == 2


def test_greenhouse_unexpected_root_is_an_event_not_a_crash() -> None:
    r = greenhouse.fetch_board(client(lambda req: httpx.Response(200, json={"error": "gone"})), "acme", "Acme")
    assert r.postings == [] and r.changes[0].kind == "missing_field"


def test_lever_and_ashby() -> None:
    lev = [
        {
            "id": "a-1",
            "text": "Platform Engineer",
            "hostedUrl": "https://jobs.lever.co/acme/a-1",
            "createdAt": 1_764_547_200_000,
            "categories": {"location": "Berlin", "team": "Infra", "commitment": "Full-time"},
            "descriptionPlain": "Kubernetes and Go. Email hr@acme.example",
            "applyUrl": "x",
        }
    ]
    r = lever.fetch_company(client(lambda req: httpx.Response(200, json=lev)), "acme", "Acme")
    assert r.postings[0].published and r.postings[0].published.startswith("2025-12-01")
    assert "hr@acme" not in r.postings[0].text and r.postings[0].extra["team"] == "Infra"
    ash = {
        "jobs": [
            {
                "id": "x1",
                "title": "ML Engineer",
                "jobUrl": "https://jobs.ashbyhq.com/acme/x1",
                "location": "Remote",
                "isRemote": True,
                "descriptionPlain": "PyTorch",
                "isListed": True,
            },
            {"id": "x2", "title": "Hidden", "jobUrl": "https://jobs.ashbyhq.com/acme/x2", "isListed": False},
        ]
    }
    r2 = ashby.fetch_board(client(lambda req: httpx.Response(200, json=ash)), "acme", "Acme")
    assert [p.title for p in r2.postings] == ["ML Engineer"] and r2.postings[0].extra["remote"] is True and r2.skipped == 1


def test_hn_keeps_top_level_comment_text_only_and_never_the_username() -> None:
    items = {
        "user/whoishiring": {"submitted": [900, 800]},
        "item/900": {"id": 900, "title": "Ask HN: Who is hiring? (December 2026)", "type": "story", "kids": [1, 2, 3, 4]},
        "item/800": {"id": 800, "title": "Ask HN: Who wants to be hired? (December 2026)", "type": "story"},
        "item/1": {
            "id": 1,
            "by": "secret_username_1",
            "parent": 900,
            "time": 1_764_547_200,
            "type": "comment",
            "text": "Acme Robotics | Senior Backend Engineer | Berlin, REMOTE | Python, Postgres<p>Write to jobs@acme.example",
        },
        "item/2": {"id": 2, "by": "secret_username_2", "parent": 1, "type": "comment", "text": "a reply, not a posting"},
        "item/3": {"id": 3, "by": "secret_username_3", "parent": 900, "dead": True, "type": "comment", "text": "spam"},
        "item/4": {"id": 4, "parent": 900, "deleted": True, "type": "comment"},
    }

    def handler(req: httpx.Request) -> httpx.Response:
        key = req.url.path.removeprefix("/v0/").removesuffix(".json")
        return httpx.Response(200, json=items[key])

    c = client(handler)
    assert hn.thread_ids(c) == [900]
    r = hn.fetch_thread(c, 900)
    assert len(r.postings) == 1 and r.skipped == 3
    p = r.postings[0]
    assert p.company == "Acme Robotics" and p.title.startswith("Acme Robotics | Senior Backend Engineer")
    assert "jobs@acme" not in p.text
    dump = json.dumps([asdict(p) for p in r.postings] + [asdict(c) for c in r.changes], default=str)
    assert "secret_username" not in dump
    assert r.changes == []  # `by` is dropped before validation: no schema event about it


def test_hn_comments_from_job_seekers_are_not_kept() -> None:
    from radar.sources import hn

    assert hn.is_employer_post("Acme | Backend Engineer | Remote\nWe build things.")
    assert not hn.is_employer_post("SEEKING WORK | Remote | Python\nI am available.")
    assert not hn.is_employer_post("Location: Berlin\nRemote: yes\nWilling to relocate: yes\nTechnologies: Python")
    assert not hn.is_employer_post("Hi James,\nI came across your post | and liked it")  # a reply addressed to a person: first line has no "|"


def test_events_keep_the_shape_of_an_unknown_field_not_its_value() -> None:
    page = [{"id": 1, "title": "Dev", "absolute_url": "https://b.example/1", "content": "x", "hiringManager": "Jane Doe"}]
    r = greenhouse.fetch_board(client(lambda req: httpx.Response(200, json={"jobs": page})), "acme", "Acme")
    ev = [c for c in r.changes if c.field == "hiringManager"]
    assert ev and "Jane" not in ev[0].example and ev[0].example == "str of 8 characters"
