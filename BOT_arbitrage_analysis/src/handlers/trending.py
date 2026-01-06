# src/handlers/trending.py
import asyncio
from aiogram import Router, F, types
from src.keyboards import trending_period_kb, news_root_kb
from src.services.x_store import get_text_since
from src.services.news_feed import SYMBOL_SYNONYMS
from src.services.ai.gpt_client import generate_trending_watchlist

router = Router()

def _count_mentions_blob(blob: str) -> list[tuple[str,int]]:
    counts: dict[str,int] = {k:0 for k in SYMBOL_SYNONYMS.keys()}
    t = blob.lower()
    for sym, keys in SYMBOL_SYNONYMS.items():
        for k in keys:
            if k.lower() in t:
                counts[sym] += 1
                break
    ranked = [(s,c) for s,c in counts.items() if c>0]
    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked

@router.callback_query(F.data == "news:trending")
async def open_trending(callback: types.CallbackQuery) -> None:
    await callback.message.edit_text(
        "🧵 Монети з X — вибери період:",
        reply_markup=trending_period_kb(),
        parse_mode=None
    )
    await callback.answer()

@router.callback_query(F.data.startswith("trending:"))
async def trending_period(callback: types.CallbackQuery) -> None:
    _, period = callback.data.split(":")
    seconds = 24*3600 if period=="24h" else 7*24*3600

    rows = get_text_since(seconds)
    blob = "\n".join([t for t,_ in rows])  # тільки заголовки
    ranking = _count_mentions_blob(blob)

    if not ranking:
        await callback.message.edit_text(
            "Поки не бачу виражених трендів у стрічці X за обраний період.",
            reply_markup=news_root_kb(), parse_mode=None
        )
        await callback.answer()
        return

    top_lines = "\n".join([f"{i+1}. {s} — {c} згадок" for i,(s,c) in enumerate(ranking[:10])])
    heads = "\n".join([f"- {t}" for t,_ in rows[:30]]) or "- (мало заголовків)"

    try:
        ai_text = await asyncio.wait_for(
            generate_trending_watchlist(top_lines, heads), timeout=14
        )
        ai_text = ai_text.replace("**", "")
    except Exception:
        ai_text = "ШІ-резюме тимчасово недоступне."

    text = (
        f"🔥 Трендові монети за {period} (X):\n\n{top_lines}\n\n"
        f"🧠 Коментар (ШІ):\n{ai_text}\n\n"
        "_Це не фінансова порада._"
    )
    await callback.message.edit_text(text, reply_markup=news_root_kb(), parse_mode="Markdown")
    await callback.answer()
