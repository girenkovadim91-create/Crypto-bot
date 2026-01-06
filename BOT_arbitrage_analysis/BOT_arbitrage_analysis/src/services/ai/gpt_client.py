# src/services/ai/gpt_client.py
from __future__ import annotations

import os
from typing import Any, Dict
from openai import AsyncOpenAI
import httpx

# httpx без читання системних проксі (trust_env=False)
_http = httpx.AsyncClient(trust_env=False, timeout=httpx.Timeout(30.0))

# У .env має бути: OPENAI_API_KEY=...
client = AsyncOpenAI(
    api_key=os.getenv("OPENAI_API_KEY", "").strip() or None,
    http_client=_http,
)

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"


async def _call_gpt(system_prompt: str, user_prompt: str, max_tokens: int = 380) -> str:
    """Базовий виклик GPT."""
    if client.api_key is None:
        return "🤖 ШІ зараз недоступний (не налаштований ключ доступу)."

    try:
        resp = await client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=max_tokens,
            temperature=0.3,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as e:
        print("GPT ERROR:", type(e), e)
        return "🤖 ШІ зараз недоступний (помилка при запиті)."


# ===== Маркет-огляд =====
async def generate_market_overview(market_snapshot_text: str) -> str:
    system_prompt = (
        "Ти — аналітик крипторинку. Пиши стисло, по суті. "
        "Формат: 3–5 коротких пунктів. Без 'купи/продай'."
    )
    user_prompt = (
        "Ось зведення по ринку (монети, ціни, зміни, обʼєми):\n\n"
        f"{market_snapshot_text}\n\n"
        "Зроби стислий огляд у 3–5 пунктах: що з ринком, сильні/слабкі, ризики."
    )
    return await _call_gpt(system_prompt, user_prompt, max_tokens=320)


# ===== Радар =====
async def generate_radar_comment(radar_snapshot_text: str) -> str:
    system_prompt = (
        "Ти аналізуєш менш популярні криптомонети з аномальним рухом. "
        "Формат: 3–5 пунктів, 1–2 речення кожен. Без 'купи/продай'."
    )
    user_prompt = (
        "Ось список менш популярних монет з аномальним рухом/обʼємами:\n\n"
        f"{radar_snapshot_text}\n\n"
        "Зроби короткий коментар: що цікаво, де ризик, на що звернути увагу."
    )
    return await _call_gpt(system_prompt, user_prompt, max_tokens=340)


# ===== PRO-аналіз монети (контекст) =====
async def generate_coin_analysis(symbol: str, timeframe: str, summary: Any) -> str:
    """Твій старий 'контекстний' аналіз (без входу/виходу) — лишаємо для сумісності."""
    system_prompt = (
        "Ти — трейдер-аналітик по криптовалютах. Стисло і структуровано.\n"
        "Формат (до 5 пунктів):\n"
        "1) 🎯 Тренд/позиція в діапазоні.\n"
        "2) 📌 Ключові зони (підтримка/опір) — діапазони.\n"
        "3) 🛡 Де сценарій ламається (ризик) — без імперативів.\n"
        "4) 🎯 Потенційні цілі — діапазони.\n"
        "5) ⚠️ 1–2 ключові ризики.\n"
        "Заборонено: 'купи/продай/лонг/шорт/стоп/тейк'. Наприкінці: 'Це не фінансова порада.'"
    )
    data_text = (
        f"Монета: {symbol}\n"
        f"Таймфрейм: {timeframe}\n"
        f"Остання ціна: {summary.last_price}\n"
        f"Зміна за свічку, %: {summary.change_pct}\n"
        f"Макс за період: {summary.high}\n"
        f"Мін за період: {summary.low}\n"
        f"Сумарний обʼєм: {summary.volume_sum}\n"
    )
    user_prompt = (
        "Ось дані по монеті:\n\n"
        f"{data_text}\n"
        "Зроби компактний аналіз у заданому форматі. Без води."
    )
    return await _call_gpt(system_prompt, user_prompt, max_tokens=360)

async def generate_entry_exit_plan(symbol: str, timeframe: str, last_price: float, levels: dict) -> str:
    # Захист: якщо раптом передали не dict
    if not isinstance(levels, dict):
        return "🤖 Помилка: некоректні дані для аналізу.\nЦе не фінансова порада."

    def _p(x: float) -> str:
        x = float(x)
        if x >= 100:
            return f"{x:.2f}"
        if x >= 1:
            return f"{x:.4f}"
        return f"{x:.6f}"

    # Дістаємо значення (і не падаємо, якщо чогось нема)
    range_low  = float(levels.get("range_low", 0.0))
    range_high = float(levels.get("range_high", 0.0))

    up_level   = float(levels.get("up_level", 0.0))
    down_level = float(levels.get("down_level", 0.0))

    inv_long   = float(levels.get("inv_long", 0.0))
    inv_short  = float(levels.get("inv_short", 0.0))

    vol_min    = levels.get("vol_min", 0)

    tp1_long   = float(levels.get("tp1_long", 0.0))
    tp2_long   = float(levels.get("tp2_long", 0.0))
    tp1_short  = float(levels.get("tp1_short", 0.0))
    tp2_short  = float(levels.get("tp2_short", 0.0))

    # Якщо хочеш додатковий контекст (15m/4h, SAR тощо) — можеш передати рядком у levels["extra_context"]
    extra_context = str(levels.get("extra_context", "")).strip()

    system_prompt = """Ти — крипто-аналітик. Твоє завдання: написати зрозумілий трейдерський розбір у стилі прикладу:

        🔍 Загальний аналіз (3–6 пунктів з ✅/⚠️)
        🎯 "Як би я зіграв" (вигаданий сценарій): 2 варіанти — 🔵 LONG та 🔴 SHORT

        Вимоги:
        1) Використовуй ТІЛЬКИ дані, які я дав. НЕ вигадуй індикатори (SAR/RSI/патерни), якщо їх немає в даних.
        2) Якщо якихось даних не вистачає — прямо напиши "даних недостатньо для ...".
        3) Не пиши "купи/продай зараз" або "гарантовано". Це навчальний "вигаданий сценарій".
        4) Пиши українською. Використовуй емодзі як у прикладі (✅⚠️🎯🔵🔴🛑📍).
        5) Вхід/вихід формулюй як умови: "1H close > ..." або "1H close < ..." + volume.
        6) Не пиши про плече.
        7) В кінці коротко: "🧠 Фокус зараз: WAIT/LONG/SHORT — чому" (1–2 рядки).
        8) Останній рядок ЗАВЖДИ: "Це не фінансова порада."

        Обсяг: можна розгорнуто (300–800 слів), але без води.
        """

    user_prompt = (
        f"Монета: {symbol}\n"
        f"Таймфрейм (основний): {timeframe}\n"
        f"Поточна ціна: {_p(last_price)}\n\n"
        f"Діапазон за період: {_p(range_low)} — {_p(range_high)}\n\n"
        "Рівні/умови (1H):\n"
        f"- LONG підтвердження: 1H close > {_p(up_level)} і volume > {vol_min}\n"
        f"- LONG інвалідація (вихід): 1H close < {_p(inv_long)}\n"
        f"- SHORT підтвердження: 1H close < {_p(down_level)} і volume > {vol_min}\n"
        f"- SHORT інвалідація (вихід): 1H close > {_p(inv_short)}\n\n"
        "TP (орієнтири від діапазону, вже пораховано):\n"
        f"- LONG: TP1={_p(tp1_long)}, TP2={_p(tp2_long)}\n"
        f"- SHORT: TP1={_p(tp1_short)}, TP2={_p(tp2_short)}\n\n"
    )

    if extra_context:
        user_prompt += (
            "Додатковий контекст (якщо є; не вигадуй нічого поза ним):\n"
            f"{extra_context}\n\n"
        )

    user_prompt += (
        "Напиши аналіз у стилі прикладу:\n"
        "1) 🔍 Загальний аналіз\n"
        "2) 🎯 Як би я зіграв (вигаданий сценарій) — 🔵 LONG і 🔴 SHORT (вхід/тейки/стоп/умови)\n"
        "3) 🧠 Фокус зараз: WAIT/LONG/SHORT — коротко чому\n"
        "Останній рядок: Це не фінансова порада.\n"
    )

    out = await _call_gpt(system_prompt, user_prompt, max_tokens=1000)
    out = (out or "").replace("**", "").strip()

    # Гарантуємо фінальну фразу, щоб не обрізало
    if "Це не фінансова порада." not in out:
        out = out.rstrip() + ("\n" if out else "") + "Це не фінансова порада."

    # Якщо модель обрізала і написала "Це не фінансова" — дописуємо
    if out.endswith("Це не фінансова"):
        out = out + " порада."

    return out





# ===== Аналіз новин по монеті (X/медіа) =====
async def generate_coin_news_analysis(symbol: str, headlines_block: str) -> str:
    system_prompt = (
        "Ти — аналітик новин крипторинку. Дуже стисло, без порад торгівлі.\n"
        "Формат (5–7 рядків):\n"
        "• Настрій: bullish/bearish/mixed\n"
        "• 2–3 наративи\n"
        "• 1–2 ризики\n"
        "• 1 рядок висновок\n"
        "Наприкінці: 'Це не фінансова порада.'"
    )
    user_prompt = (
        f"Монета: {symbol}\n\n"
        "Заголовки/твіти (сире):\n"
        f"{headlines_block}\n\n"
        "Зроби короткий новинний висновок."
    )
    return await _call_gpt(system_prompt, user_prompt, max_tokens=220)


# ===== X-тренди (watchlist) =====
async def generate_trending_watchlist(top_lines: str, headlines_dump: str) -> str:
    system_prompt = (
        "Ти — крипто-аналітик. На вході ранжований список тикерів за згадками у X/медіа "
        "та сирий дамп заголовків. Завдання — дуже стислий, практичний коментар:\n"
        "— про що саме говорять (наративи: ETF, листинги, хардфорки, регуляторика);\n"
        "— де хайп без підстав;\n"
        "— ризики (волатильність, фейки, ліквідність).\n"
        "Формат: 4–6 пунктів, по 1–2 короткі речення. Без 'купи/продай'."
    )
    user_prompt = (
        "Ранжований список згадок:\n"
        f"{top_lines}\n\n"
        "Добірка заголовків (сире):\n"
        f"{headlines_dump}\n\n"
        "Зроби резюме з 4–6 пунктів українською. Заверш: 'Це не фінансова порада.'"
    )
    return await _call_gpt(system_prompt, user_prompt, max_tokens=260)


# ===== Вплив подій (macro/crypto) =====
async def generate_events_impact(headlines_dump: str) -> str:
    system_prompt = (
        "Ти — аналітик ринку. На вході заголовки подій (біржі, регуляторика, макро). "
        "Поясни потенційний вплив на волатильність/настрій. 3–5 лаконічних пунктів. "
        "Без 'купи/продай'."
    )
    user_prompt = (
        "Заголовки (сире зведення):\n"
        f"{headlines_dump}\n\n"
        "Зроби 3–5 пунктів: ключова суть і можливий вплив. Наприкінці: 'Це не фінансова порада.'"
    )
    return await _call_gpt(system_prompt, user_prompt, max_tokens=220)


async def generate_three_tf_story(symbol: str, pack: dict, levels_1h: dict, bias: str) -> str:
    """
    Стиль як у твоєму прикладі. bias = LONG/SHORT (твій код рахує).
    ВАЖЛИВО: виводимо цілі TP1/TP2/TP3 в кожному сценарії.
    """

    system_prompt = """Ти — крипто-аналітик. Напиши максимально просто і зрозуміло, як у прикладі.

Формат відповіді (дотримуйся структури 1:1):

⸻
🔍 Загальний аналіз трьох графіків (SYMBOL/USDT)
На всіх трьох таймфреймах видно такі моменти:
✅/⚠️ 3–6 пунктів, тільки за даними нижче (PSAR, діапазони, свічка, vol_ratio).
ВАЖЛИВО: не називай "імпульс вниз/вгору", якщо це не підтверджується напрямком свічки (open/close).

⸻
🎯 План дій (можливі сценарії)

🔵 Варіант 1 — ЛОНГ (безпечніший)
- 1–2 рядки пояснення
📍 Точка входу:
➡️ Після підтвердження: 1H close > LONG_LEVEL і volume > VOL_MIN
🎯 Цілі:
 • TP1: ...
 • TP2: ...
 • TP3: ...
🛑 Стоп:
 • ... (invalidation)

⸻
🔴 Варіант 2 — ШОРТ (логічний)
- 1–2 рядки пояснення
📍 Точка входу:
➡️ Після підтвердження: 1H close < SHORT_LEVEL і volume > VOL_MIN
🎯 Цілі:
 • TP1: ...
 • TP2: ...
 • TP3: ...
🛑 Стоп:
 • ... (invalidation)

⸻
🧠 Мій коментар по ситуації
👉 Я б зайшов у LONG або SHORT (обовʼязково одне) — 2–4 причини з даних
але вхід тільки після підтвердження: (умова з рівнями)

Правила:
- Не вигадуй індикатори/рівні.
- Не пиши про плече.
- Числа округлюй (>=100 до 2 знаків).
- Останній рядок: Це не фінансова порада.
"""

    p15 = pack["tfs"]["15m"]
    p1h = pack["tfs"]["1h"]
    p4h = pack["tfs"]["4h"]

    def f2(x: float) -> str:
        x = float(x)
        return f"{x:.2f}" if x >= 100 else (f"{x:.4f}" if x >= 1 else f"{x:.6f}")

    # Важливо: ми даємо і PSAR-тренд, і свічку (open/close), і vol_ratio
    user_prompt = (
        f"SYMBOL={symbol}\n"
        f"LAST_PRICE={f2(pack['last_price'])}\n"
        f"BIAS={bias} (в кінці вибери саме цей напрям як 'я б зайшов')\n\n"

        "=== 15m ===\n"
        f"range: {f2(p15['range_low'])} — {f2(p15['range_high'])}\n"
        f"psar: {p15['psar_trend']} (last={f2(p15['psar_last'])})\n"
        f"candle: O={f2(p15['last_open'])} C={f2(p15['last_close'])}\n"
        f"volume ratio: {p15['vol_ratio']:.2f}x\n\n"

        "=== 1h ===\n"
        f"range: {f2(p1h['range_low'])} — {f2(p1h['range_high'])}\n"
        f"psar: {p1h['psar_trend']} (last={f2(p1h['psar_last'])})\n"
        f"candle: O={f2(p1h['last_open'])} C={f2(p1h['last_close'])}\n"
        f"volume ratio: {p1h['vol_ratio']:.2f}x\n\n"

        "=== 4h ===\n"
        f"range: {f2(p4h['range_low'])} — {f2(p4h['range_high'])}\n"
        f"psar: {p4h['psar_trend']} (last={f2(p4h['psar_last'])})\n"
        f"candle: O={f2(p4h['last_open'])} C={f2(p4h['last_close'])}\n"
        f"volume ratio: {p4h['vol_ratio']:.2f}x\n\n"

        "=== Рівні/умови (1H) ===\n"
        f"LONG_LEVEL={f2(levels_1h['long_entry'])}\n"
        f"VOL_MIN={levels_1h['vol_min']}\n"
        f"LONG_STOP={f2(levels_1h['long_stop'])}\n"
        f"LONG_TP1={f2(levels_1h['tp1_long'])}\n"
        f"LONG_TP2={f2(levels_1h['tp2_long'])}\n"
        f"LONG_TP3={f2(levels_1h['tp3_long'])}\n\n"

        f"SHORT_LEVEL={f2(levels_1h['short_entry'])}\n"
        f"SHORT_STOP={f2(levels_1h['short_stop'])}\n"
        f"SHORT_TP1={f2(levels_1h['tp1_short'])}\n"
        f"SHORT_TP2={f2(levels_1h['tp2_short'])}\n"
        f"SHORT_TP3={f2(levels_1h['tp3_short'])}\n"
    )

    out = await _call_gpt(system_prompt, user_prompt, max_tokens=1000)
    out = (out or "").replace("**", "").strip()
    if "Це не фінансова порада." not in out:
        out += ("\n" if out else "") + "Це не фінансова порада."
    return out
