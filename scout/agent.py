"""Agent orchestration: scout the long tail, inspect one token deeply."""

from __future__ import annotations

from datetime import datetime, timezone

from .coingecko import CoinGecko
from .geckoterminal import GeckoTerminal
from .scoring import assess


class Scout:
    def __init__(self, cg: CoinGecko | None = None, gt: GeckoTerminal | None = None):
        self.cg = cg or CoinGecko()
        self.gt = gt or GeckoTerminal()

    # -- deep dive on one mint -------------------------------------------
    def inspect(self, address: str) -> dict:
        token = self.gt.token(address)
        if token is None:
            raise LookupError(f"token {address} not found on GeckoTerminal (Solana)")
        pools = self.gt.token_pools(address)
        # Only pools where this token is the base asset describe its market;
        # keep the rest as context but score on its own pools.
        own = [p for p in pools if (p.get("base_address") or "").lower() == address.lower()]
        info = self.gt.token_info(address)
        try:
            cg_coin = self.cg.coin_by_solana_contract(address)
        except Exception:
            cg_coin = None  # rate-limited public tier must not kill the memo
        result = assess(token, own or pools, info, cg_coin)
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "token": token,
            "pools": own or pools,
            "info": info,
            "coingecko": ({"id": cg_coin.get("id"), "name": cg_coin.get("name"),
                           "symbol": cg_coin.get("symbol"),
                           "market_cap_rank": cg_coin.get("market_cap_rank")}
                          if cg_coin else None),
            "coingecko_plan": self.cg.plan,
            "assessment": result,
        }

    # -- scan new + trending pools, score every base token ---------------
    def scout(self, limit: int = 12) -> dict:
        seen: dict[str, dict] = {}
        for source, pools in (("new", self.gt.new_pools()), ("trending", self.gt.trending_pools())):
            for p in pools:
                addr = p.get("base_address")
                if not addr or addr in seen:
                    continue
                # Skip stablecoin/SOL-base pools: we scout the long tail.
                if (p.get("base_symbol") or "").upper() in {"SOL", "WSOL", "USDC", "USDT"}:
                    continue
                seen[addr] = {"source": source, "pool": p}
        ranked = []
        for addr, item in list(seen.items())[: limit * 2]:
            p = item["pool"]
            token = {"address": addr, "name": p.get("base_symbol"),
                     "symbol": p.get("base_symbol"), "price_usd": p.get("price_usd"),
                     "fdv_usd": p.get("fdv_usd"), "market_cap_usd": p.get("market_cap_usd"),
                     "volume_h24_usd": p.get("volume_h24_usd"),
                     "reserve_usd": p.get("reserve_usd")}
            result = assess(token, [p], None, None)
            ranked.append({"source": item["source"], "token": token, "pool": p,
                           "assessment": result})
        ranked.sort(key=lambda r: r["assessment"].score, reverse=True)
        return {"generated_at": datetime.now(timezone.utc).isoformat(),
                "coingecko_plan": self.cg.plan,
                "candidates": ranked[:limit]}
