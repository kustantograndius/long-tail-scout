# Superteam submission draft — Long Tail AI Agents (AI Agents track)

**Project name:** LongTail Scout — Solana long-tail token due-diligence agent

**One-liner:** Before you ape a brand-new Solana token, get a memo: an agent
that scouts new + trending Solana pools and scores every token 0–100 with a
transparent, evidence-backed risk model.

## Description (paste-ready)

Thousands of Solana tokens launch every day; most go to zero within hours.
The data to spot the obvious traps exists — liquidity depth, pool age, FDV
vs. exit liquidity, wash-trading turnover, sell-side dominance, holder
concentration, live mint/freeze authority — but it is scattered across pool
pages nobody reads at 3am before aping.

LongTail Scout turns that data into a decision:

1. **Scout** — scans new + trending Solana pools (GeckoTerminal, CoinGecko's
   onchain API) and ranks every candidate by risk score, red flags first.
2. **Inspect** — a full due-diligence memo for any mint: nine named factors,
   published weights, and the raw evidence printed next to every point.
   Output as terminal text, Markdown, JSON, or a static HTML page.
3. **Pre-swap check** — grade plus estimated round-trip cost for your exact
   trade size, with an OK / CAUTION / NO-GO verdict.

Unlike black-box "AI score" bots, the model is fully auditable: if data is
missing, the factor scores low and says so. Real example from build day
(11 Dec 2026): trending token PUNCH scored 73.4/100 (grade B) — the memo
still flagged its 24× volume-to-liquidity wash-trading signature; a
minutes-old launch scored 26.8 (grade F, $8 of liquidity, "do not ape");
benchmark BONK scored 85.5 (grade A). The model separates established from
disposable, and shows its work.

## How CoinGecko API is used

- GeckoTerminal (CoinGecko onchain): new/trending Solana pools, per-token
  pools, liquidity, volume, buy/sell + trader counts, price change, FDV,
  pool age, holders + top-10 concentration, mint/freeze authority, honeypot
  flag, GT score, socials.
- CoinGecko API: `/coins/solana/contract/{mint}` listing check (a 404 is a
  scored signal), `/search`, `/coins/markets` for rank/market data.
- Analyst-plan ready: `COINGECKO_API_KEY` env var switches the client to
  pro-api.coingecko.com; demo/public tiers work with no key, so the demo is
  reproducible by anyone. Attribution printed on every output.

## How Solana is used

Solana-native end to end: scouts Solana DEX pools (pump.fun, PumpSwap,
Raydium, Orca, Meteora), resolves mints, and evaluates onchain market
structure — liquidity, holder distribution, mint/freeze authority — for
Solana tokens. Roadmap: pre-swap check wired to a Solana wallet
(connect → memo → sign only if the grade clears your threshold).

## Links (fill at submit time)

- GitHub repo: <TO FILL — public repo>
- Live demo / repo: <TO FILL — repo link satisfies this>
- Demo video (≤3 min): <TO FILL — upload demo/demo.mp4 to YouTube/Loom/X>
- Screenshots: demo/screenshot-scout.png, demo/screenshot-memo-punch.png,
  demo/screenshot-memo-amst.png, demo/screenshot-memo-bonk.png

## Honest status notes (internal, delete before submit)

- Track AI Agents already has 469 submissions — this entry's edge is the
  auditable scoring + pre-swap cost estimate, not novelty of category.
- Analyst API claim sent; key goes to kustantograndius@gmail.com (Gmail not
  connected, key not yet in hand). Agent runs today on free public
  endpoints; plug the key in via env var when it arrives, re-run examples.
- Superteam login blocked by Cloudflare in cloud browser — final submit
  needs another login path before 15 Dec 2026 23:59 UTC.
