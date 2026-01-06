# src/handlers/coins_events.py
import asyncio
from aiogram import Router, F, types

from src.keyboards import coins_root_menu
from src.services.news_feed import fetch_events, fetch_macro_events, render_news_list
from src.services.ai.gpt_client import generate_events_impact
from src.utils.loading import run_with_timer

router = Router()

@router.callback_query(F.data == "coins:events")
async def coins_events(callback: types.CallbackQuery) -> None:
    bot = callback.message.bot
    chat_id = callback.message.chat.id

    async def _work() -> str:
        # крипто-івенти + великі макро-заголовки разом
        evts = await fetch_events()
        macros = await fetch_macro_events()
        items = (evts[:8] + macros[:8])[:14]
        text = render_news_list(items, limit=14)

        heads = "\n".join([f"- {it.title}" for it in items[:25]]) or "- (мало заголовків)"
        try:
            ai_text = await asyncio.wait_for(generate_events_impact(heads), timeout=16)
            ai_text = ai_text.replace("**", "")
        except Exception:
            ai_text = "ШІ-резюме тимчасово недоступне."

        return text + "\n\n🧠 Можливий вплив (ШІ):\n" + ai_text + "\n\nЦе не фінансова порада."

    final = await run_with_timer(bot, chat_id, _work, prefix="⏳ Збираю події…", timeout_sec=60)
    await callback.message.edit_text(final, reply_markup=coins_root_menu(), parse_mode=None)
    await callback.answer()
