from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any

# Файл БД: /src/services/../data/bot.db
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "bot.db"


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Створюємо таблицю users, якщо її ще немає + додаємо нові поля при оновленні."""
    conn = _get_conn()
    cur = conn.cursor()

    # базова структура (для нової БД)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE NOT NULL,
            is_premium INTEGER DEFAULT 0,
            premium_until TEXT,
            free_graph_credits INTEGER DEFAULT 0,
            last_free_graph_date TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    # простий “міграційний” хак: додаємо поле, якщо його ще немає
    try:
        cur.execute("ALTER TABLE users ADD COLUMN last_free_graph_date TEXT")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()


def _row_to_user(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "telegram_id": row["telegram_id"],
        "is_premium": bool(row["is_premium"]),
        "premium_until": row["premium_until"],
        "free_graph_credits": row["free_graph_credits"],
        "last_free_graph_date": row["last_free_graph_date"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_user(telegram_id: int) -> Optional[Dict[str, Any]]:
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        return None
    return _row_to_user(row)


def get_or_create_user(telegram_id: int) -> Dict[str, Any]:
    user = get_user(telegram_id)
    if user is not None:
        return user

    now_iso = datetime.utcnow().isoformat(timespec="seconds")
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO users (telegram_id, is_premium, premium_until,
                           free_graph_credits, created_at, updated_at)
        VALUES (?, 0, NULL, 0, ?, ?)
        """,
        (telegram_id, now_iso, now_iso),
    )
    conn.commit()
    conn.close()
    return get_user(telegram_id)  # type: ignore


def grant_premium(telegram_id: int, days: int) -> Dict[str, Any]:
    """
    Додає N днів преміума.
    Якщо преміум вже є – продовжує від поточної дати закінчення.
    """
    user = get_or_create_user(telegram_id)
    now = datetime.utcnow()

    if user["premium_until"]:
        try:
            current_until = datetime.fromisoformat(user["premium_until"])
        except ValueError:
            current_until = now
        base = current_until if current_until > now else now
    else:
        base = now

    new_until = base + timedelta(days=days)
    new_until_iso = new_until.isoformat(timespec="seconds")
    now_iso = now.isoformat(timespec="seconds")

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE users
        SET is_premium = 1,
            premium_until = ?,
            updated_at = ?
        WHERE telegram_id = ?
        """,
        (new_until_iso, now_iso, telegram_id),
    )
    conn.commit()
    conn.close()

    return get_user(telegram_id)  # type: ignore


def add_graph_credits(telegram_id: int, count: int) -> Dict[str, Any]:
    """
    Додає N безкоштовних аналізів графіків.
    """
    _ = get_or_create_user(telegram_id)
    now_iso = datetime.utcnow().isoformat(timespec="seconds")

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE users
        SET free_graph_credits = free_graph_credits + ?,
            updated_at = ?
        WHERE telegram_id = ?
        """,
        (count, now_iso, telegram_id),
    )
    conn.commit()
    conn.close()

    return get_user(telegram_id)  # type: ignore


def is_premium_active(user: Dict[str, Any]) -> bool:
    """
    Перевіряє, чи у юзера активний преміум на даний момент.
    """
    if user["is_premium"] and not user["premium_until"]:
        return True

    if not user["premium_until"]:
        return False

    try:
        until = datetime.fromisoformat(user["premium_until"])
    except ValueError:
        return False

    return until > datetime.utcnow()


def revoke_premium(telegram_id: int) -> Dict[str, Any]:
    """
    Знімає преміум у користувача:
      - is_premium = 0
      - premium_until = NULL
    """
    now_iso = datetime.utcnow().isoformat(timespec="seconds")

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE users
        SET is_premium = 0,
            premium_until = NULL,
            updated_at = ?
        WHERE telegram_id = ?
        """,
        (now_iso, telegram_id),
    )
    conn.commit()
    conn.close()

    return get_or_create_user(telegram_id)


# =========================
# FREE PRO-АНАЛІЗ: 1/доба
# =========================

def free_graph_used_today(user: Dict[str, Any]) -> bool:
    """True, якщо у користувача вже був 1 безкоштовний PRO-аналіз сьогодні (UTC-доба)."""
    today_str = datetime.utcnow().date().isoformat()
    return (user.get("last_free_graph_date") == today_str)


def mark_free_graph_used_today(telegram_id: int) -> None:
    """Позначає, що користувач використав свій free PRO-аналіз сьогодні (оновлює last_free_graph_date)."""
    today_str = datetime.utcnow().date().isoformat()
    now_iso = datetime.utcnow().isoformat(timespec="seconds")

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE users
        SET last_free_graph_date = ?, updated_at = ?
        WHERE telegram_id = ?
        """,
        (today_str, now_iso, telegram_id),
    )
    conn.commit()
    conn.close()
