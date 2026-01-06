# src/services/x_api.py
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx


def _ts_from_iso(iso: str) -> int:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return int(dt.astimezone(timezone.utc).timestamp())


class XClient:
    """Офіційний X/Twitter API v2 клієнт (Bearer token).

    Пробуємо два base URL:
      - https://api.x.com/2
      - https://api.twitter.com/2
    """

    def __init__(self, bearer: str):
        self.bearer = bearer.strip()
        self.headers = {"Authorization": f"Bearer {self.bearer}"}
        self._bases = ["https://api.x.com/2", "https://api.twitter.com/2"]

    async def _get(self, path: str, params: Optional[dict] = None) -> Any:
        last_err: Optional[Exception] = None
        for base in self._bases:
            url = f"{base}{path}"
            try:
                async with httpx.AsyncClient(timeout=15.0, trust_env=False) as client:
                    r = await client.get(url, headers=self.headers, params=params)
                    r.raise_for_status()
                    return r.json()
            except Exception as e:
                last_err = e
                continue
        raise last_err or RuntimeError("X API request failed")

    async def user_id_by_username(self, username: str) -> str:
        username = username.lstrip("@")
        data = await self._get(f"/users/by/username/{username}")
        return data["data"]["id"]

    async def recent_tweets(self, user_id: str, max_results: int = 25) -> List[Dict[str, Any]]:
        params = {
            "max_results": max(5, min(100, int(max_results))),
            "tweet.fields": "created_at,lang",
            "exclude": "replies,retweets",
        }
        data = await self._get(f"/users/{user_id}/tweets", params=params)
        out: List[Dict[str, Any]] = []
        for t in (data.get("data") or []):
            tid = t["id"]
            text = (t.get("text") or "").strip()
            if not text:
                continue
            created_at = t.get("created_at")
            ts = _ts_from_iso(created_at) if created_at else int(datetime.now(tz=timezone.utc).timestamp())
            out.append({"id": tid, "text": text, "ts": ts, "url": f"https://x.com/i/web/status/{tid}"})
        return out


def get_x_client_from_env() -> Optional[XClient]:
    bearer = os.environ.get("X_BEARER_TOKEN", "").strip()
    if not bearer:
        return None
    return XClient(bearer)
