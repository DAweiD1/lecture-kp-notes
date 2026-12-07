#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从「知识点汇总」源文件抽出公式表（公式 + 一句说明 + 式中符号含义）。

用法：
    python3 formula_sheet.py "知识点总结/L03_利率风险管理基础.md" [--out-dir 公式表] [--no-build]

产物（默认写在源文件同级的 公式表/ 目录）：
    <out-dir>/L03_利率风险管理基础_公式表.md     紧凑样式（density: formulas）
    <out-dir>/out/<课程号>_L03_…_公式表.pdf      直接可拼 cheat sheet 的 PDF

抽取规则：只取「有编号、有说明」的公式；公式后面紧跟的「符号 / 记号 / 变量」表自动压成
`式中：符号 含义；符号 含义` 一行。原章节文件不需要改，公式编号沿用原文档的 (章.序)。
"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import mdrender  # noqa: E402

SYM_HEADS = {"符号", "记号", "变量", "symbol", "notation"}


def extract_entries(blocks):
    """按文档顺序抽出 (节标题, 公式块, 符号表行)。"""
    entries, section = [], None
    for i, b in enumerate(blocks):
        if b["k"] == "h2":
            section = b["text"]
        elif b["k"] == "eq" and b.get("cap"):
            legends = []
            if i + 1 < len(blocks) and blocks[i + 1]["k"] == "table":
                rows = blocks[i + 1]["rows"]
                if rows and rows[0] and rows[0][0].strip().lower() in SYM_HEADS:
                    for row in rows[1:]:
                        cells = [c for c in row if c and c.strip()]
                        if len(cells) >= 2:
                            legends.append((cells[0], "，".join(cells[1:])))
            entries.append({"section": section, "eq": b, "legends": legends})
    return entries


def build_markdown(meta, entries, extra_legends=None):
    header = [
        "---",
        f"course: {meta.get('course', '')}",
        f"course_zh: {meta.get('course_zh', '')}",
        f"lecture: {meta.get('lecture', '')}",
        f"title: {meta.get('title', '').strip() or '公式表'}",
        "title_en: Formula Sheet",
        f"date: {meta.get('date', '')}",
        "density: formulas",
        "doc_tag: 公式表",
        "---",
        "",
    ]
    body, current = [], None
    for e in entries:
        if e["section"] and e["section"] != current:
            current = e["section"]
            body.append(f"## {current}\n")
        eq = e["eq"]
        eid = f" {{#eq:{eq['id']}}}" if eq.get("id") else ""
        body.append(f"$$ {eq['tex']} $$ {eid} {eq['cap']}\n" if eid else
                    f"$$ {eq['tex']} $$ {eq['cap']}\n")
        legs = e["legends"]
        if not legs and extra_legends:
            fallback = extra_legends.get(f"{meta.get('lecture', '')}:{eq['no']}")
            if fallback:
                legs = [(fallback, "")]          # 已写成整句
        if legs:
            if legs[0][1] == "":
                body.append("式中：" + legs[0][0] + "\n")
            else:
                body.append("式中：" + "；".join(f"{s} {m}" for s, m in legs) + "\n")
    return "\n".join(header + body)


def main():
    ap = argparse.ArgumentParser(description="从知识点汇总生成公式表")
    ap.add_argument("src")
    ap.add_argument("--out-dir", default=None, help="默认：源文件同级 公式表/")
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--legends", default=None, help="补充式中说明的 JSON（键：lecture:eqNo）")
    ap.add_argument("--keep-status", default=None, metavar="旧公式表.md",
                    help="从旧公式表按 {#eq:id} 继承考点状态标记（〔必考〕/〔不考〕等）")
    args = ap.parse_args()

    src = pathlib.Path(args.src).expanduser().resolve()
    text = src.read_text(encoding="utf-8")
    meta, body = mdrender.split_frontmatter(text)
    blocks = mdrender.parse_blocks(body.split("\n"))
    mdrender.assign_numbers(blocks, meta.get("lecture", "").strip())   # 先编号，供补充说明按编号匹配
    entries = extract_entries(blocks)
    if args.keep_status:
        ref = pathlib.Path(args.keep_status).expanduser().resolve()
        smap = mdrender.status_map(ref.read_text(encoding="utf-8"))
        kept = 0
        for e in entries:
            mk = smap.get(e["eq"].get("id") or "")
            if mk and not e["eq"]["cap"].startswith(mk):
                e["eq"]["cap"] = mk + e["eq"]["cap"]
                kept += 1
        print("· 继承考点标记 %d 条（源：%s）" % (kept, ref.name))
    if not entries:
        raise SystemExit(f"没有抽到公式（源文件里需要有说明的编号公式）：{src}")

    out_dir = pathlib.Path(args.out_dir).expanduser().resolve() if args.out_dir else src.parent / "公式表"
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = re.sub(r"^L(\d+)_", lambda m: f"L{int(m.group(1)):02d}_", src.stem)
    md_path = out_dir / f"{stem}.md"
    extra = None
    if args.legends:
        import json
        extra = json.loads(pathlib.Path(args.legends).read_text(encoding="utf-8"))
    md_path.write_text(build_markdown(meta, entries, extra), encoding="utf-8")

    course = re.sub(r"[^0-9A-Za-z]+", "", meta.get("course", "")) or "COURSE"
    pdf_name = f"{course}_{stem}_公式表.pdf"
    print(f"· 抽到 {len(entries)} 条公式 → {md_path}")

    if not args.no_build:
        import build_notes
        raise SystemExit(build_notes.build(str(md_path), str(out_dir / "out" / pdf_name)))
    return 0


if __name__ == "__main__":
    sys.exit(main())