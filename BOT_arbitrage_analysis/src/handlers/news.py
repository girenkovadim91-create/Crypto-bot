# src/handlers/news.py

import asyncio
from aiogram import Router, types, F

from src.keyboards import game_stub_kb, news_root_kb
from src.services.news_feed import (
    fetch_market_news,
    fetch_macro_events,   # макро/політика/регуляторика
    render_news_list,
)
from src.services.ai.gpt_client import generate_events_impact
from src.utils.loading import run_with_timer

router = Router()


# ===== КОРІНЬ РОЗДІЛУ "Новини" =====
@router.callback_query(F.data == "menu:news")
async def news_root(callback: types.CallbackQuery) -> None:
    text = (
        "📰 Новини та події ринку\n\n"
        "Обери, що подивитися:\n"
        "• 🌍 Макро-події — великі політичні/економічні фактори (FOMC, CPI, перемовини тощо)\n"
        "• 📰 Новини ринку — основні заголовки з топ-медіа\n"
        "• 🎯 Ідеї дня — watch-лист (демо)\n\n"
        "Нагадування: це не фінансова порада."
    )
    await callback.message.edit_text(text, reply_markup=news_root_kb(), parse_mode=None)
    await callback.answer()


# ===== 📰 Новини ринку (залишимо простими) =====
@router.callback_query(F.data == "news:market")
async def news_market(callback: types.CallbackQuery) -> None:
    bot = callback.message.bot
    chat_id = callback.message.chat.id

    async def _work() -> str:
        items = await fetch_market_news()
        text = render_news_list(items, limit=12)
        # короткий ШІ-коментар до ринку (перевикористовуємо events_impact як узагальнений)
        heads = "\n".join([f"- {it.title}" for it in items[:15]]) or "—"
        try:
            ai_text = await asyncio.wait_for(generate_events_impact(heads), timeout=14)
            ai_text = ai_text.replace("**", "")
        except Exception:
            ai_text = "ШІ-резюме тимчасово недоступне."
        return text + "\n\n🧠 Короткий контекст (ШІ):\n" + ai_text

    final_text = await run_with_timer(bot, chat_id, _work, prefix="⏳ Збираю новини…", timeout_sec=60)
    await bot.send_message(chat_id, final_text, reply_markup=game_stub_kb(), parse_mode=None)


# ===== ⚡ Події (ОСНОВНЕ, ЩО ТИ ХОЧЕШ) =====
@router.callback_query(F.data == "news:events")
async def news_events(callback: types.CallbackQuery) -> None:
    """
    Великі макро/політичні події (перемовини, FOMC, CPI, регуляторика тощо)
    + ШІ-резюме впливу на крипторинок.
    """
    bot = callback.message.bot
    chat_id = callback.message.chat.id

    # ховаємо старе повідомлення (щоб не висіло)
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.answer()

    async def _work() -> str:
        items = await fetch_macro_events()
        news_text = render_news_list(items, limit=12)

        # формуємо компактну підбірку заголовків для ШІ
        heads = "\n".join([f"- {it.title}" for it in items[:20]]) or "— важливих заголовків небагато"
        try:
            ai_text = await asyncio.wait_for(generate_events_impact(heads), timeout=18)
            ai_text = ai_text.replace("**", "")
        except Exception as e:
            print("[news:events][AI] error:", e)
            ai_text = "ШІ-резюме тимчасово недоступне."

        return (
            "⚡ Події (макро/політика), що можуть вплинути на крипторинок\n\n"
            + news_text
            + "\n\n🧠 Можливий вплив (ШІ):\n"
            + ai_text
            + "\n\nЦе не фінансова порада."
        )

    final_text = await run_with_timer(bot, chat_id, _work, prefix="⏳ Збираю події…", timeout_sec=60)
    await bot.send_message(chat_id, final_text, reply_markup=news_root_kb(), parse_mode=None)


# ===== 🎯 Ідеї дня (демо) =====
@router.callback_query(F.data == "news:ideas")
async def news_ideas(callback: types.CallbackQuery) -> None:
    text = (
        "🎯 Ідеї дня (watch-лист, демо)\n\n"
        "У майбутньому сюди потраплятимуть монети, які виглядають цікавими "
        "за сукупністю сигналів (обʼєм/волатильність, технічна картина, новини X).\n\n"
        "Поки що це лише каркас."
    )
    await callback.message.edit_text(text, reply_markup=game_stub_kb(), parse_mode=None)
    await callback.answer()
