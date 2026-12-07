# -*- coding: utf-8 -*-
"""测量单个 part 在「一栏宽」版面下占用的高度（cm）。

原理：用与成品完全相同的栏宽（9.36 cm）、字体、行距排一页 60 cm 高的单栏页面，
转 PDF 后取最下方文字/公式的 y 坐标。结果直接对应成品里「占多少栏」：
    占栏比例 = 高度 / 19.9 cm

用法：
  python3 scripts/measure_part.py parts/L03.py
  python3 scripts/measure_part.py parts/L03.py parts/L04.py
"""
import os
import subprocess
import sys
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from sheetbase import Sheet  # noqa: E402

COL_W = 9.36          # A4 横向、0.5 cm 边距、3 栏、150 twips 栏距
COL_H = 19.9          # 栏高
PAGE_H = 60.0
BUILDER_PY = sys.executable


def load_part(path):
    spec = importlib.util.spec_from_file_location("part_meas", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def render_items(s, items):
    for it in items:
        kind = it[0]
        if kind == "H":
            s.subhead(it[1])
        elif kind == "F":
            note = it[3] if len(it) > 3 else None
            s.fml(it[2], note=note, label=it[1])
        elif kind == "T":
            s.line(it[1])
        elif kind == "K":
            s.trap(it[1])
        elif kind == "S":
            s.small(it[1])
        elif kind == "TB":
            s.table(it[1], it[2] if len(it) > 2 else None)
        else:
            raise ValueError(kind)


def measure(part_path):
    mod = load_part(part_path)
    s = Sheet(width_cm=COL_W, height_cm=PAGE_H, columns=1,
              margin_lr=0.0, margin_tb=0.25)
    render_items(s, mod.ITEMS)
    outdir = os.path.join(ROOT, "parts", "_measure")
    os.makedirs(outdir, exist_ok=True)
    name = os.path.splitext(os.path.basename(part_path))[0]
    docx = os.path.join(outdir, name + ".docx")
    s.save(docx)
    profile = "file:///tmp/lo_meas_profile_%d" % os.getpid()
    soffice = os.environ.get("SOFFICE") or "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    subprocess.run([soffice,
                    "-env:UserInstallation=" + profile,
                    "--headless", "--convert-to", "pdf",
                    "--outdir", outdir, docx],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pdf = os.path.join(outdir, name + ".pdf")
    r = subprocess.run([sys.executable, os.path.join(HERE, "_pdf_extent.py"), pdf],
                       capture_output=True, text=True, check=True)
    height_cm, npages = [float(x) for x in r.stdout.strip().split(",")]
    return height_cm, npages, docx


def main(paths):
    print("%-22s %8s %8s %10s" % ("part", "height", "cols", "target ok"))
    bad = 0
    for p in paths:
        h, npages, _ = measure(p)
        frac = h / COL_H
        flag = "!" if (npages > 1 or h > COL_H) else "ok"
        if flag == "!":
            bad += 1
        print("%-22s %7.2fcm %7.2f %9s" % (os.path.basename(p), h, frac, flag))
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
