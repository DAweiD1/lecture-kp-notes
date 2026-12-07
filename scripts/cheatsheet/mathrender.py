# -*- coding: utf-8 -*-
"""
把 cheat sheet 里的 Unicode 伪数学写法转成真正的 Word 公式（OMML）。

管线：Unicode 文本 -> LaTeX -> MathML (latex2mathml) -> OMML (Word 自带 mathml2omml.xsl)
输出：可直接 append 到 python-docx 段落的 <m:oMath> 元素。

说明：mathml2omml.xsl 从本机 Microsoft Word.app 复制到 scripts/ 下，保证可复现，
不依赖 Word 是否安装。
"""
import os
import re
import copy

from lxml import etree
import latex2mathml.converter as l2m

_HERE = os.path.dirname(os.path.abspath(__file__))
XSL_PATH = os.path.join(_HERE, "mathml2omml.xsl")

MATH_FONT = "STIX Two Math"   # 本机 macOS 自带，WPS/Word 都能真正取到

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

_xsl = etree.XSLT(etree.parse(XSL_PATH))

# 希腊字母 -> LaTeX 名
GREEK = {
    "α": r"\alpha ", "β": r"\beta ", "γ": r"\gamma ", "δ": r"\delta ",
    "ε": r"\epsilon ", "ζ": r"\zeta ", "η": r"\eta ", "θ": r"\theta ",
    "κ": r"\kappa ", "λ": r"\lambda ", "μ": r"\mu ", "ν": r"\nu ",
    "ξ": r"\xi ", "π": r"\pi ", "ρ": r"\rho ", "σ": r"\sigma ",
    "τ": r"\tau ", "φ": r"\varphi ", "χ": r"\chi ", "ψ": r"\psi ",
    "ω": r"\omega ", "Δ": r"\Delta ", "Σ": r"\Sigma ", "∏": r"\prod ",
    "Λ": r"\Lambda ", "Φ": r"\Phi ", "Ω": r"\Omega ",
}

# 带帽 / 带波浪的修饰符（先处理 β̂、σ̂、ȳ、x̄、ŷ）
ACCENT = {
    "β̂": r"\hat{\beta}", "σ̂": r"\hat{\sigma}", "α̂": r"\hat{\alpha}",
    "ŷ": r"\hat{y}", "ȳ": r"\bar{y}", "x̄": r"\bar{x}", "r̂": r"\hat{r}",
    "ρ̂": r"\hat{\rho}", "μ̂": r"\hat{\mu}",
}

# 其它单字符替换
SYM = {
    "≈": r"\approx ", "≤": r"\leq ", "≥": r"\geq ", "≠": r"\neq ",
    "→": r"\to ", "⇒": r"\Rightarrow ", "±": r"\pm ", "×": r"\times ",
    "·": r"\cdot ", "±": r"\pm ", "∈": r"\in ", "∀": r"\forall ",
    "Σ": r"\sum ", "∏": r"\prod ", "∫": r"\int ", "√": r"\sqrt ",
    "−": "-", "–": "-", "∞": r"\infty ", "≡": r"\equiv ",
    "~": r"\sim ", "⌈": r"\lceil ", "⌉": r"\rceil ", "⌊": r"\lfloor ", "⌋": r"\rfloor ",
    "ᵏ": "^{k}", "₀": "_0", "₁": "_1", "₂": "_2", "₃": "_3", "₄": "_4",
    "₅": "_5", "₆": "_6", "₇": "_7", "₈": "_8", "₉": "_9",
    "¹": "^1", "²": "^2", "³": "^3", "⁴": "^4",
    "·": r"\cdot ",
}


def _brace_arg(tok):
    """把一个原子包成 LaTeX 参数：F(x) -> {F(x)}，SST_x -> {SST_{x}}。"""
    tok = tok.strip()
    if tok.startswith("{") and tok.endswith("}"):
        return tok
    return "{" + _protect_braces(tok) + "}"


def _protect_braces(s):
    """把 _xx / ^xx 的裸参数用大括号包起来，再交给 LaTeX。"""
    # ^ { ... } 已有花括号
    s = re.sub(r"\^\s*\{", "^{<<", s)   # 临时标记，避免重复处理
    s = re.sub(r"_\s*\{", "_{<<", s)
    s = re.sub(r"\^([A-Za-z0-9]+)", r"^{\1}", s)
    s = re.sub(r"_([A-Za-z0-9]+)", r"_{\1}", s)
    s = s.replace("^{<<", "^{").replace("_{<<", "_{")
    return s


# 生成原子的正则（顺序即优先级）
_BASE = (
    r"\\frac\{[^{}]*\}\{[^{}]*\}"
    r"|\\(?:sqrt|hat|bar|overline|text|mathrm)(?:\s*\{[^{}]*\}|[A-Za-z0-9])?"
    r"|\\(?:varphi|sigma|omega|alpha|beta|rho|mu|tau|epsilon|lambda|theta|pi|Delta|Sigma|Phi|Omega|Lambda)(?:\s*\{[^{}]*\}|[A-Za-z0-9])?"
    r"|\[[^\[\]]*\]"
    r"|\([^()]*\)"
    r"|[A-Za-z]"
    r"|[0-9]+(?:\.[0-9]+)?"
)
_ATOM_RE = re.compile(r"(?:%s)(?:_\{[^{}]*\}|\^\{[^{}]*\}|_[A-Za-z0-9])*" % _BASE)


def _atoms(s):
    """切出所有原子及其区间。"""
    return [(m.start(), m.end(), m.group(0)) for m in _ATOM_RE.finditer(s)]


def _bad_start(s, st):
    """原子不能从一个「词中」开始：前面是字母/数字/点/} 都不行。"""
    if st == 0:
        return False
    c = s[st - 1]
    return c.isalnum() or c in ".}"


def _fracify(s):
    """把 a/b 转成真分数 \\frac{a}{b}。

    做法：把串切成原子，找 / 号，左取「恰好在 / 前结束」的原子（且起点干净），
    右取「紧跟 / 之后」的原子；两侧干净才转换。这样
    1% / 5%、φ(z_q) / q、Cov(X,Y) / Var(X)、RSS/(n-k-1) 都不会被误拆。
    """
    for _ in range(8):
        ats = _atoms(s)
        done = False
        for i, ch in enumerate(s):
            if ch != "/":
                continue
            lefts = [(st, en, g) for (st, en, g) in ats if en == i and not _bad_start(s, st)]
            if not lefts:
                continue
            lst, len_, ltxt = min(lefts, key=lambda t: t[0])   # 最长（起点最靠左）
            j = i + 1
            while j < len(s) and s[j] == " ":
                j += 1
            rights = [(st, en, g) for (st, en, g) in ats if st == j]
            if not rights:
                continue
            rst, ren, rtxt = max(rights, key=lambda t: t[1])
            if ren < len(s) and s[ren] in "%0123456789.":
                continue
            s = s[:lst] + r"\frac{%s}{%s}" % (ltxt.strip(), rtxt.strip()) + s[ren:]
            done = True
            break
        if not done:
            break
    return s


def unicode_to_tex(s, frac=True):
    """Unicode 伪数学 -> LaTeX。只做替换，不试图解析结构。"""
    for k, v in ACCENT.items():
        s = s.replace(k, v + " ")
    # 下标中的中文（σ_年 / σ_月）先塞成 \text{}
    s = re.sub(r"_{([\u4e00-\u9fff]+)}", r"_{\\text{\1}}", s)
    s = re.sub(r"_([\u4e00-\u9fff])", r"_{\\text{\1}}", s)
    for k, v in GREEK.items():
        s = s.replace(k, v)
    for k, v in SYM.items():
        s = s.replace(k, v)
    # 先把 Unicode 上下标写成显式 { } 形式（否则会被分数逻辑切坏）
    s = _protect_braces(s)
    # 根号：√[...] 与 √单原子统一写成 \sqrt{...}，避免被分数逻辑切开
    def _rad(m):
        inner = m.group(1) if m.group(1) is not None else m.group(2)
        return "\\sqrt" + _brace_arg(inner)
    s = re.sub(r"\\sqrt\s*\[\s*([^\]]*)\]|\\sqrt\s*([A-Za-z0-9]+)",
               _rad, s)
    # 再做分数（此时函数名还是裸字母，不会被 \mathrm 拆坏），最后美化函数名
    if frac:
        s = _fracify(s)
    # 函数名与常量的正体化
    for fn in ["Cov", "Var", "Corr", "VaR", "RSE", "SE", "TSS", "RSS",
               "OLS", "KDE", "ACF", "GARCH", "ARCH", "SIM", "CAPM", "SML",
               "SST", "GMVP", "OOS", "LR", "CDF", "PDF", "Q-Q", "EDF"]:
        s = re.sub(r"(?<![A-Za-z\\])" + fn + r"(?![A-Za-z])", r"\\mathrm{" + fn + r"}", s)
    # diff/ln/log 这类算子
    s = re.sub(r"(?<![A-Za-z\\])diff\(", r"\\mathrm{diff}(", s)
    s = re.sub(r"(?<![A-Za-z\\])ln\(", r"\\ln(", s)
    s = re.sub(r"(?<![A-Za-z\\])log\(", r"\\log(", s)
    s = re.sub(r"(?<![A-Za-z\\])max\(", r"\\max(", s)
    s = s.replace("i.i.d.", r"\ \mathrm{i.i.d.}\ ")
    s = s.replace("~", r"\sim ") if r"\sim" not in s else s
    return s


def tex_to_omml(tex):
    """LaTeX -> <m:oMath> 元素（带 m 命名空间）。"""
    mathml = l2m.convert(tex)
    node = etree.fromstring(mathml.encode("utf-8"))
    omml = _xsl(node)
    out = etree.fromstring(etree.tostring(omml))
    tag = "{%s}oMath" % M_NS
    if out.tag == tag:
        return out
    # XSLT 可能返回 @display 包装 -> 找到 oMath
    found = out.find(".//" + tag)
    if found is not None:
        return found
    raise ValueError("XSLT 未产出 oMath: %r" % etree.tostring(out)[:200])


def tex_token(tex, size_pt=None):
    """返回 (oMath 元素, 后续 rPr 设置函数)，供 docx 段落复用。"""
    om = tex_to_omml(tex)
    return om


def _set_math_font(om, size_pt=8.5):
    """统一公式里的字体为 MATH_FONT + 指定字号。"""
    rpr_tag = "{%s}rPr" % M_NS
    rpr_plain = "{%s}rPr" % W_NS
    for r in om.iter("{%s}r" % M_NS):
        rpr = r.find(rpr_tag)
        if rpr is None:
            rpr = etree.SubElement(r, rpr_tag)
            r.insert(0, rpr)
        # 字号必须写进 <w:rPr>（Word 运行属性）；放进 <m:rPr> 会被忽略，
        # 导致公式永远按正文默认字号渲染。
        fonts = etree.SubElement(rpr, "{%s}rFonts" % W_NS)
        fonts.set("{%s}ascii" % W_NS, MATH_FONT)
        fonts.set("{%s}hAnsi" % W_NS, MATH_FONT)
        fonts.set("{%s}eastAsia" % W_NS, MATH_FONT)
        # <w:rPr> 必须紧跟 <m:rPr>、排在 <m:t> 之前：OMML CT_R 的元素顺序是
        # (m:rPr?, w:rPr?, 内容)。挂在 <m:r> 末尾属非法顺序，Word 与
        # LibreOffice 都会静默丢弃它 —— 公式于是回退到 docDefaults 的
        # w:sz=22（约 12pt），而不是这里请求的字号。
        wrpr = r.find(rpr_plain)
        if wrpr is None:
            wrpr = etree.Element(rpr_plain)
            r.insert(list(r).index(rpr) + 1, wrpr)
        for tag in ("sz", "szCs"):
            el = etree.SubElement(wrpr, "{%s}%s" % (W_NS, tag))
            el.set("{%s}val" % W_NS, str(int(round(size_pt * 2))))
    return om


def make_math(tex, size_pt=8.5):
    """外部入口：LaTeX -> 已设字体的 oMath。"""
    return _set_math_font(tex_to_omml(tex), size_pt)


def make_math_auto(text, size_pt=8.5):
    """外部入口：Unicode 伪数学 -> 已设字体的 oMath。"""
    return make_math(unicode_to_tex(text), size_pt)


def to_math(text, size_pt=8.5, strict=True):
    """Unicode -> oMath；失败时 strict=False 返回 None 供回退。"""
    try:
        return make_math_auto(text, size_pt)
    except Exception:
        if strict:
            raise
        return None
