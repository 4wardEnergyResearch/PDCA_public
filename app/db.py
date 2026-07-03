"""SQLite-Persistenzschicht für das PDCA4Future-Tool."""
from __future__ import annotations

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "pdca.db"


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scenarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    capex REAL NOT NULL DEFAULT 0,
    opex_betrieb REAL NOT NULL DEFAULT 0,
    ghg_factor REAL NOT NULL DEFAULT 1.0,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS handlungsfelder (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    weight REAL NOT NULL DEFAULT 0.2,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    handlungsfeld_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (handlungsfeld_id) REFERENCES handlungsfelder(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS user_groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL UNIQUE,
    user_group_id INTEGER NOT NULL,
    submitted_at TEXT NOT NULL,
    FOREIGN KEY (user_group_id) REFERENCES user_groups(id)
);

CREATE TABLE IF NOT EXISTS response_ratings (
    response_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    scenario_id INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    PRIMARY KEY (response_id, question_id, scenario_id),
    FOREIGN KEY (response_id) REFERENCES responses(id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE,
    FOREIGN KEY (scenario_id) REFERENCES scenarios(id) ON DELETE CASCADE
);
"""


def init_schema() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _migrate_drop_opex_wartung(conn)


def _migrate_drop_opex_wartung(conn: sqlite3.Connection) -> None:
    """Entferne die nicht mehr verwendete Spalte ``opex_wartung`` aus Alt-DBs."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(scenarios)")}
    if "opex_wartung" in cols:
        try:
            conn.execute("ALTER TABLE scenarios DROP COLUMN opex_wartung")
        except sqlite3.OperationalError:
            # SQLite < 3.35 kennt DROP COLUMN nicht – Spalte bleibt ungenutzt liegen.
            pass


# ---------- Settings -------------------------------------------------------

def get_setting(key: str, default: str | None = None) -> str | None:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


# ---------- Scenarios ------------------------------------------------------

def list_scenarios() -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM scenarios ORDER BY sort_order, id"
        ).fetchall()


def upsert_scenario(scenario_id: int | None, name: str, capex: float,
                    opex_betrieb: float,
                    ghg_factor: float, sort_order: int) -> int:
    with get_conn() as conn:
        if scenario_id:
            conn.execute(
                "UPDATE scenarios SET name=?, capex=?, "
                "opex_betrieb=?, ghg_factor=?, sort_order=? WHERE id=?",
                (name, capex, opex_betrieb, ghg_factor, sort_order, scenario_id),
            )
            return scenario_id
        cur = conn.execute(
            "INSERT INTO scenarios(name, capex, opex_betrieb, ghg_factor, sort_order)"
            " VALUES(?, ?, ?, ?, ?)",
            (name, capex, opex_betrieb, ghg_factor, sort_order),
        )
        return cur.lastrowid


def delete_scenario(scenario_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM scenarios WHERE id = ?", (scenario_id,))


# ---------- Handlungsfelder ------------------------------------------------

def list_handlungsfelder() -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM handlungsfelder ORDER BY sort_order, id"
        ).fetchall()


def update_handlungsfeld(hf_id: int, name: str, weight: float, sort_order: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE handlungsfelder SET name=?, weight=?, sort_order=? WHERE id=?",
            (name, weight, sort_order, hf_id),
        )


# ---------- Questions ------------------------------------------------------

def list_questions() -> list[sqlite3.Row]:
    """Alle Fragen, sortiert nach Handlungsfeld und Frage-Sortierung."""
    with get_conn() as conn:
        return conn.execute(
            "SELECT q.*, h.name AS handlungsfeld_name, h.sort_order AS hf_sort "
            "FROM questions q "
            "JOIN handlungsfelder h ON h.id = q.handlungsfeld_id "
            "ORDER BY h.sort_order, h.id, q.sort_order, q.id"
        ).fetchall()


def list_questions_for_hf(hf_id: int) -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM questions WHERE handlungsfeld_id = ? ORDER BY sort_order, id",
            (hf_id,),
        ).fetchall()


def update_question(question_id: int, text: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE questions SET text = ? WHERE id = ?", (text, question_id))


# ---------- User Groups ----------------------------------------------------

def list_user_groups() -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute("SELECT * FROM user_groups ORDER BY id").fetchall()


def add_user_group(name: str) -> int:
    with get_conn() as conn:
        cur = conn.execute("INSERT INTO user_groups(name) VALUES(?)", (name,))
        return cur.lastrowid


def delete_user_group(group_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM user_groups WHERE id = ?", (group_id,))


# ---------- Responses ------------------------------------------------------

def save_response(user_group_id: int, ratings: dict[tuple[int, int], int]) -> str:
    """Speichere eine vollständige Bewertung. `ratings`: {(question_id, scenario_id): 1..5}."""
    session_id = str(uuid.uuid4())
    submitted_at = datetime.utcnow().isoformat(timespec="seconds")
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO responses(session_id, user_group_id, submitted_at) VALUES(?, ?, ?)",
            (session_id, user_group_id, submitted_at),
        )
        response_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO response_ratings(response_id, question_id, scenario_id, rating)"
            " VALUES(?, ?, ?, ?)",
            [(response_id, q_id, s_id, r) for (q_id, s_id), r in ratings.items()],
        )
    return session_id


def count_responses() -> int:
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS c FROM responses").fetchone()
        return int(row["c"])


def count_responses_by_group() -> dict[int, int]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT user_group_id, COUNT(*) AS c FROM responses GROUP BY user_group_id"
        ).fetchall()
        return {int(r["user_group_id"]): int(r["c"]) for r in rows}


def fetch_all_ratings(user_group_id: int | None = None) -> list[sqlite3.Row]:
    """Liefere Rohbewertungen optional gefiltert nach Nutzergruppe."""
    query = (
        "SELECT rr.question_id, rr.scenario_id, rr.rating, r.user_group_id, "
        "       q.handlungsfeld_id "
        "FROM response_ratings rr "
        "JOIN responses r ON r.id = rr.response_id "
        "JOIN questions q ON q.id = rr.question_id"
    )
    params: tuple = ()
    if user_group_id is not None:
        query += " WHERE r.user_group_id = ?"
        params = (user_group_id,)
    with get_conn() as conn:
        return conn.execute(query, params).fetchall()


def export_responses_csv() -> str:
    """Liefere alle Bewertungen als CSV-String."""
    import csv
    import io

    with get_conn() as conn:
        rows = conn.execute(
            "SELECT r.session_id, r.submitted_at, ug.name AS user_group, "
            "       h.name AS handlungsfeld, q.text AS question, "
            "       s.name AS scenario, rr.rating "
            "FROM response_ratings rr "
            "JOIN responses r ON r.id = rr.response_id "
            "JOIN user_groups ug ON ug.id = r.user_group_id "
            "JOIN questions q ON q.id = rr.question_id "
            "JOIN handlungsfelder h ON h.id = q.handlungsfeld_id "
            "JOIN scenarios s ON s.id = rr.scenario_id "
            "ORDER BY r.submitted_at, r.session_id, h.sort_order, q.sort_order, s.sort_order"
        ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["session_id", "submitted_at", "user_group", "handlungsfeld",
                     "question", "scenario", "rating"])
    for r in rows:
        writer.writerow([r["session_id"], r["submitted_at"], r["user_group"],
                         r["handlungsfeld"], r["question"], r["scenario"], r["rating"]])
    return buf.getvalue()


def delete_all_responses() -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM response_ratings")
        conn.execute("DELETE FROM responses")
