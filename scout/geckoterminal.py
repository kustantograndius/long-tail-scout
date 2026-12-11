"""GeckoTerminal client — CoinGecko's onchain DEX data API.

Free public endpoints, no key required. This is where the Solana long-tail
actually lives: brand-new pools, liquidity, volume and trade counts that
never reach a CEX listing page.
Docs: https://www.geckoterminal.com/dex-api
"""

from __future__ import annotations

from .http import ApiError, get_json

BASE = "https://api.geckoterminal.com/api/v2"
NETWORK = "solana"


def _pool(raw: dict, included: dict) -> dict:
    a = raw.get("attributes", {})
    rel = raw.get("relationships", {})
    base_id = rel.get("base_token", {}).get("data", {}).get("id", "")
    quote_id = rel.get("quote_token", {}).get("data", {}).get("id", "")
    dex_id = rel.get("dex", {}).get("data", {}).get("id", "")
    base = included.get(base_id, {})
    quote = included.get(quote_id, {})
    tx = a.get("transactions", {}).get("h24", {})
    vol = a.get("volume_usd", {})
    chg = a.get("price_change_percentage", {})
    return {
        "address": a.get("address"),
        "name": a.get("name"),
        "dex": dex_id,
        "created_at": a.get("pool_created_at"),
        "base_symbol": base.get("symbol"),
        "base_address": base.get("address"),
        "quote_symbol": quote.get("symbol"),
        "price_usd": _f(a.get("base_token_price_usd")),
        "reserve_usd": _f(a.get("reserve_in_usd")),
        "fdv_usd": _f(a.get("fdv_usd")),
        "market_cap_usd": _f(a.get("market_cap_usd")),
        "volume_h24_usd": _f(vol.get("h24")),
        "volume_h1_usd": _f(vol.get("h1")),
        "price_change_h24_pct": _f(chg.get("h24")),
        "price_change_h1_pct": _f(chg.get("h1")),
        "txns_h24_buys": tx.get("buys"),
        "txns_h24_sells": tx.get("sells"),
        "txns_h24_buyers": tx.get("buyers"),
        "txns_h24_sellers": tx.get("sellers"),
        "url": f"https://www.geckoterminal.com/solana/pools/{a.get('address')}",
    }


def _f(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _included(payload: dict) -> dict:
    out = {}
    for item in payload.get("included", []):
        out[item["id"]] = item.get("attributes", {})
    return out


class GeckoTerminal:
    def __init__(self, network: str = NETWORK):
        self.network = network

    def _pools(self, path: str) -> list[dict]:
        payload = get_json(f"{BASE}{path}")
        inc = _included(payload)
        return [_pool(p, inc) for p in payload.get("data", [])]

    def new_pools(self, page: int = 1) -> list[dict]:
        return self._pools(
            f"/networks/{self.network}/new_pools?page={page}&include=base_token,quote_token,dex")

    def trending_pools(self, page: int = 1) -> list[dict]:
        return self._pools(
            f"/networks/{self.network}/trending_pools?page={page}&include=base_token,quote_token,dex")

    def token(self, address: str) -> dict | None:
        try:
            payload = get_json(f"{BASE}/networks/{self.network}/tokens/{address}")
        except ApiError as e:
            if e.status == 404:
                return None
            raise
        a = payload.get("data", {}).get("attributes", {})
        return {
            "address": a.get("address", address),
            "name": a.get("name"),
            "symbol": a.get("symbol"),
            "decimals": a.get("decimals"),
            "total_supply": _f(a.get("total_supply")),
            "price_usd": _f(a.get("price_usd")),
            "fdv_usd": _f(a.get("fdv_usd")),
            "market_cap_usd": _f(a.get("market_cap_usd")),
            "volume_h24_usd": _f((a.get("volume_usd") or {}).get("h24")),
            "reserve_usd": _f(a.get("total_reserve_in_usd")),
            "url": f"https://www.geckoterminal.com/solana/tokens/{address}",
        }

    def token_pools(self, address: str) -> list[dict]:
        return self._pools(
            f"/networks/{self.network}/tokens/{address}/pools?include=base_token,quote_token,dex")

    def token_info(self, address: str) -> dict | None:
        """Socials / description / GT score when GeckoTerminal has them."""
        try:
            payload = get_json(f"{BASE}/networks/{self.network}/tokens/{address}/info")
        except ApiError as e:
            if e.status in (404, 422):
                return None
            raise
        a = payload.get("data", {}).get("attributes", {})
        return {
            "description": a.get("description"),
            "websites": a.get("websites") or [],
            "twitter_handle": a.get("twitter_handle"),
            "telegram_handle": a.get("telegram_handle"),
            "discord_url": a.get("discord_url"),
            "gt_score": a.get("gt_score"),
            "gt_score_details": a.get("gt_score_details"),
            "holders": a.get("holders"),
            # GeckoTerminal returns "yes" / "no" / "unknown" strings here.
            "is_honeypot": a.get("is_honeypot"),
            "mint_authority": a.get("mint_authority"),
            "freeze_authority": a.get("freeze_authority"),
            "developer_holding_percentage": a.get("developer_holding_percentage"),
            "gt_verified": a.get("gt_verified"),
            "coingecko_coin_id": a.get("coingecko_coin_id"),
        }
