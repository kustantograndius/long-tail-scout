"""Tiny stdlib HTTP JSON client with honest error reporting."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

USER_AGENT = "LongTailScout/1.0 (+https://www.coingecko.com/en/api)"


class ApiError(Exception):
    def __init__(self, url: str, status: int | None, message: str):
        super().__init__(f"{message} ({url})")
        self.url = url
        self.status = status
        self.message = message


def get_json(url: str, headers: dict | None = None, timeout: float = 20.0):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                "Accept": "application/json",
                                                **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ApiError(url, e.code, f"HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise ApiError(url, None, str(e)) from e
