from dataclasses import dataclass
from typing import List, Tuple

import ccxt


@dataclass
class RadarCoin:
    symbol: str        # наприклад "ACH/USDT"
    last: float        # остання ціна
    change_pct: float  # зміна за 24h, %
    quote_volume: float  # обʼєм у USDT


BIG_COINS = {
    "BTC", "ETH", "BNB", "SOL", "XRP", "TON", "DOGE", "LINK",
    "ADA", "TRX", "LTC", "DOT", "AVAX", "OP", "ARB",
    "USDT", "FDUSD", "BUSD", "USDC",
}


def fetch_top_and_radar() -> Tuple[List[RadarCoin], List[RadarCoin]]:
    """
    Тягнемо всі тікери з Binance і будуємо:
      - top_10 за обсягом (USDT)
      - radar_10: менш відомі монети з хорошим рухом
    """
    exchange = ccxt.binance()
    tickers = exchange.fetch_tickers()

    coins: List[RadarCoin] = []

    for symbol, t in tickers.items():
        # беремо тільки пари до USDT
        if not symbol.endswith("/USDT"):
            continue

        last = float(t.get("last") or 0.0)
        change_pct = float(t.get("percentage") or 0.0)
        quote_volume = float(
            t.get("quoteVolume")
            or t.get("baseVolume")
            or 0.0
        )

        if quote_volume <= 0:
            continue

        coins.append(
            RadarCoin(
                symbol=symbol,
                last=last,
                change_pct=change_pct,
                quote_volume=quote_volume,
            )
        )

    # ТОП-10 за обсягом
    top_10 = sorted(
        coins,
        key=lambda c: c.quote_volume,
        reverse=True,
    )[:10]

    # Кандидати в "радар": не стейбли й не топові мейджори
    radar_candidates = [
        c
        for c in coins
        if c.symbol.split("/")[0] not in BIG_COINS
    ]

    # Сортуємо по зміні % (ті, що сильніше ростуть – вище)
    radar_sorted = sorted(
        radar_candidates,
        key=lambda c: c.change_pct,
        reverse=True,
    )

    radar_10 = radar_sorted[:10]

    return top_10, radar_10
