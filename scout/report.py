"""Render memos as terminal text, Markdown, JSON and a static HTML page.

Every number in every format comes from the same live API payload — the
report layer never invents data. Attribution to CoinGecko/GeckoTerminal is
printed on every output, as the API terms require.
"""

from __future__ import annotations

import html
import json

ATTRIBUTION = "Data: CoinGecko API + GeckoTerminal (CoinGecko onchain). Not financial advice."


def _usd(v) -> str:
    if v is None:
        return "—"
    if abs(v) >= 1_000_000:
        return f"${v/1e6:.2f}M"
    if abs(v) >= 1_000:
        return f"${v/1e3:.1f}K"
    return f"${v:.2f}"


def _price(v) -> str:
    if v is None:
        return "—"
    return f"${v:.8f}".rstrip("0").rstrip(".") if v < 0.01 else f"${v:,.4f}"


def to_jsonable(memo: dict) -> dict:
    a = memo["assessment"]
    return {
        "generated_at": memo["generated_at"],
        "token": memo["token"],
        "pools": memo["pools"],
        "info": memo["info"],
        "coingecko": memo["coingecko"],
        "coingecko_plan": memo["coingecko_plan"],
        "score": a.score, "grade": a.grade, "verdict": a.verdict,
        "factors": [{"name": f.name, "points": f.points, "max": f.max_points,
                     "evidence": f.evidence, "flag": f.flag, "severity": f.severity}
                    for f in a.factors],
        "attribution": ATTRIBUTION,
    }


def memo_text(memo: dict) -> str:
    t, a = memo["token"], memo["assessment"]
    lines = [
        f"🔎 {t.get('name')} (${(t.get('symbol') or '?').upper()}) — Solana long-tail due diligence",
        f"   mint {t['address']}",
        f"   price {_price(t.get('price_usd'))} · liquidity {_usd(t.get('reserve_usd'))} · "
        f"24h vol {_usd(t.get('volume_h24_usd'))} · FDV {_usd(t.get('fdv_usd'))}",
        f"   SCORE {a.score}/100  GRADE {a.grade} — {a.verdict}",
        "",
        "   Factor breakdown (points earned / max — evidence):",
    ]
    for f in a.factors:
        lines.append(f"   {f.points:>5}/{f.max_points:<3} {f.name:<22} {f.evidence}")
    if a.red_flags:
        lines += ["", "   🚩 Red flags:"]
        for f in a.red_flags:
            lines.append(f"   [{f.severity.upper()}] {f.flag}")
    lines += ["", f"   Pools: " + ", ".join(
        f"{p['name']} ({p['dex']}, {_usd(p['reserve_usd'])})" for p in memo["pools"][:5]),
        f"   Sources: {t['url']}" + (f" · https://www.coingecko.com/en/coins/{memo['coingecko']['id']}"
                                     if memo["coingecko"] else " · not listed on CoinGecko"),
        f"   {ATTRIBUTION} Generated {memo['generated_at']} · CoinGecko plan: {memo['coingecko_plan']}"]
    return "\n".join(lines)


def memo_markdown(memo: dict) -> str:
    t, a = memo["token"], memo["assessment"]
    rows = "\n".join(f"| {f.name} | {f.points}/{f.max_points} | {f.evidence} |"
                     for f in a.factors)
    flags = "\n".join(f"- **[{f.severity.upper()}]** {f.flag}" for f in a.red_flags) \
        or "- None triggered."
    pools = "\n".join(
        f"| [{p['name']}]({p['url']}) | {p['dex']} | {_usd(p['reserve_usd'])} | "
        f"{_usd(p['volume_h24_usd'])} | {p['created_at']} |" for p in memo["pools"][:8])
    return f"""# Due-diligence memo — {t.get('name')} (${(t.get('symbol') or '?').upper()})

- **Mint:** `{t['address']}` (Solana)
- **Price:** {_price(t.get('price_usd'))} · **Liquidity:** {_usd(t.get('reserve_usd'))} ·
  **24h volume:** {_usd(t.get('volume_h24_usd'))} · **FDV:** {_usd(t.get('fdv_usd'))}
- **Score: {a.score}/100 — Grade {a.grade}.** {a.verdict}

## Factor breakdown

| Factor | Points | Evidence |
|---|---|---|
{rows}

## Red flags

{flags}

## Pools

| Pool | DEX | Liquidity | 24h volume | Created |
|---|---|---|---|---|
{pools}

## Sources

- GeckoTerminal: {t['url']}
- CoinGecko: {('https://www.coingecko.com/en/coins/' + memo['coingecko']['id']) if memo['coingecko'] else 'not listed (contract lookup returned 404)'}

*{ATTRIBUTION} Generated {memo['generated_at']} · CoinGecko plan: {memo['coingecko_plan']}.*
"""


def memo_html(memo: dict) -> str:
    t, a = memo["token"], memo["assessment"]
    color = {"A": "#2ecc71", "B": "#a3d653", "C": "#f5c542",
             "D": "#f08c3c", "F": "#e74c3c"}[a.grade]
    factor_rows = "".join(
        f"<tr><td>{html.escape(f.name)}</td><td class='num'>{f.points}/{f.max_points}</td>"
        f"<td><div class='bar'><div style='width:{100*f.points/f.max_points:.0f}%'></div></div></td>"
        f"<td>{html.escape(f.evidence)}</td></tr>" for f in a.factors)
    flags = "".join(f"<li><b class='sev-{f.severity}'>[{f.severity.upper()}]</b> "
                    f"{html.escape(f.flag)}</li>" for f in a.red_flags) \
        or "<li>No red flags triggered.</li>"
    pool_rows = "".join(
        f"<tr><td><a href='{p['url']}'>{html.escape(p['name'] or '')}</a></td>"
        f"<td>{html.escape(p['dex'] or '')}</td><td class='num'>{_usd(p['reserve_usd'])}</td>"
        f"<td class='num'>{_usd(p['volume_h24_usd'])}</td><td>{p['created_at'] or ''}</td></tr>"
        for p in memo["pools"][:8])
    cg = (f"<a href='https://www.coingecko.com/en/coins/{memo['coingecko']['id']}'>CoinGecko listing</a>"
          if memo["coingecko"] else "not listed on CoinGecko")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(t.get('name') or 'Token')} — LongTail Scout memo</title>
<style>
 body{{background:#0b0f14;color:#e6edf3;font:16px/1.55 system-ui,sans-serif;margin:0;padding:32px}}
 .wrap{{max-width:880px;margin:auto}} h1{{margin:.2em 0}} .sub{{color:#8b98a5}}
 .score{{display:flex;gap:20px;align-items:center;background:#121922;border:1px solid #223;
   border-radius:16px;padding:20px;margin:20px 0}}
 .grade{{font-size:64px;font-weight:800;color:{color};line-height:1}}
 .big{{font-size:34px;font-weight:700}} table{{width:100%;border-collapse:collapse;margin:12px 0}}
 td,th{{padding:8px 10px;border-bottom:1px solid #1d2733;text-align:left;vertical-align:top}}
 .num{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
 .bar{{width:110px;height:8px;background:#1d2733;border-radius:4px;overflow:hidden}}
 .bar div{{height:100%;background:{color}}} a{{color:#58a6ff}}
 .sev-high{{color:#e74c3c}} .sev-medium{{color:#f08c3c}} .sev-low{{color:#f5c542}}
 code{{background:#121922;padding:2px 6px;border-radius:6px;word-break:break-all}}
 footer{{color:#8b98a5;font-size:13px;margin-top:28px}}
</style></head><body><div class="wrap">
<p class="sub">🦎 LongTail Scout — Solana long-tail due diligence</p>
<h1>{html.escape(t.get('name') or '')} <span class="sub">${html.escape((t.get('symbol') or '').upper())}</span></h1>
<p><code>{t['address']}</code></p>
<div class="score"><div class="grade">{a.grade}</div>
<div><div class="big">{a.score} / 100</div><div>{html.escape(a.verdict)}</div>
<div class="sub">Price {_price(t.get('price_usd'))} · Liquidity {_usd(t.get('reserve_usd'))} ·
24h volume {_usd(t.get('volume_h24_usd'))} · FDV {_usd(t.get('fdv_usd'))}</div></div></div>
<h2>Factor breakdown</h2>
<table><tr><th>Factor</th><th class="num">Points</th><th></th><th>Evidence</th></tr>{factor_rows}</table>
<h2>🚩 Red flags</h2><ul>{flags}</ul>
<h2>Pools</h2>
<table><tr><th>Pool</th><th>DEX</th><th class="num">Liquidity</th><th class="num">24h vol</th><th>Created</th></tr>{pool_rows}</table>
<p>Sources: <a href="{t['url']}">GeckoTerminal token page</a> · {cg}</p>
<footer>{ATTRIBUTION}<br>Generated {memo['generated_at']} · CoinGecko plan: {memo['coingecko_plan']}</footer>
</div></body></html>"""


def scout_text(scan: dict) -> str:
    lines = [f"🦎 LongTail Scout — Solana new + trending pools, scored "
             f"({scan['generated_at']})", ""]
    for i, c in enumerate(scan["candidates"], 1):
        t, a, p = c["token"], c["assessment"], c["pool"]
        lines.append(
            f"{i:>2}. [{a.grade} {a.score:>5}/100] ${(t['symbol'] or '?').upper():<12} "
            f"({c['source']}) liq {_usd(p['reserve_usd'])} · vol24h {_usd(p['volume_h24_usd'])} · "
            f"pool {p['name']} on {p['dex']}")
        if a.red_flags:
            lines.append(f"     🚩 {a.red_flags[0].flag}")
        lines.append(f"     mint {t['address']}")
    lines += ["", ATTRIBUTION]
    return "\n".join(lines)


def scout_jsonable(scan: dict) -> dict:
    return {"generated_at": scan["generated_at"], "coingecko_plan": scan["coingecko_plan"],
            "candidates": [{"source": c["source"], "token": c["token"], "pool": c["pool"],
                            "score": c["assessment"].score, "grade": c["assessment"].grade,
                            "verdict": c["assessment"].verdict,
                            "red_flags": [f.flag for f in c["assessment"].red_flags]}
                           for c in scan["candidates"]],
            "attribution": ATTRIBUTION}


def dumps(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)
