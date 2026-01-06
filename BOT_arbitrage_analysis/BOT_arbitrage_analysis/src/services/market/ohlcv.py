# src/services/market/ohlcv.py
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Dict, Any, Tuple
import httpx

from src.services.market.indicators import psar


@dataclass
class OhlcvSummary:
    symbol: str
    timeframe: str
    last_price: float
    change_pct: float
    high: float
    low: float
    volume_sum: float


def _to_binance_symbol(symbol: str) -> str:
    s = symbol.upper().replace(" ", "")
    return s.replace("/", "")


def _interval_map(timeframe: str) -> str:
    tf_map = {
        "15m": "15m",
        "1h": "1h",
        "4h": "4h",
        "1d": "1d",
    }
    return tf_map.get(timeframe, timeframe)


async def fetch_klines(symbol: str, timeframe: str, limit: int) -> List[List[Any]]:
    """
    Binance /api/v3/klines
    returns list of lists:
    [ openTime, open, high, low, close, volume, closeTime, ... ]
    """
    binance_symbol = _to_binance_symbol(symbol)
    interval = _interval_map(timeframe)

    url = "https://api.binance.com/api/v3/klines"
    params = {"symbol": binance_symbol, "interval": interval, "limit": limit}

    async with httpx.AsyncClient(timeout=10.0, trust_env=False) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    if not isinstance(data, list) or len(data) < 3:
        raise ValueError("Not enough OHLCV data from Binance")

    return data


async def get_ohlcv_summary(symbol: str, timeframe: str = "1h", limit: int = 48) -> OhlcvSummary:
    data = await fetch_klines(symbol, timeframe, limit)

    closes: List[float] = [float(c[4]) for c in data]
    highs: List[float] = [float(c[2]) for c in data]
    lows: List[float] = [float(c[3]) for c in data]
    vols: List[float] = [float(c[5]) for c in data]

    last_price = closes[-1]
    prev_close = closes[-2]
    change_pct = ((last_price - prev_close) / prev_close * 100.0) if prev_close else 0.0

    return OhlcvSummary(
        symbol=_to_binance_symbol(symbol),
        timeframe=timeframe,
        last_price=last_price,
        change_pct=change_pct,
        high=max(highs),
        low=min(lows),
        volume_sum=sum(vols),
    )


async def get_three_tf_pack(symbol: str, limit_15m: int = 120, limit_1h: int = 80, limit_4h: int = 80) -> Dict[str, Any]:
    """
    Пакет даних для "як у прикладі" (15m/1h/4h + PSAR + обсяги).
    """
    kl_15 = await fetch_klines(symbol, "15m", limit_15m)
    kl_1h = await fetch_klines(symbol, "1h", limit_1h)
    kl_4h = await fetch_klines(symbol, "4h", limit_4h)

    def build(tf: str, data: List[List[Any]]) -> Dict[str, Any]:
        opens = [float(x[1]) for x in data]
        highs = [float(x[2]) for x in data]
        lows  = [float(x[3]) for x in data]
        closes= [float(x[4]) for x in data]
        vols  = [float(x[5]) for x in data]

        ps, bull = psar(highs, lows)
        ps_last = float(ps[-1]) if ps else 0.0
        trend = "bullish" if (bull[-1] if bull else (closes[-1] >= closes[-2])) else "bearish"

        last_open = opens[-1]
        last_close= closes[-1]
        last_high = highs[-1]
        last_low  = lows[-1]
        last_vol  = vols[-1]
        avg_vol   = sum(vols) / max(1, len(vols))
        vol_ratio = (last_vol / avg_vol) if avg_vol else 0.0

        # прості “ключові рівні” як локальні екстремуми за вікно
        highN = max(highs)
        lowN  = min(lows)

        return {
            "tf": tf,
            "range_low": lowN,
            "range_high": highN,
            "last_open": last_open,
            "last_close": last_close,
            "last_high": last_high,
            "last_low": last_low,
            "last_vol": last_vol,
            "avg_vol": avg_vol,
            "vol_ratio": vol_ratio,
            "psar_last": ps_last,
            "psar_trend": trend,
        }

    p15 = build("15m", kl_15)
    p1h = build("1h", kl_1h)
    p4h = build("4h", kl_4h)

    return {
        "symbol": _to_binance_symbol(symbol),
        "last_price": p1h["last_close"],
        "tfs": {
            "15m": p15,
            "1h": p1h,
            "4h": p4h,
        }
    }
