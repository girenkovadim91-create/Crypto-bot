# src/handlers/start.py
from __future__ import annotations

from aiogram import Router, types, F
from aiogram.filters import CommandStart, Command

from src.keyboards import main_menu
from src.services.x_store import (
    count_posts,
    count_posts_since,
    max_published_ts,
)
from src.services.ingest_x import ingest_once
from src.services.ui_state import is_pro_symbol_wait  # ✅ ДОДАНО

router = Router()


def _fmt_ts(ts: int | None) -> str:
    if not ts:
        return "—"
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


@router.message(CommandStart())
async def cmd_start(message: types.Message) -> None:
    await message.answer(
        "Привіт! 🔥\n"
        "Я — бот для криптоаналізу.\n\n"
        "Допомагаю дивитися базову статистику по монетах, отримувати PRO-аналіз графіків і стежити за ринком.",
        reply_markup=main_menu(),
    )


@router.message(Command("whoami"))
async def cmd_whoami(message: types.Message) -> None:
    await message.answer(f"Твій Telegram ID: `{message.from_user.id}`", parse_mode="Markdown")


@router.message(Command("xstatus"))
async def cmd_xstatus(message: types.Message) -> None:
    try:
        total = count_posts()
        d1 = count_posts_since(24 * 3600)
        d7 = count_posts_since(7 * 24 * 3600)
        last_ts = max_published_ts()
        await message.answer(
            "📡 Статус індексації X/медіа\n\n"
            f"• Усього постів у базі: {total}\n"
            f"• За 24h: {d1}\n"
            f"• За 7d: {d7}\n"
            f"• Остання публікація: { _fmt_ts(last_ts) }\n",
            parse_mode=None,
        )
    except Exception as e:
        await message.answer(f"❌ Помилка статусу: {type(e).__name__}: {e}")


@router.message(Command("ingest_now"))
async def cmd_ingest_now(message: types.Message) -> None:
    await message.answer("⏳ Запускаю одноразовий інджест X/медіа…")
    try:
        found, inserted = await ingest_once()
        await message.answer(f"✅ Готово: знайдено {found}, нових збережено {inserted}.")
    except Exception as e:
        await message.answer(f"❌ Помилка ingest_once: {type(e).__name__}: {e}")


@router.message(F.text & ~F.text.startswith("/"))
async def any_text(message: types.Message) -> None:
    if is_pro_symbol_wait(message.chat.id):
        return

    await message.answer(
        "Я готовий 😊\n"
        "Натисни /start для меню або:\n"
        "• /whoami — твій ID\n"
        "• /xstatus — статус індексації X/медіа\n"
        "• /ingest_now — примусовий збір постів",
    )
