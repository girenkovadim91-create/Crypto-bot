import httpx
from src.services.market.ohlcv import _to_binance_symbol


async def get_last_price(symbol: str) -> float:
    """
    Повертає останню ціну монети з Binance:
    BTCUSDT -> /api/v3/ticker/price
    """
    s = _to_binance_symbol(symbol)
    url = "https://api.binance.com/api/v3/ticker/price"
    params = {"symbol": s}

    async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    return float(data["price"])
