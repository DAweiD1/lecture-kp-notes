# -*- coding: utf-8 -*-
"""预先把 parts 里所有公式渲染成 PNG 缓存（用系统 python3：它有 playwright）。

版式 v2.5：框里只放公式，标题由 docx 正文行承担 —— 缓存按 tex 键，
不再按 (label, tex) 组合。

用法（构建前自动跑）：
  python3 scripts/render_formula_cache.py
产物：.cache_formulas/meta.json + *.png
"""
import glob
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from formulaimg import FormulaImages, MAX_CM  # noqa: E402

CACHE = os.path.join(ROOT, ".cache_formulas")
FONT_PT = 6.5
SCALE = 6


def load_part(path):
    spec = importlib.util.spec_from_file_location("p_cache", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def collect():
    texes = []
    for path in sorted(glob.glob(os.path.join(ROOT, "parts", "L*.py"))):
        mod = load_part(path)
        for it in mod.ITEMS:
            if it[0] == "F":
                t = it[2]
                if t not in texes:
                    texes.append(t)
    return texes


def main():
    texes = collect()
    print("formulas:", len(texes))
    os.makedirs(CACHE, exist_ok=True)
    fi = FormulaImages(CACHE, font_pt=FONT_PT, scale=SCALE)
    try:
        widest = []
        for i, t in enumerate(texes):
            info = fi.get(t)
            widest.append((info["w_cm"], t))
            if (i + 1) % 20 == 0:
                print("  %d/%d" % (i + 1, len(texes)))
        meta = {t: fi.get(t) for t in texes}
        with open(os.path.join(CACHE, "meta.json"), "w") as f:
            json.dump(meta, f, ensure_ascii=False, indent=0)
        widest.sort(reverse=True)
        over = [w for w in widest if w[0] > MAX_CM]
        print("cached:", len(meta), "->", CACHE)
        print("widest: %.2f cm (limit %.2f)" % (widest[0][0], MAX_CM))
        for w, t in over:
            print("  [TOO WIDE %.2fcm] %r" % (w, t[:60]))
    finally:
        fi.close()


if __name__ == "__main__":
    main()