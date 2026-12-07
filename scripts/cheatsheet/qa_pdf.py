# -*- coding: utf-8 -*-
"""成品 PDF 质检（系统 python3 + PyMuPDF）：

1) 页数（目标 2）；
2) 每页内容的纵向范围（判断第 2 页填充率、有没有空白栏）；
3) 横向溢栏：任何文字/公式超出所在栏的右边界（按 A4 横向 3 栏几何计算）。

用法： python3 scripts/qa_pdf.py "out/FINA5360 cheating sheet v1.0.pdf"
"""
import sys

import fitz

# A4 横向：842 x 595 pt；边距 0.5 cm；3 栏；栏距 150 twips
PAGE_W, PAGE_H = 841.89, 595.30
MARGIN = 0.5 / 2.54 * 72.0            # 14.17 pt
GAP = 150.0 / 20.0                    # 150 twips = 7.5 pt
COL_W = (PAGE_W - 2 * MARGIN - 2 * GAP) / 3.0
COLS = [(MARGIN + i * (COL_W + GAP), MARGIN + i * (COL_W + GAP) + COL_W) for i in range(3)]
TOL = 1.5   # pt


def spans(page):
    out = []
    d = page.get_text("dict")
    for b in d["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if s["text"].strip():
                    out.append(s)
    return out


def main(path):
    doc = fitz.open(path)
    print("pages:", doc.page_count)
    problems = 0
    for pno, page in enumerate(doc):
        sp = spans(page)
        ymax = max((s["bbox"][3] for s in sp), default=0.0)
        fill = ymax / PAGE_H * 100
        # 每栏内容高度
        colinfo = []
        for i, (x0, x1) in enumerate(COLS):
            ys = [s["bbox"][3] for s in sp
                  if s["bbox"][0] >= x0 - 2 and s["bbox"][2] <= x1 + 2]
            colinfo.append(max(ys, default=0.0) / PAGE_H * 100)
        print("page %d: content bottom %.1f%% of page | col bottoms %s"
              % (pno + 1, fill, " / ".join("%.0f%%" % c for c in colinfo)))
        # 坏字形检查：LibreOffice 公式解析失败会画成红色 ¿
        for s2 in sp:
            if "¿" in s2["text"]:
                print("  [BADGLYPH] p%d y=%.0f %r" % (pno + 1, s2["bbox"][1], s2["text"][:40]))
                problems += 1
        # 图片（公式）溢栏检查：图片不在 text spans 里，要单独看
        for im in page.get_image_info():
            x0, y0, x1, y1 = im["bbox"]
            for i, (cx0, cx1) in enumerate(COLS):
                if x1 > cx1 + TOL and x0 < cx1:
                    print("  [IMG OVERFLOW] p%d col%d y=%.0f over=%.1fpt" %
                          (pno + 1, i + 1, y0, x1 - cx1))
                    problems += 1
                    break
        # 溢栏检查
        for s in sp:
            x0, y0, x1, y1 = s["bbox"]
            for i, (cx0, cx1) in enumerate(COLS):
                # 只关心「明显跨过栏右边界」的 span
                if x1 > cx1 + TOL and x0 < cx1:  # 从本栏出发向右溢出
                    over = x1 - cx1
                    print("  [OVERFLOW] p%d col%d y=%.0f over=%.1fpt %r"
                          % (pno + 1, i + 1, y0, over, s["text"][:40]))
                    problems += 1
                    break
    print("overflow problems:", problems)
    return problems


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1]) else 0)
