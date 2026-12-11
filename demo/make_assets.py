#!/usr/bin/env python3
"""Generate screenshots + demo video from the REAL example outputs.

Reads examples/*.json (live runs, 11 Dec 2026) and renders report cards
with PIL, then assembles a captioned demo video with ffmpeg. No numbers
are invented here — everything on screen comes from those run files.
"""

from __future__ import annotations

import json
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
EX, DEMO = ROOT / "examples", ROOT / "demo"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

BG, PANEL, INK, MUTED, LINE = "#0b0f14", "#121922", "#e6edf3", "#8b98a5", "#22303f"
GRADE_COLOR = {"A": "#2ecc71", "B": "#a3d653", "C": "#f5c542", "D": "#f08c3c", "F": "#e74c3c"}


def font(size, bold=False, mono=False):
    return ImageFont.truetype(MONO if mono else (BOLD if bold else FONT), size)


def clean(t):
    return "".join(c if ord(c) < 128 else "" for c in str(t)).strip()


def usd(v):
    if v is None:
        return "—"
    if abs(v) >= 1e6:
        return f"${v/1e6:.2f}M"
    if abs(v) >= 1e3:
        return f"${v/1e3:.1f}K"
    return f"${v:.2f}"


def canvas(w=1280, h=720):
    img = Image.new("RGB", (w, h), BG)
    return img, ImageDraw.Draw(img)


def header(d, title, sub, w=1280):
    d.text((48, 36), title, font=font(34, bold=True), fill=INK)
    d.text((48, 84), sub, font=font(19), fill=MUTED)
    d.line([(48, 122), (w - 48, 122)], fill=LINE, width=2)


def footer(d, text, h=720):
    d.text((48, h - 42), text, font=font(16), fill=MUTED)


def scout_card():
    scan = json.loads((EX / "scout-scan.json").read_text())
    img, d = canvas()
    header(d, "LongTail Scout — Solana new + trending pools, scored",
           f"Live scan {scan['generated_at'][:16].replace('T', ' ')} UTC · "
           "CoinGecko + GeckoTerminal data")
    y = 148
    for i, c in enumerate(scan["candidates"][:9], 1):
        t, p = c["token"], c["pool"]
        col = GRADE_COLOR[c["grade"]]
        d.rounded_rectangle([48, y, 1232, y + 52], 10, fill=PANEL)
        d.text((68, y + 10), f"{c['grade']} {c['score']:.0f}", font=font(24, bold=True), fill=col)
        d.text((170, y + 12), f"${clean(t['symbol']).upper()}"[:16],
               font=font(22, bold=True), fill=INK)
        d.text((430, y + 14), clean(f"{c['source']} - {p['name']} on {p['dex']}")[:44],
               font=font(19), fill=MUTED)
        d.text((920, y + 14), f"liq {usd(p['reserve_usd'])}", font=font(19), fill=INK)
        d.text((1080, y + 14), f"vol {usd(p['volume_h24_usd'])}", font=font(19), fill=INK)
        y += 62
    footer(d, "Data: CoinGecko API + GeckoTerminal (CoinGecko onchain). Not financial advice.")
    img.save(DEMO / "screenshot-scout.png")
    return img


def memo_card(json_name, out_name):
    m = json.loads((EX / json_name).read_text())
    t = m["token"]
    img, d = canvas()
    header(d, f"{clean(t['name']) or clean(t['symbol'])}  (${clean(t['symbol']).upper()}) — due-diligence memo",
           f"mint {t['address']}")
    col = GRADE_COLOR[m["grade"]]
    d.rounded_rectangle([48, 148, 1232, 252], 14, fill=PANEL)
    d.text((76, 162), m["grade"], font=font(76, bold=True), fill=col)
    d.text((190, 166), f"{m['score']} / 100", font=font(40, bold=True), fill=INK)
    d.text((190, 216), textwrap.shorten(m["verdict"], 58), font=font(19), fill=MUTED)
    d.text((820, 176), f"liquidity {usd(t['reserve_usd'])}", font=font(20), fill=INK)
    d.text((820, 206), f"24h volume {usd(t['volume_h24_usd'])}", font=font(20), fill=INK)
    y = 278
    for f in m["factors"]:
        d.text((48, y), f["name"][:30], font=font(18), fill=INK)
        d.text((420, y), f"{f['points']}/{f['max']}", font=font(18, mono=True), fill=MUTED)
        d.rounded_rectangle([540, y + 4, 700, y + 16], 6, fill=LINE)
        d.rounded_rectangle([540, y + 4, 542 + 158 * f["points"] / f["max"], y + 16], 6, fill=col)
        d.text((724, y), textwrap.shorten(clean(f["evidence"]), 62), font=font(17), fill=MUTED)
        y += 34
    flags = [f for f in m["factors"] if f["flag"]]
    y += 8
    for f in flags[:3]:
        d.text((48, y), textwrap.shorten(f"[{f['severity'].upper()}] {f['flag']}", 108),
               font=font(18), fill="#f08c3c" if f["severity"] != "high" else "#e74c3c")
        y += 30
    footer(d, "Data: CoinGecko API + GeckoTerminal (CoinGecko onchain). Not financial advice.")
    img.save(DEMO / out_name)
    return img


def text_slide(title, lines, caption, name):
    img, d = canvas(1920, 1080)
    d.text((120, 150), title, font=font(64, bold=True), fill=INK)
    y = 300
    for line in lines:
        for wrapped in textwrap.wrap(line, 62):
            d.text((120, y), wrapped, font=font(36), fill=MUTED if not line.startswith("•") else INK)
            y += 54
        y += 18
    d.rounded_rectangle([0, 940, 1920, 1080], 0, fill="#000000")
    for i, wrapped in enumerate(textwrap.wrap(caption, 88)):
        d.text((120, 972 + i * 44), wrapped, font=font(32, bold=True), fill="#ffffff")
    img.save(DEMO / name)
    return name


def captioned(img_path, caption, name):
    img = Image.open(img_path).convert("RGB").resize((1920, 1080))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 940, 1920, 1080], 0, fill="#000000")
    for i, wrapped in enumerate(textwrap.wrap(caption, 88)):
        d.text((80, 972 + i * 44), wrapped, font=font(32, bold=True), fill="#ffffff")
    img.save(DEMO / name)
    return name


def main():
    scout_card()
    memo_card("memo-punch.json", "screenshot-memo-punch.png")
    memo_card("memo-amst.json", "screenshot-memo-amst.png")
    memo_card("memo-bonk.json", "screenshot-memo-bonk.png")
    print("screenshots done")

    punch = json.loads((EX / "memo-punch.json").read_text())
    amst = json.loads((EX / "memo-amst.json").read_text())
    bonk = json.loads((EX / "memo-bonk.json").read_text())

    slides = [
        (text_slide("LongTail Scout",
                    ["A due-diligence agent for Solana's long tail.",
                     "Before you ape a brand-new token, get a memo."],
                    "Thousands of Solana tokens launch every day. Most go to zero within hours.",
                    "slide-1.png"), 14),
        (captioned(DEMO / "screenshot-scout.png",
                   "Scout scans new and trending Solana pools via GeckoTerminal, "
                   "CoinGecko's onchain API, and scores every candidate.",
                   "slide-2.png"), 20),
        (captioned(DEMO / "screenshot-memo-punch.png",
                   f"Inspect builds a full memo. PUNCH scores {punch['score']} of 100, grade "
                   f"{punch['grade']} — real liquidity, but volume is 24 times the pool: "
                   "a wash-trading signature the memo names explicitly.",
                   "slide-3.png"), 26),
        (captioned(DEMO / "screenshot-memo-amst.png",
                   f"A minutes-old launch scores {amst['score']}, grade {amst['grade']}: "
                   "eight dollars of liquidity, inside the rug window. Avoid.",
                   "slide-4.png"), 20),
        (captioned(DEMO / "screenshot-memo-bonk.png",
                   f"Benchmark: BONK scores {bonk['score']}, grade {bonk['grade']} — deep "
                   "liquidity, a million holders, CoinGecko-listed. The model separates "
                   "established from disposable.",
                   "slide-5.png"), 24),
        (text_slide("Nine factors. Zero black box.",
                    ["• Liquidity depth, exit-liquidity ratio, pool age",
                     "• Volume health, trade balance, volatility",
                     "• Market structure, holders & authority, CoinGecko listing",
                     "Every point ships with its raw evidence. Missing data scores low — and says so."],
                    "Every score is auditable: named rules, published weights, evidence attached.",
                    "slide-6.png"), 24),
        (text_slide("Built on CoinGecko data",
                    ["• GeckoTerminal onchain: pools, liquidity, trades, holders, authority",
                     "• CoinGecko API: listing check, rank, market data",
                     "• Analyst-plan key plugs in via environment variable",
                     "• Pure Python standard library — clone and run"],
                    "Clone it, run one command, get a memo. LongTail Scout — know before you ape.",
                    "slide-7.png"), 22),
    ]
    total = sum(s for _, s in slides)
    assert total <= 180, total
    listing = DEMO / "slides.txt"
    with listing.open("w") as fh:
        for name, secs in slides:
            fh.write(f"file '{name}'\nduration {secs}\n")
        fh.write(f"file '{slides[-1][0]}'\n")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
         "-vf", "fps=12,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", "-movflags", "+faststart", str(DEMO / "demo.mp4")],
        check=True, capture_output=True, text=True)
    print(f"video done: {total}s")


if __name__ == "__main__":
    main()
