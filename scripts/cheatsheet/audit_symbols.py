# -*- coding: utf-8 -*-
"""符号覆盖审计：找出「公式里出现、式中却没解释」的符号。

用法： python3 scripts/audit_symbols.py [parts/L03.py ...]

做法：把公式 LaTeX 里的字母记号（含下标，如 D_{A}、P_{c}）抽出来，
与「式中」正文里出现过的记号比对；t/T/e/i/j/k/n/a/m/l 这类通用时点与期数默认不报
（由 cheat sheet 末尾那行「通用记号」统一交代）。
"""
import glob
import importlib.util
import os
import re
import sys

GREEK = {"Delta": "Δ", "lambda": "λ", "sigma": "σ", "mu": "μ", "Pi": "Π", "Sigma": "Σ"}
SKIP = {"i", "j", "k", "n", "a", "m", "l", "t", "T", "e"}


def strip_tex(tex):
    t = re.sub(r"\\(?:begin|end)\{[^}]*\}", " ", tex)
    t = re.sub(r"\\(?:text|mathrm|operatorname)\{([^{}]*)\}", r"\1", t)
    for k, v in GREEK.items():
        t = re.sub(r"\\%s\b" % k, v, t)
    t = re.sub(r"\\(?:frac|dfrac|tfrac)\s*", " ", t)
    t = re.sub(r"\\[a-zA-Z]+", " ", t)
    t = re.sub(r"\\[^a-zA-Z]", " ", t)
    return t


def tokens(s):
    out = set()
    pat = r"(?<![A-Za-z])([A-Za-zΔλσμΠΣ])(_[A-Za-z0-9,]{1,3}|_\{[^{}]{1,8}\})?(?![A-Za-z])"
    for m in re.finditer(pat, s):
        b, sub = m.group(1), (m.group(2) or "").replace("_{", "").replace("}", "")
        out.add(b + ("_" + sub if sub else ""))
    return out


def audit(paths):
    bad = 0
    for f in paths:
        spec = importlib.util.spec_from_file_location("p_" + os.path.basename(f), f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for it in mod.ITEMS:
            if it[0] != "F":
                continue
            ft = tokens(strip_tex(it[2]))
            gt = tokens(strip_tex(it[4] if len(it) > 4 and it[4] else ""))
            bases = {t.split("_")[0] for t in gt}
            miss = [t for t in sorted(ft) if t not in gt and t.split("_")[0] not in bases and t not in SKIP]
            if miss:
                bad += 1
                print("[%s] %s 缺: %s" % (os.path.basename(f), it[1][:32], ", ".join(miss)))
    print("有条目缺符号:", bad)
    return bad


if __name__ == "__main__":
    args = sys.argv[1:] or sorted(glob.glob(os.path.join("parts", "L*.py")))
    audit(args)
