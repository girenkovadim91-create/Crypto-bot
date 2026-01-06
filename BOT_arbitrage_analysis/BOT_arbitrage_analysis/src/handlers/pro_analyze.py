# src/handlers/pro_analyze.py
from __future__ import annotations

from aiogram import Router, F, types
from src.keyboards import back_to_charts
from src.services.ui_state import set_pro_symbol_wait, is_pro_symbol_wait
from src.services.db import (
    get_or_create_user,
    is_premium_active,
    free_graph_used_today,
    mark_free_graph_used_today,
)
from src.services.market.ohlcv import get_three_tf_pack
from src.services.ai.gpt_client import generate_three_tf_story

router = Router()

BUF_PCT = 0.002  # 0.2%
WINDOW_1H = 80   # для 1h пакету (внутрішньо)


def _fmt(x: float) -> str:
    x = float(x)
    if x >= 100:
        return f"{x:.2f}"
    if x >= 1:
        return f"{x:.4f}"
    return f"{x:.6f}"


@router.callback_query(F.data == "charts:pro_coin")
async def cb_pro_coin(callback: types.CallbackQuery) -> None:
    chat_id = callback.message.chat.id

    user = get_or_create_user(callback.from_user.id)
    premium_active = is_premium_active(user)

    if not premium_active and free_graph_used_today(user):
        await callback.message.edit_text(
            "🧠 PRO-аналіз\n\nСьогодні безкоштовний PRO-аналіз вже використано.\n"
            "Оформи PRO-доступ для необмежених розборів.",
            reply_markup=back_to_charts(),
            parse_mode=None,
        )
        await callback.answer()
        return

    set_pro_symbol_wait(chat_id, True)
    await callback.message.edit_text(
        "🧠 PRO-аналіз (як у прикладі)\n\n"
        "Надішли символ (наприклад: BTCUSDT / BNBUSDT / SOLUSDT).\n"
        "Я зроблю розбір 15m + 1h + 4h з PSAR і сценаріями LONG/SHORT.",
        reply_markup=back_to_charts(),
        parse_mode=None,
    )
    await callback.answer()


@router.message(F.text & ~F.text.startswith("/"))
async def handle_symbol(message: types.Message) -> None:
    if not is_pro_symbol_wait(message.chat.id):
        return

    set_pro_symbol_wait(message.chat.id, False)

    user = get_or_create_user(message.from_user.id)
    premium_active = is_premium_active(user)

    if not premium_active and free_graph_used_today(user):
        await message.answer(
            "Сьогодні безкоштовний PRO-аналіз вже використано.\n"
            "Оформи PRO-доступ для необмежених розборів.",
            reply_markup=back_to_charts(),
            parse_mode=None,
        )
        return

    symbol = (message.text or "").strip().upper()
    await message.answer(f"⏳ Збираю 15m/1h/4h та PSAR для {symbol}…", parse_mode=None)

    try:
        pack = await get_three_tf_pack(symbol)
    except Exception as e:
        await message.answer(
            f"Не вдалося отримати дані по {symbol}: {type(e).__name__}: {e}",
            reply_markup=back_to_charts(),
            parse_mode=None,
        )
        return

    # 1H рівні (твоя логіка, але з TP1/TP2/TP3 як у прикладі)
    p1h = pack["tfs"]["1h"]
    hiN = float(p1h["range_high"])
    loN = float(p1h["range_low"])
    rng = max(1e-12, hiN - loN)

    avg_vol = float(p1h["avg_vol"])
    vol_min = int(avg_vol)  # простий “мінімум” як раніше

    long_entry = hiN * (1.0 + BUF_PCT)
    short_entry = loN * (1.0 - BUF_PCT)
    long_stop = hiN * (1.0 - BUF_PCT)
    short_stop = loN * (1.0 + BUF_PCT)

    tp1_long = hiN + 0.25 * rng
    tp2_long = hiN + 0.50 * rng
    tp3_long = hiN + 0.75 * rng

    tp1_short = loN - 0.25 * rng
    tp2_short = loN - 0.50 * rng
    tp3_short = loN - 0.75 * rng

    levels_1h = {
        "vol_min": vol_min,
        "long_entry": long_entry,
        "long_stop": long_stop,
        "tp1_long": tp1_long,
        "tp2_long": tp2_long,
        "tp3_long": tp3_long,
        "short_entry": short_entry,
        "short_stop": short_stop,
        "tp1_short": tp1_short,
        "tp2_short": tp2_short,
        "tp3_short": tp3_short,
    }

    # (необовʼязково) короткий тех-блок, щоб трейдер бачив цифри “зразу”
    tech = (
        f"🧠 PRO-аналіз {pack['symbol']} (15m/1h/4h)\n\n"
        f"• Поточна ціна (1h close): {_fmt(pack['last_price'])}\n"
        f"• 1H діапазон: {_fmt(loN)} — {_fmt(hiN)}\n"
        f"• Умови підтвердження:\n"
        f"  🔵 LONG: 1H close > {_fmt(long_entry)} і vol > {vol_min}\n"
        f"  🔴 SHORT: 1H close < {_fmt(short_entry)} і vol > {vol_min}\n\n"
    )
    tech += (
    f"🎯 LONG цілі: {_fmt(tp1_long)} / {_fmt(tp2_long)} / {_fmt(tp3_long)} | стоп: {_fmt(long_stop)}\n"
    f"🎯 SHORT цілі: {_fmt(tp1_short)} / {_fmt(tp2_short)} / {_fmt(tp3_short)} | стоп: {_fmt(short_stop)}\n\n"
    )


     # bias: LONG або SHORT (щоб в кінці ШІ завжди вибрав напрям)
    bull = 0
    bear = 0
    for tf in ("15m", "1h", "4h"):
        if pack["tfs"][tf]["psar_trend"] == "bullish":
            bull += 1
        else:
            bear += 1

    if bull > bear:
        bias = "LONG"
    elif bear > bull:
        bias = "SHORT"
    else:
        # якщо 50/50 — вибираємо той, до якого ближче ціна (умовний пріоритет)
        last_price = float(pack["last_price"])
        dist_long = abs(last_price - float(long_entry))
        dist_short = abs(last_price - float(short_entry))
        bias = "LONG" if dist_long <= dist_short else "SHORT"


    try:
        story = await generate_three_tf_story(pack["symbol"], pack, levels_1h, bias=bias)

    except Exception as e:
        story = f"🤖 ШІ тимчасово недоступний: {type(e).__name__}: {e}\nЦе не фінансова порада."

    await message.answer(tech + story, reply_markup=back_to_charts(), parse_mode=None)

    if not premium_active:
        mark_free_graph_used_today(message.from_user.id)
