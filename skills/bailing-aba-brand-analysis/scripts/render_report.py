#!/usr/bin/env python3
"""ABA 品牌视图 HTML 诊断报告。CSV 标签表仍由 run_pipeline 写出，本脚本生成 HTML。"""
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


def _overview_rows(overview: dict) -> list:
    pairs = [
        ("展现", "impressions"),
        ("点击", "clicks"),
        ("加购", "cart"),
        ("购买", "purchases"),
    ]
    rows = []
    for label, key in pairs:
        rows.append([
            label,
            fmt_num(overview.get(f"market_{key}")),
            fmt_num(overview.get(f"brand_{key}")),
            fmt_num(overview.get(f"{'impr' if key == 'impressions' else 'click' if key == 'clicks' else 'cart' if key == 'cart' else 'purch'}_share"), 2, suffix="%"),
        ])
    return rows


def _weeks(trend):
    if isinstance(trend, dict):
        return trend.get("weekly_overview") or []
    if isinstance(trend, list):
        return trend
    return []


def build_body(data: dict) -> str:
    data = data or {}
    overview = data.get("overview") or {}
    pareto = data.get("pareto") or {}
    head = pareto.get("head") or {}
    tail = pareto.get("tail") or {}
    gaps = data.get("head_gaps") or []
    tails = data.get("tail_categories") or []
    prices = data.get("price_segments") or []
    trend = data.get("weekly_trend")
    weeks = _weeks(trend)
    meta = data.get("meta") or {}

    funnel = table(
        ["环节", "大盘", "品牌", "品牌份额"],
        _overview_rows(overview),
    ) + table(
        ["指标", "大盘", "品牌"],
        [
            ["CTR", fmt_num(overview.get("market_ctr"), 2, suffix="%"), fmt_num(overview.get("brand_ctr"), 2, suffix="%")],
            ["加购率", fmt_num(overview.get("market_cart_rate"), 2, suffix="%"), fmt_num(overview.get("brand_cart_rate"), 2, suffix="%")],
            ["转化率", fmt_num(overview.get("market_conv"), 2, suffix="%"), fmt_num(overview.get("brand_conv"), 2, suffix="%")],
            ["均价", fmt_num(overview.get("market_avg_price"), 2), fmt_num(overview.get("brand_avg_price"), 2)],
        ],
    )

    pareto_table = table(
        ["分组", "词数", "品牌展现", "品牌点击", "品牌购买", "CTR", "转化率"],
        [
            ["头部", fmt_num(head.get("count")), fmt_num(head.get("brand_impressions")), fmt_num(head.get("brand_clicks")),
             fmt_num(head.get("brand_purchases")), fmt_num(head.get("brand_ctr"), 2, suffix="%"), fmt_num(head.get("brand_conv"), 2, suffix="%")],
            ["长尾", fmt_num(tail.get("count")), fmt_num(tail.get("brand_impressions")), fmt_num(tail.get("brand_clicks")),
             fmt_num(tail.get("brand_purchases")), fmt_num(tail.get("brand_ctr"), 2, suffix="%"), fmt_num(tail.get("brand_conv"), 2, suffix="%")],
        ],
    ) + f"<p class='note'>切分点 {esc(fmt_num(pareto.get('pareto_cut')))} 个词，占搜索词 {esc(fmt_num(pareto.get('head_pct'), 1, suffix='%'))}，贡献品牌展现 {esc(fmt_num(pareto.get('head_impr_pct'), 1, suffix='%'))}、购买 {esc(fmt_num(pareto.get('head_purch_pct'), 1, suffix='%'))}。</p>"

    gap_rows = [[
        row.get("query", ""), fmt_num(row.get("brand_impr")), fmt_num(row.get("impr_share"), 2, suffix="%"),
        fmt_num(row.get("brand_ctr"), 2), fmt_num(row.get("mkt_ctr"), 2), fmt_num(row.get("ctr_gap"), 2),
        fmt_num(row.get("brand_conv"), 2), fmt_num(row.get("mkt_conv"), 2), fmt_num(row.get("conv_gap"), 2),
    ] for row in gaps]

    tail_rows = [[
        row.get("label") or row.get("category"), fmt_num(row.get("count")), fmt_num(row.get("brand_impr")),
        fmt_num(row.get("brand_ctr"), 2), fmt_num(row.get("ctr_gap"), 2),
        fmt_num(row.get("brand_conv"), 2), fmt_num(row.get("conv_gap"), 2),
        "、".join(row.get("sample_queries") or []),
    ] for row in tails]

    price_rows = [[
        row.get("label") or row.get("name"), fmt_num(row.get("query_count")),
        fmt_num(row.get("brand_ctr"), 2, suffix="%"), fmt_num(row.get("market_ctr"), 2, suffix="%"),
        fmt_num(row.get("brand_conv"), 2, suffix="%"), fmt_num(row.get("market_conv"), 2, suffix="%"),
        fmt_num(row.get("impr_share"), 2, suffix="%"), fmt_num(row.get("purch_share"), 2, suffix="%"),
        fmt_num(row.get("avg_brand_price"), 2), fmt_num(row.get("avg_market_price"), 2),
    ] for row in prices]

    week_rows = [[
        row.get("week") or row.get("date_range") or "",
        fmt_num(row.get("brand_impressions")), fmt_num(row.get("brand_clicks")), fmt_num(row.get("brand_purchases")),
        fmt_num(row.get("brand_ctr"), 2, suffix="%"), fmt_num(row.get("brand_conv"), 2, suffix="%"),
        fmt_num(row.get("impr_share"), 2, suffix="%"), fmt_num(row.get("purch_share"), 2, suffix="%"),
    ] for row in weeks]

    flow = trend if isinstance(trend, dict) else {}
    flow_note = ""
    if flow:
        flow_note = (
            f"<p class='note'>新增词 {esc(fmt_num(flow.get('new_keywords_count')))}，"
            f"消失词 {esc(fmt_num(flow.get('lost_keywords_count')))}。"
            f"新增样本：{esc('、'.join(flow.get('new_keywords_sample') or []) or '无')}。"
            f"消失样本：{esc('、'.join(flow.get('lost_keywords_sample') or []) or '无')}。</p>"
        )
        trend_rows = [[
            row.get("query", ""), fmt_num(row.get("oldest_impr")), fmt_num(row.get("newest_impr")),
            fmt_num(row.get("impr_change")), row.get("trend", ""),
        ] for row in (flow.get("keyword_trends_top20") or [])]
    else:
        trend_rows = []

    csv_path = data.get("keyword_tags_csv") or ""
    parts = [
        section(
            "KPI概览",
            kpi_cards([
                ("搜索词", fmt_num(overview.get("total_queries"))),
                ("品牌展现", fmt_num(overview.get("brand_impressions"))),
                ("品牌点击", fmt_num(overview.get("brand_clicks"))),
                ("品牌购买", fmt_num(overview.get("brand_purchases"))),
                ("展现份额", fmt_num(overview.get("impr_share"), 2, suffix="%")),
                ("购买份额", fmt_num(overview.get("purch_share"), 2, suffix="%")),
            ])
            + f"<p class='note'>品牌：{esc(overview.get('brand') or meta.get('brand') or '-')}；周期：{esc(overview.get('date_range') or overview.get('week') or '-')}</p>",
            "overview，最新一周",
        ),
        section("一、大盘vs品牌漏斗对比", funnel, "overview 漏斗与份额"),
        section("二、帕累托分析", pareto_table, "pareto.head / pareto.tail"),
        section(
            "三、头部关键词差距与长尾分类",
            "<h3>头部词差距</h3>" + table(
                ["搜索词", "品牌展现", "展现份额", "品牌CTR", "大盘CTR", "CTR Gap", "品牌转化", "大盘转化", "Conv Gap"],
                gap_rows,
            )
            + "<h3>长尾分类</h3>" + table(
                ["分类", "词数", "品牌展现", "品牌CTR", "CTR Gap", "品牌转化", "Conv Gap", "样例"],
                tail_rows,
            ),
            "head_gaps / tail_categories",
        ),
        section(
            "四、价格价位段深度分析",
            bars([(row.get("label") or row.get("name"), row.get("brand_purchases")) for row in prices])
            + table(
                ["价位", "词数", "品牌CTR", "大盘CTR", "品牌转化", "大盘转化", "展现份额", "购买份额", "品牌均价", "大盘均价"],
                price_rows,
            ),
            "price_segments",
        ),
        section(
            "五、多周动态趋势",
            (table(["周", "品牌展现", "品牌点击", "品牌购买", "CTR", "转化率", "展现份额", "购买份额"], week_rows) if weeks else "<p>单周数据，无多周趋势。</p>")
            + flow_note
            + (table(["搜索词", "最旧展现", "最新展现", "变化", "方向"], trend_rows) if trend_rows else ""),
            "weekly_trend",
        ),
        section(
            "六、综合研判与行动项",
            '<div class="swot">'
            f"<div><strong>优势</strong><p>购买份额 {esc(fmt_num(overview.get('purch_share'), 2, suffix='%'))}，品牌转化率 {esc(fmt_num(overview.get('brand_conv'), 2, suffix='%'))}。</p></div>"
            f"<div><strong>劣势</strong><p>CTR 差距：品牌 {esc(fmt_num(overview.get('brand_ctr'), 2, suffix='%'))} / 大盘 {esc(fmt_num(overview.get('market_ctr'), 2, suffix='%'))}。</p></div>"
            f"<div><strong>机会</strong><p>头部 {esc(fmt_num(pareto.get('head_pct'), 1, suffix='%'))} 的词贡献购买 {esc(fmt_num(pareto.get('head_purch_pct'), 1, suffix='%'))}。</p></div>"
            f"<div><strong>价格</strong><p>品牌均价 {esc(fmt_num(overview.get('brand_avg_price'), 2))}，大盘均价 {esc(fmt_num(overview.get('market_avg_price'), 2))}。</p></div>"
            "</div>"
            + bullets([
                "头部词优先看 CTR Gap 为负的行，先改主图和标题再加预算。",
                "长尾分类里品牌购买更高的意图，单独建手动活动。",
                "价位段购买份额高于展现份额的区间，作为定价参照。",
                f"关键词标签表：{csv_path or '见 keyword_tags_csv'}。",
            ]),
            "overview / pareto / keyword_tags_csv，数字均来自流水线字段",
        ),
    ]
    return "".join(parts)


def write_brand_report(data: dict, out_path: str, inject: str = "") -> dict:
    brand = ((data or {}).get("overview") or {}).get("brand") or ((data or {}).get("meta") or {}).get("brand") or ""
    title = f"ABA 品牌视图诊断 {brand}".strip()
    return deliver(out_path, title, build_body(data), language="zh", inject=inject)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="生成 ABA 品牌视图 HTML 报告")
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
        info = deliver(args.out, args.title or "ABA 品牌视图诊断", body, args.language, args.inject)
    elif args.json_path:
        with open(args.json_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        info = write_brand_report(data, args.out, inject=args.inject)
    else:
        parser.error("需要 --json 或 --content-file")
        return 2
    print(json.dumps(info, ensure_ascii=False))
    return 0 if info.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
