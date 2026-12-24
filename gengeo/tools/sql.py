"""Read-only SQL tool over the project lab/boring database."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|attach|pragma|replace)\b", re.I)


def schema(db_path: Path) -> str:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT sql FROM sqlite_master WHERE type='table'").fetchall()
        return "\n".join(r[0] for r in rows)
    finally:
        con.close()


def run_query(db_path: Path, query: str, max_rows: int = 50) -> str:
    q = query.strip().rstrip(";")
    if not q.lower().startswith("select") or FORBIDDEN.search(q) or ";" in q:
        return "ERROR: only a single read-only SELECT statement is allowed."
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        cur = con.execute(q)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchmany(max_rows)
    except sqlite3.Error as e:
        return f"ERROR: {e}"
    finally:
        con.close()
    lines = [" | ".join(cols)] + [" | ".join("" if v is None else str(v) for v in r) for r in rows]
    return "\n".join(lines) if rows else " | ".join(cols) + "\n(no rows)"
