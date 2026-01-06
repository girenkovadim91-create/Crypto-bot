# src/services/ingest_x.py
from __future__ import annotations

import asyncio
import time
import random
import re
import os
from typing import Tuple, Optional

import httpx
import feedparser

from src.services.x_store import add_post
from src.services.x_api import get_x_client_from_env

def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    parts = [p.strip() for p in re.split(r"[\s,]+", raw) if p.strip()]
    return parts or default


NITTER_BASES = [
    "https://nitter.net",
    "https://nitter.poast.org",
    "https://nitter.fdn.fr",
    "https://nitter.privacydev.net",
    "https://nitter.pufe.org",
    "https://nitter.catsarch.com",
    "https://nitter.d420.de",
    "https://n.opnxng.com",
]
RSSHUB_BASES = [
    "https://rsshub.app",
    "https://rsshub.uneccse.com",
]

NITTER_BASES = _env_list("NITTER_BASES", NITTER_BASES)
RSSHUB_BASES = _env_list("RSSHUB_BASES", RSSHUB_BASES)

ALL_X_HANDLES = [
    "@WatcherGuru",
    "@raoulgmi",
    "@intocryptoverse",
    "@balajis",
    "@CryptoCobain",
    "@WhalePanda",
    "@vitalikbuterin",
    "@cz_binance",
    "@aantonop",
    "@saylor",
    "@elonmusk",
]
ALL_X_HANDLES = _env_list("X_HANDLES", ALL_X_HANDLES)

MEDIA_FEEDS = [
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://cointelegraph.com/rss",
    "https://bitcoinmagazine.com/.rss/full/",
    "https://decrypt.co/feed",
]
MEDIA_FEEDS = _env_list("MEDIA_FEEDS", MEDIA_FEEDS)

_X_ID_CACHE: dict[str, str] = {}


def _handle_to_rss_candidates(handle: str) -> list[str]:
    h = handle.lstrip("@")
    out: list[str] = []
    for base in RSSHUB_BASES:
        out.append(f"{base}/twitter/user/{h}")
    for base in NITTER_BASES:
        out.append(f"{base}/{h}/rss")
    return out


def _handle_to_html_candidates(handle: str) -> list[str]:
    h = handle.lstrip("@")
    return [f"{base}/{h}" for base in NITTER_BASES]


async def _fetch(url: str, timeout: float = 10.0) -> Optional[str]:
    try:
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
            r = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code != 200:
                return None
            return r.text
    except Exception:
        return None


async def _parse_feed(url: str) -> list[tuple[str, str, int]]:
    try:
        raw = await _fetch(url, timeout=10.0)
        if not raw:
            return []
        feed = feedparser.parse(raw)
        items = []
        for e in feed.entries[:20]:
            title = (getattr(e, "title", "") or "").strip()
            link = (getattr(e, "link", "") or "").strip()
            if getattr(e, "published_parsed", None):
                ts = int(time.mktime(e.published_parsed))
            else:
                ts = int(time.time())
            if title:
                items.append((title, link, ts))
        return items
    except Exception:
        return []


def _clean_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    s = s.replace("&quot;", '"').replace("&#39;", "'")
    s = re.sub(r"\s+", " ", s).strip()
    return s


async def _parse_nitter_html(url: str) -> list[tuple[str, str, int]]:
    html = await _fetch(url, timeout=12.0)
    if not html:
        return []

    items: list[tuple[str, str, int]] = []
    for m in re.finditer(r'class="tweet-content[^"]*"[^>]*>(.*?)</div>', html, flags=re.S | re.I):
        text = _clean_html(m.group(1))
        if not text:
            continue
        link_m = re.search(r'href="(/[^/]+/status/\d+)"', html[m.start():m.start()+1200])
        link = ""
        if link_m:
            link = url.rstrip("/") + link_m.group(1)
        ts = int(time.time())
        items.append((text, link, ts))
        if len(items) >= 15:
            break
    return items


async def _ingest_handle(handle: str) -> Tuple[int, int]:
    found, inserted = 0, 0

    # 0) X API first
    x = get_x_client_from_env()
    if x is not None:
        try:
            h = handle.lstrip("@")
            user_id = _X_ID_CACHE.get(h)
            if not user_id:
                user_id = await x.user_id_by_username(h)
                _X_ID_CACHE[h] = user_id

            posts = await x.recent_tweets(user_id, max_results=25)
            for p in posts:
                found += 1
                if add_post(source=handle, title=p["text"], url=p["url"], published_ts=p["ts"]):
                    inserted += 1

            if found > 0:
                return found, inserted

        except Exception as e:
            print(f"[ingest_x] X API failed for {handle}: {type(e).__name__}: {e}")

    # 1) RSS fallback
    rss_candidates = _handle_to_rss_candidates(handle)
    random.shuffle(rss_candidates)
    for url in rss_candidates:
        items = await _parse_feed(url)
        if items:
            for title, link, ts in items:
                found += 1
                if add_post(source=handle, title=title, url=link, published_ts=ts):
                    inserted += 1
            return found, inserted

    # 2) HTML fallback
    html_candidates = _handle_to_html_candidates(handle)
    random.shuffle(html_candidates)
    for url in html_candidates:
        items = await _parse_nitter_html(url)
        if items:
            for title, link, ts in items:
                found += 1
                if add_post(source=handle, title=title, url=link, published_ts=ts):
                    inserted += 1
            return found, inserted

    if x is None:
        print(f"[news] X API OFF. X handle failed on all RSS+HTML sources: {handle}")
    else:
        print(f"[news] X API ON but no data. Also RSS+HTML failed for: {handle}")
    return 0, 0


async def _ingest_media_feed(url: str) -> Tuple[int, int]:
    try:
        items = await _parse_feed(url)
        found, inserted = 0, 0
        for title, link, ts in items:
            found += 1
            if add_post(source="media", title=title, url=link, published_ts=ts):
                inserted += 1
        return found, inserted
    except Exception as e:
        print(f"[news] skip feed {url}: {type(e).__name__}: {e}")
        return 0, 0


async def ingest_once() -> tuple[int, int]:
    total_found, total_inserted = 0, 0

    handles = list(ALL_X_HANDLES)
    random.shuffle(handles)

    if get_x_client_from_env() is None:
        print("[ingest_x] X API: OFF (set X_BEARER_TOKEN to enable)")
    else:
        print("[ingest_x] X API: ON")

    for h in handles:
        f, ins = await _ingest_handle(h)
        total_found += f
        total_inserted += ins
        await asyncio.sleep(0.3)

    tasks = [asyncio.create_task(_ingest_media_feed(u)) for u in MEDIA_FEEDS]
    for t in tasks:
        try:
            f, ins = await t
            total_found += f
            total_inserted += ins
        except Exception:
            pass

    return total_found, total_inserted


_running_lock = asyncio.Lock()


async def ingest_loop(period_sec: int = 120) -> None:
    print("[ingest_x] started")
    while True:
        try:
            async with _running_lock:
                _ = await ingest_once()
        except Exception as e:
            print("[ingest_x] loop error:", type(e), e)
        await asyncio.sleep(period_sec)
