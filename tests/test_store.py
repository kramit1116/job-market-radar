import httpx

from radar import db
from radar.http import PoliteClient
from radar.sources import greenhouse

BOARD = {
    "jobs": [
        {
            "id": 1,
            "title": "Backend Engineer",
            "absolute_url": "https://b.example/1",
            "content": "Python and Go",
            "location": {"name": "Berlin"},
        },
        {"id": 2, "title": "Data Engineer", "absolute_url": "https://b.example/2", "content": "Spark and SQL"},
    ]
}


def fetch(board: dict) -> object:  # type: ignore[type-arg]
    c = PoliteClient(min_gap=0, transport=httpx.MockTransport(lambda r: httpx.Response(200, json=board)), sleep=lambda s: None)
    return greenhouse.fetch_board(c, "acme", "Acme")


def run(conn, board):  # type: ignore[no-untyped-def]
    rid = db.start_run(conn, "greenhouse", "acme")
    return db.store(conn, rid, "greenhouse", "acme", fetch(board), close_missing=True)  # type: ignore[arg-type]


def test_rerunning_the_same_window_writes_nothing_new(conn) -> None:  # type: ignore[no-untyped-def]
    first = run(conn, BOARD)
    assert (first["inserted"], first["updated"]) == (2, 0)
    snapshot = conn.execute("SELECT external_id, content_hash, first_seen, last_changed FROM raw_postings ORDER BY 1").fetchall()
    second = run(conn, BOARD)
    assert (second["inserted"], second["updated"], second["unchanged"], second["closed"]) == (0, 0, 2, 0)
    assert conn.execute("SELECT external_id, content_hash, first_seen, last_changed FROM raw_postings ORDER BY 1").fetchall() == snapshot
    assert conn.execute("SELECT count(*) FROM raw_postings").fetchone()[0] == 2


def test_a_changed_posting_is_updated_a_missing_one_is_closed_and_a_returning_one_reopens(conn) -> None:  # type: ignore[no-untyped-def]
    run(conn, BOARD)
    changed = {"jobs": [{**BOARD["jobs"][0], "content": "Python, Go and Rust"}]}  # posting 2 disappeared
    r = run(conn, changed)
    assert (r["updated"], r["closed"]) == (1, 1)
    closed = conn.execute("SELECT closed_at IS NOT NULL FROM raw_postings WHERE external_id = 'acme:2'").fetchone()[0]
    assert closed
    r = run(conn, BOARD)  # both back: 1 changed back, 2 reopened
    assert r["updated"] == 2 and conn.execute("SELECT count(*) FROM raw_postings WHERE closed_at IS NULL").fetchone()[0] == 2


def test_schema_changes_are_stored_with_the_run(conn) -> None:  # type: ignore[no-untyped-def]
    run(conn, {"jobs": [{**BOARD["jobs"][0], "surprise": "x"}]})
    row = conn.execute("SELECT kind, field FROM schema_events").fetchone()
    assert row == ("unknown_field", "surprise")


def test_no_personal_data_reaches_the_database(conn) -> None:  # type: ignore[no-untyped-def]
    board = {
        "jobs": [
            {
                "id": 9,
                "title": "SRE",
                "absolute_url": "https://b.example/9",
                "content": "Contact Jane Doe, jane@acme.example, +1 415 555 0134, linkedin.com/in/jane",
            }
        ]
    }
    run(conn, board)
    text = conn.execute("SELECT text FROM raw_postings").fetchone()[0]
    for bad in ("jane@", "Jane Doe", "555 0134", "linkedin.com/in/jane"):
        assert bad not in text
