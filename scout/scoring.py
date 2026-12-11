"""Transparent risk scoring for Solana long-tail tokens.

Every point is earned by a named rule with the raw evidence attached, so a
reader can re-derive the score from the memo alone. No black box, no LLM
vibes: if the data is missing, the factor scores low and says so.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class Factor:
    name: str
    points: float
    max_points: float
    evidence: str
    flag: str | None = None          # red-flag text when this factor is bad
    severity: str | None = None      # "high" | "medium" | "low"


@dataclass
class Assessment:
    score: float
    grade: str
    verdict: str
    factors: list[Factor] = field(default_factory=list)

    @property
    def red_flags(self) -> list[Factor]:
        order = {"high": 0, "medium": 1, "low": 2}
        return sorted((f for f in self.factors if f.flag),
                      key=lambda f: order.get(f.severity, 3))


def _usd(v: float | None) -> str:
    if v is None:
        return "unknown"
    if v >= 1_000_000:
        return f"${v/1e6:.2f}M"
    if v >= 1_000:
        return f"${v/1e3:.1f}K"
    return f"${v:.0f}"


def _age_hours(iso: str | None, now: datetime) -> float | None:
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    return max(0.0, (now - dt).total_seconds() / 3600)


def _band(value: float, stops: list[tuple[float, float]]) -> float:
    """Piecewise-linear interpolation over (value, points) stops."""
    if value <= stops[0][0]:
        return stops[0][1]
    for (x0, y0), (x1, y1) in zip(stops, stops[1:]):
        if value <= x1:
            return y0 + (y1 - y0) * (value - x0) / (x1 - x0)
    return stops[-1][1]


def assess(token: dict, pools: list[dict], info: dict | None,
           cg_coin: dict | None, now: datetime | None = None) -> Assessment:
    now = now or datetime.now(timezone.utc)
    factors: list[Factor] = []

    reserve = token.get("reserve_usd")
    if reserve is None and pools:
        reserve = sum(p["reserve_usd"] or 0 for p in pools)
    fdv = token.get("fdv_usd")
    volume = token.get("volume_h24_usd")
    if volume is None and pools:
        volume = sum(p["volume_h24_usd"] or 0 for p in pools)

    # 1 — Liquidity depth (20): can you actually exit?
    if reserve:
        pts = _band(math.log10(max(reserve, 1)),
                    [(2, 0), (3, 4), (4, 9), (5, 15), (6, 19), (7, 20)])
        flag = sev = None
        if reserve < 5_000:
            flag, sev = f"Only {_usd(reserve)} total liquidity — a small sell moves price violently", "high"
        elif reserve < 25_000:
            flag, sev = f"Thin liquidity ({_usd(reserve)}) — exit slippage will be severe", "medium"
        factors.append(Factor("Liquidity depth", round(pts, 1), 20,
                              f"total reserve across pools {_usd(reserve)}", flag, sev))
    else:
        factors.append(Factor("Liquidity depth", 0, 20, "no reserve data",
                              "No measurable liquidity", "high"))

    # 2 — Pool age (12): rug window is the first hours/days.
    ages = [h for h in (_age_hours(p.get("created_at"), now) for p in pools) if h is not None]
    if ages:
        oldest = max(ages)
        pts = _band(oldest, [(0, 0), (1, 1), (6, 3), (24, 6), (24 * 7, 9), (24 * 30, 12)])
        flag = sev = None
        if oldest < 6:
            flag, sev = f"Oldest pool is {oldest:.1f}h old — inside the classic rug window", "high"
        elif oldest < 48:
            flag, sev = f"Oldest pool only {oldest:.0f}h old — unproven survival", "medium"
        label = f"{oldest/24:.1f} days" if oldest >= 48 else f"{oldest:.1f} hours"
        factors.append(Factor("Pool age", round(pts, 1), 12,
                              f"oldest pool {label} old ({len(pools)} pool(s) seen)", flag, sev))
    else:
        factors.append(Factor("Pool age", 0, 12, "pool creation time unknown",
                              "Pool age unknown", "medium"))

    # 3 — Exit-liquidity ratio (14): FDV vs real money in the pool.
    if fdv and reserve:
        ratio = fdv / reserve
        pts = _band(math.log10(max(ratio, 1)),
                    [(0, 14), (0.5, 12), (1, 9), (1.5, 5), (2, 2), (2.5, 0)])
        flag = sev = None
        if ratio > 100:
            flag, sev = f"FDV is {ratio:.0f}× the liquidity — paper valuation, no exit", "high"
        elif ratio > 30:
            flag, sev = f"FDV/liquidity ratio {ratio:.0f}× — most holders cannot exit near spot", "medium"
        factors.append(Factor("Exit-liquidity ratio", round(pts, 1), 14,
                              f"FDV {_usd(fdv)} vs liquidity {_usd(reserve)} = {ratio:.1f}×",
                              flag, sev))
    else:
        factors.append(Factor("Exit-liquidity ratio", 3, 14,
                              "FDV or liquidity missing — ratio cannot be verified",
                              "Valuation cannot be checked against liquidity", "medium"))

    # 4 — Volume health (12): real trading vs wash / dead.
    if volume is not None and reserve:
        turnover = volume / reserve if reserve else 0
        if volume < 500:
            pts, flag, sev = 1.0, f"24h volume only {_usd(volume)} — effectively dead market", "medium"
        elif turnover > 20:
            pts, flag, sev = 3.0, (f"24h volume is {turnover:.0f}× liquidity — "
                                   "wash-trading / churn signature"), "high"
        elif turnover > 8:
            pts, flag, sev = 6.0, f"24h turnover {turnover:.1f}× liquidity — unusually hot", "low"
        else:
            pts, flag, sev = 9 + min(3, volume / 100_000), None, None
        factors.append(Factor("Volume health", round(min(pts, 12), 1), 12,
                              f"24h volume {_usd(volume)}, turnover {turnover:.2f}× liquidity",
                              flag, sev))
    else:
        factors.append(Factor("Volume health", 0, 12, "no volume data",
                              "No trading volume data", "medium"))

    # 5 — Trade balance (12): are people buying, or only leaving?
    buys = sum(p["txns_h24_buys"] or 0 for p in pools)
    sells = sum(p["txns_h24_sells"] or 0 for p in pools)
    buyers = sum(p["txns_h24_buyers"] or 0 for p in pools)
    sellers = sum(p["txns_h24_sellers"] or 0 for p in pools)
    total_tx = buys + sells
    if total_tx:
        buy_share = buys / total_tx
        balance_pts = 7 * (1 - abs(buy_share - 0.52) * 2) if buy_share >= 0.3 else 7 * buy_share / 0.3
        traders = buyers + sellers
        breadth_pts = _band(traders, [(0, 0), (10, 1), (50, 2.5), (200, 4), (1000, 5)])
        flag = sev = None
        if buy_share < 0.35:
            flag, sev = (f"Sells dominate: {sells} sells vs {buys} buys in 24h "
                         f"({buy_share:.0%} buys) — distribution in progress"), "high"
        elif traders < 20:
            flag, sev = f"Only {traders} unique traders in 24h — a handful of wallets set the price", "medium"
        factors.append(Factor("Trade balance", round(max(0, balance_pts) + breadth_pts, 1), 12,
                              f"24h {buys} buys / {sells} sells, {buyers} buyers / {sellers} sellers",
                              flag, sev))
    else:
        factors.append(Factor("Trade balance", 0, 12, "no trades in 24h",
                              "Zero trades in 24h", "medium"))

    # 6 — Volatility (8): 24h move on the deepest pool.
    changes = [abs(p["price_change_h24_pct"]) for p in pools
               if p.get("price_change_h24_pct") is not None]
    if changes:
        move = max(changes)
        pts = _band(move, [(0, 8), (10, 7), (30, 5), (80, 2.5), (200, 0)])
        flag = sev = None
        if move > 100:
            flag, sev = f"24h price move {move:.0f}% — casino-grade volatility", "medium"
        factors.append(Factor("Volatility", round(pts, 1), 8,
                              f"largest 24h move across pools {move:.1f}%", flag, sev))
    else:
        factors.append(Factor("Volatility", 2, 8, "no price-change data"))

    # 7 — Market structure (8): more pools/DEXes = harder to fake.
    dexes = {p["dex"] for p in pools if p.get("dex")}
    pts = min(8, len(pools) * 1.6 + len(dexes) * 1.6)
    flag = sev = None
    if len(pools) <= 1:
        flag, sev = "Single pool on a single DEX — one liquidity pull ends the market", "medium"
    factors.append(Factor("Market structure", round(pts, 1), 8,
                          f"{len(pools)} pool(s) across {len(dexes)} DEX(es): "
                          f"{', '.join(sorted(dexes)) or 'unknown'}", flag, sev))

    # 8 — Identity, holders & authority (8): anonymous = disposable,
    # concentrated holders / live mint authority = one wallet ends you.
    pts, bits, flag, sev = 0.0, [], None, None
    if info:
        if info.get("websites"):
            pts += 1.5; bits.append("website")
        if info.get("twitter_handle"):
            pts += 1.5; bits.append(f"X @{info['twitter_handle']}")
        if info.get("telegram_handle") or info.get("discord_url"):
            pts += 1; bits.append("community chat")
        if info.get("description"):
            pts += 1; bits.append("description")
        if info.get("gt_score") is not None:
            pts += min(1, info["gt_score"] / 100)
            bits.append(f"GT score {info['gt_score']:.0f}")
        holders = info.get("holders") or {}
        count = holders.get("count")
        top10 = (holders.get("distribution_percentage") or {}).get("top_10")
        if count:
            pts += _band(math.log10(count), [(1, 0), (2, 0.5), (3, 1.2), (4, 1.7), (5, 2)])
            bits.append(f"{count:,} holders")
        if top10 is not None:
            bits.append(f"top-10 hold {float(top10):.0f}%")
            if float(top10) > 60:
                flag, sev = (f"Top 10 wallets hold {float(top10):.0f}% of supply — "
                             "one dump ends the chart"), "high"
        if str(info.get("mint_authority")).lower() == "yes":
            pts = max(0, pts - 3)
            flag, sev = "Mint authority still live — supply can be inflated at will", "high"
            bits.append("mint authority LIVE")
        if str(info.get("freeze_authority")).lower() == "yes":
            pts = max(0, pts - 2)
            if sev != "high":
                flag, sev = "Freeze authority still live — your tokens can be frozen", "medium"
            bits.append("freeze authority LIVE")
        if str(info.get("is_honeypot")).lower() == "yes":
            pts = 0
            flag, sev = "HONEYPOT flagged by GeckoTerminal — buys work, sells don't", "high"
            bits.append("honeypot: YES")
    if flag is None and pts < 2:
        flag, sev = "No website/socials/holder data on record — anonymous, disposable identity", "medium"
    factors.append(Factor("Identity, holders & authority", round(min(pts, 8), 1), 8,
                          ", ".join(bits) if bits else "nothing on record", flag, sev))

    # 9 — CoinGecko listing (6): survived someone else's review.
    if cg_coin:
        rank = (cg_coin.get("market_cap_rank") or "unranked")
        factors.append(Factor("CoinGecko listing", 6, 6,
                              f"listed as {cg_coin.get('name')} ({cg_coin.get('symbol', '').upper()}), "
                              f"market-cap rank {rank}"))
    else:
        factors.append(Factor("CoinGecko listing", 0, 6,
                              "not listed on CoinGecko (contract lookup 404)",
                              "Unlisted long-tail token — no third-party review", "low"))

    score = round(sum(f.points for f in factors), 1)
    if score >= 75:
        grade, verdict = "A", "Comparatively established for the long tail — still verify before sizing."
    elif score >= 60:
        grade, verdict = "B", "Tradable with care — real liquidity, but long-tail risks remain."
    elif score >= 45:
        grade, verdict = "C", "Speculative — size as a lottery ticket, expect violent moves."
    elif score >= 30:
        grade, verdict = "D", "High risk — thin/young/one-sided. Most such tokens go to zero."
    else:
        grade, verdict = "F", "Avoid — rug/dead-market signature. Do not ape."
    return Assessment(score=score, grade=grade, verdict=verdict, factors=factors)


def pre_swap_check(memo_assessment: Assessment, reserve_usd: float | None,
                   amount_usd: float) -> dict:
    """Estimate round-trip cost of a trade against pool liquidity.

    Constant-product approximation: one side of the pool holds roughly
    reserve/2. Buying `amount` moves price by amount/(side+amount);
    selling back pays it again. This is an estimate for sizing, labelled
    as such — concentrated-liquidity pools differ.
    """
    if not reserve_usd or reserve_usd <= 0:
        return {"amount_usd": amount_usd, "verdict": "NO-GO",
                "reason": "no measurable liquidity to trade against"}
    side = reserve_usd / 2
    one_way = amount_usd / (side + amount_usd)
    round_trip_pct = (1 - (1 - one_way) ** 2) * 100
    grade = memo_assessment.grade
    if grade == "F" or round_trip_pct > 25:
        verdict = "NO-GO"
    elif grade in ("C", "D") or round_trip_pct > 8:
        verdict = "CAUTION"
    else:
        verdict = "OK"
    return {"amount_usd": amount_usd, "reserve_usd": reserve_usd,
            "est_one_way_impact_pct": round(one_way * 100, 2),
            "est_round_trip_cost_pct": round(round_trip_pct, 2),
            "est_round_trip_cost_usd": round(amount_usd * round_trip_pct / 100, 2),
            "grade": grade, "verdict": verdict,
            "note": "constant-product estimate vs total pool reserve; "
                    "concentrated-liquidity pools differ"}
