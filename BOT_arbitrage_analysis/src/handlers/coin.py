import asyncio
from typing import Dict, Tuple, Optional

from aiogram import Router, types, F
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

from src.services.market.ohlcv import get_ohlcv_summary
from src.services.market.ticker import get_last_price

from src.services.db import get_or_create_user, is_premium_active
from src.services.scheduler import register_watch, is_watching  # один імпорт
from src.keyboards import coin_actions_alerts  # використовуємо розширену клаву

router = Router()

# ключ: (chat_id, message_id)
LIVE_TASKS: Dict[Tuple[int, int], asyncio.Task] = {}


def stop_live_updates_for_message(chat_id: int, message_id: int) -> None:
    key = (chat_id, message_id)
    task: Optional[asyncio.Task] = LIVE_TASKS.pop(key, None)
    if task and not task.done():
        task.cancel()


def _start_live_price_task(message: types.Message, symbol: str, base_text: str) -> None:
    key = (message.chat.id, message.message_id)
    old_task: Optional[asyncio.Task] = LIVE_TASKS.get(key)
    if old_task and not old_task.done():
        old_task.cancel()

    task = asyncio.create_task(_live_price_updates(message, symbol, base_text))
    LIVE_TASKS[key] = task


@router.message(Command("coin"))
async def cmd_coin(message: types.Message, command: CommandObject):
    if not command.args:
        await message.answer(
            "Введи монету у форматі Binance, наприклад:\n"
            "/coin BTCUSDT\n"
            "/coin ETHUSDT\n"
            "/coin SOLUSDT"
        )
        return

    symbol = command.args.strip().upper()
    await _send_coin_summary(message, symbol, edit=False)


@router.callback_query(F.data.startswith("coin:"))
async def coin_from_button(call: CallbackQuery):
    symbol = call.data.split(":", 1)[1].upper()
    await _send_coin_summary(call.message, symbol, edit=True)


@router.callback_query(F.data.startswith("coin_refresh:"))
async def coin_refresh(call: CallbackQuery):
    symbol = call.data.split(":", 1)[1].upper()
    await _send_coin_summary(call.message, symbol, edit=True)


async def _send_coin_summary(target_message: types.Message, symbol: str, edit: bool = False):
    if edit:
        await target_message.edit_text(f"⏳ Отримую дані з Binance для {symbol}...")
    else:
        await target_message.answer(f"⏳ Отримую дані з Binance для {symbol}...")

    try:
        summary = await get_ohlcv_summary(symbol=symbol, timeframe="1h", limit=24)
    except Exception as e:
        print("\n=== COIN SUMMARY ERROR ===")
        print("Symbol:", symbol)
        print("Error type:", type(e))
        print("Error:", e)
        print("=== END COIN SUMMARY ERROR ===\n")

        text = (
            "Не вдалося отримати дані для цієї монети.\n"
            "Можливо, такої пари немає на Binance (спот) "
            "або зараз біржа недоступна."
        )
        # показуємо базову клаву без алертів
        if edit:
            await target_message.edit_text(text)
        else:
            await target_message.answer(text)
        return

    base_text = (
        f"📊 Аналіз {summary.symbol} (таймфрейм {summary.timeframe})\n\n"
        f"• Остання ціна (за 1h-свічками): `{summary.last_price:.3f}`\n"
        f"• Зміна за останню свічку: `{summary.change_pct:+.2f}%`\n"
        f"• Макс за період: `{summary.high:.3f}`\n"
        f"• Мін за період: `{summary.low:.3f}`\n"
        f"• Сумарний обʼєм: `{summary.volume_sum:.2f}`"
    )

    info_text = (
        base_text
        + "\n\n💹 Live ціна запускається...\n"
        + "_Лайв-оновлення активне до 10 хвилин від відкриття аналізу._"
    )

    # стан алертів для цього чату/символу
    try:
        alerts_on = is_watching(target_message.chat.id, summary.symbol, summary.timeframe)
    except Exception:
        alerts_on = False

    if edit:
        await target_message.edit_text(
            info_text,
            parse_mode="Markdown",
            reply_markup=coin_actions_alerts(summary.symbol, alerts_on),
        )
        msg = target_message
    else:
        msg = await target_message.answer(
            info_text,
            parse_mode="Markdown",
            reply_markup=coin_actions_alerts(summary.symbol, alerts_on),
        )

    # автопідписка преміумів на тригер-алерти
    try:
        user = get_or_create_user(target_message.from_user.id)
        if is_premium_active(user):
            register_watch(target_message.chat.id, summary.symbol, summary.timeframe)
            # оновимо кнопку на 🔕
            try:
                await msg.edit_reply_markup(
                    reply_markup=coin_actions_alerts(summary.symbol, True)
                )
            except Exception:
                pass
    except Exception as _e:
        print("[coin] register_watch error:", type(_e), _e)

    _start_live_price_task(msg, summary.symbol, base_text)


async def _live_price_updates(
    message: types.Message,
    symbol: str,
    base_text: str,
    duration_seconds: int = 600,     # 10 хв максимум
    interval_seconds: float = 1.5,   # ~1.5 с
):
    bot = message.bot
    loop = asyncio.get_running_loop()
    start_time = loop.time()
    end_time = start_time + duration_seconds

    last_price: float | None = None
    last_elapsed: int | None = None

    try:
        while loop.time() < end_time:
            elapsed = int(loop.time() - start_time)
            elapsed = max(0, min(elapsed, duration_seconds))

            elapsed_min, elapsed_sec = divmod(elapsed, 60)
            total_min, total_sec = divmod(duration_seconds, 60)
            timer_str = f"{elapsed_min:02d}:{elapsed_sec:02d} / {total_min:02d}:{total_sec:02d}"

            try:
                price = await get_last_price(symbol)

                if (
                    last_price is not None
                    and abs(price - last_price) < 1e-8
                    and last_elapsed is not None
                    and elapsed == last_elapsed
                ):
                    await asyncio.sleep(interval_seconds)
                    continue

                last_price = price
                last_elapsed = elapsed

                text = (
                    base_text
                    + f"\n\n💹 Live ціна (Binance): `{price:.3f}`\n"
                    + f"⏱ Час лайв-режиму: `{timer_str}`\n"
                    + "_Лайв-оновлення зупиниться максимум через 10 хвилин або при виході з монети._"
                )

                await bot.edit_message_text(
                    chat_id=message.chat.id,
                    message_id=message.message_id,
                    text=text,
                    parse_mode="Markdown",
                    reply_markup=coin_actions_alerts(symbol, is_watching(message.chat.id, symbol, "1h")),
                )

            except TelegramRetryAfter as e:
                print("\n=== LIVE PRICE TELEGRAM RETRY AFTER ===")
                print("Symbol:", symbol)
                print("Retry after (sec):", e.retry_after)
                print("=== END LIVE PRICE TELEGRAM RETRY AFTER ===\n")
                await asyncio.sleep(e.retry_after)
                continue

            except TelegramBadRequest as e:
                msg = str(e)
                if "message to edit not found" in msg:
                    break
                if "message is not modified" in msg:
                    await asyncio.sleep(interval_seconds)
                    continue
                print("\n=== LIVE PRICE TELEGRAM ERROR ===")
                print("Symbol:", symbol)
                print("Error:", e)
                print("=== END LIVE PRICE TELEGRAM ERROR ===\n")
                break

            except Exception as e:
                print("\n=== LIVE PRICE ERROR ===")
                print("Symbol:", symbol)
                print("Error type:", type(e))
                print("Error:", e)
                print("=== END LIVE PRICE ERROR ===\n")
                break

            await asyncio.sleep(interval_seconds)

    except asyncio.CancelledError:
        pass
    finally:
        key = (message.chat.id, message.message_id)
        task = LIVE_TASKS.get(key)
        if task and task.done():
            LIVE_TASKS.pop(key, None)
