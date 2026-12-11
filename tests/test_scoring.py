"""Offline unit tests — fixtures only, no network."""

import unittest
from datetime import datetime, timedelta, timezone

from scout.scoring import assess

NOW = datetime(2026, 12, 11, tzinfo=timezone.utc)


def pool(**kw):
    base = {"address": "pool1", "name": "TKN / SOL", "dex": "raydium",
            "base_address": "Mint111", "created_at": (NOW - timedelta(days=90)).isoformat(),
            "reserve_usd": 500_000, "volume_h24_usd": 200_000,
            "price_change_h24_pct": 5.0, "txns_h24_buys": 1000, "txns_h24_sells": 900,
            "txns_h24_buyers": 600, "txns_h24_sellers": 550,
            "url": "https://www.geckoterminal.com/solana/pools/pool1"}
    return {**base, **kw}


TOKEN = {"address": "Mint111", "name": "Token", "symbol": "TKN",
         "price_usd": 0.01, "reserve_usd": 500_000, "fdv_usd": 2_000_000,
         "volume_h24_usd": 200_000, "url": "https://www.geckoterminal.com/solana/tokens/Mint111"}

INFO = {"websites": ["https://example.com"], "twitter_handle": "tkn",
        "telegram_handle": "tkn", "description": "A token.", "gt_score": 80,
        "holders": {"count": 50_000,
                    "distribution_percentage": {"top_10": "25.0"}},
        "is_honeypot": "no", "mint_authority": "no", "freeze_authority": "no"}

CG = {"id": "token", "name": "Token", "symbol": "tkn", "market_cap_rank": 500}


class TestScoring(unittest.TestCase):
    def test_healthy_token_scores_high(self):
        a = assess(TOKEN, [pool(), pool(address="p2", dex="orca")], INFO, CG, now=NOW)
        self.assertGreaterEqual(a.score, 75)
        self.assertEqual(a.grade, "A")
        self.assertEqual(a.red_flags, [])

    def test_fresh_thin_token_scores_low_with_flags(self):
        token = {**TOKEN, "reserve_usd": 1_200, "fdv_usd": 900_000, "volume_h24_usd": 300}
        fresh = pool(created_at=(NOW - timedelta(minutes=20)).isoformat(),
                     reserve_usd=1_200, volume_h24_usd=300, price_change_h24_pct=400,
                     txns_h24_buys=5, txns_h24_sells=40,
                     txns_h24_buyers=4, txns_h24_sellers=30)
        a = assess(token, [fresh], None, None, now=NOW)
        self.assertLess(a.score, 30)
        self.assertEqual(a.grade, "F")
        self.assertTrue(any(f.severity == "high" for f in a.red_flags))

    def test_honeypot_string_yes_only(self):
        for value, expect_flag in (("yes", True), ("no", False), ("unknown", False), (None, False)):
            a = assess(TOKEN, [pool()], {**INFO, "is_honeypot": value}, CG, now=NOW)
            flagged = any("HONEYPOT" in (f.flag or "") for f in a.factors)
            self.assertEqual(flagged, expect_flag, value)

    def test_live_mint_authority_penalised(self):
        clean = assess(TOKEN, [pool()], INFO, CG, now=NOW)
        risky = assess(TOKEN, [pool()], {**INFO, "mint_authority": "yes"}, CG, now=NOW)
        self.assertLess(risky.score, clean.score)
        self.assertTrue(any("Mint authority" in (f.flag or "") for f in risky.red_flags))

    def test_wash_volume_flagged(self):
        token = {**TOKEN, "reserve_usd": 10_000, "volume_h24_usd": 2_000_000}
        a = assess(token, [pool(reserve_usd=10_000, volume_h24_usd=2_000_000)],
                   INFO, CG, now=NOW)
        self.assertTrue(any("wash" in (f.flag or "") for f in a.red_flags))

    def test_missing_data_never_crashes_and_scores_low(self):
        a = assess({"address": "X"}, [], None, None, now=NOW)
        self.assertLess(a.score, 20)
        self.assertTrue(a.red_flags)

    def test_score_bounds(self):
        a = assess(TOKEN, [pool()] * 10, INFO, CG, now=NOW)
        self.assertLessEqual(a.score, 100)
        self.assertEqual(sum(f.max_points for f in a.factors), 100)


if __name__ == "__main__":
    unittest.main()


class TestPreSwap(unittest.TestCase):
    def test_deep_pool_small_trade_ok(self):
        from scout.scoring import pre_swap_check
        a = assess(TOKEN, [pool(), pool(address="p2", dex="orca")], INFO, CG, now=NOW)
        r = pre_swap_check(a, 500_000, 100)
        self.assertEqual(r["verdict"], "OK")
        self.assertLess(r["est_round_trip_cost_pct"], 1)

    def test_thin_pool_big_trade_no_go(self):
        from scout.scoring import pre_swap_check
        a = assess(TOKEN, [pool()], INFO, CG, now=NOW)
        r = pre_swap_check(a, 1_000, 500)
        self.assertEqual(r["verdict"], "NO-GO")
        self.assertGreater(r["est_round_trip_cost_pct"], 25)
