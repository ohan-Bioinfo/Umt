from app import db
from conftest import SNAP


def count(c, t):
    return c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]


def test_seed_counts(conn):
    assert count(conn, "samples") == 6
    assert count(conn, "facts") == 54
    assert count(conn, "literature") == 7
    assert count(conn, "analyses") >= 8
    assert count(conn, "datasets") == 7  # 1 bioproject + 6 runs


def test_seed_idempotent_and_keeps_requests(conn):
    conn.execute("INSERT INTO requests(ref,status) VALUES('R-1','submitted')")
    conn.commit()
    db.seed(conn, SNAP)
    db.seed(conn, SNAP)
    assert count(conn, "samples") == 6 and count(conn, "literature") == 7 and count(conn, "datasets") == 7
    assert count(conn, "requests") == 1


def test_every_fact_has_source(conn):
    missing = conn.execute("SELECT key FROM facts WHERE source='' OR source IS NULL").fetchall()
    assert missing == []
