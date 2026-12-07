# -*- coding: utf-8 -*-
"""PDF 内容纵向范围测量（用系统 python3，依赖 PyMuPDF）。

输出：height_cm,pages
height_cm = 页面最下方内容（文字或图形）的 y 坐标 / 72 * 2.54
"""
import sys

import fitz


def main(path):
    doc = fitz.open(path)
    max_y = 0.0
    for page in doc:
        for block in page.get_text("blocks"):
            x0, y0, x1, y1 = block[:4]
            max_y = max(max_y, y1)
        for dr in page.get_drawings():
            r = dr["rect"]
            max_y = max(max_y, r.y1)
    h_cm = max_y / 72.0 * 2.54
    print("%.3f,%d" % (h_cm, doc.page_count))


if __name__ == "__main__":
    main(sys.argv[1])
