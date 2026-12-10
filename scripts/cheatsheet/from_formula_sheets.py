# -*- coding: utf-8 -*-
"""从各章「公式表」md 原封不动抽取全部公式，生成 cheat sheet 的 parts/Lxx.py。

规则：
- 公式 LaTeX 原样照抄（不改写、不合并）；
- 标题 = 公式表里的 **English（中文）** 原样；
- 文字解释精简：优先只保留符号说明（式中），太长就截取到前几个符号；
- 〔备〕公式也收进来，标题后标「〔备〕」，方便之后筛选。

用法：python3 scripts/from_formula_sheets.py [--write]
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(os.path.dirname(ROOT), "公式表")   # 默认：<课程目录>/公式表，可用 --formula-dir 覆盖




# 公式表漏掉的公式（知识点总结里有、例题实际要用）：(讲, 插在哪个 eq 之后, label, tex, 式中)
EXTRA = {
 "L02": [
   ("comp", "Semi-Annual Compounding（半年复利）",
    r"Z(t,T)=\frac{1}{\left(1+\dfrac{r_{2}(t,T)}{2}\right)^{2(T-t)}}",
    "Z 折现因子；r_2 半年复利年化利率；2(T−t) 复利期数"),
 ],
}



SUPPLEMENT_SYM = {
 "Monotonicity of Z": "Z 折现因子；T_1<T_2（正利率下 Z 随期限递减）",
 "Compounding Frequency Conversion": "r 连续复利；r_n n 次复利年化报价；n 复利次数",
 "Term Spread": "s 期限利差；r(t,T) 即期利率；T_1<T_2",
 "Zero-Coupon Bond Pricing": "P_z 零息债价格；Z 折现因子；100 面值",
 "Discounted Cash Flow": "DCF_i 第 i 期现金流现值；C_i 现金流；Z 折现因子",
 "Bank Discount Rate": "d 银行贴现率；P_bill 国库券价格；n 天数（按 360 天）",
 "Full vs Clean Price": "全价 = 净价 + 应计利息；AI 按已计天数/付息间隔计",
 "Par Bond Identity": "r_2 半年基准利率；100 面值（分子恰为分母的 100 倍）",
 "Spread Decomposition": "P_FR 含利差价格；P^0_FR 无利差价格；s 固定利差；Z 折现因子",
 "FRN Between Resets": "P_FR 重置日间价值；Z(t,T_{i+1}) 折现因子；r_2 上次重置利率",
 "Macaulay Duration": "D^Mc 麦考利久期；y 到期收益率；w_j 现值权重；T_j 时间",
 "FRA Value by Replication": "V_FRA FRA 价值；N 本金；M=1/F 复制份数；Z 折现因子",
 "Forward Price of Zeros": "P_z^fwd 零息远期价格；F 远期折现因子；100 面值",
}



FALLBACK_NAMES = {
    "DCF_{i}=C_{i}": "Discounted Cash Flow（现金流现值）",
}


def parse_md(path):
    raw = open(path).read()
    m = re.match(r"^---\n(.*?)\n---\n", raw, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        raw = raw[m.end():]
    lines = raw.splitlines()
    items = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if "$$" not in line:
            i += 1
            continue
        # 收集公式（支持多行）
        start = line.find("$$")
        buf = line[start + 2:]
        if "$$" in buf:
            tex, tail = buf.split("$$", 1)
        else:
            tex = buf
            i += 1
            while i < len(lines) and "$$" not in lines[i]:
                tex += "\n" + lines[i]
                i += 1
            tex += "\n" + lines[i]
            tex, tail = tex.split("$$", 1)
        # 解析紧跟的 {#eq:} 〔备〕 **English（中文）**：解释
        head = re.match(r"\s*(\{#eq:[^}]+\})?\s*(〔备〕)?\s*(〔不考〕)?\s*\*\*(.+?)\*\*\s*[：:]?\s*(.*)$", tail)
        if not head:
            # 少数公式块没有「**English（中文）**」标题：给一个兜底标题
            fb = None
            for k, v in FALLBACK_NAMES.items():
                if tex.strip().startswith(k):
                    fb = v
                    break
            if fb:
                items.append(dict(eqid="", backup=False, name=fb, explain="",
                                  tex=tex.strip(), sym=""))
            i += 1
            continue
        eqid = (head.group(1) or "").strip()
        backup = bool(head.group(2))
        nopass = bool(head.group(3))
        name = head.group(4).strip()
        explain = ("〔不考〕" if nopass else "") + head.group(5).strip()
        # 下一非空行：式中
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        sym = ""
        if j < len(lines) and lines[j].strip().startswith("式中："):
            sym = lines[j].strip()[3:].strip()
            i = j + 1
        else:
            i += 1
        items.append(dict(eqid=eqid, backup=backup, name=name,
                          explain=explain, tex=tex.strip(), sym=sym))
    return meta, items



_CMD_MAP = {
    "Pr": "Pr", "max": "max", "min": "min", "ln": "ln", "log": "log", "exp": "exp",
    "sum": "Σ", "prod": "∏", "sqrt": "√", "partial": "∂", "infty": "∞",
    "approx": "≈", "pm": "±", "mp": "∓", "times": "×", "cdot": "·", "div": "÷",
    "leq": "≤", "geq": "≥", "neq": "≠", "le": "≤", "ge": "≥", "ne": "≠",
    "to": "→", "rightarrow": "→", "Rightarrow": "⇒", "left": "", "right": "",
    "qquad": "  ", "quad": "  ", "cdots": "…", "ldots": "…", "dots": "…",
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "Delta": "Δ",
    "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ",
    "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π",
    "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ", "varphi": "φ", "chi": "χ",
    "psi": "ψ", "omega": "ω", "Omega": "Ω", "Sigma": "Σ", "Lambda": "Λ",
    "Phi": "Φ", "Pi": "Π", "Theta": "Θ",
}


def _clean_math(seg):
    seg = re.sub(r"\\(?:bar|overline)\{([^{}]*)\}", lambda m: m.group(1) + "\u0304", seg)
    seg = re.sub(r"\\(?:mathrm|text|mathbf|mathcal|boldsymbol)\{([^{}]*)\}", r"\1", seg)
    def repl(m):
        name = m.group(1)
        return _CMD_MAP.get(name, name)
    return re.sub(r"\\([A-Za-z]+)", repl, seg)


def sanitize_sym(s):
    if not s:
        return ""
    s = re.sub(r"\{\{eq:[^}]+\}\}", "", s)
    s = re.sub(r"\{#eq:[^}]+\}", "", s)
    s = s.replace("{,}", ",")
    parts = s.split("$")
    out = []
    for i, seg in enumerate(parts):
        if i % 2 == 1:
            out.append("$" + _clean_math(seg) + "$")
        else:
            out.append(seg.replace("{", "").replace("}", ""))
    s = "".join(out)
    if s.count("$") % 2 == 1:
        s = s.replace("$", "")
    return re.sub(r"\s{2,}", " ", s).strip()



def clean_label(name):
    """标题里的行内公式（$Z$、$p^{*}$）转成纯文本，因为框内标题是普通文字。"""
    def repl(m):
        inner = m.group(1)
        inner = re.sub(r"\\[a-zA-Z]+", "", inner)
        inner = inner.replace("{", "").replace("}", "")
        inner = inner.replace("^", "").replace("_", "")
        return inner
    return re.sub(r"\$([^$]*)\$", repl, name)


def trim_sym(sym, max_chars=58):
    """精简式中：整条整条地保留符号说明（不在 LaTeX 中间截断），总量控制在一行左右。

    2026-12-10：截断时不再补「…」。省略号在成品上看起来像「还有内容没写」，
    而 cheat sheet 上每个公式本来就是挑主要符号写，末尾挂三个点只是噪音。
    """
    if not sym:
        return ""
    sym = re.sub(r"^式中[：:]\s*", "", sym)
    parts = [p.strip() for p in re.split(r"[；;]", sym) if p.strip()]
    out, total = [], 0
    for p in parts:
        if out and total + len(p) > max_chars:
            break
        out.append(p)
        total += len(p) + 1
    return "；".join(out)


def _eqid(x):
    return x.get("eqid", "").replace("{#eq:", "").replace("}", "")


def insert_extras(lec, items):
    extra = EXTRA.get(lec, [])
    if not extra:
        return items
    merged, pending = [], list(extra)
    for it in items:
        merged.append(it)
        eid = _eqid(it)
        for e in list(pending):
            if e[0] == eid:
                merged.append(dict(eqid="", backup=False, name=e[1],
                                   explain="", tex=e[2], sym=e[3]))
                pending.remove(e)
    for e in pending:
        merged.append(dict(eqid="", backup=False, name=e[1],
                           explain="", tex=e[2], sym=e[3]))
    return merged


def build(md_paths, write=False):
    os.makedirs(os.path.join(ROOT, "parts"), exist_ok=True)
    total = 0
    for path in md_paths:
        meta, items = parse_md(path)
        lec = "L%02d" % int(meta.get("lecture") or
                            re.match(r"L(\d+)_", os.path.basename(path)).group(1))
        items = insert_extras(lec, items)
        items = [it for it in items
                 if "〔不考〕" not in (it.get("explain", "") + it.get("name", ""))]
        title = meta.get("title", lec)
        ch = "Ch %s" % meta.get("lecture", lec[1:])
        out = ['# -*- coding: utf-8 -*-',
               '"""%s（源：整理/公式表/%s，公式原样照抄）"""' % (title, os.path.basename(path)),
               '', 'TITLE = "%s"' % title, 'CH = "%s"' % ch, '', 'ITEMS = [']
        for it in items:
            name = clean_label(it["name"])
            if it["backup"]:
                name = name + "〔备〕"
            sym = sanitize_sym(trim_sym(
                it["sym"] or SUPPLEMENT_SYM.get(
                    clean_label(it["name"]).split("（")[0].strip(), "")))
            tex = it["tex"]

            def q(s):
                return 'r"' + s.replace('"', '\\"') + '"'
            out.append('    ("F", %s, %s, None, %s),'
                       % (q(name), q(tex), q(sym) if sym else '""'))
        out += [']', '']
        dest = os.path.join(ROOT, "parts", lec + ".py")
        if write:
            open(dest, "w").write("\n".join(out))
        total += len(items)
        print("%s %-30s %3d 公式" % (lec, title, len(items)))
    print("total formulas:", total)


def exam_excluded(meta):
    """frontmatter 里 exam: 不考 的讲次整讲跳过（例如第十章多步二叉树不考）。"""
    return "不考" in (meta.get("exam", "") + meta.get("status", ""))


if __name__ == "__main__":
    import argparse
    _ap = argparse.ArgumentParser(description="从公式表抽取 cheat sheet parts（跳过 exam: 不考 与〔不考〕公式）")
    _ap.add_argument("--write", action="store_true", help="写入 parts/L*.py")
    _ap.add_argument("--formula-dir", default=SRC, help="公式表目录（默认 <课程目录>/公式表）")
    _a = _ap.parse_args()
    paths = sorted(glob.glob(os.path.join(_a.formula_dir, "L*.md")))
    kept = []
    for p in paths:
        meta, _ = parse_md(p)
        if exam_excluded(meta):
            print("skip %-28s（exam: %s）" % (os.path.basename(p), meta.get("exam", "")))
            continue
        kept.append(p)
    build(kept, write=_a.write)
