# -*- coding: utf-8 -*-
"""正文里「裸写」的数学记号 → 真正的上下标 / Unicode 符号（纯文本处理，不依赖 docx）。

背景：cheat sheet 的源稿里，作者经常把 LaTeX 写在 `$...$` **外面**
（例如 `CapEx_{0} 为第 0 年的净现金流出`、`r_f 为无风险利率`）。渲染器只把
`$...$` 变成 Word 公式对象，于是这些残留会原样印出来，读者看到的就是
「符号没渲染出来」。本模块负责把这些裸写法就地转成上下标与 Unicode 符号。

被两处共用：
  - `5210/scripts/docx_kit.py` 的 `_plain()`：生成文档时直接产出正确排版；
  - `scripts/fix_docx_latex.py`：修复历史上已经生成好的 docx。

判定「是不是数学记号」很关键：裸写的 `_x` 与普通下划线命名
（`Momentum_High`、`Lec6_7`、`Size_2`、`FINA5250_Lec6_7`）长得一模一样，
所以只有「底数像数学符号」时才转换，宁可漏转也不能把因子名改坏。
"""
import re

CMD = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "varepsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ", "iota": "ι",
    "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π",
    "rho": "ρ", "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ",
    "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ",
    "Pi": "Π", "Sigma": "Σ", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ",
    "Omega": "Ω",
    "times": "×", "cdot": "·", "div": "÷", "pm": "±", "mp": "∓",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠",
    "approx": "≈", "equiv": "≡", "propto": "∝", "sim": "∼",
    "Rightarrow": "⇒", "rightarrow": "→", "to": "→", "leftarrow": "←",
    "leftrightarrow": "↔", "Leftrightarrow": "⇔", "iff": "⇔",
    "in": "∈", "notin": "∉", "infty": "∞", "partial": "∂", "nabla": "∇",
    "perp": "⊥", "angle": "∠", "sum": "Σ", "prod": "∏", "int": "∫",
    "ldots": "…", "dots": "…", "cdots": "…", "vdots": "⋮",
    "ast": "∗", "star": "⋆", "circ": "∘", "bullet": "•", "prime": "′",
    "sqrt": "√", "quad": "\u3000", "qquad": "\u3000",
    " ": " ", ",": "", ";": "", "!": "", ":": "",
    "%": "%", "$": "$", "&": "&", "#": "#", "_": "_", "{": "{", "}": "}",
    "textbackslash": "\\",
}

_FRAC = re.compile(r"\\(?:d|t)?frac\s*\{")
_GROUP = re.compile(r"\\(?:text|mathrm|mbox|operatorname)\s*\{")
_CMD = re.compile(r"\\([A-Za-z]+)\s?")

_BRACED = re.compile(r"([_^])\{([^{}]{1,24})\}")
_BARE = re.compile(r"([_^])([A-Za-z0-9]{1,3}(?:,[A-Za-z0-9]{1,3})?)"
                   r"(?![A-Za-z0-9])")
_BASE_SUB = re.compile(r"[A-Za-zα-ωΑ-Ω)\]]$")
_BASE_SUP = re.compile(r"[A-Za-z0-9α-ωΑ-Ω)\]]$")
_WORD = re.compile(r"[A-Za-zα-ωΑ-Ω]+$")

# 多字母底数白名单：写全名的数学记号才允许转上下标。
MULTI = {
    "Div", "div", "FCF", "fcf", "CapEx", "capex", "EBIT", "EBITDA", "NWC",
    "NPV", "IRR", "WACC", "Income", "Cost", "Costs", "Price", "Value",
    "Units", "Ratio", "Var", "Cov", "SD", "Sharpe", "Treynor", "Beta",
    "Sigma", "Delta", "Depreciation", "Sales", "Tax", "Growth", "Retention",
    "Earnings", "Cash", "Flow", "Flows", "Discount", "Premium", "Return",
    "Yield", "Annuity", "Perpetuity", "Present", "Future", "Book", "Market",
    "Divs", "EPS", "DPS", "ROE", "ROA", "VaR", "EAC", "EAA", "ARR", "AF",
    "BetaU", "BetaL", "Prob", "Mkt", "Asset", "Equity", "Debt",
}


def _read_group(s, i):
    depth = 0
    for j in range(i, len(s)):
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
    return s[i + 1:], len(s)


def expand_cmds(s):
    """先把 \\frac/\\text 这类带参数的命令展开，再把命令名换成 Unicode。"""
    out, i = [], 0
    while i < len(s):
        m = _FRAC.match(s, i)
        if m:
            a, i = _read_group(s, m.end() - 1)
            b, i = _read_group(s, i)
            out.append("(%s)/(%s)" % (expand_cmds(a), expand_cmds(b)))
            continue
        m = _GROUP.match(s, i)
        if m:
            a, i = _read_group(s, m.end() - 1)
            out.append(expand_cmds(a))
            continue
        m = _CMD.match(s, i)
        if m:
            out.append(CMD.get(m.group(1), m.group(1)))
            i = m.end()
            continue
        if s[i] == "\\" and i + 1 < len(s):
            nxt = s[i + 1]
            out.append(CMD.get(nxt, "" if nxt in " ,;:!" else nxt))
            i += 2
            continue
        out.append(s[i])
        i += 1
    return "".join(out)


_COMB = re.compile(r"[\u0300-\u036f]")     # 组合重音（r̃ / σ̂ 里的那个符号）
_SUPS = "⁰¹²³⁴⁵⁶⁷⁸⁹"


def _base_of(text, cur, at):
    """取 `_`/`^` 前面的底数与紧邻字符。

    只看 `text[cur:at]`（上一处已转换记号之后的这一段），不能看整个 `text[:at]`：
    否则 `w_Aσ_A` 里第二个 `_A` 的底数会被认成 `Aσ`（长度 2，不在白名单里）
    而被误否决，于是「一次只转一半」，怎么跑都收敛不了。

    另外先去组合重音再判断——`r̃_f` 的底数是 `r` 而不是「带波浪号的 r」。
    """
    head = _COMB.sub("", text[cur:at])
    prev = head[-1] if head else ""
    m = _WORD.search(head)
    return (m.group(0) if m else ""), prev, head


def _bare_ok(text, cur, at, kind):
    base, prev, head = _base_of(text, cur, at)
    if kind == "_":
        if prev in _SUPS:                    # σ²_M：上标之后再挂下标
            return bool(_WORD.search(head[:-1]))
        if not (len(base) == 1 or base in MULTI):
            return False
        return bool(_BASE_SUB.match(prev))
    if prev.isdigit():
        return True
    if not (len(base) == 1 or base in MULTI):
        return False
    return bool(_BASE_SUP.match(prev))


def split_scripts(text):
    """`x_{ab}` / `x^2` → [('t','x'), ('sub','ab')]；没有可转的就返回 None。

    `pos` 是「已产出到哪」，`cur` 是「正则从哪继续找」。两者必须分开：
    被否决的候选（`Momentum_High`、`Lec6_7`）只能推进 `cur`，
    要是顺手推进了 `pos`，中间那段正文就被静默吞掉了。
    """
    segs, pos, cur, changed = [], 0, 0, False

    def push(kind, s):
        if s:
            segs.append((kind, s))

    def emit(start, end, kind, s):
        nonlocal pos, cur, changed
        if start > pos:
            push("t", text[pos:start])
        push(kind, s)
        pos = cur = end
        changed = True

    while True:
        mb = _BRACED.search(text, cur)
        m2 = _BARE.search(text, cur)
        cands = [m for m in (mb, m2) if m]
        if not cands:
            break
        m = min(cands, key=lambda x: x.start())
        if m.re is _BARE and not _bare_ok(text, cur, m.start(), m.group(1)):
            cur = m.start() + 1          # 不是数学记号（文件名/因子名），跳过去
            continue
        emit(m.start(), m.end(), "sub" if m.group(1) == "_" else "sup",
             m.group(2))
    if not changed:
        return None
    push("t", text[pos:])
    return segs


def _plain(s):
    """把一段内容压成纯文本（嵌套上下标只能压平：Word 里没有「下标的下标」）。"""
    if "{" not in s:
        return s
    segs = split_scripts(s)
    if not segs:
        return s
    return "".join(t for _, t in segs)


def flatten_nested(s):
    r"""`V_{T_{2}}` -> `V_{T2}`、`e^{r_{0}\Delta}` -> `e^{r0\Delta}`。

    split_scripts 的正则只认一层花括号；二层以上的写法（下标里再带下标、
    上标里带下标）会被切错，印出 `V_{T` + 小号 `2` + `}` 这种东西。
    这里先把嵌套组压平，交给原来的单层逻辑处理。
    """
    out, i = [], 0
    while i < len(s):
        if s[i] in "_^" and i + 1 < len(s) and s[i + 1] == "{":
            inner, j = _read_group(s, i + 1)
            if "{" in inner:
                out.append("%s{%s}" % (s[i], _plain(inner)))
            else:
                out.append(s[i:j])
            i = j
            continue
        out.append(s[i])
        i += 1
    return "".join(out)


def to_segments(text):
    """原文 → [(kind, text), ...]，kind ∈ {'t','sub','sup'}。无改动则原样返回。"""
    expanded = flatten_nested(expand_cmds(text))
    segs = split_scripts(expanded)
    if segs is None:
        return [("t", expanded)]
    return segs


def preview(text):
    """把 to_segments 的结果渲染成可读串，供 dry-run 报告用。"""
    return "".join(("⟨sub %s⟩" % s) if k == "sub" else
                   ("⟨sup %s⟩" % s) if k == "sup" else s
                   for k, s in to_segments(text))
