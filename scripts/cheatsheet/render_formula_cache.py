# -*- coding: utf-8 -*-
"""预先把 parts 里所有公式渲染成 PNG 缓存（用系统 python3：它有 playwright）。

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
from formulaimg import FormulaImages  # noqa: E402

CACHE = os.path.join(ROOT, ".cache_formulas")
FONT_PT = 6.5
SCALE = 6


def load_part(path):
    spec = importlib.util.spec_from_file_location("p_cache", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def collect():
    pairs = []
    for path in sorted(glob.glob(os.path.join(ROOT, "parts", "L*.py"))):
        mod = load_part(path)
        for it in mod.ITEMS:
            if it[0] == "F":
                pair = (it[1], it[2])
                if pair not in pairs:
                    pairs.append(pair)
    return pairs


def main():
    pairs = collect()
    print("formulas:", len(pairs))
    os.makedirs(CACHE, exist_ok=True)
    fi = FormulaImages(CACHE, font_pt=FONT_PT, scale=SCALE)
    try:
        for i, (label, t) in enumerate(pairs):
            fi.get(t, label)
            if (i + 1) % 20 == 0:
                print("  %d/%d" % (i + 1, len(pairs)))
        meta = {"%s\x00%s" % (label, t): fi.get(t, label) for label, t in pairs}
        with open(os.path.join(CACHE, "meta.json"), "w") as f:
            json.dump(meta, f, ensure_ascii=False, indent=0)
        print("cached:", len(meta), "->", CACHE)
    finally:
        fi.close()


if __name__ == "__main__":
    main()
