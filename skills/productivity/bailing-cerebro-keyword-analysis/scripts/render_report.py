#!/usr/bin/env python3
"""Cerebro 四维度 HTML 报告。数据只取 analysis-stats JSON，不依赖外部排版技能。"""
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
    note,
    ordered_items,
    section,
    table,
)


TRAFFIC_ORDER = ["S", "A", "B", "C", "D"]
BLUE_ORDER = ["蓝海", "温和", "一般", "激烈", "极激烈", "无数据"]
ABA_ORDER = ["友好", "一般", "高", "很高", "极激烈", "无数据"]
RELEVANCE_ORDER = ["高", "中", "弱", "不相关", "无数据"]
ACTION_ORDER = ["主推", "测试", "选品方向", "防守", "品牌壁垒", "待确认", "观察", "否定"]


def _kw_rows(items, columns):
    rows = []
    for item in items or []:
        rows.append([item.get(key, "-") for key in columns])
    return rows


def _dist_section(title, dist, preferred, source, extra=""):
    pairs = ordered_items(dist, preferred)
    body = bars(pairs) + table(["档位", "关键词数"], [(k, fmt_num(v)) for k, v in pairs])
    if extra:
        body += extra
    return section(title, body, source)


def build_body(stats: dict, asin: str = "") -> str:
    stats = stats or {}
    core = "、".join(str(w) for w in (stats.get("discovered_core_words") or [])[:12]) or "暂无"
    dim_hits = stats.get("dim_hit_counts") or {}
    dim_rows = sorted(dim_hits.items(), key=lambda item: item[1], reverse=True)
    traffic = (stats.get("traffic_summary") or {})
    blue = (stats.get("blue_ocean_summary") or {})
    aba = (stats.get("aba_monopoly_summary") or {})
    rel = (stats.get("relevance_summary") or {})
    action = (stats.get("action_summary") or {})

    parts = [
        section(
            "大盘概览",
            kpi_cards([
                ("关键词总数", fmt_num(stats.get("total_keywords"))),
                ("品牌词", fmt_num(stats.get("brand_count"))),
                ("多维命中(≥4维)", fmt_num(stats.get("multi_dim_count"))),
            ])
            + note(f"核心词：{core}")
            + table(["属性维度", "命中关键词数"], [(k, fmt_num(v)) for k, v in dim_rows]),
            "analysis-stats JSON：total_keywords / brand_count / discovered_core_words / dim_hit_counts",
        ),
        _dist_section(
            "维度一：流量等级",
            traffic.get("distribution"),
            TRAFFIC_ORDER,
            "traffic_summary.distribution；阈值 S≥5万 / A≥1万 / B≥5千 / C≥1千 / D<1千",
            "".join(
                f"<h3>{esc(level)} 级 Top 关键词</h3>"
                + table(
                    ["关键词", "搜索量", "竞品数", "蓝海度", "推荐行动"],
                    _kw_rows(words, ["keyword", "vol", "comp_asins", "blue_ocean", "action"]),
                )
                for level, words in (traffic.get("top_keywords") or {}).items()
                if words
            ),
        ),
        _dist_section(
            "维度二：蓝海程度",
            blue.get("distribution"),
            BLUE_ORDER,
            "blue_ocean_summary.distribution；竞品数 <500 / 500–1千 / 1千–5千 / 5千–1万 / ≥1万",
            "<h3>蓝海词</h3>"
            + table(
                ["关键词", "搜索量", "竞品数", "推荐行动"],
                _kw_rows(blue.get("blue_ocean_top"), ["keyword", "vol", "comp_asins", "action"]),
            )
            + "<h3>激烈 / 极激烈词</h3>"
            + table(
                ["关键词", "搜索量", "竞品数"],
                _kw_rows(blue.get("red_ocean_top"), ["keyword", "vol", "comp_asins"]),
            ),
        ),
        _dist_section(
            "维度三：ABA垄断度",
            aba.get("distribution"),
            ABA_ORDER,
            "aba_monopoly_summary.distribution；由 ABA 转化份额分档",
            "<h3>高垄断词</h3>"
            + table(
                ["关键词", "搜索量", "ABA转化份额", "准入难度"],
                _kw_rows(aba.get("high_monopoly_top"), ["keyword", "vol", "aba_conv", "entry_barrier"]),
            )
            + "<h3>友好 / 一般</h3>"
            + table(
                ["关键词", "搜索量", "ABA转化份额", "准入难度"],
                _kw_rows(aba.get("low_monopoly_top"), ["keyword", "vol", "aba_conv", "entry_barrier"]),
            ),
        ),
        _dist_section(
            "维度四：相关性",
            rel.get("distribution"),
            RELEVANCE_ORDER,
            "relevance_summary.distribution；由竞品表现得分分档",
            "<h3>高相关词</h3>"
            + table(
                ["关键词", "搜索量", "相关性", "推荐行动"],
                _kw_rows(rel.get("high_relevance_top"), ["keyword", "vol", "relevance", "action"]),
            ),
        ),
    ]

    action_dist = action.get("distribution") or {}
    action_body = bars(ordered_items(action_dist, ACTION_ORDER))
    action_body += table(
        ["推荐行动", "关键词数"],
        [(k, fmt_num(v)) for k, v in ordered_items(action_dist, ACTION_ORDER)],
    )
    for name, words in (action.get("top_keywords") or {}).items():
        if not words:
            continue
        action_body += f"<h3>{esc(name)}</h3>" + table(
            ["关键词", "搜索量", "蓝海度", "准入难度", "相关性"],
            _kw_rows(words, ["keyword", "vol", "blue_ocean", "entry_barrier", "relevance"]),
        )
    action_body += bullets([
        "主推 / 测试词进入核心词池，优先核对 Listing 与广告匹配。",
        "选品方向是高需求、低竞品、低垄断且相关性弱的词，用于新品判断。",
        "品牌壁垒与待确认词保留人工判断，不在本报告里改写成否定。",
    ])
    parts.append(section(
        "行动建议",
        action_body,
        "action_summary；推荐行动由四维度规则在流水线中写好，本报告只展示",
    ))
    if asin:
        parts.insert(0, note(f"ASIN：{asin}"))
    return "".join(parts)


def write_cerebro_report(stats: dict, out_path: str, asin: str = "", inject: str = "") -> dict:
    title = f"Cerebro 关键词四维度报告 {asin}".strip()
    return deliver(out_path, title, build_body(stats, asin=asin), language="zh", inject=inject)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="生成 Cerebro 四维度 HTML 报告")
    parser.add_argument("--json", dest="json_path", help="analysis-stats JSON")
    parser.add_argument("--content-file", help="已写好的 HTML 正文片段")
    parser.add_argument("--out", required=True, help="输出 HTML 路径")
    parser.add_argument("--asin", default="")
    parser.add_argument("--title", default="")
    parser.add_argument("--language", default="zh")
    parser.add_argument("--inject", default="", help="可选。已存在的 inject_report.py。未提供或文件不存在时使用内置模板。")
    args = parser.parse_args(argv)
    if args.content_file:
        with open(args.content_file, "r", encoding="utf-8") as handle:
            body = handle.read()
        info = deliver(args.out, args.title or "Cerebro 关键词四维度报告", body, args.language, args.inject)
    elif args.json_path:
        with open(args.json_path, "r", encoding="utf-8") as handle:
            stats = json.load(handle)
        info = write_cerebro_report(stats, args.out, asin=args.asin, inject=args.inject)
    else:
        parser.error("需要 --json 或 --content-file")
        return 2
    print(json.dumps(info, ensure_ascii=False))
    return 0 if info.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
