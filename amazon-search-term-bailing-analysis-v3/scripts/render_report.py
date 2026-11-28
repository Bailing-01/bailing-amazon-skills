#!/usr/bin/env python3
"""搜索词份额报告 HTML。章节与 SKILL 报告产物一致，数字只取流水线 JSON。"""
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
    fmt_ratio,
    kpi_cards,
    section,
    table,
)


def _portfolios(data: dict) -> dict:
    data = data or {}
    nested = data.get("portfolios")
    if isinstance(nested, dict):
        return nested
    if isinstance(data, dict) and any(isinstance(v, dict) and "total_keywords" in v for v in data.values()):
        return {k: v for k, v in data.items() if isinstance(v, dict)}
    return {}


def _sum(items, key):
    total = 0
    for item in items:
        try:
            total += float(item.get(key) or 0)
        except (TypeError, ValueError):
            continue
    return total


def _top_dicts(mapping, limit, value_key):
    rows = []
    for name, item in (mapping or {}).items():
        if not isinstance(item, dict):
            continue
        rows.append((name, item))
    rows.sort(key=lambda pair: _sum([pair[1]], value_key), reverse=True)
    return rows[:limit]


def build_body(data: dict) -> str:
    portfolios = _portfolios(data)
    names = list(portfolios.keys())
    spend = _sum(portfolios.values(), "total_spend")
    orders = _sum(portfolios.values(), "total_orders")
    clicks = _sum(portfolios.values(), "total_clicks")
    terms = _sum(portfolios.values(), "search_terms_count")
    campaigns = sum(len((p.get("campaigns") or {})) for p in portfolios.values())
    targets = sum(len((p.get("targets") or {})) for p in portfolios.values())
    cvr = orders / clicks if clicks else 0

    product_rows = []
    for name, item in portfolios.items():
        product_rows.append([
            name,
            fmt_num(item.get("total_spend"), 2),
            fmt_num(item.get("total_orders")),
            fmt_ratio(item.get("cvr")),
            fmt_num(item.get("cpa"), 2),
            fmt_ratio((item.get("total_spend") or 0) / spend if spend else 0),
        ])

    campaign_rows = []
    target_rows = []
    acos_rows = []
    for name, item in portfolios.items():
        for camp, metrics in _top_dicts(item.get("campaigns"), 8, "spend"):
            campaign_rows.append([
                name, camp, fmt_num(metrics.get("spend"), 2), fmt_num(metrics.get("orders")),
                fmt_ratio(metrics.get("cvr")), fmt_num(metrics.get("cpa"), 2),
            ])
            acos_rows.append([
                name, camp, fmt_ratio(metrics.get("acos")),
                "、".join(metrics.get("match_types") or []) or "-",
                fmt_num(metrics.get("search_terms_count")),
            ])
        for targ, metrics in _top_dicts(item.get("targets"), 8, "spend"):
            target_rows.append([
                name, targ, fmt_num(metrics.get("spend"), 2), fmt_num(metrics.get("orders")),
                fmt_ratio(metrics.get("cvr")), fmt_num(metrics.get("cpa"), 2),
            ])
    campaign_rows = campaign_rows[:15]
    target_rows = target_rows[:15]
    acos_rows = acos_rows[:15]

    pareto_rows = []
    share_rows = []
    tail_rows = []
    head_rows = []
    c2_blocks = []
    for name, item in portfolios.items():
        if "top_4_order_pct" not in item and "top_20_order_pct" not in item:
            continue
        pareto_rows.append([
            name,
            fmt_num(item.get("total_keywords")),
            fmt_num(item.get("top_20_count")),
            fmt_ratio(item.get("top_20_order_pct")),
            fmt_num(item.get("top_4_count")),
            fmt_ratio(item.get("top_4_order_pct")),
        ])
        for tier, dist in (item.get("share_dist") or {}).items():
            share_rows.append([
                name, tier, fmt_num(dist.get("count")), fmt_num(dist.get("spend"), 2), fmt_num(dist.get("orders")),
            ])
        for cat, dist in (item.get("longtail_categories") or {}).items():
            tail_rows.append([
                name, cat, fmt_num(dist.get("count")), fmt_num(dist.get("spend"), 2),
                fmt_num(dist.get("clicks")), fmt_num(dist.get("orders")),
            ])
        for term in (item.get("top_4_terms") or [])[:30]:
            head_rows.append([
                name, term.get("keyword", ""), fmt_num(term.get("orders")), fmt_ratio(term.get("cvr")),
                fmt_ratio(term.get("share")), fmt_num(term.get("rank"), 1), fmt_num(term.get("cpa"), 2),
                fmt_num(term.get("market_total")),
            ])
        c2 = item.get("c2_deep_analysis")
        if isinstance(c2, dict):
            c2_blocks.append(
                f"<h3>{esc(name)}</h3>"
                + kpi_cards([
                    ("C2 词数", fmt_num(c2.get("c2_total"))),
                    ("1 次点击", fmt_num(c2.get("c2_1click_count"))),
                    ("2–5 次点击", fmt_num(c2.get("c2_2_5_count"))),
                    ("6 次及以上", fmt_num(c2.get("c2_6plus_count"))),
                    ("共享词根", fmt_num(c2.get("shared_root_count"))),
                    ("独特词根", fmt_num(c2.get("unique_root_count"))),
                ])
                + table(
                    ["共享词根词", "点击", "花费", "命中词根"],
                    [[
                        row.get("keyword", ""),
                        fmt_num(row.get("clicks")),
                        fmt_num(row.get("spend"), 2),
                        "、".join(row.get("matched_roots") or []),
                    ] for row in (c2.get("top_shared") or [])],
                )
                + table(
                    ["独特词根词", "点击", "花费"],
                    [[row.get("keyword", ""), fmt_num(row.get("clicks")), fmt_num(row.get("spend"), 2)]
                     for row in (c2.get("top_unique") or [])],
                )
            )

    advice = []
    if campaign_rows:
        advice.append(f"花费最高的活动样本：{campaign_rows[0][1]}（组合 {campaign_rows[0][0]}，花费 {campaign_rows[0][2]}，CVR {campaign_rows[0][4]}）。")
    if target_rows:
        advice.append(f"花费最高的投放样本：{target_rows[0][1]}（CVR {target_rows[0][4]}，CPA {target_rows[0][5]}）。")
    if not advice:
        advice.append("活动层与投放层字段为空，建议先确认 Excel 是否含广告活动与投放列。")

    term_advice = []
    if pareto_rows:
        term_advice.append("前 4% 与前 20% 的订单占比见帕累托表，头部词优先保排名。")
    if tail_rows:
        richest = max(tail_rows, key=lambda row: _num_cell(row[3]))
        term_advice.append(f"长尾里花费最高的一类是 {richest[1]}（组合 {richest[0]}，花费 {richest[3]}）。")
    if not term_advice:
        term_advice.append("帕累托字段为空。")

    parts = [
        '<div class="module-divider">模块一：广告结构分析</div>',
        section(
            "一、报表结构总览",
            kpi_cards([
                ("广告组合", fmt_num(len(names))),
                ("广告活动", fmt_num(campaigns)),
                ("投放", fmt_num(targets)),
                ("搜索词", fmt_num(terms)),
                ("花费", fmt_num(spend, 2)),
                ("订单", fmt_num(orders)),
                ("CVR", fmt_ratio(cvr)),
            ]),
            "S2 portfolios 汇总",
        ),
        section(
            "二、按产品拆分广告活动层对比",
            table(["广告组合", "花费", "订单", "CVR", "CPA", "花费占比"], product_rows),
            "S2 portfolios",
        ),
        section(
            "三、广告活动 Top",
            table(["组合", "活动", "花费", "订单", "CVR", "CPA"], campaign_rows),
            "S2 campaigns，按花费取每组前 8，全表最多 15 行",
        ),
        section(
            "四、投放层 Top",
            table(["组合", "投放", "花费", "订单", "CVR", "CPA"], target_rows),
            "S2 targets，按花费取每组前 8，全表最多 15 行",
        ),
        section(
            "五、活动 ACOS 与匹配类型",
            table(["组合", "活动", "ACOS", "匹配类型", "搜索词数"], acos_rows),
            "S2 campaigns.acos / match_types",
        ),
        section("六、活动/投放层级行动建议", bullets(advice), "由已计算的花费、CVR、CPA 直接指出样本，不另算统计"),
        '<div class="module-divider">模块二：关键词分析</div>',
        section(
            "七、帕累托分析",
            table(["组合", "搜索词数", "前20%词数", "前20%订单占比", "前4%词数", "前4%订单占比"], pareto_rows),
            "S3 top_20_order_pct / top_4_order_pct",
        ),
        section(
            "八、头部4%核心词详表",
            table(["组合", "关键词", "订单", "CVR", "份额", "排名", "CPA", "市场量"], head_rows),
            "S3 top_4_terms，每组合最多 30 行",
        ),
        section(
            "九、份额分级",
            bars([(f"{row[0]} {row[1]}", _num_cell(row[2])) for row in share_rows[:12]])
            + table(["组合", "份额档", "词数", "花费", "订单"], share_rows),
            "S3 share_dist",
        ),
        section(
            "十、长尾80%分类归组",
            table(["组合", "分类", "词数", "花费", "点击", "订单"], tail_rows),
            "S3 longtail_categories，7 类",
        ),
        section("十一、长尾花费分布", bars([(f"{row[0]} {row[1]}", _num_cell(row[3])) for row in tail_rows]), "同一长尾分类的花费字段"),
        section("十二、搜索词维度行动建议", bullets(term_advice), "由帕累托与长尾分类字段归纳"),
    ]
    if c2_blocks:
        parts.append(section("C2 长尾深度分析", "".join(c2_blocks), "S3.5 c2_deep_analysis"))

    comparison = data.get("period_comparison") if isinstance(data, dict) else None
    if comparison:
        parts.append('<div class="module-divider">模块三：周期对比分析</div>')
        overall_rows = []
        head_cmp = []
        flow_rows = []
        for name, item in comparison.items():
            overall = item.get("overall") or {}
            for metric in ("spend", "orders", "cvr", "acos", "cpc"):
                cell = overall.get(metric) or {}
                overall_rows.append([
                    name, metric, fmt_num(cell.get("prev"), 4), fmt_num(cell.get("cur"), 4), fmt_num(cell.get("delta"), 4),
                ])
            for term in (item.get("top4_comparison") or [])[:10]:
                head_cmp.append([
                    name, term.get("keyword", ""), fmt_ratio(term.get("prev_share")), fmt_ratio(term.get("cur_share")),
                    fmt_num(term.get("prev_orders")), fmt_num(term.get("cur_orders")),
                ])
            for term in (item.get("acos_worse") or [])[:5]:
                flow_rows.append([name, "ACOS恶化", term.get("keyword", ""), fmt_num(term.get("acos_delta"), 4)])
            for term in (item.get("acos_better") or [])[:5]:
                flow_rows.append([name, "ACOS改善", term.get("keyword", ""), fmt_num(term.get("acos_delta"), 4)])
            for term in (item.get("new_keywords") or [])[:5]:
                flow_rows.append([name, "新增", term.get("keyword", ""), fmt_num(term.get("spend"), 2)])
            stats = item.get("stats") or {}
            flow_rows.append([name, "消失词数", "", fmt_num(stats.get("lost_count"))])
        parts.extend([
            section("十三、广告组合环比总览", table(["组合", "指标", "上周期", "本周期", "变化"], overall_rows), "S6 period_comparison.overall"),
            section("十四、头部核心词环比", table(["组合", "关键词", "上期份额", "本期份额", "上期订单", "本期订单"], head_cmp), "S6 top4_comparison"),
            section("十五、ACOS 变化与新增/消失词", table(["组合", "类型", "关键词", "数值"], flow_rows), "S6 acos_worse / acos_better / new_keywords / lost_count"),
        ])
    return "".join(parts)


def _num_cell(text):
    try:
        return float(str(text).replace(",", "").replace("%", "") or 0)
    except ValueError:
        return 0.0


def write_search_term_report(data: dict, out_path: str, inject: str = "") -> dict:
    return deliver(out_path, "搜索词展示量份额分析", build_body(data), language="zh", inject=inject)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="生成搜索词份额 HTML 报告")
    parser.add_argument("--json", dest="json_path")
    parser.add_argument("--content-file")
    parser.add_argument("--out", required=True)
    parser.add_argument("--title", default="搜索词展示量份额分析")
    parser.add_argument("--language", default="zh")
    parser.add_argument("--inject", default="")
    args = parser.parse_args(argv)
    if args.content_file:
        with open(args.content_file, "r", encoding="utf-8") as handle:
            body = handle.read()
        info = deliver(args.out, args.title, body, args.language, args.inject)
    elif args.json_path:
        with open(args.json_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        info = write_search_term_report(data, args.out, inject=args.inject)
    else:
        parser.error("需要 --json 或 --content-file")
        return 2
    print(json.dumps(info, ensure_ascii=False))
    return 0 if info.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
