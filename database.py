"""
Хранение истории проверок NARCOGUARD AI в локальной базе SQLite.
"""
import json
import sqlite3
from datetime import datetime
from typing import Dict, List

DB_PATH = "narcoguard.db"


def get_conn(db_path: str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                source_label TEXT,
                text TEXT NOT NULL,
                language TEXT,
                category_title TEXT,
                risk_level TEXT,
                confidence REAL,
                reasons_json TEXT,
                recommendation TEXT,
                status TEXT
            )
        """)
        conn.commit()


def save_check(result: Dict, source_label: str = "Тестовый пример", db_path: str = DB_PATH) -> int:
    init_db(db_path)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO checks (
                created_at, source_label, text, language, category_title,
                risk_level, confidence, reasons_json, recommendation, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now,
                source_label,
                result["text"],
                result["language"],
                result["category_title"],
                result["risk_level"],
                float(result["confidence"]),
                json.dumps(result["reasons"], ensure_ascii=False),
                result["recommendation"],
                result["status"],
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def list_checks(risk_filter: str = "Все", db_path: str = DB_PATH) -> List[Dict]:
    init_db(db_path)
    with get_conn(db_path) as conn:
        if risk_filter and risk_filter != "Все":
            rows = conn.execute(
                "SELECT * FROM checks WHERE risk_level = ? ORDER BY id DESC", (risk_filter,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM checks ORDER BY id DESC").fetchall()

    items = []
    for r in rows:
        d = dict(r)
        try:
            d["reasons"] = json.loads(d.get("reasons_json") or "[]")
        except Exception:
            d["reasons"] = []
        items.append(d)
    return items


def clear_checks(db_path: str = DB_PATH) -> None:
    init_db(db_path)
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM checks")
        conn.commit()
