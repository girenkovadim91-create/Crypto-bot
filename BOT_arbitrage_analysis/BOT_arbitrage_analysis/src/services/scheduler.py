from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Dict, Tuple, List, Optional

import ccxt
from aiogram import Bot

# === Параметри тригерів ===
VOL_SMA_N = 20
BUF_PCT = 0.002
UP_VOL_MULT = 1.20
COOL_DOWN_SEC = 3 * 3600

@dataclass(frozen=True)
class WatchKey:
    chat_id: int
    symbol: str
    timeframe: str

# Підписки та анти-спам для сигналів
_SUBSCRIPTIONS: Dict[WatchKey, bool] = {}
_LAST_SIGNAL: Dict[Tuple[str, str, str], Tuple[float, float]] = {}
# ключ = (symbol, timeframe, signal), значення = (ts, last_close)


# ---------- УТИЛІТИ ----------

def _norm(symbol: str) -> str:
    return symbol.upper().replace(" ", "")

def _to_binance_symbol(symbol: str) -> str:
    s = _norm(symbol)
    if "/" in s:
        return s
    if s.endswith("USDT"):
        base = s[:-4]
        return f"{base}/USDT"
    return s


# ---------- ПУБЛІЧНИЙ API ДЛЯ ПІДПИСОК ----------

def register_watch(chat_id: int, symbol: str, timeframe: str = "1h") -> None:
    key = WatchKey(chat_id=chat_id, symbol=_norm(symbol), timeframe=timeframe)
    _SUBSCRIPTIONS[key] = True

def unregister_watch(chat_id: int, symbol: str, timeframe: str = "1h") -> None:
    key = WatchKey(chat_id=chat_id, symbol=_norm(symbol), timeframe=timeframe)
    _SUBSCRIPTIONS.pop(key, None)

def clear_watches_for_chat(chat_id: int) -> None:
    to_del = [k for k in _SUBSCRIPTIONS.keys() if k.chat_id == chat_id]
    for k in to_del:
        _SUBSCRIPTIONS.pop(k, None)

def list_watches(chat_id: Optional[int] = None) -> List[WatchKey]:
    if chat_id is None:
        return list(_SUBSCRIPTIONS.keys())
    return [k for k in _SUBSCRIPTIONS.keys() if k.chat_id == chat_id]

def is_watching(chat_id: int, symbol: str, timeframe: str = "1h") -> bool:
    key = WatchKey(chat_id=chat_id, symbol=_norm(symbol), timeframe=timeframe)
    return key in _SUBSCRIPTIONS

def toggle_watch(chat_id: int, symbol: str, timeframe: str = "1h", enabled: bool = True) -> None:
    if enabled:
        register_watch(chat_id, symbol, timeframe)
    else:
        unregister_watch(chat_id, symbol, timeframe)


# ---------- OHLCV/ТРИГЕРИ ----------

def _fetch_ohlcv(symbol: str, timeframe: str = "1h", limit: int = 60) -> List[List[float]]:
    ex = ccxt.binance()
    sym = _to_binance_symbol(symbol)
    return ex.fetch_ohlcv(sym, timeframe=timeframe, limit=limit)

def _sma(values: List[float], n: int) -> float:
    if not values:
        return 0.0
    if len(values) < n:
        return sum(values) / max(1, len(values))
    return sum(values[-n:]) / n

def _check_triggers_from_ohlcv(ohlcv: List[List[float]]) -> Dict[str, float]:
    if len(ohlcv) < VOL_SMA_N + 3:
        raise ValueError("Недостатньо свічок для розрахунку тригерів")

    closes = [c[4] for c in ohlcv]
    highs = [c[2] for c in ohlcv]
    lows = [c[3] for c in ohlcv]
    vols = [c[5] for c in ohlcv]

    last_close = float(closes[-2])   # остання ЗАКРИТА
    last_vol = float(vols[-2])

    window = 48 if len(highs) >= 50 else (len(highs) - 2)
    hiN = float(max(highs[-(window+2):-2]))
    loN = float(min(lows[-(window+2):-2]))

    sma_vol = _sma([float(v) for v in vols[:-1]], VOL_SMA_N)

    up_level = hiN * (1.0 + BUF_PCT)
    down_level = loN * (1.0 - BUF_PCT)

    return {
        "close": last_close,
        "highN": hiN,
        "lowN": loN,
        "last_vol": last_vol,
        "sma_vol": float(sma_vol),
        "up_level": up_level,
        "down_level": down_level,
    }

def _detect_signal(metrics: Dict[str, float]) -> Optional[str]:
    c = metrics["close"]
    up_lvl = metrics["up_level"]
    dn_lvl = metrics["down_level"]
    hi = metrics["highN"]
    lo = metrics["lowN"]
    v = metrics["last_vol"]
    sv = metrics["sma_vol"]

    if c > up_lvl and v > (sv * 1.20):
        return "UP_TRIGGER"
    if c < dn_lvl and v > sv:
        return "DOWN_TRIGGER"
    if c < hi * (1.0 - BUF_PCT):
        return "INVALIDATION_UP"
    if c > lo * (1.0 + BUF_PCT):
        return "INVALIDATION_DOWN"
    return None

def _should_send(symbol: str, timeframe: str, signal: str, last_close: float) -> bool:
    key = (_norm(symbol), timeframe, signal)
    now = time.time()
    prev = _LAST_SIGNAL.get(key)
    if prev:
        prev_ts, prev_close = prev
        if now - prev_ts < COOL_DOWN_SEC and abs(prev_close - last_close) / max(1.0, last_close) < 0.0005:
            return False
    _LAST_SIGNAL[key] = (now, last_close)
    return True


# ---------- ФОНОВИЙ ЦИКЛ ----------

async def live_loop_15s(bot: Bot) -> None:
    print("[scheduler] live_loop_15s запущено")
    while True:
        try:
            by_pair: Dict[Tuple[str, str], List[int]] = {}
            for k in list(_SUBSCRIPTIONS.keys()):
                by_pair.setdefault((k.symbol, k.timeframe), []).append(k.chat_id)

            for (symbol, timeframe), chat_ids in by_pair.items():
                try:
                    ohlcv = _fetch_ohlcv(symbol, timeframe=timeframe, limit=max(60, VOL_SMA_N + 4))
                    m = _check_triggers_from_ohlcv(ohlcv)
                    sig = _detect_signal(m)
                    if not sig:
                        continue

                    if not _should_send(symbol, timeframe, sig, m["close"]):
                        continue

                    if sig == "UP_TRIGGER":
                        txt = (
                            f"✅ ЛОНГ-тригер виконано для *{symbol}* ({timeframe}).\n"
                            f"Умова входу виконана: закриття свічки вище діапазону з підвищеним обсягом.\n"
                            f"close≈{m['close']:.4f}, up≈{m['up_level']:.4f}, vol≈{m['last_vol']:.0f} > SMA≈{m['sma_vol']:.0f}\n"
                            f"Нагадування: це не фінансова порада."
                        )
                    elif sig == "DOWN_TRIGGER":
                        txt = (
                            f"✅ ШОРТ-тригер виконано для *{symbol}* ({timeframe}).\n"
                            f"Умова входу виконана: закриття свічки нижче діапазону з підвищеним обсягом.\n"
                            f"close≈{m['close']:.4f}, down≈{m['down_level']:.4f}, vol≈{m['last_vol']:.0f} > SMA≈{m['sma_vol']:.0f}\n"
                            f"Нагадування: це не фінансова порада."
                        )
                    elif sig == "INVALIDATION_UP":
                        txt = (
                            f"⚠️ Інвалідація ап-імпульсу для *{symbol}* ({timeframe}).\n"
                            f"Повернення під верхню межу діапазону.\n"
                            f"close≈{m['close']:.4f}, high≈{m['highN']:.4f}\n"
                            f"Це не фінансова порада."
                        )
                    else:
                        txt = (
                            f"⚠️ Інвалідація даун-імпульсу для *{symbol}* ({timeframe}).\n"
                            f"Повернення над нижню межу діапазону.\n"
                            f"close≈{m['close']:.4f}, low≈{m['lowN']:.4f}\n"
                            f"Це не фінансова порада."
                        )

                    for cid in chat_ids:
                        try:
                            await bot.send_message(cid, txt, parse_mode="Markdown")
                        except Exception as send_err:
                            print(f"[scheduler] send_message error chat={cid}: {send_err}")

                except Exception as pair_err:
                    print(f"[scheduler] error for {symbol} {timeframe}: {pair_err}")

        except Exception as loop_err:
            print(f"[scheduler] loop error: {loop_err}")

        await asyncio.sleep(15)
