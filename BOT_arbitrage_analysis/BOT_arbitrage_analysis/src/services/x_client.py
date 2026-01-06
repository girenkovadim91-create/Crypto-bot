from __future__ import annotations

import os
import httpx
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

X_API_BASE = "https://api.x.com/2"  # інколи працює також https://api.twitter.com/2


def _ts_from_iso(iso: str) -> int:
    # iso приклад: "2025-12-18T13:55:02.000Z"
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return int(dt.replace(tzinfo=timezone.utc).timestamp())


class XClient:
    def __init__(self, bearer: str):
        self.bearer = bearer.strip()
        self._headers = {"Authorization": f"Bearer {self.bearer}"}

    async def _get(self, path: str, params: Optional[dict] = None) -> Any:
        url = f"{X_API_BASE}{path}"
        async with httpx.AsyncClient(timeout=15.0, trust_env=False) as client:
            r = await client.get(url, headers=self._headers, params=params)
            r.raise_for_status()
            return r.json()

    async def user_id_by_username(self, username: str) -> str:
        username = username.lstrip("@")
        data = await self._get(f"/users/by/username/{username}")
        return data["data"]["id"]

    async def recent_tweets(self, user_id: str, max_results: int = 20) -> List[Dict[str, Any]]:
        params = {
            "max_results": max(5, min(100, max_results)),
            "tweet.fields": "created_at,lang",
            "exclude": "replies,retweets",
        }
        data = await self._get(f"/users/{user_id}/tweets", params=params)
        out = []
        for t in data.get("data", []) or []:
            out.append({
                "post_id": t["id"],
                "text": t.get("text", ""),
                "published_ts": _ts_from_iso(t["created_at"]),
                "lang": t.get("lang", ""),
                "url": f"https://x.com/i/web/status/{t['id']}",
                "source": "x_api",
            })
        return out


def get_x_client_from_env() -> Optional[XClient]:
    bearer = os.getenv("X_BEARER_TOKEN", "").strip()
    if not bearer:
        return None
    return XClient(bearer)
