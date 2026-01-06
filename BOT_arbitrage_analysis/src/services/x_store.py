# src/services/x_store.py
from __future__ import annotations

from pathlib import Path
import sqlite3
from datetime import datetime, timedelta
from typing import Optional, Tuple, List

BASE_DIR = Path(__file__).resolve().parents[2]  # .../src
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "news.db"  # окремо від bot.db


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_x_store() -> None:
    conn = _conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title        TEXT NOT NULL,
            url          TEXT,
            published_ts INTEGER,
            created_at   INTEGER DEFAULT (strftime('%s','now'))
        );
    """)

    cur.execute("PRAGMA table_info(posts)")
    cols = {row[1] for row in cur.fetchall()}

    if "source" not in cols:
        cur.execute("ALTER TABLE posts ADD COLUMN source TEXT DEFAULT 'media'")
    if "url" not in cols:
        cur.execute("ALTER TABLE posts ADD COLUMN url TEXT")
    if "published_ts" not in cols:
        cur.execute("ALTER TABLE posts ADD COLUMN published_ts INTEGER")
    if "created_at" not in cols:
        cur.execute("ALTER TABLE posts ADD COLUMN created_at INTEGER DEFAULT (strftime('%s','now'))")

    try:
        cur.execute("CREATE INDEX IF NOT EXISTS ix_posts_pub ON posts(published_ts)")
    except Exception:
        pass
    try:
        cur.execute("CREATE INDEX IF NOT EXISTS ix_posts_source ON posts(source)")
    except Exception:
        pass
    try:
        cur.execute("CREATE INDEX IF NOT EXISTS ix_posts_url ON posts(url)")
    except Exception:
        pass

    cur.execute("UPDATE posts SET source='media' WHERE source IS NULL")

    conn.commit()
    conn.close()


def add_post(source: str, title: str, url: Optional[str], published_ts: int) -> bool:
    """True якщо додано новий запис.

    Дедуп:
      - якщо є url -> дедуп по url (краще для X API)
      - інакше -> дедуп по (source,title)
    """
    conn = _conn()
    cur = conn.cursor()

    if url:
        cur.execute("SELECT 1 FROM posts WHERE url=? LIMIT 1", (url,))
        if cur.fetchone():
            conn.close()
            return False
    else:
        cur.execute("SELECT 1 FROM posts WHERE source=? AND title=? LIMIT 1", (source, title))
        if cur.fetchone():
            conn.close()
            return False

    cur.execute(
        "INSERT INTO posts(source, title, url, published_ts) VALUES(?,?,?,?)",
        (source, title, url, int(published_ts or 0)),
    )
    conn.commit()
    conn.close()
    return True


def get_text_since(seconds: int) -> List[Tuple[str, Optional[str]]]:
    conn = _conn()
    cur = conn.cursor()
    since = int((datetime.utcnow() - timedelta(seconds=seconds)).timestamp())
    cur.execute(
        "SELECT title, url FROM posts WHERE published_ts >= ? ORDER BY published_ts DESC LIMIT 2000",
        (since,),
    )
    rows = [(r["title"], r["url"]) for r in cur.fetchall()]
    conn.close()
    return rows


def get_text_since_x_only(seconds: int) -> List[Tuple[str, Optional[str]]]:
    conn = _conn()
    cur = conn.cursor()
    since = int((datetime.utcnow() - timedelta(seconds=seconds)).timestamp())
    cur.execute(
        """
        SELECT title, url
        FROM posts
        WHERE published_ts >= ?
          AND source LIKE '@%'
        ORDER BY published_ts DESC
        LIMIT 2000
        """,
        (since,),
    )
    rows = [(r["title"], r["url"]) for r in cur.fetchall()]
    conn.close()
    return rows


def count_posts() -> int:
    conn = _conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS c FROM posts")
    c = int(cur.fetchone()["c"])
    conn.close()
    return c


def count_posts_since(seconds: int) -> int:
    conn = _conn()
    cur = conn.cursor()
    since = int((datetime.utcnow() - timedelta(seconds=seconds)).timestamp())
    cur.execute("SELECT COUNT(*) AS c FROM posts WHERE published_ts >= ?", (since,))
    c = int(cur.fetchone()["c"])
    conn.close()
    return c


def max_published_ts() -> Optional[int]:
    conn = _conn()
    cur = conn.cursor()
    cur.execute("SELECT MAX(published_ts) AS m FROM posts")
    r = cur.fetchone()["m"]
    conn.close()
    return int(r) if r is not None else None
