# 🦎 LongTail Scout — Solana long-tail token due-diligence agent

**Before you ape a brand-new Solana token, get a memo.** LongTail Scout scans
new + trending Solana pools, scores every candidate 0–100 with a transparent,
evidence-backed risk model, and writes a due-diligence memo for any mint —
every point traceable to a live number, every red flag named.

Built for the **Long Tail AI Agents** hackathon (CoinGecko × Superteam, Solana).

![Scout leaderboard](demo/screenshot-scout.png)

| Due-diligence memo — trending token (grade B, wash-trading flagged) | Memo — minutes-old launch (grade F, "do not ape") |
|---|---|
| ![Memo PUNCH](demo/screenshot-memo-punch.png) | ![Memo AMST](demo/screenshot-memo-amst.png) |

**Watch it work:** [3-minute demo video](https://www.loom.com/share/47fd803a58c34c54bcc7445fc22123ab) ·
**Live example memos:** [PUNCH](https://kustantograndius.github.io/long-tail-scout/examples/memo-punch.html) ·
[BONK](https://kustantograndius.github.io/long-tail-scout/examples/memo-bonk.html) ·
[$AMST](https://kustantograndius.github.io/long-tail-scout/examples/memo-amst.html)

*Built during the hackathon (11 Dec 2026) — a new project, not a reskin: the
scoring model, both API clients, the CLI and every example output were created
for this track.*

## Why

Thousands of Solana tokens launch daily; most go to zero within hours. The
data to spot the obvious traps exists — liquidity depth, pool age, FDV vs.
exit liquidity, wash-trading turnover, sell-side dominance, holder
concentration, live mint/freeze authority — but it is scattered across pool
pages. LongTail Scout turns it into one scored memo in seconds, and a ranked
shortlist of everything that just launched.

Unlike black-box "AI score" bots, the model here is **fully auditable**: nine
named factors, published weights, and the raw evidence printed next to every
point. If data is missing, the factor scores low and says so.

## Quick start

No dependencies — Python 3.10+ standard library only.

```bash
# Rank today's new + trending Solana pools
python3 longtail.py scout --limit 12

# Deep due-diligence memo for one mint (terminal + HTML/Markdown/JSON)
python3 longtail.py inspect DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 \
    --html memo.html --md memo.md --json memo.json

# Pre-swap check: grade + estimated round-trip cost for your trade size
python3 longtail.py check <mint> --amount 500

# Full demo: scout, then inspect the best and worst candidate
python3 longtail.py demo --outdir examples
```

Real output from 11 Dec 2026 lives in [`examples/`](examples/) — a scout scan
plus memos for a trending token (PUNCH, grade B), a minutes-old launch
($AMST, grade F) and an established benchmark (BONK, grade A).

## How CoinGecko API is used

- **GeckoTerminal (CoinGecko's onchain API)** is the workhorse for the long
  tail: `new_pools` / `trending_pools` discovery, per-token pools, liquidity
  (`reserve_in_usd`), 24h volume, buy/sell transaction and trader counts,
  price change, FDV, pool creation time, plus token info — holders and
  top-10 concentration, mint/freeze authority, honeypot flag, GT score,
  socials.
- **CoinGecko API** enriches and cross-checks: `/coins/solana/contract/{mint}`
  tells us whether the token survived CoinGecko's listing review (a 404 is
  itself a scored signal), `/search` and `/coins/markets` resolve listed
  coins and market-cap rank.
- **Analyst-plan ready:** set `COINGECKO_API_KEY` and the client switches to
  `pro-api.coingecko.com` with the `x-cg-pro-api-key` header (500k calls);
  `COINGECKO_DEMO_KEY` uses the demo tier. With no key it runs on the free
  public endpoints, so anyone can reproduce the demo. Keys are read from the
  environment only — see [`.env.example`](.env.example). Attribution is
  printed on every output.

## How Solana is used

The agent is Solana-native end to end: it scouts Solana DEX pools
(pump.fun, PumpSwap, Raydium, Orca, Meteora, …) via GeckoTerminal's Solana
network data, resolves mints, and evaluates onchain market structure —
liquidity, holder distribution, mint/freeze authority — for Solana tokens.
The natural next step (roadmap) is a pre-swap check wired to a Solana wallet:
paste a mint, get the memo, sign only if the grade clears your threshold.

## The scoring model (100 points, all evidence shown)

| Factor | Pts | What it catches |
|---|---|---|
| Liquidity depth | 20 | Can you exit at all? |
| Exit-liquidity ratio (FDV ÷ liquidity) | 14 | Paper valuation vs. real money |
| Pool age | 12 | The first-hours rug window |
| Volume health | 12 | Dead markets and wash-trading turnover |
| Trade balance | 12 | Sell-side distribution, few-wallet price setting |
| Volatility | 8 | Casino-grade 24h moves |
| Market structure | 8 | Single pool / single DEX fragility |
| Identity, holders & authority | 8 | Anonymous teams, top-10 concentration, live mint/freeze authority, honeypot flag |
| CoinGecko listing | 6 | Survived third-party review |

Grades: **A** ≥75 · **B** ≥60 · **C** ≥45 · **D** ≥30 · **F** <30 ("Avoid").

## Tests

```bash
python3 -m unittest discover -s tests -v   # 12 tests, offline fixtures
```

## Project layout

```
longtail.py            CLI entry point
scout/coingecko.py     CoinGecko API client (Analyst/demo/public tiers)
scout/geckoterminal.py GeckoTerminal onchain client (Solana pools/tokens)
scout/scoring.py       transparent 9-factor risk model
scout/agent.py         scout + inspect orchestration
scout/report.py        terminal / Markdown / JSON / static HTML memos
tests/                 offline unit tests
examples/              real run outputs (11 Dec 2026)
demo/                  screenshots + demo video + asset generator
```

## Roadmap

- Pre-swap wallet check (connect wallet → memo → sign/skip)
- Watchlist alerts when a scouted token's grade changes
- Analyst-plan historical OHLCV for liquidity-trend factors
- LP lock/burn verification via Solana RPC

*Data: CoinGecko API + GeckoTerminal (CoinGecko onchain). Not financial advice.*
