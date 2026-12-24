"""Seed the fictional HPG-2041 laboratory/boring database (SQLite).

Run:  python data/seed_db.py   -> writes data/hpg2041.sqlite
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "hpg2041.sqlite"

BORING_LAYERS = [
    # boring, top_ft, bottom_ft, uscs, description, n60, w_pct, ll, pi, gamma_pcf
    ("B-1", 0, 12, "SM", "Medium dense silty sand", 18, 14, None, None, 120),
    ("B-1", 12, 28, "CH", "Firm fat clay", 7, 38, 64, 41, 113),
    ("B-1", 28, 40, "SP", "Dense sand", 38, 18, None, None, 125),
    ("B-2", 0, 10, "SM", "Medium dense silty sand", 16, 15, None, None, 120),
    ("B-2", 10, 30, "CH", "Soft to firm fat clay", 5, 42, 68, 45, 112),
    ("B-2", 30, 40, "SP", "Dense sand", 41, 19, None, None, 125),
    ("B-3", 0, 9, "SM", "Medium dense silty sand", 15, 16, None, None, 119),
    ("B-3", 9, 31, "CH", "Soft to firm fat clay", 6, 40, 66, 43, 112),
    ("B-3", 31, 40, "SP", "Dense sand", 36, 18, None, None, 125),
]

CONSOLIDATION_TESTS = [
    # sample_id, boring, depth_ft, e0, cc, cr, sigma_p_psf, cv_ft2_per_day, note
    ("B1-ST3", "B-1", 18, 0.98, 0.38, 0.05, 1900, 0.06, "B-1 is outside the mat footprint"),
    ("B2-ST3", "B-2", 15, 1.08, 0.44, 0.07, 1500, 0.045, "Upper clay; partially disturbed sample"),
    ("B2-ST4", "B-2", 20, 1.05, 0.42, 0.06, 1650, 0.05, "Mid-layer; governs design per GIR Rev B"),
    ("B3-ST4", "B-3", 20, 1.02, 0.40, 0.06, 1700, 0.05, None),
]


def seed(db_path: Path = DB_PATH) -> Path:
    db_path.unlink(missing_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript(
        """
        CREATE TABLE boring_layers (
            boring TEXT, top_ft REAL, bottom_ft REAL, uscs TEXT, description TEXT,
            n60 INTEGER, w_pct REAL, ll REAL, pi REAL, gamma_pcf REAL
        );
        CREATE TABLE consolidation_tests (
            sample_id TEXT PRIMARY KEY, boring TEXT, depth_ft REAL, e0 REAL, cc REAL, cr REAL,
            sigma_p_psf REAL, cv_ft2_per_day REAL, note TEXT
        );
        """
    )
    con.executemany("INSERT INTO boring_layers VALUES (?,?,?,?,?,?,?,?,?,?)", BORING_LAYERS)
    con.executemany("INSERT INTO consolidation_tests VALUES (?,?,?,?,?,?,?,?,?)", CONSOLIDATION_TESTS)
    con.commit()
    con.close()
    return db_path


if __name__ == "__main__":
    print(f"Seeded {seed()}")
