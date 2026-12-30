"""Small admin fixes found in Edwin's test of every admin button (2026-12-30). Written from the expected behaviour
before the code: the Overview's latest run skips a run whose answers were all errors; a log with no row still
downloads a CSV with its header row."""
import csv, io
from psycopg.types.json import Jsonb


def add_run(db, statuses, status="done"):
    with db.connect() as con:
        run = con.execute("INSERT INTO eval_runs (status, settings, note) VALUES (%s, '{}', 'test') RETURNING id",
                          (status,)).fetchone()["id"]
        for i, s in enumerate(statuses):
            con.execute("INSERT INTO eval_results (run_id, question_id, tag, split, result) VALUES (%s,%s,'answerable',"
                        "'tune',%s)", (run, f"A{i:03d}", Jsonb({"status_raw": s})))
    return run


def test_the_latest_run_skips_a_run_where_every_answer_was_an_error(clean_db):
    from app.api_admin import latest_run_id
    good = add_run(clean_db, ["ANSWERED", "NOT_SUPPORTED"])
    add_run(clean_db, ["ERROR", "ERROR", "ERROR"])               # e.g. no Groq key, or the daily quota used up
    assert latest_run_id() == good


def test_a_run_with_some_errors_still_counts(clean_db):
    from app.api_admin import latest_run_id
    add_run(clean_db, ["ANSWERED"])
    mixed = add_run(clean_db, ["ERROR", "ANSWERED"])
    assert latest_run_id() == mixed


def test_unfinished_and_empty_runs_do_not_count(clean_db):
    from app.api_admin import latest_run_id
    good = add_run(clean_db, ["ANSWERED"])
    add_run(clean_db, ["ANSWERED"], status="running")
    add_run(clean_db, [])                                         # finished with no result at all
    assert latest_run_id() == good


def test_no_usable_run_gives_none(clean_db):
    from app.api_admin import latest_run_id
    assert latest_run_id() is None
    add_run(clean_db, ["ERROR"])
    assert latest_run_id() is None


def test_an_empty_log_still_downloads_its_header_row():
    from app import logs
    head = next(csv.reader(io.StringIO(logs.as_csv([], logs.USER_LOG_FIELDS))))
    assert head == ["id", "at", "event", "query_id", "detail"]
    head = next(csv.reader(io.StringIO(logs.as_csv([], logs.ADMIN_LOG_FIELDS))))
    assert head == ["id", "at", "admin_email", "action", "target_user_id", "status", "detail"]


def test_a_log_with_rows_is_unchanged():
    from app import logs
    rows = [{"id": 1, "at": "2026-12-30", "event": "login", "query_id": None, "detail": {"ok": True}}]
    out = list(csv.reader(io.StringIO(logs.as_csv(rows, logs.USER_LOG_FIELDS))))
    assert out[0] == ["id", "at", "event", "query_id", "detail"] and out[1][2] == "login" and out[1][4] == '{"ok": true}'


def test_the_overview_counts_citations_and_counts_again_after_a_change(clean_db, monkeypatch):
    from app import api_admin
    api_admin.CITATION_COUNT.update(n=None, at=0.0)
    with clean_db.connect() as con:
        con.execute("INSERT INTO citations VALUES ('550', 'U.S.', '1', 5)")
    assert api_admin.home()["counts"]["citations"] == 1
    with clean_db.connect() as con:
        con.execute("INSERT INTO citations VALUES ('551', 'U.S.', '1', 6)")
    assert api_admin.home()["counts"]["citations"] == 1            # kept for 10 minutes: no second slow count
    api_admin.CITATION_COUNT["n"] = None                           # what an addition or a removal does
    assert api_admin.home()["counts"]["citations"] == 2
