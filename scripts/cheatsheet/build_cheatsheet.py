# -*- coding: utf-8 -*-
"""A4 双面 cheat sheet 构建器（通用版）。

前置：把 from_formula_sheets.py 生成的 parts/L*.py 放在 <课程目录>/parts/ 下，
公式图片缓存放 <课程目录>/.cache_formulas/（先跑 render_formula_cache.py）。

用法：
  python3 scripts/cheatsheet/build_cheatsheet.py            # 自动拼 parts/L*.py → ../cheat_sheet_A4.docx
  python3 scripts/cheatsheet/build_cheatsheet.py --only L01,L03
  python3 scripts/cheatsheet/build_cheatsheet.py --out ../x.docx --title "..." --subject "..."
"""
import argparse
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from sheetbase import Sheet  # noqa: E402
from formulaimg import FormulaCache  # noqa: E402

FORMULA_PT = 6.5     # 公式图片字号（pt）

def discover_parts():
    """自动发现 parts/L*.py（按编号排序）；没有就用空列表并报错。"""
    import glob
    names = [os.path.splitext(os.path.basename(p))[0]
             for p in glob.glob(os.path.join(ROOT, "parts", "L*.py"))]
    return sorted(names)


def load_part(name):
    path = os.path.join(ROOT, "parts", name + ".py")
    spec = importlib.util.spec_from_file_location("part_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def render_items(s, items):
    for it in items:
        kind = it[0]
        if kind == "H":
            s.subhead(it[1])
        elif kind == "F":
            label, tex = it[1], it[2]
            note = it[3] if len(it) > 3 else None
            sym = it[4] if len(it) > 4 else None
            s.fml(tex, note=note, label=label, sym=sym)
        elif kind == "L":
            s.line([(it[1] + "：", "b"), (it[2], "")])
        elif kind == "T":
            s.line(it[1])
        elif kind == "TN":          # 无项目符的一行（用于与公式平级的流程注记）
            s.line(it[1], bullet="")
        elif kind == "K":
            s.trap(it[1])
        elif kind == "S":
            s.small(it[1])
        elif kind == "TB":
            rows = it[1]
            widths = it[2] if len(it) > 2 else None
            s.table(rows, widths)
        else:
            raise ValueError("未知条目类型 %r" % (kind,))


def build(out_path, only=None, images=True, title=None, subject=None, show_ch=True, footer=True):
    fi = None
    if images:
        fi = FormulaCache(os.path.join(ROOT, ".cache_formulas"))
        if not fi.meta:
            print("[warn] 公式图片缓存为空（先跑 scripts/render_formula_cache.py），回落 OMML")
            fi = None
    s = Sheet(formula_images=fi)
    names = only if only else discover_parts()
    if not names:
        raise SystemExit("parts/ 下没有 L*.py：先运行 from_formula_sheets.py --write")
    for name in names:
        part = load_part(name)
        s.head(name, part.TITLE, getattr(part, "CH", None) if show_ch else None)
        render_items(s, part.ITEMS)

    if footer:
        s.line([("套路：", "b"),
                ("定价=现金流×逐期 $Z$｜FRA/远期/互换=折现因子之比｜久期/凸性=现值权重×时间（²）｜"
                 "对冲=令净美元久期=0（再消凸性联立 2×2）｜期权=payoff/保险/collar/put-call parity｜树=两状态 $p^*$ 回推。", "")])
        s.line([("检查：", "b"),
                ("年化还是每期、净价还是全价、空头有没有取负、单位是 % / bp / 百万。", "")])

    cp = s.doc.core_properties
    cp.title = title or "Final Cheat Sheet"
    cp.subject = subject or "one A4 double-sided cheat sheet"
    cp.author = "lecture-kp-notes"
    cp.comments = "由 scripts/cheatsheet/build_cheatsheet.py 生成；内容源 parts/L*.py（〔不考〕公式已删）"

    s.save(out_path)
    if fi is not None:
        print("formula images:", len(fi.meta), "张 ->", fi.cache_dir)
    print("saved", out_path)
    return out_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--out", default=os.path.join(ROOT, "cheat_sheet_A4.docx"))
    ap.add_argument("--title", default=None, help="docx 标题（默认 Final Cheat Sheet）")
    ap.add_argument("--subject", default=None, help="docx subject（默认 one A4 double-sided cheat sheet）")
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--no-ch", action="store_true", help="章标题后面不印「Ch 2」这类编号")
    ap.add_argument("--no-footer", action="store_true", help="末尾不印「套路/检查」两行")
    a = ap.parse_args()
    only = a.only.split(",") if a.only else None
    build(a.out, only, images=not a.no_images, title=a.title, subject=a.subject,
          show_ch=not a.no_ch, footer=not a.no_footer)
