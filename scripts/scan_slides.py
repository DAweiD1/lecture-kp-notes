#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""课件扫描：把 PDF 课件拆成「逐页文字 + 逐页位图」，供写知识点总结时对照。

用法：
    python3 scan_slides.py 课件.pdf --out .build/scan
    python3 scan_slides.py 课件.pdf --out .build/scan --dpi 160 --pages 12-30

产物：
    <out>/source-text.md   逐页可提取文字（公式常被打散，只作线索，不要照抄）
    <out>/p01.png …        逐页位图（公式是图片时靠它看原文）
    <out>/manifest.json    页数、每页字数、图片路径

为什么还要位图：PPT 导出的公式多数是图片或矢量对象，文字层只有半截；写公式必须看位图。
"""
import argparse
import json
import pathlib
import sys


def parse_pages(spec, n):
    if not spec:
        return list(range(1, n + 1))
    out = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return [p for p in out if 1 <= p <= n]


def main():
    ap = argparse.ArgumentParser(description="课件 PDF → 逐页文字 + 位图")
    ap.add_argument("pdf")
    ap.add_argument("--out", default=".build/scan")
    ap.add_argument("--dpi", type=int, default=150, help="位图分辨率（默认 150）")
    ap.add_argument("--pages", help="只处理部分页，如 12-30 或 3,7,9")
    args = ap.parse_args()

    try:
        import fitz
    except ImportError:
        raise SystemExit("需要 PyMuPDF：python3 -m pip install pymupdf")

    pdf = pathlib.Path(args.pdf).expanduser().resolve()
    out = pathlib.Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(pdf)
    wanted = parse_pages(args.pages, len(doc))
    text_md, manifest = ["# %s 逐页文字" % pdf.name, ""], {"pdf": str(pdf), "pages": []}

    for i, page in enumerate(doc, start=1):
        if i not in wanted:
            continue
        txt = page.get_text().strip()
        text_md.append(f"---\n\n## 第 {i} 页（文字 {len(txt)} 字）\n\n{txt}\n")
        pix = page.get_pixmap(dpi=args.dpi)
        img = out / f"p{i:02d}.png"
        pix.save(img)
        manifest["pages"].append({"n": i, "chars": len(txt), "image": img.name,
                                  "w": pix.width, "h": pix.height})

    (out / "source-text.md").write_text("\n".join(text_md), encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    print(f"· 课件    {pdf}（{len(doc)} 页，扫描 {len(wanted)} 页）")
    print(f"· 文字    {out / 'source-text.md'}")
    print(f"· 位图    {out}/p01.png …（{args.dpi} dpi）")
    return 0


if __name__ == "__main__":
    sys.exit(main())