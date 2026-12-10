# -*- coding: utf-8 -*-
"""校验一个 part 文件：结构、公式能否渲染、行内公式能否转文字上下标。

用法： python3 scripts/validate_part.py parts/L07.py
退出码 0 = 全部通过。
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from mathrender import make_math  # noqa: E402
from inline_scripts import to_segments  # noqa: E402
from sheetbase import Sheet  # noqa: E402

MAX_LABEL = 44   # 「English（中文）」一行放得下的上限（9.36 cm / 6.5 pt），超了会折行
MAX_NOTE = 16


def _check_inline(s, where, errs):
    for i, seg in enumerate(s.split("$")):
        if i % 2 == 1:
            tex = Sheet._brace_scripts(seg.strip())
            if "\\frac" in tex:
                errs.append("%s: 行内公式不要用 \\frac (%s)" % (where, seg[:30]))
            try:
                to_segments(tex)
            except Exception as e:  # pragma: no cover
                errs.append("%s: 行内公式转换失败 %r (%s)" % (where, seg[:30], e))


def check(path):
    spec = importlib.util.spec_from_file_location("part_chk", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    errs, warns = [], []
    for attr in ("TITLE", "CH", "ITEMS"):
        if not hasattr(mod, attr):
            errs.append("缺少 %s" % attr)
    if errs:
        return errs, warns, 0
    items = mod.ITEMS
    nf = nt = nk = nh = 0
    for idx, it in enumerate(items):
        kind = it[0]
        where = "ITEMS[%d] %s" % (idx, kind)
        if kind == "H":
            nh += 1
            _check_inline(it[1], where, errs)
        elif kind == "F":
            nf += 1
            label, tex = it[1], it[2]
            if len(label) > MAX_LABEL:
                warns.append("%s: label 过长 %r" % (where, label))
            try:
                make_math(tex, size_pt=12.0)
            except Exception as e:
                errs.append("%s: 公式渲染失败 %r (%s)" % (where, tex[:50], e))
            if "aligned" in tex:
                errs.append("%s: 用 array/cases 代替 aligned（aligned 会报错）" % where)
            if "\\text{" in tex and any("\u4e00" <= c <= "\u9fff" for c in tex):
                errs.append("%s: 公式里不要写中文 \\text" % where)
            if len(it) > 3 and it[3]:
                if len(it[3]) > MAX_NOTE:
                    warns.append("%s: note 过长 %r" % (where, it[3]))
                _check_inline(it[3], where + " note", errs)
        elif kind in ("T", "K"):
            nf += 0
            nt += 1 if kind == "T" else 0
            nk += 1 if kind == "K" else 0
            _check_inline(it[1], where, errs)
        elif kind == "TB":
            for r in it[1]:
                for cell in r:
                    _check_inline(str(cell), where + " table", errs)
        else:
            errs.append("%s: 未知类型 %r" % (where, kind))
    print("=" * 60)
    print("%s | %s %s" % (os.path.basename(path), mod.CH, mod.TITLE))
    print("条目: %d (F=%d H=%d T=%d K=%d)" % (len(items), nf, nh, nt, nk))
    for w in warns:
        print("  [warn]", w)
    for e in errs:
        print("  [ERROR]", e)
    print("结果:", "OK" if not errs else "FAIL")
    return errs, warns, len(items)


if __name__ == "__main__":
    bad = 0
    for p in sys.argv[1:]:
        errs, _, _ = check(p)
        bad += len(errs)
    sys.exit(1 if bad else 0)
