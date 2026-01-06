from aiogram import Router, F
from aiogram.types import CallbackQuery

from src.keyboards import coin_actions_alerts
from src.services.news_feed import fetch_symbol_news, render_symbol_news
from src.services.ai.gpt_client import generate_coin_news_analysis
from src.services.scheduler import is_watching

router = Router()

@router.callback_query(F.data.startswith("coin_news:"))
async def coin_news_analyze(call: CallbackQuery):
    symbol = call.data.split(":", 1)[1].upper()
    await call.message.edit_text(
        f"⏳ Тягну свіжі твіти/новини для {symbol}…",
        reply_markup=coin_actions_alerts(symbol, is_watching(call.message.chat.id, symbol, "1h")),
        parse_mode=None
    )

    try:
        items = await fetch_symbol_news(symbol, limit=12)
        headlines_block = "\n".join([f"- {it.title}" for it in items]) or "— (згадок не знайдено)"
        human_list = render_symbol_news(symbol, items, limit=10)
    except Exception as e:
        print("[coin_news] fetch_symbol_news error:", e)
        headlines_block = "— (згадок не знайдено)"
        human_list = f"🧵 Новини/твіти по {symbol}:\n\nНе вдалося отримати свіжі згадки."

    try:
        ai_text = await generate_coin_news_analysis(symbol, headlines_block)
        ai_text = ai_text.replace("**", "")
    except Exception as e:
        print("[coin_news] GPT error:", e)
        ai_text = "🤖 ШІ-аналіз новин тимчасово недоступний."

    text = f"{human_list}\n\n🧠 Висновок ШІ:\n{ai_text}"
    try:
        await call.message.edit_text(
            text,
            reply_markup=coin_actions_alerts(symbol, is_watching(call.message.chat.id, symbol, "1h")),
            parse_mode=None
        )
    except Exception:
        await call.message.edit_text(
            text,
            reply_markup=coin_actions_alerts(symbol, is_watching(call.message.chat.id, symbol, "1h")),
            parse_mode=None
        )

    await call.answer()
