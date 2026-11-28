#!/usr/bin/env python3
"""ABA ASIN 视图 HTML 诊断报告。章节对应 SKILL 报告产物，数字来自 run_pipeline JSON。"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from report_shell import (  # noqa: E402
    bars,
    bullets,
    deliver,
    esc,
    fmt_num,
    kpi_cards,
    section,
    table,
)


def _rows(items, columns, limit=20):
    out = []
    for item in (items or [])[:limit]:
        out.append([item.get(key, "-") for key in columns])
    return out


def build_body(data: dict) -> str:
    data = data or {}
    quads = data.get("quadrant_summary") or {}
    weekly = data.get("weekly_trend") or []
    gaps = data.get("keyword_gaps") or []
    roots = data.get("root_analysis") or []
    ads = data.get("ad_structure") or []
    negation = data.get("negation") or {}

    week_rows = [[
        row.get("date", ""),
        fmt_num(row.get("asin_impressions")),
        fmt_num(row.get("market_impressions")),
        fmt_num(row.get("asin_ctr"), 2, suffix="%"),
        fmt_num(row.get("market_ctr"), 2, suffix="%"),
        fmt_num(row.get("asin_conv"), 2, suffix="%"),
        fmt_num(row.get("market_conv"), 2, suffix="%"),
        fmt_num(row.get("ctr_gap"), 2),
        fmt_num(row.get("conv_gap"), 2),
    ] for row in weekly]

    quad_rows = []
    for qid in ("Q1", "Q2", "Q3", "Q4"):
        item = quads.get(qid) or {}
        quad_rows.append([
            qid, fmt_num(item.get("count")), fmt_num(item.get("impressions")),
            fmt_num(item.get("clicks")), fmt_num(item.get("purchases")),
            fmt_num(item.get("ctr"), 2, suffix="%"), fmt_num(item.get("conv"), 2, suffix="%"),
        ])

    ad_rows = [[
        item.get("name", ""), fmt_num(item.get("keywords")), item.get("match", ""),
        item.get("bid", ""), fmt_num(item.get("budget_pct"), 0, suffix="%"),
        item.get("source", ""), item.get("strategy", ""),
    ] for item in ads]

    exact = negation.get("exact") or []
    phrase = negation.get("phrase_candidates") or []
    q1 = quads.get("Q1") or {}
    q2 = quads.get("Q2") or {}
    q3 = quads.get("Q3") or {}
    q4 = quads.get("Q4") or {}

    parts = [
        section(
            "KPI概览",
            kpi_cards([
                ("搜索词", fmt_num(data.get("total_queries"))),
                ("展现", fmt_num(data.get("total_impressions"))),
                ("点击", fmt_num(data.get("total_clicks"))),
                ("购买", fmt_num(data.get("total_purchases"))),
                ("CTR", fmt_num(data.get("avg_ctr"), 2, suffix="%")),
                ("转化率", fmt_num(data.get("avg_conv"), 2, suffix="%")),
            ])
            + f"<p class='note'>ASIN：{esc(data.get('asin') or '-')}；品牌：{esc(data.get('brand') or '-')}；周期：{esc(data.get('date_range') or '-')}</p>",
            "run_pipeline 汇总 total_impressions / total_clicks / total_purchases / avg_ctr / avg_conv",
        ),
        section(
            "大盘周度趋势",
            bars([(row.get("date", ""), row.get("asin_impressions")) for row in weekly])
            + table(["周", "ASIN展现", "大盘展现", "ASIN CTR", "大盘 CTR", "ASIN转化", "大盘转化", "CTR Gap", "Conv Gap"], week_rows),
            "weekly_trend",
        ),
        section(
            "逐关键词Gap分析",
            table(
                ["搜索词", "ASIN展现", "展现份额", "ASIN CTR", "大盘 CTR", "CTR Gap", "ASIN转化", "大盘转化", "Conv Gap", "象限"],
                [[
                    row.get("query", ""), fmt_num(row.get("asin_impressions")), fmt_num(row.get("impr_share"), 2, suffix="%"),
                    fmt_num(row.get("asin_ctr"), 2), fmt_num(row.get("market_ctr"), 2), fmt_num(row.get("ctr_gap"), 2),
                    fmt_num(row.get("asin_conv"), 2), fmt_num(row.get("market_conv"), 2), fmt_num(row.get("conv_gap"), 2),
                    row.get("quadrant_label") or row.get("quadrant") or "-",
                ] for row in gaps[:20]],
            ),
            "keyword_gaps，按展现量已排序，表内前 20 条",
        ),
        section(
            "词根拆解",
            bars([(row.get("root", ""), row.get("asin_impressions")) for row in roots[:12]])
            + table(
                ["词根", "词数", "ASIN展现", "CTR Gap", "Conv Gap"],
                [[row.get("root", ""), fmt_num(row.get("query_count")), fmt_num(row.get("asin_impressions")),
                  fmt_num(row.get("ctr_gap"), 2), fmt_num(row.get("conv_gap"), 2)] for row in roots[:20]],
            ),
            "root_analysis",
        ),
        section(
            "四象限分群",
            table(["象限", "词数", "展现", "点击", "购买", "CTR", "转化率"], quad_rows)
            + "<h3>Q1</h3>" + table(["搜索词", "展现", "点击", "购买", "标签"], _rows(data.get("q1_keywords"), ["query", "asin_impressions", "asin_clicks", "asin_purchases", "quadrant_label"], 15))
            + "<h3>Q2</h3>" + table(["搜索词", "展现", "点击", "购买", "标签"], _rows(data.get("q2_keywords"), ["query", "asin_impressions", "asin_clicks", "asin_purchases", "quadrant_label"], 15))
            + "<h3>Q3</h3>" + table(["搜索词", "展现", "点击", "购买", "标签"], _rows(data.get("q3_keywords"), ["query", "asin_impressions", "asin_clicks", "asin_purchases", "quadrant_label"], 15))
            + "<h3>Q4</h3>" + table(["搜索词", "展现", "点击", "购买", "标签"], _rows(data.get("q4_keywords"), ["query", "asin_impressions", "asin_clicks", "asin_purchases", "quadrant_label"], 15)),
            "quadrant_summary 与 q1_keywords–q4_keywords",
        ),
        section(
            "广告结构建议",
            table(["活动", "词数", "匹配", "竞价", "预算占比", "来源", "策略"], ad_rows)
            + "<h3>精准否定</h3>" + table(["搜索词"], [[q] for q in exact[:30]])
            + "<h3>词组否定候选</h3>" + table(["搜索词"], [[q] for q in phrase[:30]]),
            "ad_structure / negation",
        ),
        section(
            "SWOT与行动项",
            '<div class="swot">'
            f"<div><strong>优势</strong><p>Q1 {esc(fmt_num(q1.get('count')))} 个词，购买 {esc(fmt_num(q1.get('purchases')))}。</p></div>"
            f"<div><strong>劣势</strong><p>Q2 {esc(fmt_num(q2.get('count')))} 个词，点击 {esc(fmt_num(q2.get('clicks')))}。</p></div>"
            f"<div><strong>机会</strong><p>Q3 {esc(fmt_num(q3.get('count')))} 个词，购买 {esc(fmt_num(q3.get('purchases')))}。</p></div>"
            f"<div><strong>威胁</strong><p>Q4 {esc(fmt_num(q4.get('count')))} 个词，精准否定 {esc(fmt_num(len(exact)))} 个。</p></div>"
            "</div>"
            + bullets([
                "Q1 词维持现有匹配与预算，优先守住已有购买。",
                "Q2 先看转化再提竞价，对应核心泛词攻坚活动。",
                "Q3 按场景词和低竞争词放到拓展活动。",
                "精准否定清单来自 Q4 且购买为 0、点击大于 3 的词。",
            ]),
            "quadrant_summary 与 ad_structure / negation 的已有计数",
        ),
    ]
    return "".join(parts)


def write_asin_report(data: dict, out_path: str, inject: str = "") -> dict:
    asin = (data or {}).get("asin") or ""
    title = f"ABA ASIN 搜索词诊断 {asin}".strip()
    return deliver(out_path, title, build_body(data), language="zh", inject=inject)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="生成 ABA ASIN HTML 诊断报告")
    parser.add_argument("--json", dest="json_path")
    parser.add_argument("--content-file")
    parser.add_argument("--out", required=True)
    parser.add_argument("--title", default="")
    parser.add_argument("--language", default="zh")
    parser.add_argument("--inject", default="")
    args = parser.parse_args(argv)
    if args.content_file:
        with open(args.content_file, "r", encoding="utf-8") as handle:
            body = handle.read()
        info = deliver(args.out, args.title or "ABA ASIN 搜索词诊断", body, args.language, args.inject)
    elif args.json_path:
        with open(args.json_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        info = write_asin_report(data, args.out, inject=args.inject)
    else:
        parser.error("需要 --json 或 --content-file")
        return 2
    print(json.dumps(info, ensure_ascii=False))
    return 0 if info.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
