# src/services/news_feed.py
from __future__ import annotations
import asyncio
from dataclasses import dataclass
from typing import List, Optional, Iterable
import aiohttp
import feedparser
import random
import time

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0 Safari/537.36"
)

MEDIA_FEEDS: list[list[str]] = [
    [
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://www.coindesk.com/arc/outboundfeeds/rss/?outputType=xml",
        "https://feeds.feedburner.com/CoinDesk",
    ],
    [
        "https://cointelegraph.com/rss",
        "https://cointelegraph.com/archives",
        "https://cointelegraph.com/tags/bitcoin.rss",
    ],
    [
        "https://decrypt.co/feed",
        "https://decrypt.co/feed?output=rss",
    ],
    [
        "https://news.bitcoin.com/feed/",
    ],
    [
        "https://bitcoinmagazine.com/.rss/full/",
        "https://bitcoinmagazine.com/.rss",
    ],
    [
        "https://cryptopotato.com/feed/",
    ],
    [
        "https://coingape.com/feed/",
    ],
]

ALL_X_HANDLES: list[str] = [
    "intocryptoverse","justinsuntron","raoulgmi","tyler","vitalikbuterin",
    "saylor","elonmusk","APompliano","Whale_alert","WatcherGuru","CryptoCobain",
    "WhalePanda","balajis","aantonop","cz_binance",
    # ... додай інші ...
]

NITTER_BASES = [
    "https://nitter.net",
    "https://nitter.cz",
    "https://nitter.privacydev.net",
]
RSSHUB_BASES = [
    "https://rsshub.app",
]

SYMBOL_SYNONYMS: dict[str, list[str]] = {
    "BTC": ["bitcoin", "btc"],
    "ETH": ["ethereum", "eth"],
    "SOL": ["solana", "sol"],
    "BNB": ["bnb"],
    "XRP": ["xrp", "ripple"],
    "DOGE": ["doge", "dogecoin"],
    "TON": ["ton", "toncoin"],
    "LINK": ["link", "chainlink"],
    # доповнюй за потреби
}


@dataclass
class NewsItem:
    source: str
    title: str
    link: str
    published: Optional[str] = None


async def _fetch_text(session: aiohttp.ClientSession, url: str) -> Optional[str]:
    try:
        async with session.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/rss+xml"},
            timeout=20,
        ) as r:
            if r.status >= 400:
                return None
            return await r.text()
    except Exception:
        return None


async def _fetch_feed_once(url: str) -> list[NewsItem]:
    async with aiohttp.ClientSession() as session:
        text = await _fetch_text(session, url)
        if not text:
            return []
        parsed = feedparser.parse(text)
        out: list[NewsItem] = []
        for e in parsed.entries[:50]:
            title = (getattr(e, "title", "") or "").strip()
            summary = (getattr(e, "summary", "") or "").strip()
            text_combined = f"{title} {summary}".strip()
            out.append(NewsItem(
                source=url,
                title=text_combined,
                link=(getattr(e, "link", "") or "").strip(),
                published=getattr(e, "published", None),
            ))
        return out


async def _fetch_with_fallback(urls: Iterable[str]) -> list[NewsItem]:
    for u in urls:
        items = await _fetch_feed_once(u)
        if items:
            return items
    return []


async def fetch_market_news() -> list[NewsItem]:
    items: list[NewsItem] = []
    for group in MEDIA_FEEDS:
        got = await _fetch_with_fallback(group)
        if got:
            items.extend(got[:20])
        await asyncio.sleep(0.5)
    return items[:120]


async def fetch_macro_events() -> list[NewsItem]:
    macro_feeds = [
        ["https://www.investing.com/rss/news.rss"],
        ["https://www.investing.com/rss/market_overview.rss"],
    ]
    items: list[NewsItem] = []
    for group in macro_feeds:
        got = await _fetch_with_fallback(group)
        if got:
            items.extend(got[:20])
        await asyncio.sleep(0.5)
    return items[:60]


async def fetch_events() -> list[NewsItem]:
    feeds = [
        ["https://blog.kraken.com/feeds/posts/default?alt=rss"],
    ]
    items: list[NewsItem] = []
    for group in feeds:
        got = await _fetch_with_fallback(group)
        if got:
            items.extend(got[:20])
        await asyncio.sleep(0.4)
    return items[:40]


async def fetch_x_posts(handles: Optional[list[str]] = None) -> list[NewsItem]:
    handles = handles or ALL_X_HANDLES
    handles = list(dict.fromkeys([h.lstrip("@").strip() for h in handles if h.strip()]))

    items: list[NewsItem] = []

    async def try_nitter(handle: str) -> list[NewsItem]:
        bases = NITTER_BASES.copy()
        random.shuffle(bases)
        for base in bases:
            url = f"{base}/{handle}/rss"
            got = await _fetch_feed_once(url)
            if got:
                for x in got[:20]:
                    x.source = f"x:@{handle}"
                return got
        return []

    async def try_rsshub(handle: str) -> list[NewsItem]:
        bases = RSSHUB_BASES.copy()
        random.shuffle(bases)
        for base in bases:
            url = f"{base}/twitter/user/{handle}"
            got = await _fetch_feed_once(url)
            if got:
                for x in got[:20]:
                    x.source = f"x:@{handle}"
                return got
        return []

    for h in handles:
        got = await try_nitter(h)
        if not got:
            got = await try_rsshub(h)
        items.extend(got)
        await asyncio.sleep(0.3)

    return items


def render_news_list(items: list[NewsItem], limit: int = 10) -> str:
    items = items[:limit]
    if not items:
        return "📰 Немає свіжих заголовків."
    lines = []
    for it in items:
        src = it.source.split("/")[2] if it.source.startswith("http") else it.source
        lines.append(f"• {it.title}\n  {it.link}  (src: {src})")
    return "📰 Останні заголовки:\n\n" + "\n".join(lines)


def published_to_epoch(published: Optional[str]) -> Optional[int]:
    """
    Конвертує рядок дати з RSS у epoch (UTC).
    Підтримує кілька поширених форматів. Повертає None, якщо не вдалось.
    """
    if not published:
        return None
    txt = published.strip()
    fmts = [
        "%a, %d %b %Y %H:%M:%S %Z",
        "%a, %d %b %Y %H:%M:%S %z",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%d %H:%M:%S %z",
        "%Y-%m-%d %H:%M:%S",
    ]
    for f in fmts:
        try:
            return int(time.mktime(time.strptime(txt, f)))
        except Exception:
            continue
    try:
        return int(time.mktime(time.strptime(txt, "%a, %d %b %Y %H:%M:%S")))
    except Exception:
        return None


# ===================== НОВИНИ/ТВІТИ ПО КОНКРЕТНІЙ МОНЕТІ =====================

def _norm_symbol_base(symbol: str) -> str:
    s = (symbol or "").strip().upper().replace(" ", "")
    if "/" in s:
        return s.split("/", 1)[0]
    if s.endswith("USDT"):
        return s[:-4]
    return s

def _symbol_keywords(base: str) -> list[str]:
    keys = [base.lower(), f"${base.lower()}", f"#{base.lower()}"]
    for k in SYMBOL_SYNONYMS.get(base, []):
        if k and k.lower() not in keys:
            keys.append(k.lower())
    return keys

def _match_symbol(text: str, keys: list[str]) -> bool:
    t = (text or "").lower()
    return any(k in t for k in keys)

async def fetch_symbol_news(symbol: str, limit: int = 12) -> list[NewsItem]:
    """
    Повертає добірку згадок по монеті:
    1) Спочатку беремо з локальної БД X/медіа (якщо доступна) — швидко і стабільно.
    2) Якщо мало — добираємо з live RSS (медіа) + X RSS.
    """
    base = _norm_symbol_base(symbol)
    keys = _symbol_keywords(base)

    out: list[NewsItem] = []

    # 1) локальна БД (ingest_x -> x_store)
    try:
        from src.services.x_store import get_text_since  # type: ignore
        rows = get_text_since(24 * 3600)  # [(title, url), ...], вже відсортовано DESC
        for title, url in rows:
            if _match_symbol(title, keys):
                out.append(NewsItem(source="x_db", title=title, link=(url or "")))
                if len(out) >= limit:
                    return out[:limit]
    except Exception:
        pass

    # 2) live медіа RSS
    try:
        media = await fetch_market_news()
        for it in media:
            if _match_symbol(it.title, keys):
                out.append(NewsItem(source="media", title=it.title, link=it.link))
                if len(out) >= limit:
                    return out[:limit]
    except Exception:
        pass

    # 3) live X RSS (важче, але інколи допомагає)
    try:
        xitems = await fetch_x_posts()
        for it in xitems:
            if _match_symbol(it.title, keys):
                out.append(NewsItem(source=it.source or "x", title=it.title, link=it.link))
                if len(out) >= limit:
                    return out[:limit]
    except Exception:
        pass

    return out[:limit]

def render_symbol_news(symbol: str, items: list[NewsItem], limit: int = 10) -> str:
    base = _norm_symbol_base(symbol)
    items = (items or [])[:limit]
    if not items:
        return f"🧵 Новини/твіти по {base}:\n\n— (згадок не знайдено)"
    lines: list[str] = []
    for it in items:
        src = it.source or "src"
        link = (it.link or "").strip()
        if link:
            lines.append(f"• {it.title}\n  {link}  (src: {src})")
        else:
            lines.append(f"• {it.title}\n  (src: {src})")
    return f"🧵 Новини/твіти по {base}:\n\n" + "\n".join(lines)
