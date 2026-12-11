"""CoinGecko API client.

Key handling (never hardcode a key):
  COINGECKO_API_KEY   Analyst/Pro plan key  -> pro-api.coingecko.com,
                      header x-cg-pro-api-key
  COINGECKO_DEMO_KEY  free Demo plan key    -> api.coingecko.com,
                      header x-cg-demo-api-key
  (neither set)       free public endpoints, lower rate limits
"""

from __future__ import annotations

import os
import urllib.parse

from .http import ApiError, get_json


class CoinGecko:
    def __init__(self, api_key: str | None = None, demo_key: str | None = None):
        self.api_key = api_key if api_key is not None else os.environ.get("COINGECKO_API_KEY")
        self.demo_key = demo_key if demo_key is not None else os.environ.get("COINGECKO_DEMO_KEY")
        if self.api_key:
            self.base = "https://pro-api.coingecko.com/api/v3"
            self.headers = {"x-cg-pro-api-key": self.api_key}
            self.plan = "analyst/pro (key from env)"
        elif self.demo_key:
            self.base = "https://api.coingecko.com/api/v3"
            self.headers = {"x-cg-demo-api-key": self.demo_key}
            self.plan = "demo (key from env)"
        else:
            self.base = "https://api.coingecko.com/api/v3"
            self.headers = {}
            self.plan = "public free (no key)"

    def _get(self, path: str, params: dict | None = None):
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        return get_json(url, headers=self.headers)

    def ping(self) -> bool:
        try:
            return "gecko_says" in self._get("/ping")
        except ApiError:
            return False

    def coin_by_solana_contract(self, address: str) -> dict | None:
        """Listed-coin data for a Solana mint, or None if not listed.

        Not being listed on CoinGecko is itself a due-diligence signal for
        long-tail tokens, so a 404 is data, not an error.
        """
        try:
            return self._get(f"/coins/solana/contract/{address}")
        except ApiError as e:
            if e.status == 404:
                return None
            raise

    def search(self, query: str) -> list[dict]:
        try:
            return self._get("/search", {"query": query}).get("coins", [])
        except ApiError:
            return []

    def markets(self, coin_ids: list[str]) -> list[dict]:
        if not coin_ids:
            return []
        return self._get("/coins/markets", {
            "vs_currency": "usd",
            "ids": ",".join(coin_ids),
            "price_change_percentage": "24h,7d",
        })
