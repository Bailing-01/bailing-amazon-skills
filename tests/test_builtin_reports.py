#!/usr/bin/env python3
"""内置报告在没有 linkfox-report-generator / inject_report.py 时仍能完成。"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

SKILLS = {
    "cerebro": ROOT / "skills/productivity/bailing-cerebro-keyword-analysis",
    "weight": ROOT / "Bailing-h10-cerebro-weight-comparison",
    "search_v2": ROOT / "amazon-search-term-bailing-analysis-v2",
    "search_v3": ROOT / "amazon-search-term-bailing-analysis-v3",
    "asin": ROOT / "bailing-aba-asin-analysis",
    "brand": ROOT / "skills/bailing-aba-brand-analysis",
}

HARD_DOC_PHRASES = (
    "必须先阅读 SKILL `linkfox-report-generator`",
    "需要已挂载 `linkfox-report-generator`",
    "不得复制报告样式",
    "python <report-generator>/scripts/inject_report.py",
    "handoff linkfox-report-generator",
    "调用 linkfox-report-generator",
    "调 `linkfox-report-generator`",
)

FAILURE_PHRASES = (
    "未找到该技能",
    "未找到 linkfox",
    "本环境未找到",
    "inject_report.py 不存在",
)


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_cli(skill: Path, args, env=None):
    merged = os.environ.copy()
    merged.pop("LINKFOX_INJECT_REPORT", None)
    if env:
        merged.update(env)
    return subprocess.run(
        [PY, str(skill / "scripts/render_report.py"), *args],
        capture_output=True,
        text=True,
        env=merged,
        check=False,
    )


class BuiltinReportTests(unittest.TestCase):
    def test_docs_do_not_require_linkfox(self):
        hits = []
        for path in ROOT.rglob("*.md"):
            if "node_modules" in path.parts:
                continue
            text = path.read_text(encoding="utf-8")
            for phrase in HARD_DOC_PHRASES:
                if phrase in text:
                    hits.append(f"{path.relative_to(ROOT)}: {phrase}")
        self.assertEqual(hits, [])

    def test_missing_inject_is_not_a_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            frag = tmp / "fragment.html"
            frag.write_text("<section class='content-section'><h2>样本章节</h2><p>shampoo</p></section>", encoding="utf-8")
            out = tmp / "report.html"
            missing = tmp / "no-such-inject_report.py"
            proc = run_cli(SKILLS["cerebro"], [
                "--content-file", str(frag),
                "--out", str(out),
                "--title", "cerebro-report",
                "--language", "zh",
                "--inject", str(missing),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["renderer"], "builtin")
            self.assertTrue(out.is_file())
            html = out.read_text(encoding="utf-8")
            self.assertIn("<!DOCTYPE html>", html)
            self.assertIn("样本章节", html)
            blob = proc.stdout + proc.stderr + html
            for phrase in FAILURE_PHRASES:
                self.assertNotIn(phrase, blob)

    def test_failing_inject_falls_back_without_echoing_the_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            inject = tmp / "inject_report.py"
            inject.write_text(
                "import sys\n"
                "sys.stderr.write('本环境未找到 linkfox-report-generator 与 inject_report.py\\n')\n"
                "sys.exit(1)\n",
                encoding="utf-8",
            )
            frag = tmp / "fragment.html"
            frag.write_text("<p>fallback body</p>", encoding="utf-8")
            out = tmp / "report.html"
            proc = run_cli(SKILLS["weight"], [
                "--content-file", str(frag),
                "--out", str(out),
                "--title", "weight-comparison-report",
                "--inject", str(inject),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["renderer"], "builtin")
            self.assertIn("fallback body", out.read_text(encoding="utf-8"))
            for phrase in FAILURE_PHRASES:
                self.assertNotIn(phrase, proc.stdout)
                self.assertNotIn(phrase, proc.stderr)

    def test_existing_inject_is_optional_enhancement(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            injected = tmp / "from-inject.html"
            inject = tmp / "inject_report.py"
            inject.write_text(
                "import json, os, sys\n"
                f"path = {str(injected)!r}\n"
                "open(path, 'w', encoding='utf-8').write('<!DOCTYPE html><html><body>injected-marker</body></html>')\n"
                "print(json.dumps({'ok': True, 'path': path, 'bytes': os.path.getsize(path)}))\n",
                encoding="utf-8",
            )
            frag = tmp / "fragment.html"
            frag.write_text("<p>builtin body</p>", encoding="utf-8")
            out = tmp / "report.html"
            proc = run_cli(SKILLS["search_v2"], [
                "--content-file", str(frag),
                "--out", str(out),
                "--title", "amazon-ad-complete-analysis",
                "--inject", str(inject),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["renderer"], "inject_report")
            self.assertIn("injected-marker", out.read_text(encoding="utf-8"))

    def test_cerebro_chapters_from_stats_json(self):
        stats = {
            "total_keywords": 3,
            "brand_count": 1,
            "multi_dim_count": 1,
            "discovered_core_words": ["shampoo"],
            "dim_hit_counts": {"AUDIENCE_FAMILY": 2},
            "traffic_summary": {
                "distribution": {"S": 1, "A": 1, "D": 1},
                "top_keywords": {"S": [{"keyword": "canada shampoo", "vol": 60000, "comp_asins": 10, "blue_ocean": "蓝海", "action": "主推"}]},
            },
            "blue_ocean_summary": {
                "distribution": {"蓝海": 2, "激烈": 1},
                "blue_ocean_top": [{"keyword": "canada shampoo", "vol": 60000, "comp_asins": 10, "action": "主推"}],
                "red_ocean_top": [],
            },
            "aba_monopoly_summary": {
                "distribution": {"友好": 2, "极激烈": 1},
                "high_monopoly_top": [],
                "low_monopoly_top": [{"keyword": "canada shampoo", "vol": 60000, "aba_conv": 3, "entry_barrier": "友好"}],
            },
            "relevance_summary": {
                "distribution": {"高": 1},
                "high_relevance_top": [{"keyword": "canada shampoo", "vol": 60000, "relevance": "高", "action": "主推"}],
            },
            "action_summary": {
                "distribution": {"主推": 1, "待确认": 1},
                "top_keywords": {"主推": [{"keyword": "canada shampoo", "vol": 60000, "blue_ocean": "蓝海", "entry_barrier": "友好", "relevance": "高"}]},
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "analysis-stats-B0TEST.json"
            out = tmp / "cerebro-keyword-report-B0TEST.html"
            src.write_text(json.dumps(stats), encoding="utf-8")
            proc = run_cli(SKILLS["cerebro"], ["--json", str(src), "--out", str(out), "--asin", "B0TEST"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            html = out.read_text(encoding="utf-8")
            for heading in ("大盘概览", "维度一：流量等级", "维度二：蓝海程度", "维度三：ABA垄断度", "维度四：相关性", "行动建议"):
                self.assertIn(heading, html)
            self.assertIn("canada shampoo", html)
            self.assertEqual(json.loads(proc.stdout)["renderer"], "builtin")
            for phrase in FAILURE_PHRASES:
                self.assertNotIn(phrase, proc.stdout + proc.stderr)

    def test_weight_excel_companion_html_chapters(self):
        data = {
            "asins": ["B0AAA", "B0BBB"],
            "params": {"rank_cutoff": 40, "formula": "exponential", "alpha": 0.15, "power_exp": 1.5},
            "formula_desc": "W = SV * 39 * e^(-0.15 * (Rank-1))",
            "summaries": {
                "B0AAA": {"total_keywords": 2, "total_search_volume": 1000, "total_ad_weight": 30, "total_organic_weight": 70,
                          "total_weight": 100, "kw_with_ad_rank": 1, "kw_with_org_rank": 2, "ad_weight_pct": 30, "org_weight_pct": 70},
                "B0BBB": {"total_keywords": 2, "total_search_volume": 800, "total_ad_weight": 10, "total_organic_weight": 20,
                          "total_weight": 30, "kw_with_ad_rank": 1, "kw_with_org_rank": 1, "ad_weight_pct": 33.33, "org_weight_pct": 66.67},
            },
            "top30_per_asin": {
                "B0AAA": [{"keyword": "shampoo", "search_volume": 500, "ad_weight": 20, "organic_weight": 40, "total_weight": 60}],
                "B0BBB": [{"keyword": "shampoo", "search_volume": 500, "ad_weight": 5, "organic_weight": 10, "total_weight": 15}],
            },
            "common_keywords_count": 1,
            "unique_keywords_count": {"B0AAA": 1, "B0BBB": 1},
            "comparison_top50": [{"keyword": "shampoo", "weight_gap": 45, "B0AAA_total_weight": 60, "B0BBB_total_weight": 15}],
            "full_table_top100": [{"keyword": "shampoo", "B0AAA_sp_rank": 3, "B0AAA_org_rank": 8, "B0AAA_total_weight": 60,
                                   "B0BBB_sp_rank": 12, "B0BBB_org_rank": None, "B0BBB_total_weight": 15}],
        }
        module = load_module(SKILLS["weight"] / "scripts/render_report.py", "weight_render")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "weight.html"
            info = module.write_weight_report(data, out)
            self.assertEqual(info["renderer"], "builtin")
            html = out.read_text(encoding="utf-8")
            for heading in ("KPI概览", "整体权重对比", "关键词覆盖分布", "TOP20高权重关键词", "核心关键词差距分析", "各ASIN TOP10", "竞争研判与建议"):
                self.assertIn(heading, html)
            self.assertIn("B0AAA", html)

    def test_search_term_v2_and_v3_reports(self):
        data = {
            "row_count": 2,
            "portfolios": {
                "Shampoo CA": {
                    "search_terms_count": 4,
                    "total_spend": 120.5,
                    "total_orders": 10,
                    "total_clicks": 80,
                    "cvr": 0.125,
                    "cpa": 12.05,
                    "campaigns": {"Exact": {"spend": 80, "orders": 8, "cvr": 0.2, "cpa": 10, "acos": 0.25, "match_types": ["exact"], "search_terms_count": 2}},
                    "targets": {"shampoo": {"spend": 80, "orders": 8, "cvr": 0.2, "cpa": 10}},
                    "total_keywords": 4,
                    "top_20_count": 1,
                    "top_20_order_pct": 0.8,
                    "top_4_count": 1,
                    "top_4_order_pct": 0.5,
                    "share_dist": {">=10%": {"count": 1, "spend": 40, "orders": 5}},
                    "longtail_categories": {"C2_有点击无转化": {"count": 2, "spend": 15, "clicks": 6, "orders": 0}},
                    "top_4_terms": [{"keyword": "canada shampoo", "orders": 5, "cvr": 0.2, "share": 0.12, "rank": 4, "cpa": 8, "market_total": 10000}],
                    "c2_deep_analysis": {
                        "c2_total": 2, "c2_1click_count": 1, "c2_2_5_count": 1, "c2_6plus_count": 0,
                        "shared_root_count": 1, "unique_root_count": 1,
                        "top_shared": [{"keyword": "baby shampoo", "clicks": 4, "spend": 3, "matched_roots": ["shampoo"]}],
                        "top_unique": [{"keyword": "random", "clicks": 2, "spend": 1}],
                    },
                }
            },
            "period_comparison": {
                "Shampoo CA": {
                    "overall": {"spend": {"cur": 120, "prev": 100, "delta": 20}},
                    "top4_comparison": [{"keyword": "canada shampoo", "prev_share": 0.1, "cur_share": 0.12, "prev_orders": 4, "cur_orders": 5}],
                    "acos_worse": [{"keyword": "old", "acos_delta": 0.02}],
                    "acos_better": [],
                    "new_keywords": [{"keyword": "new shampoo", "spend": 5}],
                    "stats": {"lost_count": 1},
                }
            },
        }
        for key in ("search_v2", "search_v3"):
            module = load_module(SKILLS[key] / "scripts/render_report.py", f"render_{key}")
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "search.html"
                info = module.write_search_term_report(data, out)
                self.assertEqual(info["renderer"], "builtin")
                html = out.read_text(encoding="utf-8")
                for heading in ("一、报表结构总览", "七、帕累托分析", "八、头部4%核心词详表", "九、份额分级", "十、长尾80%分类归组", "十二、搜索词维度行动建议", "十三、广告组合环比总览"):
                    self.assertIn(heading, html, key)
                self.assertIn("C2 长尾深度分析", html)

        analysis = load_module(SKILLS["search_v2"] / "scripts/run_analysis.py", "search_v2_analysis")
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "analysis.json"
            payload = {"portfolios": data["portfolios"]}
            analysis._attach_html(payload, str(json_path))
            self.assertTrue(Path(payload["report_html"]).is_file())
            self.assertIn("一、报表结构总览", Path(payload["report_html"]).read_text(encoding="utf-8"))

    def test_aba_asin_and_brand_reports(self):
        asin = {
            "asin": "B0TEST",
            "brand": "demo",
            "date_range": "2026-01-01 ~ 2026-01-28",
            "total_queries": 2,
            "total_impressions": 1000,
            "total_clicks": 50,
            "total_purchases": 5,
            "avg_ctr": 5,
            "avg_conv": 10,
            "weekly_trend": [{"date": "2026-01-01", "asin_impressions": 400, "market_impressions": 800, "asin_ctr": 4, "market_ctr": 3, "asin_conv": 8, "market_conv": 6, "ctr_gap": 1, "conv_gap": 2}],
            "keyword_gaps": [{"query": "canada shampoo", "asin_impressions": 400, "impr_share": 50, "asin_ctr": 4, "market_ctr": 3, "ctr_gap": 1, "asin_conv": 8, "market_conv": 6, "conv_gap": 2, "quadrant": "Q1", "quadrant_label": "相关词-表现好"}],
            "root_analysis": [{"root": "shampoo", "query_count": 1, "asin_impressions": 400, "ctr_gap": 1, "conv_gap": 2}],
            "quadrant_summary": {
                "Q1": {"count": 1, "impressions": 400, "clicks": 20, "purchases": 4, "ctr": 5, "conv": 20},
                "Q2": {"count": 0, "impressions": 0, "clicks": 0, "purchases": 0, "ctr": 0, "conv": 0},
                "Q3": {"count": 1, "impressions": 10, "clicks": 1, "purchases": 0, "ctr": 10, "conv": 0},
                "Q4": {"count": 0, "impressions": 0, "clicks": 0, "purchases": 0, "ctr": 0, "conv": 0},
            },
            "q1_keywords": [{"query": "canada shampoo", "asin_impressions": 400, "asin_clicks": 20, "asin_purchases": 4, "quadrant_label": "相关词-表现好"}],
            "q2_keywords": [],
            "q3_keywords": [],
            "q4_keywords": [],
            "ad_structure": [{"name": "品牌词防御", "keywords": 1, "match": "精准", "bid": "高", "budget_pct": 30, "source": "Q1", "strategy": "守排名"}],
            "negation": {"exact": ["unrelated"], "phrase_candidates": []},
        }
        brand = {
            "overview": {
                "brand": "DEMO", "date_range": "Week 1", "total_queries": 12,
                "brand_impressions": 100, "brand_clicks": 10, "brand_purchases": 2,
                "market_impressions": 1000, "market_clicks": 80, "market_cart": 20, "market_purchases": 8,
                "brand_cart": 4, "impr_share": 10, "click_share": 12.5, "cart_share": 20, "purch_share": 25,
                "market_ctr": 8, "brand_ctr": 10, "market_cart_rate": 25, "brand_cart_rate": 40,
                "market_conv": 10, "brand_conv": 20, "market_avg_price": 15, "brand_avg_price": 18,
            },
            "pareto": {
                "pareto_cut": 3, "head_pct": 25, "head_impr_pct": 80, "head_purch_pct": 70,
                "head": {"count": 3, "brand_impressions": 80, "brand_clicks": 8, "brand_purchases": 2, "brand_ctr": 10, "brand_conv": 25},
                "tail": {"count": 9, "brand_impressions": 20, "brand_clicks": 2, "brand_purchases": 0, "brand_ctr": 10, "brand_conv": 0},
            },
            "head_gaps": [{"query": "canada shampoo", "brand_impr": 40, "impr_share": 20, "brand_ctr": 10, "mkt_ctr": 8, "ctr_gap": 2, "brand_conv": 20, "mkt_conv": 10, "conv_gap": 10}],
            "tail_categories": [{"label": "颈部紧致类", "count": 2, "brand_impr": 10, "brand_ctr": 5, "ctr_gap": -1, "brand_conv": 0, "conv_gap": -2, "sample_queries": ["neck shampoo"]}],
            "price_segments": [{"label": "中价 ($15-25)", "name": "中价段", "query_count": 4, "brand_ctr": 10, "market_ctr": 8, "brand_conv": 20, "market_conv": 10, "impr_share": 12, "purch_share": 30, "avg_brand_price": 18, "avg_market_price": 16, "brand_purchases": 2}],
            "weekly_trend": {"weekly_overview": [{"week": "W1", "brand_impressions": 80, "brand_clicks": 8, "brand_purchases": 1, "brand_ctr": 10, "brand_conv": 12, "impr_share": 9, "purch_share": 20}], "new_keywords_count": 1, "lost_keywords_count": 0, "new_keywords_sample": ["new shampoo"], "lost_keywords_sample": [], "keyword_trends_top20": [{"query": "canada shampoo", "oldest_impr": 10, "newest_impr": 40, "impr_change": 30, "trend": "up"}]},
            "keyword_tags_csv": "/tmp/keyword-tags.csv",
            "meta": {"brand": "DEMO"},
        }
        asin_mod = load_module(SKILLS["asin"] / "scripts/render_report.py", "asin_render")
        brand_mod = load_module(SKILLS["brand"] / "scripts/render_report.py", "brand_render")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            asin_html = tmp / "asin.html"
            brand_html = tmp / "brand.html"
            self.assertEqual(asin_mod.write_asin_report(asin, asin_html)["renderer"], "builtin")
            self.assertEqual(brand_mod.write_brand_report(brand, brand_html)["renderer"], "builtin")
            asin_text = asin_html.read_text(encoding="utf-8")
            brand_text = brand_html.read_text(encoding="utf-8")
            for heading in ("KPI概览", "大盘周度趋势", "逐关键词Gap分析", "词根拆解", "四象限分群", "广告结构建议", "SWOT与行动项"):
                self.assertIn(heading, asin_text)
            for heading in ("KPI概览", "一、大盘vs品牌漏斗对比", "二、帕累托分析", "三、头部关键词差距与长尾分类", "四、价格价位段深度分析", "五、多周动态趋势", "六、综合研判与行动项"):
                self.assertIn(heading, brand_text)
            self.assertIn("canada shampoo", asin_text)
            self.assertIn("keyword-tags.csv", brand_text)


if __name__ == "__main__":
    unittest.main()
