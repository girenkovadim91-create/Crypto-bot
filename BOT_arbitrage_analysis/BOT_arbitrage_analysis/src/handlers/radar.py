# src/handlers/radar.py

import asyncio
from aiogram import Router, types, F
from aiogram.exceptions import TelegramBadRequest

from src.keyboards import back_to_main
from src.services.market.scanner import fetch_top_and_radar
from src.services.db import get_or_create_user, is_premium_active
from src.services.ai.gpt_client import generate_market_overview, generate_radar_comment

router = Router()


# ---------- форматування чисел ----------

def _short_price(value: float) -> str:
    """
    Акуратне форматування ціни:
    - > 100     → 2 знаки після коми
    - 1–100     → 4 знаки
    - < 1       → 6 знаків
    """
    if value >= 100:
        return f"{value:.2f}"
    elif value >= 1:
        return f"{value:.4f}"
    else:
        return f"{value:.6f}"


def _short_volume(value: float) -> str:
    """
    1921424478 → 1.92B, 310064845 → 310.06M, 137451 → 137.45K
    """
    abs_val = abs(value)
    if abs_val >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2f}B"
    if abs_val >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if abs_val >= 1_000:
        return f"{value / 1_000:.2f}K"
    return f"{value:.0f}"


# ---------- ризик / статус монети ----------

def _risk_label(change_pct: float) -> str:
    """
    Проста шкала по абсолютній зміні за період:
      |change| < 5%   → 🟢 спокійний рух
      5–15%           → 🟡 волатильний, підвищений ризик
      > 15%           → 🔴 агресивний памп/дамп, дуже ризиково
    """
    ch = abs(change_pct)

    if ch < 5:
        return "🟢 Статус: спокійний рух, стандартний ризик"
    elif ch < 15:
        return "🟡 Статус: волатильний, підвищений ризик"
    else:
        return "🔴 Статус: агресивний памп/дамп, дуже високий ризик"


def _format_coin_block(
    idx: int,
    symbol: str,
    last: float,
    change: float,
    vol: float,
) -> str:
    """
    Блок з двох рядків:

    1. BTC — 85694.43 USDT (-1.27%, обʼєм ≈ 1.92B USDT)
       🟢 Статус: спокійний рух, стандартний ризик
    """
    base = symbol.replace("/USDT", "")
    price_str = _short_price(last)
    vol_str = _short_volume(vol)

    line1 = (
        f"{idx}. {base} — {price_str} USDT "
        f"({change:+.2f}%, обʼєм ≈ {vol_str} USDT)"
    )
    line2 = _risk_label(change)

    return f"{line1}\n   {line2}"


# ---------- тріммер для free-версії ----------

def _trim_for_free(text: str, max_chars: int = 175) -> str:
    """
    Обрізаємо довгий ШІ-текст для безкоштовних користувачів,
    щоб зекономити символи.

    - Беремо перші max_chars
    - Пробуємо обрізати по останньому переносу рядка, щоб не рвати фразу
    - Додаємо "..." в кінці
    - Потім дописуємо, що повний текст у PRO
    """
    text = text.strip()
    if len(text) <= max_chars:
        # Короткий текст — показуємо повністю, без PRO-хвоста
        return text

    short = text[:max_chars]

    # якщо є перенос рядка — обрізаємо до нього, щоб виглядало акуратніше
    last_nl = short.rfind("\n")
    if last_nl > max_chars * 0.5:
        short = short[:last_nl]

    short = short.rstrip()

    # додаємо "..." якщо його ще нема
    if not short.endswith("..."):
        short += "..."

    return (
        short
        + "\n\n(Повний розгорнутий аналіз доступний у PRO-версії бота)"
    )



# ===== 🌍 ОГЛЯД УСЬОГО РИНКУ (ПОПУЛЯРНІ МОНЕТИ) =====


@router.callback_query(F.data == "coins:overview")
async def cb_overview(callback: types.CallbackQuery) -> None:
    """
    🌍 Огляд усього ринку (ТОП-10 за обсягом).
    - УСІ бачать усі 10 монет з ціною, % зміни, обʼємом і статусом ризику.
    - PRO користувачі бачать повний GPT-коментар.
    - Free користувачі бачать урізану версію коментаря (перші N символів).
    """
    await callback.answer("Готую огляд ринку...")

    chat_id = callback.message.chat.id
    bot = callback.message.bot

    user = get_or_create_user(callback.from_user.id)
    premium_active = is_premium_active(user)

    # видаляємо попереднє меню "Аналіз монет"
    try:
        await callback.message.delete()
    except TelegramBadRequest:
        pass

    # тягнемо дані (ТОП-10 + радар, але тут беремо тільки ТОП-10)
    loop = asyncio.get_running_loop()
    top_10, _ = await loop.run_in_executor(None, fetch_top_and_radar)

    parts: list[str] = []
    parts.append("🌍 Огляд ринку")
    parts.append("")
    parts.append("ТОП-10 монет за обсягом (24h):")
    parts.append("")

    if not top_10:
        parts.append("— Дані тимчасово недоступні, спробуй пізніше.")
        await bot.send_message(
            chat_id,
            "\n".join(parts),
            reply_markup=back_to_main(),
        )
        return

    # показуємо всі 10 монет з ризик-лейблом
    for idx, coin in enumerate(top_10, start=1):
        parts.append(
            _format_coin_block(
                idx,
                coin.symbol,
                coin.last,
                coin.change_pct,
                coin.quote_volume,
            )
        )

    parts.append("")

    # === GPT-коментар: повний для PRO, урізаний для FREE ===
    try:
        snapshot_text = "\n".join(
            _format_coin_block(
                idx + 1,
                coin.symbol,
                coin.last,
                coin.change_pct,
                coin.quote_volume,
            )
            for idx, coin in enumerate(top_10)
        )
        ai_comment = await generate_market_overview(snapshot_text)
    except Exception as e:
        print("AI ERROR (overview):", e)
        ai_comment = "🤖 ШІ-коментар тимчасово недоступний."

    if premium_active:
        parts.append("🤖 Коментар ШІ:")
        parts.append(ai_comment)
    else:
        parts.append("🤖 Коментар ШІ (скорочена версія):")
        parts.append(_trim_for_free(ai_comment))

    parts.append("")
    parts.append(
        "Це не фінансова порада. Бот показує структуру ринку та ризики, "
        "але рішення про угоди ти приймаєш сам."
    )

    await bot.send_message(
        chat_id,
        "\n".join(parts),
        reply_markup=back_to_main(),
    )


# ===== 🚀 РАДАР НЕПОПУЛЯРНИХ МОНЕТ =====


@router.callback_query(F.data == "coins:radar")
async def cb_radar(callback: types.CallbackQuery) -> None:
    """
    🚀 Радар непопулярних монет.
    - УСІ бачать повний список радара (ціна, % зміни, обʼєм, статус ризику).
    - PRO користувачі бачать повний GPT-коментар.
    - Free бачать урізану версію GPT-коментаря.
    """
    chat_id = callback.message.chat.id
    bot = callback.message.bot

    user = get_or_create_user(callback.from_user.id)
    premium_active = is_premium_active(user)

    # видаляємо старе меню "Аналіз монет"
    try:
        await callback.message.delete()
    except TelegramBadRequest:
        pass

    await callback.answer("Сканую ринок, це може зайняти кілька секунд...")

    loop = asyncio.get_running_loop()
    _, radar_10 = await loop.run_in_executor(None, fetch_top_and_radar)

    lines: list[str] = []
    lines.append("🚀 Радар непопулярних монет")
    lines.append("")

    if not radar_10:
        lines.append("Зараз не вдалося знайти цікавих монет. Спробуй пізніше.")
        await bot.send_message(
            chat_id,
            "\n".join(lines),
            reply_markup=back_to_main(),
        )
        return

    # показуємо всі монети радара з ризик-лейблом
    for idx, coin in enumerate(radar_10, start=1):
        lines.append(
            _format_coin_block(
                idx,
                coin.symbol,
                coin.last,
                coin.change_pct,
                coin.quote_volume,
            )
        )

    lines.append("")

    # === GPT-коментар для радара ===
    try:
        snapshot_text = "\n".join(
            _format_coin_block(
                idx + 1,
                coin.symbol,
                coin.last,
                coin.change_pct,
                coin.quote_volume,
            )
            for idx, coin in enumerate(radar_10)
        )
        ai_comment = await generate_radar_comment(snapshot_text)
    except Exception as e:
        print("AI ERROR (radar):", e)
        ai_comment = "🤖 ШІ-коментар до радара тимчасово недоступний."

    if premium_active:
        lines.append("🤖 Коментар ШІ:")
        lines.append(ai_comment)
        lines.append("")
        lines.append(
            "Це не фінансова порада. Бот показує монети з обсягом і рухом, "
            "але рішення про вхід/вихід ти приймаєш сам."
        )
    else:
        lines.append("🤖 Коментар ШІ (скорочена версія):")
        lines.append(_trim_for_free(ai_comment))
        lines.append("")
        lines.append(
            "Повний розгорнутий аналіз радара доступний у PRO-версії.\n"
            "Нагадування: це не фінансова порада."
        )

    await bot.send_message(
        chat_id,
        "\n".join(lines),
        reply_markup=back_to_main(),
    )
