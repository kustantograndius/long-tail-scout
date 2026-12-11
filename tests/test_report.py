"""Report rendering tests — attribution and evidence must survive."""

import unittest
from datetime import datetime, timezone

from scout.report import memo_html, memo_markdown, memo_text, to_jsonable
from scout.scoring import assess
from tests.test_scoring import CG, INFO, NOW, TOKEN, pool


def memo():
    return {"generated_at": NOW.isoformat(), "token": TOKEN, "pools": [pool()],
            "info": INFO, "coingecko": CG, "coingecko_plan": "public free (no key)",
            "assessment": assess(TOKEN, [pool()], INFO, CG, now=NOW)}


class TestReport(unittest.TestCase):
    def test_all_formats_carry_attribution_and_score(self):
        m = memo()
        for out in (memo_text(m), memo_markdown(m), memo_html(m)):
            self.assertIn("CoinGecko", out)
            self.assertIn(str(m["assessment"].score), out)
            self.assertIn("Not financial advice", out)

    def test_jsonable_is_serialisable_shape(self):
        data = to_jsonable(memo())
        self.assertEqual(data["grade"], memo()["assessment"].grade)
        self.assertEqual(len(data["factors"]), 9)

    def test_html_escapes_token_name(self):
        m = memo()
        m["token"] = {**TOKEN, "name": "<script>alert(1)</script>"}
        self.assertNotIn("<script>alert(1)</script>", memo_html(m))


if __name__ == "__main__":
    unittest.main()
