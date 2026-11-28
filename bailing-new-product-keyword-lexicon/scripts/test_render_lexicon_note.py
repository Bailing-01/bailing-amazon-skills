#!/usr/bin/env python3
"""Lock the reproduced CPS rule and the local note. No network, no LinkFox."""

import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_lexicon_note as note  # noqa: E402


def base_run(**overrides):
    payload = {
        "marketplace": "CA",
        "main_asin": "B0SEED0001",
        "competitor_asins": ["B0SEED0001", "B0COMP0002"],
        "fetched_at": "2026-11-29T00:00:00Z",
        "request_kind": "compare_asin_keywords",
        "cps_source": "official",
        "truncated": False,
        "rank_cutoff_note": "临时套用",
        "rows": [
            {
                "keyword": "example shampoo",
                "cps": 8,
                "search_volume": 12000,
                "competitor_count": 800,
                "ranks": {"B0SEED0001": {"organic": 4, "sponsored": 9}},
            }
        ],
    }
    payload.update(overrides)
    return payload


class DeriveCpsTest(unittest.TestCase):
    def test_three_competitors_full_coverage(self):
        score, notes = note.derive_cps(Decimal(10), 3, 3)
        self.assertEqual(score, Decimal(10))
        self.assertEqual(notes, [])

    def test_partial_coverage_two_competitors(self):
        score, notes = note.derive_cps(Decimal(10), 1, 2)
        self.assertEqual(score, Decimal("6"))
        self.assertEqual(notes, [])

    def test_band_edges(self):
        self.assertEqual(note.s_of_avg(Decimal(16))[0], Decimal(10))
        self.assertEqual(note.s_of_avg(Decimal(32))[0], Decimal(8))
        self.assertEqual(note.s_of_avg(Decimal(64))[0], Decimal(6))
        self.assertEqual(note.s_of_avg(Decimal(96))[0], Decimal(4))
        self.assertEqual(note.s_of_avg(Decimal(192))[0], Decimal(2))
        self.assertEqual(note.s_of_avg(Decimal(193))[0], Decimal(0))
        self.assertEqual(note.s_of_avg(None)[0], Decimal(0))

    def test_gap_between_192_and_193_is_missing(self):
        score, notes = note.derive_cps(Decimal("192.5"), 2, 2)
        self.assertIsNone(score)
        self.assertTrue(notes)

    def test_group_of_four_is_unverified(self):
        score, notes = note.derive_cps(Decimal(10), 4, 4)
        self.assertEqual(score, Decimal(10))
        self.assertTrue(any("系数未验证" in item for item in notes))

    def test_relevance_bands(self):
        self.assertEqual(note.relevance_level(Decimal(8)), "高")
        self.assertEqual(note.relevance_level(Decimal(6)), "中")
        self.assertEqual(note.relevance_level(Decimal(4)), "弱")
        self.assertEqual(note.relevance_level(Decimal("3.9")), "不相关")
        self.assertEqual(note.relevance_level(None), "无数据")


class RenderTest(unittest.TestCase):
    def test_official_score_is_not_rederived(self):
        table = note.build_table(
            base_run(
                rows=[
                    {
                        "keyword": "example shampoo",
                        "cps": 9,
                        "competitive_avg": 100,
                        "ranking_competitors": 2,
                        "total_competitors": 2,
                        "search_volume": 12000,
                        "competitor_count": 800,
                    }
                ]
            )
        )
        self.assertEqual(table["rows"][0]["score_text"], "9")
        self.assertEqual(table["rows"][0]["score_label"], "官方 CPS")
        self.assertEqual(table["rows"][0]["relevance"], "高")
        self.assertEqual(table["rows"][0]["traffic"], "A")
        self.assertEqual(table["rows"][0]["blue_ocean"], "温和")

    def test_missing_official_cps_stays_missing(self):
        table = note.build_table(
            base_run(
                rows=[
                    {
                        "keyword": "example shampoo",
                        "cps": None,
                        "competitive_avg": 10,
                        "ranking_competitors": 2,
                        "total_competitors": 2,
                    }
                ]
            )
        )
        row = table["rows"][0]
        self.assertEqual(row["score_text"], "无数据")
        self.assertEqual(row["relevance"], "无数据")
        self.assertEqual(row["traffic"], "无数据")
        self.assertEqual(row["blue_ocean"], "无数据")
        self.assertNotIn("主推", row["use"])
        self.assertNotIn("测试", row["use"])

    def test_derived_score_uses_the_rule_and_labels_itself(self):
        table = note.build_table(
            base_run(
                cps_source="derived",
                rows=[
                    {
                        "keyword": "example shampoo",
                        "cps": 99,
                        "competitive_avg": 10,
                        "ranking_competitors": 1,
                        "total_competitors": 2,
                    }
                ],
            )
        )
        row = table["rows"][0]
        self.assertEqual(row["score_text"], "6")
        self.assertTrue(row["score_label"].startswith("推导分，不是 H10 官方 CPS"))
        self.assertNotEqual(row["score_text"], "99")

    def test_derived_group_of_four_is_labeled_unverified(self):
        payload = base_run(
            cps_source="derived",
            main_asin="B0SEED0001",
            competitor_asins=["B01", "B02", "B03", "B04"],
            rows=[
                {
                    "keyword": "example shampoo",
                    "competitive_avg": 10,
                    "ranking_competitors": 4,
                    "total_competitors": 4,
                }
            ],
        )
        table = note.build_table(payload)
        self.assertIn("系数未验证", table["rows"][0]["score_label"])
        text = "\n".join(note.header_lines(payload, table))
        self.assertIn("系数未验证", text)
        self.assertIn("不含种子", text)

    def test_compliance_term_cannot_enter_title(self):
        table = note.build_table(
            base_run(
                rows=[
                    {
                        "keyword": "hair regrowth serum",
                        "cps": 9,
                        "flags": [],
                    }
                ]
            )
        )
        row = table["rows"][0]
        self.assertIn("合规敏感", row["flags"])
        self.assertIn("不写入标题/五点", row["use"])
        self.assertNotIn("标题建议", row["use"])

    def test_brand_flag_is_locked_without_inventing_a_brand(self):
        table = note.build_table(
            base_run(rows=[{"keyword": "plain word", "cps": 9, "flags": ["竞品品牌"]}])
        )
        self.assertIn("不写入标题/五点", table["rows"][0]["use"])

    def test_zero_rank_is_missing_not_a_position(self):
        table = note.build_table(
            base_run(
                rows=[
                    {
                        "keyword": "example shampoo",
                        "cps": 8,
                        "ranks": {"B0SEED0001": {"organic": 0, "sponsored": None}},
                    }
                ]
            )
        )
        self.assertIsNone(table["rows"][0]["ranks"]["B0SEED0001"]["organic"])

    def test_single_asin_pull_is_not_called_multi(self):
        table = note.build_table(base_run(request_kind="get_keywords_by_asin"))
        text = "\n".join(note.header_lines(base_run(request_kind="get_keywords_by_asin"), table))
        self.assertIn("不能把结果写成多 ASIN 相关性", text)
        self.assertIn("换种子会导致官方 CPS 变化", text)

    def test_files_render_without_linkfox_language(self):
        payload = base_run()
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "run.json"
            source.write_text(json.dumps(payload), encoding="utf-8")
            out = Path(tmp) / "out"
            paths = note.render(json.loads(source.read_text(encoding="utf-8")), out)
            markdown = paths["markdown"].read_text(encoding="utf-8")
            html = paths["html"].read_text(encoding="utf-8")
            self.assertIn("B0SEED0001", markdown)
            self.assertIn("CA", markdown)
            self.assertIn("2026-11-29T00:00:00Z", markdown)
            self.assertIn("换种子会导致官方 CPS 变化", markdown)
            self.assertIn("一次多 ASIN 请求", markdown)
            self.assertNotIn("linkfox", markdown.casefold())
            self.assertNotIn("未找到", markdown)
            self.assertNotIn("linkfox", html.casefold())
            import openpyxl

            book = openpyxl.load_workbook(paths["xlsx"])
            self.assertIn("根表", book.sheetnames)
            self.assertIn("登记状态", [cell.value for cell in book["根表"][1]])
            self.assertEqual(book["根表"][2][0].value, "example shampoo")


if __name__ == "__main__":
    unittest.main()
