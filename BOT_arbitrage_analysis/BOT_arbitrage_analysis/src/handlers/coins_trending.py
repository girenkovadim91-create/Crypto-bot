# src/handlers/coins_trending.py
from __future__ import annotations
import asyncio
import re
from datetime import datetime, timezone

from aiogram import Router, F, types
from aiogram.filters import Command

from src.keyboards import trending_period_kb, coins_root_menu
from src.services.x_store import (
    get_text_since_x_only, count_posts, count_posts_since, max_published_ts
)
from src.services.ai.gpt_client import generate_trending_watchlist
from src.services.ingest_x import ingest_once  # форс-скан

router = Router()

# парсери тегів
_CASHTAG = re.compile(r'(?<![A-Z0-9])\$([A-Z]{2,10})(?![A-Z0-9])')
_HASHTAG = re.compile(r'(?<![A-Z0-9])#([A-Za-z0-9]{2,15})(?![A-Za-z0-9])')

# прості синоніми (розширюй за потреби)
SYMBOL_SYNONYMS = {
    "BTC": ["bitcoin", "btc", "satoshi", "sats"],
    "ETH": ["ethereum", "eth", "vitalik", "rollup", "l2"],
    "SOL": ["solana", "sol"],
    "BNB": ["bnb", "binance chain"],
    "XRP": ["xrp", "ripple"],
    "DOGE": ["doge", "dogecoin", "elon"],
    "TON": ["ton", "toncoin", "telegram coin"],
    "LINK": ["link", "chainlink", "oracle", "oracles"],
}

def _count_mentions_blob(blob: str) -> list[tuple[str, int]]:
    """Рахує КОЖНЕ входження (ваги: $=3, #=2, слова=1/кожне входження)."""
    counts: dict[str, int] = {}
    low = blob.lower()

    for t in _CASHTAG.findall(blob):
        sym = t.upper()
        counts[sym] = counts.get(sym, 0) + 3

    for t in _HASHTAG.findall(blob):
        u = t.upper()
        if 2 <= len(u) <= 10 and u.isalpha():
            counts[u] = counts.get(u, 0) + 2

    for sym, keys in SYMBOL_SYNONYMS.items():
        sym_count = 0
        for k in keys:
            sym_count += low.count(k.lower())
        if sym_count > 0:
            counts[sym] = counts.get(sym, 0) + sym_count

    ranked = [(s, c) for s, c in counts.items() if c > 0]
    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked

def _fmt_ts(ts: int | None) -> str:
    if not ts:
        return "—"
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M UTC")


# ===== СЕРВІСНІ КОМАНДИ (щоб бачити, що відбувається) =====

@router.message(Command("whoami"))
async def whoami(message: types.Message) -> None:
    await message.answer(f"Твій Telegram ID: `{message.from_user.id}`", parse_mode=None)


@router.message(Command("xstatus"))
async def x_status_cmd(message: types.Message) -> None:
    # ВІДКРИТО ДЛЯ ВСІХ (щоб не блокувався статус)
    total = count_posts()
    d1 = count_posts_since(24 * 3600)
    d7 = count_posts_since(7 * 24 * 3600)
    last_ts = max_published_ts()
    await message.answer(
        "📡 Статус індексації X\n\n"
        f"• Усього постів у базі: {total}\n"
        f"• За 24h: {d1}\n"
        f"• За 7d: {d7}\n"
        f"• Остання публікація: { _fmt_ts(last_ts) }\n",
        parse_mode=None,
    )


@router.message(Command("ingest_now"))
async def ingest_now(message: types.Message) -> None:
    # Форс-скан прямо зараз (для діагностики)
    await message.answer("⏳ Запускаю одноразовий інджест X/медіа…")
    try:
        found, inserted = await ingest_once()
        await message.answer(f"✅ Готово: знайдено {found}, нових збережено {inserted}.")
    except Exception as e:
        await message.answer(f"❌ Помилка ingest_once: {type(e).__name__}: {e}")


# ===== Меню "Монети з X" =====

@router.callback_query(F.data == "coins:trending")
async def open_trending(callback: types.CallbackQuery) -> None:
    try:
        await callback.answer()
    except Exception:
        pass

    await callback.message.edit_text(
        "🧵 Монети з X\n\n"
        "Індексація X (акаунти/медіа) крутиться у фоні.\n"
        "— Обери період для аналізу нижче.",
        reply_markup=trending_period_kb(),
        parse_mode=None,
    )


# ===== Аналіз періоду =====

@router.callback_query(F.data.startswith("trending:"))
async def trending_period(callback: types.CallbackQuery) -> None:
    try:
        await callback.answer()
    except Exception:
        pass

    _, period = callback.data.split(":")
    seconds = 24 * 3600 if period == "24h" else 7 * 24 * 3600

    rows = get_text_since_x_only(seconds)  # [(title, url), ...]
    total_rows = len(rows)
    blob = "\n".join([t for t, _ in rows])

    if not blob.strip():
        await callback.message.edit_text(
            "Поки не бачу виражених трендів у стрічці X за обраний період.\n"
            "💡 Запусти /ingest_now, потім /xstatus і повтори спробу.",
            reply_markup=coins_root_menu(),
            parse_mode=None,
        )
        return

    ranking = _count_mentions_blob(blob)
    if not ranking:
        await callback.message.edit_text(
            "Пости є, але згадок монет майже немає (або їх не впізнав парсер).\n"
            "Можна розширити словник синонімів та список акаунтів.",
            reply_markup=coins_root_menu(),
            parse_mode=None,
        )
        return

    top_lines = "\n".join([f"{i+1}. {s} — {c} згадок"
                           for i, (s, c) in enumerate(ranking[:15])])

    # Витягнемо трохи заголовків для контексту ШІ
    heads = "\n".join([f"- {t}" for t, _ in rows[:120]]) or "- (мало заголовків)"

    try:
        ai_text = await asyncio.wait_for(
            generate_trending_watchlist(top_lines, heads),
            timeout=18,
        )
        ai_text = ai_text.replace("**", "")
    except Exception:
        ai_text = "ШІ-резюме тимчасово недоступне."

    last_ts = max_published_ts()
    meta = (
        f"\n\nПроаналізовано: {total_rows} постів; "
        f"остання публікація: {_fmt_ts(last_ts)}."
    )


    text = (
        f"🔥 Трендові монети за {period} (X + медіа):\n\n{top_lines}\n\n"
        f"🧠 Коментар (ШІ):\n{ai_text}{meta}\n\n"
        "Це не фінансова порада."
    )

    await callback.message.edit_text(text, reply_markup=coins_root_menu(), parse_mode=None)
