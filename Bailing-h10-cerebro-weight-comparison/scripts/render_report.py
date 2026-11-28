#!/usr/bin/env python3
"""多 ASIN Cerebro 权重对比 HTML。Excel 仍由 run_pipeline 写出，本脚本只补 HTML。"""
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


def _num(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def build_body(data: dict) -> str:
    data = data or {}
    asins = list(data.get("asins") or [])
    summaries = data.get("summaries") or {}
    params = data.get("params") or {}
    weights = [(asin, _num((summaries.get(asin) or {}).get("total_weight"))) for asin in asins]
    leader = max(weights, key=lambda item: item[1])[0] if weights else ""
    total_weight = sum(item[1] for item in weights)
    common = data.get("common_keywords_count")
    unique = data.get("unique_keywords_count") or {}
    gap_rows = data.get("comparison_top50") or []
    max_gap = gap_rows[0]["weight_gap"] if gap_rows else 0

    kpi = kpi_cards([
        ("ASIN 数", fmt_num(len(asins))),
        ("共有关键词", fmt_num(common)),
        ("总权重合计", fmt_num(total_weight, 0)),
        ("最大权重差距", fmt_num(max_gap, 0)),
    ])
    meta = (
        f"公式：{esc(data.get('formula_desc') or params.get('formula') or '-')}"
        f"；rank_cutoff={esc(params.get('rank_cutoff', '-'))}"
        f"；alpha={esc(params.get('alpha', '-'))}"
    )

    summary_rows = []
    for asin in asins:
        item = summaries.get(asin) or {}
        summary_rows.append([
            asin,
            fmt_num(item.get("total_keywords")),
            fmt_num(item.get("total_search_volume")),
            fmt_num(item.get("total_ad_weight")),
            fmt_num(item.get("total_organic_weight")),
            fmt_num(item.get("total_weight")),
            fmt_num(item.get("ad_weight_pct"), 1, suffix="%"),
            fmt_num(item.get("org_weight_pct"), 1, suffix="%"),
        ])

    cover_rows = []
    for asin in asins:
        item = summaries.get(asin) or {}
        cover_rows.append([
            asin,
            fmt_num(item.get("kw_with_ad_rank")),
            fmt_num(item.get("kw_with_org_rank")),
            fmt_num(unique.get(asin)),
        ])

    top_headers = ["关键词"]
    for asin in asins:
        top_headers.extend([f"{asin} 广告排名", f"{asin} 自然排名", f"{asin} 总权重"])
    top_rows = []
    for row in (data.get("full_table_top100") or [])[:20]:
        cells = [row.get("keyword", "")]
        for asin in asins:
            cells.append(row.get(f"{asin}_sp_rank") if row.get(f"{asin}_sp_rank") is not None else "-")
            cells.append(row.get(f"{asin}_org_rank") if row.get(f"{asin}_org_rank") is not None else "-")
            cells.append(fmt_num(row.get(f"{asin}_total_weight")))
        top_rows.append(cells)

    gap_headers = ["关键词", "权重差距", "领先 ASIN"]
    gap_table_rows = []
    for row in gap_rows[:15]:
        leader_asin = ""
        leader_weight = -1
        for asin in asins:
            weight = _num(row.get(f"{asin}_total_weight"))
            if weight > leader_weight:
                leader_weight = weight
                leader_asin = asin
        gap_table_rows.append([
            row.get("keyword", ""),
            fmt_num(row.get("weight_gap")),
            leader_asin,
        ])

    per_asin = []
    top30 = data.get("top30_per_asin") or {}
    for asin in asins:
        rows = []
        for item in (top30.get(asin) or [])[:10]:
            rows.append([
                item.get("keyword", ""),
                fmt_num(item.get("search_volume")),
                fmt_num(item.get("ad_weight")),
                fmt_num(item.get("organic_weight")),
                fmt_num(item.get("total_weight")),
            ])
        per_asin.append(
            f"<h3>{esc(asin)} TOP10</h3>"
            + table(["关键词", "搜索量", "广告权重", "自然权重", "总权重"], rows)
        )

    judge = [
        f"总权重领先：{leader}（{fmt_num(dict(weights).get(leader))}）。" if leader else "暂无 ASIN 汇总。",
        f"共有关键词 {fmt_num(common)} 个；差距最大的词见下表第一行。",
    ]
    for asin in asins:
        item = summaries.get(asin) or {}
        judge.append(
            f"{asin} 广告权重占比 {fmt_num(item.get('ad_weight_pct'), 1, suffix='%')}，"
            f"自然权重占比 {fmt_num(item.get('org_weight_pct'), 1, suffix='%')}。"
        )

    parts = [
        section("KPI概览", kpi + f"<p class='note'>{meta}</p>", "S1 summaries / params"),
        section(
            "整体权重对比",
            bars([(asin, (summaries.get(asin) or {}).get("total_weight")) for asin in asins])
            + table(
                ["ASIN", "关键词数", "总搜索量", "广告权重", "自然权重", "总权重", "广告占比", "自然占比"],
                summary_rows,
            ),
            "S1 summaries",
        ),
        section(
            "关键词覆盖分布",
            bars([(asin, (summaries.get(asin) or {}).get("kw_with_ad_rank")) for asin in asins])
            + table(["ASIN", "有广告排名的词", "有自然排名的词", "相对缺失词数"], cover_rows),
            "S1 summaries.kw_with_ad_rank / kw_with_org_rank；unique_keywords_count",
        ),
        section("TOP20高权重关键词", table(top_headers, top_rows), "S1 full_table_top100 前 20 条"),
        section("核心关键词差距分析", table(gap_headers, gap_table_rows), "S1 comparison_top50 前 15 条；领先方取该行 total_weight 最大的 ASIN"),
        section("各ASIN TOP10", "".join(per_asin) or "<p>暂无数据</p>", "S1 top30_per_asin 每 ASIN 前 10"),
        section("竞争研判与建议", bullets(judge), "由 S1 汇总字段直接比较，没有新增统计口径"),
    ]
    return "".join(parts)


def write_weight_report(data: dict, out_path: str, inject: str = "") -> dict:
    return deliver(out_path, "Cerebro 多ASIN权重对比", build_body(data), language="zh", inject=inject)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="生成权重对比 HTML 报告")
    parser.add_argument("--json", dest="json_path")
    parser.add_argument("--content-file")
    parser.add_argument("--out", required=True)
    parser.add_argument("--title", default="Cerebro 多ASIN权重对比")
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
        info = write_weight_report(data, args.out, inject=args.inject)
    else:
        parser.error("需要 --json 或 --content-file")
        return 2
    print(json.dumps(info, ensure_ascii=False))
    return 0 if info.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
