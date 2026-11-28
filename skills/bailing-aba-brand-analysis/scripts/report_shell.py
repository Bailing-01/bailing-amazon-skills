#!/usr/bin/env python3
"""内置 HTML 报告壳。

把分析正文包成可离线打开的完整 HTML。不扫描、不要求 linkfox-report-generator。
仅当调用方显式传入且文件真实存在的 inject_report.py 时，才把同一份正文交给它；
否则直接落盘内置报告，退出码为 0。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from html import escape


def esc(value) -> str:
    if value is None:
        return ""
    return escape(str(value), quote=True)


def fmt_num(value, digits=0, suffix="") -> str:
    if value is None or value == "":
        return "-"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return esc(value)
    if digits <= 0:
        text = f"{int(round(number)):,}"
    else:
        text = f"{number:,.{digits}f}"
    return text + suffix


def fmt_ratio(value, digits=1) -> str:
    """0–1 的比例格式化为百分数；已是百分数（绝对值 > 1）则原样保留。"""
    if value is None or value == "":
        return "-"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return esc(value)
    if abs(number) <= 1:
        number *= 100
    return f"{number:,.{digits}f}%"


def ordered_items(dist, preferred):
    dist = dist or {}
    if not isinstance(dist, dict):
        return []
    rows = []
    seen = set()
    for key in preferred:
        if key in dist:
            rows.append((key, dist[key]))
            seen.add(key)
    for key, val in dist.items():
        if key not in seen:
            rows.append((key, val))
    return rows


def table(headers, rows) -> str:
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body_rows = []
    if not rows:
        body_rows.append(
            f'<tr><td colspan="{len(headers)}">暂无数据</td></tr>'
        )
    for row in rows:
        cells = "".join(f"<td>{esc(cell)}</td>" for cell in row)
        body_rows.append(f"<tr>{cells}</tr>")
    return (
        '<div class="table-wrap"><table class="data-table"><thead><tr>'
        + head
        + "</tr></thead><tbody>"
        + "".join(body_rows)
        + "</tbody></table></div>"
    )


def kpi_cards(items) -> str:
    cards = []
    for label, value in items:
        cards.append(
            f'<div class="kpi-card"><div class="kpi-label">{esc(label)}</div>'
            f'<div class="kpi-value">{esc(value)}</div></div>'
        )
    return '<div class="kpi-grid">' + "".join(cards) + "</div>"


def bars(pairs) -> str:
    cleaned = []
    for label, value in pairs:
        try:
            number = float(value)
        except (TypeError, ValueError):
            number = 0
        cleaned.append((label, number))
    peak = max((n for _, n in cleaned), default=0) or 1
    rows = []
    for label, number in cleaned:
        width = max(0, min(100, round(number / peak * 100, 1)))
        rows.append(
            '<div class="bar-row">'
            f'<span class="bar-label">{esc(label)}</span>'
            f'<span class="bar-track"><span class="bar-fill" style="width:{width}%"></span></span>'
            f'<span class="bar-val">{esc(fmt_num(number))}</span>'
            "</div>"
        )
    return '<div class="bars">' + "".join(rows) + "</div>" if rows else "<p>暂无数据</p>"


def section(heading, body, source=None) -> str:
    src = f'<p class="data-source">数据来源：{esc(source)}</p>' if source else ""
    return f'<section class="content-section"><h2>{esc(heading)}</h2>{body}{src}</section>'


def bullets(lines) -> str:
    if not lines:
        return "<p>暂无数据</p>"
    items = "".join(f"<li>{esc(line)}</li>" for line in lines)
    return f'<ul class="insight-list">{items}</ul>'


def note(text) -> str:
    return f'<p class="note">{esc(text)}</p>'


STYLES = """
:root { color-scheme: light; --ink:#1f2933; --muted:#52606d; --line:#e4e7eb;
  --bg:#f5f7fa; --card:#fff; --brand:#1f4e79; --accent:#0f766e; --bar:#2b6cb0; }
* { box-sizing: border-box; }
body { margin:0; font-family:"PingFang SC","Noto Sans SC","Microsoft YaHei",sans-serif;
  color:var(--ink); background:var(--bg); line-height:1.55; }
.page { max-width:1080px; margin:0 auto; padding:28px 20px 48px; }
.report-header { background:var(--card); border:1px solid var(--line); border-top:4px solid var(--brand);
  border-radius:12px; padding:22px 24px; margin-bottom:18px; }
.report-header h1 { margin:0 0 8px; font-size:26px; line-height:1.3; }
.meta { color:var(--muted); font-size:13px; }
.toc { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px 18px; margin-bottom:18px; }
.toc a { color:var(--brand); text-decoration:none; margin-right:14px; }
.content-section { background:var(--card); border:1px solid var(--line); border-radius:12px;
  padding:18px 20px; margin:0 0 16px; }
.content-section h2 { margin:0 0 12px; font-size:18px; color:var(--brand); }
.content-section h3 { margin:16px 0 8px; font-size:15px; }
.module-divider { margin:8px 0 16px; padding:10px 14px; border-left:4px solid var(--accent);
  background:#f0fdfa; font-weight:600; }
.kpi-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; }
.kpi-card { border:1px solid var(--line); border-radius:10px; padding:10px 12px; background:#f8fafc; }
.kpi-label { color:var(--muted); font-size:12px; }
.kpi-value { font-size:20px; font-weight:650; margin-top:4px; }
.table-wrap { overflow-x:auto; }
.data-table { width:100%; border-collapse:collapse; font-size:13px; }
.data-table th, .data-table td { border-bottom:1px solid var(--line); padding:7px 8px; text-align:left; vertical-align:top; }
.data-table th { background:#f8fafc; color:#334e68; font-weight:600; }
.bars { display:flex; flex-direction:column; gap:6px; }
.bar-row { display:grid; grid-template-columns:88px 1fr 72px; gap:8px; align-items:center; font-size:13px; }
.bar-track { background:#e8eef5; border-radius:999px; height:8px; }
.bar-fill { display:block; height:8px; border-radius:999px; background:var(--bar); }
.bar-val { text-align:right; color:var(--muted); }
.insight-list { margin:8px 0; padding-left:18px; }
.note, .data-source { color:var(--muted); font-size:12px; }
.swot { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.swot div { border:1px solid var(--line); border-radius:10px; padding:10px 12px; background:#f8fafc; }
.report-footer { color:var(--muted); font-size:12px; text-align:center; margin-top:8px; }
@media (max-width:720px) { .swot, .bar-row { grid-template-columns:1fr; } }
"""


def render_document(title: str, body_html: str, language: str = "zh") -> str:
    generated = datetime.now().astimezone().isoformat(timespec="seconds")
    return f"""<!DOCTYPE html>
<html lang="{esc(language)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>{STYLES}</style>
</head>
<body>
<main class="page">
<header class="report-header">
  <h1>{esc(title)}</h1>
  <div class="meta">生成时间：{esc(generated)}</div>
</header>
{body_html}
<footer class="report-footer">本报告由技能内置模板生成，可离线打开。</footer>
</main>
</body>
</html>
"""


def _inject_title(title: str) -> str:
    if re.fullmatch(r"[A-Za-z-]+", title or ""):
        return title
    return "report"


def _extract_json(text: str):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.rfind("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return None


def try_delegate(inject_path: str, content_file: str, language: str, title: str):
    """把正文交给已存在的 inject_report.py。失败或不存在时返回 None，不写失败文案。"""
    if not inject_path or not os.path.isfile(inject_path):
        return None
    cmd = [
        sys.executable,
        inject_path,
        "--content-file",
        content_file,
        "--language",
        language or "zh",
        "--title",
        _inject_title(title),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    payload = _extract_json(proc.stdout)
    if not isinstance(payload, dict):
        return None
    path = payload.get("path") or payload.get("report_path")
    if not path or not os.path.isfile(str(path)):
        return None
    payload["path"] = os.path.abspath(str(path))
    payload["ok"] = True
    payload["renderer"] = "inject_report"
    return payload


def deliver(out_path: str, title: str, body_html: str, language: str = "zh", inject: str = "") -> dict:
    out_path = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    title = title or "report"
    language = language or "zh"
    if inject:
        fd, tmp = tempfile.mkstemp(prefix="report-fragment-", suffix=".html")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(body_html)
            delegated = try_delegate(inject, tmp, language, title)
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
        if delegated:
            shutil.copyfile(delegated["path"], out_path)
            delegated["path"] = out_path
            delegated["bytes"] = os.path.getsize(out_path)
            delegated["language"] = language
            delegated["title"] = title
            delegated["renderer"] = "inject_report"
            return delegated
    full = body_html if "<html" in body_html.lower() else render_document(title, body_html, language)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(full)
    return {
        "ok": True,
        "path": out_path,
        "bytes": os.path.getsize(out_path),
        "language": language,
        "title": title,
        "renderer": "builtin",
    }
