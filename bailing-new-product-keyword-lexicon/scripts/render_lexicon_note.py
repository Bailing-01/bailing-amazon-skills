#!/usr/bin/env python3
"""Write the new-product lexicon root table and note from a real run JSON.

Local files only. Does not call Helium 10, SellerSprite, or
linkfox-report-generator. Missing values stay 「无数据」.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

MISSING = "无数据"
NO_LINK = "无连接"

MULTI_ASIN_REQUESTS = {
    "compare_asin_keywords",
    "helium10__compare_asin_keywords",
}

LOCK_FLAGS = ("合规敏感", "竞品品牌", "他牌品牌", "类目泛词", "周边品溢出")
LOCKED_USE = "市场观察，不写入标题/五点"
DEFAULT_USE = "待人工确认（根表不是 Listing 或广告终稿）"
OBSERVE = "观察、待确认"

# Explicit terms from the skill. Language variants still belong in flags.
COMPLIANCE_PHRASES = (
    "anti-hair loss",
    "anti hair loss",
    "minoxidil",
    "finasteride",
    "regrowth",
    "生发",
    "抗脱",
    "脱发",
)
COMPLIANCE_TOKENS = ("dht",)

DERIVED_LABEL = "推导分，不是 H10 官方 CPS"
OFFICIAL_LABEL = "官方 CPS"
UNVERIFIED = "系数未验证，不得称作官方分数"


def load_run(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("rows"), list):
        raise ValueError("根表 JSON 需要对象，且含 rows 数组")
    return data


def as_decimal(value):
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def as_int(value):
    number = as_decimal(value)
    if number is None or number != number.to_integral_value():
        return None
    return int(number)


def text_or_missing(value) -> str:
    if value is None:
        return MISSING
    text = str(value).strip()
    return text if text else MISSING


def format_cps(score: Decimal) -> str:
    quantized = score.quantize(Decimal("0.0001"))
    integral = quantized.to_integral_value()
    if quantized == integral:
        return str(integral)
    return format(quantized.normalize(), "f")


def s_of_avg(avg: Decimal | None):
    """Return (S, note). Empty average is 0. The open interval (192, 193) has no band."""
    if avg is None:
        return Decimal(0), None
    if avg >= Decimal(193):
        return Decimal(0), None
    if avg <= Decimal(16):
        return Decimal(10), None
    if avg <= Decimal(32):
        return Decimal(8), None
    if avg <= Decimal(64):
        return Decimal(6), None
    if avg <= Decimal(96):
        return Decimal(4), None
    if avg <= Decimal(192):
        return Decimal(2), None
    return None, "推导规则未覆盖该 competitive_avg（落在 192 与 193 之间），得分标无数据"


def derive_cps(avg: Decimal | None, ranking, total):
    """Apply the reproduced rule. Returns (score or None, notes)."""
    notes = []
    if ranking is None or total is None:
        return None, ["缺少 ranking_competitors 或 total_competitors，推导分标无数据"]
    if total <= 0:
        return None, ["total_competitors 不是正数，推导分标无数据"]
    if ranking < 0:
        return None, ["ranking_competitors 为负，推导分标无数据"]
    score_s, gap = s_of_avg(avg)
    if gap:
        return None, [gap]
    coverage = min(Decimal(1), Decimal("1.2") * Decimal(ranking) / Decimal(total))
    if ranking > total:
        notes.append("排上个数大于组内个数，覆盖系数已按规则封顶为 1，请核对原始数据")
    if total >= 4:
        notes.append(UNVERIFIED)
    return score_s * coverage, notes


def relevance_level(score: Decimal | None) -> str:
    if score is None:
        return MISSING
    if score >= Decimal(8):
        return "高"
    if score >= Decimal(6):
        return "中"
    if score >= Decimal(4):
        return "弱"
    return "不相关"


def traffic_level(volume) -> str:
    if volume is None:
        return MISSING
    if volume >= 50000:
        return "S"
    if volume >= 10000:
        return "A"
    if volume >= 5000:
        return "B"
    if volume >= 1000:
        return "C"
    return "D"


def blue_ocean(comp) -> str:
    if comp is None:
        return MISSING
    if comp >= 10000:
        return "极激烈"
    if comp >= 5000:
        return "激烈"
    if comp >= 1000:
        return "一般"
    if comp >= 500:
        return "温和"
    return "蓝海"


def compliance_hit(keyword: str) -> bool:
    folded = keyword.casefold()
    if any(phrase in folded for phrase in COMPLIANCE_PHRASES):
        return True
    tokens = set(folded.replace("-", " ").split())
    return any(token in tokens for token in COMPLIANCE_TOKENS)


def positive_rank(value):
    number = as_int(value)
    if number is None or number <= 0:
        return None
    return number


def accept_score(row: dict, cps_source: str):
    if cps_source == "official":
        score = as_decimal(row.get("cps"))
        if score is None:
            return None, MISSING, ["官方 cps 缺失，未用推导分顶替"]
        return score, OFFICIAL_LABEL, []
    if cps_source == "derived":
        has_avg = "competitive_avg" in row
        ranking = as_int(row.get("ranking_competitors"))
        total = as_int(row.get("total_competitors"))
        avg = as_decimal(row.get("competitive_avg")) if has_avg else None
        if not has_avg and ranking is None and total is None:
            return None, MISSING, ["推导组件缺失，得分标无数据"]
        if not has_avg:
            return None, MISSING, ["competitive_avg 键缺失，推导分标无数据"]
        score, notes = derive_cps(avg, ranking, total)
        if score is None:
            return None, MISSING, notes
        label = DERIVED_LABEL
        if any(UNVERIFIED in note for note in notes):
            label = f"{DERIVED_LABEL}；{UNVERIFIED}"
        return score, label, notes
    return None, MISSING, []


def rank_asins(run: dict, rows: list) -> list:
    ordered = []
    seen = set()
    own = str(run.get("own_asin") or "").strip()
    include_own = bool(run.get("include_own_asin"))

    def add(asin, keep_own=False):
        text = str(asin).strip() if asin is not None else ""
        if not text or text in seen:
            return
        if own and text == own and not include_own and not keep_own:
            return
        seen.add(text)
        ordered.append(text)

    add(run.get("main_asin"), keep_own=True)
    for asin in run.get("competitor_asins") or []:
        add(asin, keep_own=True)
    if include_own:
        add(own, keep_own=True)
    for row in rows:
        ranks = row.get("ranks") if isinstance(row.get("ranks"), dict) else {}
        for asin in ranks:
            add(asin)
    return ordered


def build_table(run: dict) -> dict:
    cps_source = str(run.get("cps_source") or "missing").strip().lower()
    if cps_source not in {"official", "derived", "missing"}:
        cps_source = "missing"
    request_kind = str(run.get("request_kind") or "").strip()
    multi = request_kind in MULTI_ASIN_REQUESTS
    source_rows = [row for row in run["rows"] if isinstance(row, dict)]
    asins = rank_asins(run, source_rows)
    built = []
    extra_notes = []
    any_score_missing = cps_source == "missing" or not source_rows

    for row in source_rows:
        keyword = text_or_missing(row.get("keyword"))
        score, score_label, score_notes = accept_score(row, cps_source)
        if score is None:
            any_score_missing = True
        flags = []
        raw_flags = row.get("flags") if isinstance(row.get("flags"), list) else []
        for flag in raw_flags:
            text = str(flag).strip()
            if text and text not in flags:
                flags.append(text)
        if keyword != MISSING and compliance_hit(keyword) and "合规敏感" not in flags:
            flags.append("合规敏感")
        locked = any(flag in LOCK_FLAGS for flag in flags)
        volume = as_int(row.get("search_volume"))
        if row.get("search_volume") not in (None, "") and volume is None:
            score_notes.append("搜索量不是整数，已标无数据")
        competitors = as_int(row.get("competitor_count"))
        if row.get("competitor_count") not in (None, "") and competitors is None:
            score_notes.append("竞品数不是整数，已标无数据")
        ranks = row.get("ranks") if isinstance(row.get("ranks"), dict) else {}
        rank_cells = {}
        for asin in asins:
            pair = ranks.get(asin) if isinstance(ranks.get(asin), dict) else {}
            rank_cells[asin] = {
                "organic": positive_rank(pair.get("organic")),
                "sponsored": positive_rank(pair.get("sponsored")),
            }
        suggested_bid = row.get("suggested_bid")
        bid_missing = suggested_bid is None or str(suggested_bid).strip() == ""
        built.append(
            {
                "keyword": keyword,
                "score": score,
                "score_text": format_cps(score) if score is not None else MISSING,
                "score_label": score_label,
                "relevance": relevance_level(score),
                "search_volume": volume,
                "traffic": traffic_level(volume),
                "competitor_count": competitors,
                "blue_ocean": blue_ocean(competitors),
                "aba": text_or_missing(row.get("aba")),
                "iq": text_or_missing(row.get("iq")),
                "cpr": text_or_missing(row.get("cpr")),
                "suggested_bid_field": text_or_missing(row.get("suggested_bid_field")),
                "suggested_bid": MISSING if bid_missing else suggested_bid,
                "ranks": rank_cells,
                "flags": flags,
                "use": LOCKED_USE if locked else DEFAULT_USE,
                "registration": text_or_missing(row.get("registration_status"))
                if row.get("registration_status") not in (None, "")
                else "已登记",
                "note": "；".join([text for text in score_notes + [str(row.get("note") or "").strip()] if text]),
            }
        )
        extra_notes.extend(score_notes)

    return {
        "cps_source": cps_source,
        "request_kind": request_kind,
        "multi": multi,
        "asins": asins,
        "rows": built,
        "any_score_missing": any_score_missing,
        "notes": list(dict.fromkeys(extra_notes)),
    }


def header_lines(run: dict, table: dict) -> list:
    main_asin = str(run.get("main_asin") or "").strip()
    raw_competitors = run.get("competitor_asins") if isinstance(run.get("competitor_asins"), list) else []
    competitors = []
    for item in raw_competitors:
        text = str(item).strip()
        if text and text != main_asin and text not in competitors:
            competitors.append(text)
    competitor_text = "、".join(competitors) or MISSING
    truncated = run.get("truncated")
    if truncated is True:
        truncation = text_or_missing(run.get("truncation_note"))
        if truncation == MISSING:
            truncation = "结果被截断，见原始 JSON 的 has_more / truncated"
    elif truncated is False:
        truncation = "未截断"
    else:
        truncation = MISSING
    if table["multi"]:
        request_line = f"一次多 ASIN 请求（{table['request_kind']}），不是多次单抓合并。"
    else:
        shown = table["request_kind"] or MISSING
        request_line = (
            f"请求类型是「{shown}」。这不是一次多 ASIN compare，不能把结果写成多 ASIN 相关性。"
        )
    if table["cps_source"] == "official":
        source_line = "得分来源：官方 CPS。官方接口只给竞品组打分，不包括主 ASIN。"
    elif table["cps_source"] == "derived":
        source_line = (
            "得分来源：推导分，不是 H10 官方 CPS。"
            "规则是 S(competitive_avg) × min(1.0, 1.2 × ranking_competitors / total_competitors)。"
            "1.2 只在竞品数=2 和 3 时验证过。"
        )
    else:
        source_line = "得分来源：无数据。没有官方 CPS，也没有按推导规则计算。"
    group_size = len([item for item in competitors if str(item).strip()])
    if table["cps_source"] == "derived" and group_size >= 4:
        group_line = (
            f"竞品列表（不含种子）有 {group_size} 个 ASIN。"
            "组大小为 4 或更大，系数未验证，不得称作官方分数。"
        )
    elif table["cps_source"] == "derived":
        group_line = "推导分的组大小以每行 total_competitors 为准；≥4 的行单独标注系数未验证。"
    else:
        group_line = "本表记录的是本次种子，不是全组均等相关分。"
    own = text_or_missing(run.get("own_asin"))
    if run.get("include_own_asin"):
        own_line = f"本品 ASIN {own} 按用户要求进入了排名列。"
    else:
        own_line = f"本品 ASIN：{own}。默认不进反查列。"
    channel = text_or_missing(run.get("channel"))
    lines = [
        f"站点：{text_or_missing(run.get('marketplace'))}",
        f"主/种子 ASIN：{text_or_missing(run.get('main_asin'))}",
        f"竞品列表：{competitor_text}",
        f"抓取时间：{text_or_missing(run.get('fetched_at'))}",
        f"通道：{channel}",
        request_line,
        source_line,
        "换种子会导致官方 CPS 变化。",
        group_line,
        own_line,
        f"截断：{truncation}",
        f"排名截断口径：{text_or_missing(run.get('rank_cutoff_note'))}",
        "建议出价保留来源字段名，不在本表换算货币。",
    ]
    if channel == NO_LINK:
        lines.append("西柚或同类连接器：无连接。没有登记到的字段保持无数据。")
    if table["any_score_missing"]:
        lines.append("相关性有缺失或整列无数据，不输出已验证的主推/测试清单。行动以观察、待确认为主。")
    else:
        lines.append("根表只登记相关性，不把词自动写成标题或五点。主推/测试以四维技能的实跑结果为准。")
    if table["notes"]:
        lines.append("计算备注：" + "；".join(table["notes"]))
    return lines


def column_headers(asins: list) -> list:
    headers = [
        "关键词",
        "竞品表现得分",
        "得分来源",
        "相关性等级",
        "搜索量",
        "流量等级",
        "竞品数",
        "蓝海度",
        "ABA",
        "IQ",
        "CPR",
        "建议出价字段",
        "建议出价",
    ]
    for asin in asins:
        headers.append(f"{asin} 自然排名")
        headers.append(f"{asin} 广告排名")
    headers.extend(["标记", "建议用途", "登记状态", "备注"])
    return headers


def row_values(row: dict, asins: list) -> list:
    values = [
        row["keyword"],
        row["score_text"],
        row["score_label"],
        row["relevance"],
        MISSING if row["search_volume"] is None else row["search_volume"],
        row["traffic"],
        MISSING if row["competitor_count"] is None else row["competitor_count"],
        row["blue_ocean"],
        row["aba"],
        row["iq"],
        row["cpr"],
        row["suggested_bid_field"],
        row["suggested_bid"],
    ]
    for asin in asins:
        pair = row["ranks"][asin]
        values.append(MISSING if pair["organic"] is None else pair["organic"])
        values.append(MISSING if pair["sponsored"] is None else pair["sponsored"])
    values.append("、".join(row["flags"]) if row["flags"] else "")
    values.extend([row["use"], row["registration"], row["note"]])
    return values


def render_markdown(run: dict, table: dict) -> str:
    lines = ["# 新品前期词库建立", "", "这份说明由本地脚本根据实跑 JSON 生成。", ""]
    for line in header_lines(run, table):
        lines.append(f"- {line}")
    lines.extend(["", "## 根表", ""])
    headers = column_headers(table["asins"])
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join("---" for _ in headers) + " |")
    for row in table["rows"]:
        cells = [str(value).replace("|", "\\|").replace("\n", " ") for value in row_values(row, table["asins"])]
        lines.append("| " + " | ".join(cells) + " |")
    if not table["rows"]:
        lines.append("")
        lines.append("根表没有数据行。")
    lines.extend(
        [
            "",
            "## 交付边界",
            "",
            "- 多 ASIN 原始 JSON、单 ASIN 原始 JSON 由抓取步骤另存，本脚本不生成假原始数据。",
            "- 权重表调用 `Bailing-h10-cerebro-weight-comparison`，四维调用 `skills/productivity/bailing-cerebro-keyword-analysis`。",
            "- 品类级 COSMO 仅当仓库里已经有 `bailing-cosmo-market-analysis` 时调用；没有则在抓取说明里写明未跑。",
            "",
        ]
    )
    return "\n".join(lines)


def render_html(run: dict, table: dict) -> str:
    items = "".join(f"<li>{html.escape(line)}</li>" for line in header_lines(run, table))
    headers = "".join(f"<th>{html.escape(name)}</th>" for name in column_headers(table["asins"]))
    body_rows = []
    for row in table["rows"]:
        cells = "".join(f"<td>{html.escape(str(value))}</td>" for value in row_values(row, table["asins"]))
        body_rows.append(f"<tr>{cells}</tr>")
    body = "".join(body_rows) or "<tr><td>根表没有数据行。</td></tr>"
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>新品前期词库建立</title>
<style>
body {{ font-family: sans-serif; margin: 24px; color: #1f2933; }}
table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
th, td {{ border: 1px solid #d9e2ec; padding: 6px 8px; text-align: left; vertical-align: top; }}
th {{ background: #f0f4f8; }}
</style>
</head>
<body>
<h1>新品前期词库建立</h1>
<p>这份说明由本地脚本根据实跑 JSON 生成。</p>
<ul>{items}</ul>
<h2>根表</h2>
<table>
<thead><tr>{headers}</tr></thead>
<tbody>{body}</tbody>
</table>
</body>
</html>
"""


def write_xlsx(path: Path, run: dict, table: dict) -> None:
    import openpyxl

    book = openpyxl.Workbook()
    note = book.active
    note.title = "说明"
    note["A1"] = "新品前期词库建立"
    for index, line in enumerate(header_lines(run, table), start=3):
        note.cell(row=index, column=1, value=line)
    note.column_dimensions["A"].width = 88

    sheet = book.create_sheet("根表")
    headers = column_headers(table["asins"])
    sheet.append(headers)
    for row in table["rows"]:
        sheet.append(row_values(row, table["asins"]))
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    book.save(path)


def render(run: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    table = build_table(run)
    markdown_path = out_dir / "lexicon-note.md"
    html_path = out_dir / "lexicon-note.html"
    xlsx_path = out_dir / "lexicon-root.xlsx"
    markdown_path.write_text(render_markdown(run, table), encoding="utf-8")
    html_path.write_text(render_html(run, table), encoding="utf-8")
    write_xlsx(xlsx_path, run, table)
    return {"markdown": markdown_path, "html": html_path, "xlsx": xlsx_path}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="从实跑 JSON 生成本地词库根表和说明")
    parser.add_argument("--input", required=True, help="实跑 JSON 路径")
    parser.add_argument("--out-dir", required=True, help="输出目录")
    args = parser.parse_args(argv)
    try:
        run = load_run(Path(args.input))
        paths = render(run, Path(args.out_dir))
    except ImportError as exc:
        print(f"写 xlsx 需要 openpyxl：{exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"根表 JSON 无法读取：{exc}", file=sys.stderr)
        return 2
    print(paths["markdown"])
    print(paths["html"])
    print(paths["xlsx"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
