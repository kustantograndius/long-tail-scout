"""CLI: scout the long tail, inspect a mint, render memos."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agent import Scout
from .report import (dumps, memo_html, memo_markdown, memo_text,
                     scout_jsonable, scout_text, to_jsonable)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="scout",
        description="LongTail Scout — Solana long-tail token due-diligence agent "
                    "(CoinGecko + GeckoTerminal data).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_scout = sub.add_parser("scout", help="scan new + trending Solana pools and score them")
    p_scout.add_argument("--limit", type=int, default=12)
    p_scout.add_argument("--json", metavar="FILE", help="also write JSON to FILE")

    p_ins = sub.add_parser("inspect", help="deep due-diligence memo for one mint address")
    p_ins.add_argument("address", help="Solana token mint address")
    p_ins.add_argument("--html", metavar="FILE", help="write static HTML memo")
    p_ins.add_argument("--md", metavar="FILE", help="write Markdown memo")
    p_ins.add_argument("--json", metavar="FILE", help="write JSON memo")

    p_check = sub.add_parser("check", help="pre-swap check: grade + estimated round-trip cost")
    p_check.add_argument("address")
    p_check.add_argument("--amount", type=float, default=100.0, help="trade size in USD")

    p_demo = sub.add_parser("demo", help="scout, then inspect the best and worst candidate")
    p_demo.add_argument("--outdir", default="examples")

    args = ap.parse_args(argv)
    scout = Scout()

    if args.cmd == "scout":
        scan = scout.scout(limit=args.limit)
        print(scout_text(scan))
        if args.json:
            Path(args.json).write_text(dumps(scout_jsonable(scan)))
            print(f"\nJSON written to {args.json}")
        return 0

    if args.cmd == "inspect":
        memo = scout.inspect(args.address)
        print(memo_text(memo))
        for path, content in ((args.html, memo_html(memo)),
                              (args.md, memo_markdown(memo)),
                              (args.json, dumps(to_jsonable(memo)))):
            if path:
                Path(path).write_text(content)
                print(f"written: {path}")
        return 0

    if args.cmd == "check":
        from .scoring import pre_swap_check
        memo = scout.inspect(args.address)
        print(memo_text(memo))
        r = pre_swap_check(memo["assessment"], memo["token"].get("reserve_usd"), args.amount)
        print(f"\nPRE-SWAP CHECK ${args.amount:,.0f}: {r['verdict']} — "
              f"est. round-trip cost {r.get('est_round_trip_cost_pct', '—')}% "
              f"(${r.get('est_round_trip_cost_usd', '—')}), grade {r.get('grade', memo['assessment'].grade)}")
        print(r.get("note", r.get("reason", "")))
        return 0

    if args.cmd == "demo":
        out = Path(args.outdir)
        out.mkdir(parents=True, exist_ok=True)
        scan = scout.scout(limit=12)
        print(scout_text(scan))
        (out / "scout-scan.json").write_text(dumps(scout_jsonable(scan)))
        (out / "scout-scan.txt").write_text(scout_text(scan))
        picks = [scan["candidates"][0], scan["candidates"][-1]]
        for pick in picks:
            memo = scout.inspect(pick["token"]["address"])
            print("\n" + memo_text(memo))
            slug = "".join(c for c in (memo["token"]["symbol"] or "token").lower()
                           if c.isalnum()) or "token"
            (out / f"memo-{slug}.html").write_text(memo_html(memo))
            (out / f"memo-{slug}.md").write_text(memo_markdown(memo))
            (out / f"memo-{slug}.json").write_text(dumps(to_jsonable(memo)))
        print(f"\nDemo artifacts in {out}/")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
