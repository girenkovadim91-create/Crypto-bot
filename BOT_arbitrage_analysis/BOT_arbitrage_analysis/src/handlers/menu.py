# src/handlers/menu.py

from datetime import datetime

from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.exceptions import TelegramBadRequest

from src.services.ui_state import set_last_main_menu
from src.keyboards import (
    main_menu,
    coins_menu,       # залишено для сумісності (кнопка ТОП-10, якщо треба)
    back_to_main,
    coins_root_menu,  # оновлене підменю: + 🧵 Монети з X, + ⚡ Події ринку
    charts_menu,
    news_root_kb,     # без watchlist, він перенесений до «Аналіз монет»
)

from src.handlers.coin import stop_live_updates_for_message
from src.services.db import get_or_create_user, is_premium_active

router = Router()


# ===== ГОЛОВНЕ МЕНЮ / НАЗАД =====

@router.callback_query(F.data == "menu:main")
async def back_main(call: CallbackQuery):
    """
    Повернення в головне меню.
    Гасимо live-оновлення для цього повідомлення, видаляємо його і шлемо нове з головним меню.
    """
    try:
        stop_live_updates_for_message(call.message.chat.id, call.message.message_id)
    except Exception:
        pass

    chat_id = call.message.chat.id

    try:
        await call.message.delete()
    except TelegramBadRequest:
        # якщо вже видалено/змінено — ігноруємо
        pass

    sent = await call.message.bot.send_message(
        chat_id,
        "Привіт! 🔥\nЯ — Crypto Kernel, бот криптоаналізу. Обери дію нижче:",
        reply_markup=main_menu(),
    )
    set_last_main_menu(chat_id, sent.message_id)


# ===== АНАЛІЗ МОНЕТ (ПІДМЕНЮ) =====

@router.callback_query(F.data == "menu:coins")
async def open_coins_menu(call: CallbackQuery):
    text = (
        "📊 Аналіз монет\n\n"
        "Обери режим:\n"
        "• 🌍 Огляд усього ринку — короткий зріз по топ-монетах.\n"
        "• 🚀 Радар непопулярних (PRO) — менш відомі монети з аномальними обʼємами/рухом.\n"
        "• 🧵 Монети з X (watchlist) — тренд за згадками у X + висновок ШІ.\n"
        "• ⚡ Події ринку — анонси/статуси + короткий вплив від ШІ.\n\n"
        "Нагадування: це не фінансова порада."
    )

    await call.message.edit_text(
        text,
        reply_markup=coins_root_menu(),
        parse_mode=None,
    )
    await call.answer()


# ===== ТОП-10 МОНЕТ (за бажанням, демо) =====

@router.callback_query(F.data == "menu:top")
async def open_top_menu(call: CallbackQuery):
    top_list = [
        "1) BTCUSDT",
        "2) ETHUSDT",
        "3) BNBUSDT",
        "4) SOLUSDT",
        "5) XRPUSDT",
        "6) TONUSDT",
        "7) DOGEUSDT",
        "8) ADAUSDT",
        "9) LINKUSDT",
        "10) OPUSDT",
    ]

    text = (
        "🔥 ТОП-10 монет (демо-версія)\n\n"
        "Можна підмінити на реальний рейтинг за обʼємом/трендом або зробити інтерактивний вибір монет.\n\n"
        + "\n".join(top_list)
    )

    await call.message.edit_text(
        text,
        reply_markup=back_to_main(),
        parse_mode=None,
    )
    await call.answer()


# ===== АНАЛІЗ ГРАФІКІВ (PRO) =====

@router.callback_query(F.data == "menu:charts")
async def open_charts_menu(call: CallbackQuery):
    """
    Екран PRO-аналізу графіків.
    Показуємо опис + кнопки з charts_menu().
    """
    text = (
        "📈 Аналіз графіків (PRO)\n\n"
        "Тут можна запустити PRO-аналіз конкретної монети:\n"
        "• загальна картина тренду\n"
        "• ключові зони підтримки/опору\n"
        "• сценарії up/down/flat\n"
        "• стислий висновок ШІ\n\n"
        "Нагадування: це не фінансова порада."
    )

    await call.message.edit_text(
        text,
        reply_markup=charts_menu(),
        parse_mode=None,
    )
    await call.answer()


# ===== НОВИНИ ТА ПОДІЇ =====

@router.callback_query(F.data == "menu:news")
async def open_news_root(call: CallbackQuery):
    """
    Кореневий екран 'Новини та події ринку'.
    Watchlist з X перенесено до «📊 Аналіз монет».
    """
    text = (
        "📰 Новини та події ринку\n\n"
        "Обери, що подивитися:\n"
        "• 📰 Новини ринку — заголовки з крипто-медіа\n"
        "• ⚡ Події — важливі дати, анонси бірж, статуси сервісів\n"
        "• 🎯 Ідеї дня — свіжі пости з X (без фільтра по символах)\n\n"
        "Watchlist з X тепер у розділі «📊 Аналіз монет»."
    )

    await call.message.edit_text(
        text,
        reply_markup=news_root_kb(),
        parse_mode=None,
    )
    await call.answer()


# ===== СТАТУС ДОСТУПУ =====

@router.callback_query(F.data == "menu:status")
async def show_status(call: CallbackQuery):
    user = get_or_create_user(call.from_user.id)

    premium_active = is_premium_active(user)
    prem_status = "активний ✅" if premium_active else "неактивний ❌"
    premium_until_str = user["premium_until"] or "-"

    days_left_str = "0"
    if user["premium_until"]:
        try:
            until = datetime.fromisoformat(user["premium_until"])
            delta = until - datetime.utcnow()
            days_left = max(delta.days, 0)
            days_left_str = str(days_left)
        except Exception:
            days_left_str = "0"

    credits_str = "∞ (преміум)" if premium_active else str(user.get("free_graph_credits", 0))

    today_str = datetime.utcnow().date().isoformat()
    if user.get("last_free_graph_date") == today_str:
        daily_str = "сьогодні вже використаний ❌"
    else:
        daily_str = "сьогодні доступний ✅"

    text = (
        "👤 Твій статус доступу\n\n"
        f"Telegram ID: {user['telegram_id']}\n"
        f"Преміум: {prem_status}\n"
        f"Преміум діє до: {premium_until_str}\n"
        f"Залишилось днів преміума: {days_left_str}\n"
        f"Безкоштовних аналізів (кредити): {credits_str}\n"
        f"Щоденний безкоштовний аналіз: {daily_str}"
    )

    await call.message.edit_text(
        text,
        reply_markup=back_to_main(),
        parse_mode=None,
    )
    await call.answer()
