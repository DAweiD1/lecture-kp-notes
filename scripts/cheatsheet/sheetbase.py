# -*- coding: utf-8 -*-
"""FINA 5360 cheat sheet 排版底座：A4 横向 3 栏、窄边距、OMML 真公式。

结构仿 5250/Cheating Sheet/cheating sheet v1.0.docx：
banner（灰底通栏）-> 大节标题（灰底+下边框）-> 小标题（加粗）-> 条目。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathrender import make_math  # noqa: E402
from inline_scripts import to_segments  # noqa: E402

from docx import Document  # noqa: E402
from docx.shared import Pt, Cm, RGBColor  # noqa: E402
from docx.enum.section import WD_ORIENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402

BODY_FONT = "Times New Roman"
CJK_FONT = "Songti SC"
MATH_FONT = "STIX Two Math"
BODY_PT = 6.5
TITLE_PT = 7.0
NOTE_PT = 5.8
SRC_PT = 5.6
SYM_PT = 5.2   # 「式中」符号说明字号
FORMULA_PT = 12.0   # OMML 里写 12pt：LibreOffice 的公式固定按 12pt 渲染，Word 按 w:sz 也即 12pt，两边一致
COL_NUM = 3
COL_W_CM = 9.36   # 成品栏宽（cm）
COL_SPACE_TW = 150  # 栏间距 twips

# 「式中」行末尾的截断标记：`；…`、`；…$`、`；$…$` 这些写法都是抽取脚本
# 「一行放不下就在整条符号说明后补个省略号」留下的，不是符号表的一部分。
SYM_TAIL_DOTS = re.compile(r"(?:[；;]?\s*\$?\s*(?:…|\.\.\.)\s*\$?\s*)+$")


def _el(tag, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items():
        e.set(qn(k), str(v))
    return e


def shade(par, fill="D9D9D9"):
    pPr = par._p.get_or_add_pPr()
    shd = _el("w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": fill})
    pPr.append(shd)


def set_borders(par, bottom=True):
    pPr = par._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    if bottom:
        b = _el("w:bottom", **{"w:val": "single", "w:sz": "6",
                               "w:space": "1", "w:color": "808080"})
        bdr.append(b)
    pPr.append(bdr)


def sect_columns(section, num=3, space_twips=150):
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sectPr.append(cols)
    cols.set(qn("w:num"), str(num))
    cols.set(qn("w:space"), str(space_twips))
    cols.set(qn("w:equalWidth"), "1")


def tight(par, before=0, after=0.6, line=1.0, left=0.0, hang=None, keep=False):
    pf = par.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line is not None:
        pf.line_spacing = line
    pf.left_indent = Cm(left)
    if hang is not None:
        pf.first_line_indent = Cm(-hang)
    if keep:
        pf.keep_with_next = True
    return par



_RPR_ORDER = ["rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps",
              "strike", "dstrike", "outline", "shadow", "emboss", "imprint",
              "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing",
              "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect",
              "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang",
              "eastAsianLayout", "specVanish", "oMath"]


def _set_position(run, half_points):
    """把 run 垂直抬起 half_points 个半磅（正=向上），用于让文字基线与公式图片基线对齐。"""
    if not half_points:
        return
    rPr = run._r.get_or_add_rPr()
    pos = OxmlElement("w:position")
    pos.set(qn("w:val"), str(int(half_points)))
    # 按 schema 规定的顺序插入
    rank = _RPR_ORDER.index("position")
    inserted = False
    for child in list(rPr):
        tag = child.tag.split("}")[-1]
        if tag in _RPR_ORDER and _RPR_ORDER.index(tag) > rank:
            child.addprevious(pos)
            inserted = True
            break
        if tag not in _RPR_ORDER:
            continue
    if not inserted:
        rPr.append(pos)
class Sheet:
    def __init__(self, width_cm=29.7, height_cm=21.0, columns=COL_NUM,
                 margin_lr=0.5, margin_tb=0.50, column_space=COL_SPACE_TW,
                 formula_images=None):
        d = Document()
        st = d.styles["Normal"]
        st.font.name = BODY_FONT
        st.font.size = Pt(BODY_PT)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
        st.paragraph_format.space_after = Pt(0)

        s = d.sections[0]
        if width_cm > height_cm:
            s.orientation = WD_ORIENT.LANDSCAPE
        s.page_width, s.page_height = Cm(width_cm), Cm(height_cm)
        s.top_margin = s.bottom_margin = Cm(margin_tb)
        s.left_margin = s.right_margin = Cm(margin_lr)
        sect_columns(s, columns, column_space)
        self.doc = d
        self.fimg = formula_images       # FormulaImages 实例；None 则回落 OMML

    # ---------------------------------------------------------------- 头部
    def banner(self, text, sub=None, fill="D0D0D0"):
        p = self.doc.add_paragraph()
        tight(p, after=0.4)
        shade(p, fill)
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(TITLE_PT + 0.6)
        if sub:
            r2 = p.add_run("  " + sub)
            r2.bold = False
            r2.font.size = Pt(SRC_PT)
        return p

    # ------------------------------------------------------------ 大节标题
    def head(self, num, title, src=None, fill="D9D9D9"):
        p = self.doc.add_paragraph()
        tight(p, before=0.6, after=0.2, keep=True)
        shade(p, fill)
        set_borders(p, bottom=True)
        r = p.add_run("%s %s" % (num, title))
        r.bold = True
        r.font.size = Pt(TITLE_PT)
        if src:
            r3 = p.add_run("  " + src)
            r3.font.size = Pt(SRC_PT)
            r3.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
        return p

    def subhead(self, text):
        p = self.doc.add_paragraph()
        tight(p, before=0.6, after=0.2, keep=True)
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(BODY_PT)
        return p

    # ---------------------------------------------------------------- 条目
    @staticmethod
    def _split_math(text):
        r"""按未转义的 $ 切分；\$ 当作字面美元号。

        注意：非公式段里 \$ 还原成 "$" 直接显示；公式段里保留 "\$" 交给行内转换器。
        """
        import re
        text = text.replace("\\$", "\x01")
        parts = re.split(r"(?<!\\)\$", text)
        out = []
        for i, p in enumerate(parts):
            out.append(p.replace("\x01", "$" if i % 2 == 0 else "\\$"))
        return out

    def _emit(self, par, text, style="", size=None):
        """输出文本；$...$ 内是短线内公式，转成真上下标文字（比 OMML 更紧凑）。"""
        size = size or BODY_PT
        for i, seg in enumerate(self._split_math(text)):
            if i % 2 == 1:
                self._inline_tex(par, seg.strip(), size, style)
            elif seg:
                r = par.add_run(seg)
                self._style_run(r, style, size)

    @staticmethod
    def _brace_scripts(tex):
        """把 $...$ 里的裸下标/上标（AD_A、D^$、p^*）补上花括号，转成真上下标。"""
        import re
        tex = re.sub(r"\^(?!\{)\*", "^{*}", tex)          # p^* -> p^{*}
        tex = re.sub(r"([_^])(?!\{)([A-Za-z0-9\$]+)", r"\1{\2}", tex)
        return tex

    def _inline_tex(self, par, tex, size, style=""):
        for kind, s in to_segments(self._brace_scripts(tex)):
            r = par.add_run(s)
            self._style_run(r, style, size)
            if kind == "sub":
                r.font.subscript = True
            elif kind == "sup":
                r.font.superscript = True

    @staticmethod
    def _style_run(r, style, size=None):
        if "b" in style:
            r.bold = True
        if "i" in style:
            r.italic = True
        if "d" in style:
            r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        if "s" in style:
            r.font.size = Pt(size - 1.0 if size else BODY_PT - 1.0)
        if size:
            r.font.size = Pt(size)

    @staticmethod
    def _md_segments(text):
        """把 '**粗体**' 拆成 [(片段, 是否粗体)]。"""
        out, bold = [], False
        for i, seg in enumerate(text.split("**")):
            if seg:
                out.append((seg, bold))
            bold = not bold
        return out

    def line(self, segs, bullet="▸", indent=0.0, hang=0.28):
        """segs: str | list[(text, style)]；style 含 b(粗) i(斜) d(灰) s(小)"""
        p = self.doc.add_paragraph()
        tight(p, after=0.3, left=indent + hang, hang=hang)
        if bullet:
            rb = p.add_run(bullet + " ")
            rb.font.size = Pt(BODY_PT - 0.8)
        if isinstance(segs, str):
            segs = [(segs, "")]
        for text, style in segs:
            for seg, is_bold in self._md_segments(text):
                self._emit(p, seg, style + ("b" if is_bold else ""))
        return p

    _BK_TAG = re.compile(r"\s*[〔\[【]\s*备\s*[〕\]】]\s*$")

    def fml(self, tex, note=None, label=None, size=None, indent=0.0, sym=None):
        """公式条目（v2.5 版式）：标题行（6.5 pt 加粗正文，左上）→ 只含公式的细框 → 式中行。

        标题不再烘进公式图片；公式框里只有公式本身。
        """
        label = (label or "").strip()
        if label:
            # 去掉旧版抽取脚本带出来的〔备〕（备用公式）筛选标记：它不是公式名的一部分
            label = self._BK_TAG.sub("", label).strip()
        if label:
            tp = self.doc.add_paragraph()
            tight(tp, before=1.2, after=0.05, left=indent, hang=0.0, line=None)
            tpf = tp.paragraph_format
            tpf.keep_with_next = True
            tpf.keep_together = True
            tpf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            tpf.line_spacing = Pt(7.0)
            r = tp.add_run(label)
            r.bold = True
            r.font.size = Pt(BODY_PT)
        p = self.doc.add_paragraph()
        tight(p, before=(0.30 if label else 1.9), after=0.0,
              left=indent, hang=0.0, line=None)
        p.paragraph_format.keep_together = True
        if sym or note:
            p.paragraph_format.keep_with_next = True
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        rendered = False
        if self.fimg is not None:
            try:
                info = self.fimg.get(tex)
                # 超过版心宽度就等比缩小（极少见）
                w = min(info["w_cm"], COL_W_CM - 0.34)
                if info["w_cm"] > COL_W_CM - 0.34:
                    print("  [shrink] %.2fcm -> %.2fcm : %r"
                          % (info["w_cm"], w, tex[:40]))
                rimg = p.add_run()
                rimg.add_picture(info["png"], width=Cm(w))
                # LibreOffice 把缺省的 wp:inline distL 当成 0.125in（9pt），
                # 左对齐时整张图会右移，标题/框对不齐；显式清零。
                for inl in rimg._r.findall(".//" + qn("wp:inline")):
                    for k in ("distT", "distB", "distL", "distR"):
                        inl.set(k, "0")
                rendered = True
            except Exception as e:
                print("  [warn] 公式图片渲染失败 %r (%s)" % (tex[:70], e))
        if not rendered:
            try:
                p._p.append(make_math(tex, size_pt=(size or FORMULA_PT)))
            except Exception as e:
                print("  [warn] 公式渲染失败 %r (%s)" % (tex[:70], e))
                r = p.add_run(tex)
                r.bold = True
                r.font.size = Pt(BODY_PT - 0.5)
        if note or sym:
            txt = sym or ""
            if note:
                txt = (txt + "｜" if txt else "") + note
            self._sym_line(txt)
        return p

    def gloss(self, text, indent=0.0, size=None, bullet=None):
        """灰色说明行：支持 **粗体** 与 $行内公式$；用于「记号」「式中」。"""
        p = self.doc.add_paragraph()
        tight(p, before=0.2, after=0.6, left=indent + 0.30, hang=0.0, line=1.0)
        size = size or (BODY_PT + 0.4)
        if bullet:
            rb = p.add_run(bullet + " ")
            rb.font.size = Pt(size)
        for seg, bold in self._md_segments(text):
            for i, part in enumerate(self._split_math(seg)):
                if i % 2 == 1:
                    self._inline_tex(p, part.strip(), size, "b" if bold else "")
                    # 颜色统一压灰
                elif part:
                    r = p.add_run(part)
                    r.font.size = Pt(size)
                    r.bold = bold
                    r.font.color.rgb = RGBColor(0x3A, 0x3A, 0x3A)
        return p

    def small(self, text, indent=0.0):
        """灰色小字说明行（无项目符号）。"""
        p = self.doc.add_paragraph()
        tight(p, after=0.3, left=indent + 0.30, hang=0.0, line=1.0)
        self._emit_note(p, text)
        return p

    def _sym_line(self, text):
        """「式中：…」符号说明：单独一行小灰字，放在公式框下方；支持 **粗体**。

        末尾的省略号（`；…`、`…$`、`$…$`）是抽取阶段「一行放不下就截断」留下的标记，
        不是符号表的一部分，渲染前一律去掉（见 SYM_TAIL_DOTS）。
        """
        text = SYM_TAIL_DOTS.sub("", text or "").rstrip("；; ")
        p = self.doc.add_paragraph()
        tight(p, before=0.25, after=0.55, left=0.12, hang=0.0, line=1.0)
        p.paragraph_format.keep_together = True
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(6.0)
        rb = p.add_run("式中：")
        rb.bold = True
        rb.font.size = Pt(SYM_PT)
        rb.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        for seg, bold in self._md_segments(text):
            for i, part in enumerate(self._split_math(seg)):
                if i % 2 == 1:
                    self._inline_tex(p, part.strip(), SYM_PT, "bd" if bold else "d")
                elif part:
                    r = p.add_run(part)
                    r.bold = bool(bold)
                    r.font.size = Pt(SYM_PT)
                    r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        return p

    def _emit_note_sized(self, par, note, size):
        for i, seg in enumerate(self._split_math(note)):
            if i % 2 == 1:
                self._inline_tex(par, seg.strip(), size, "d")
            elif seg:
                r = par.add_run(seg)
                r.font.size = Pt(size)
                r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    def _emit_note(self, par, note):
        for i, seg in enumerate(self._split_math(note)):
            if i % 2 == 1:
                self._inline_tex(par, seg.strip(), NOTE_PT, "d")
            elif seg:
                r = par.add_run(seg)
                r.font.size = Pt(NOTE_PT)
                r.font.color.rgb = RGBColor(0x44, 0x44, 0x44)

    def trap(self, segs, indent=0.0):
        p = self.doc.add_paragraph()
        tight(p, after=0.3, left=indent + 0.30, hang=0.30)
        rb = p.add_run("▸【坑】")
        rb.bold = True
        rb.font.size = Pt(BODY_PT - 0.6)
        if isinstance(segs, str):
            segs = [(segs, "")]
        for t, style in segs:
            self._emit(p, t, style)
        return p

    def table(self, rows, widths=None, header=True, font=None):
        font = font or (BODY_PT - 1.2)
        cols = len(rows[0])
        t = self.doc.add_table(rows=0, cols=cols)
        t.style = "Table Grid"
        t.autofit = False
        tblPr = t._tbl.tblPr
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tblPr.append(layout)
        if widths:
            total = sum(widths)
            tblW = OxmlElement("w:tblW")
            tblW.set(qn("w:w"), str(int(total * 567)))
            tblW.set(qn("w:type"), "dxa")
            tblPr.append(tblW)
            grid = t._tbl.tblGrid
            for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
                gc.set(qn("w:w"), str(int(w * 567)))
        for i, row in enumerate(rows):
            cells = t.add_row().cells
            for c, txt in zip(cells, row):
                c.text = ""
                p = c.paragraphs[0]
                tight(p, after=0.1, line=1.0)
                if header and i == 0:
                    r = p.add_run(str(txt))
                    r.bold = True
                    r.font.size = Pt(font)
                else:
                    for seg, is_bold in self._md_segments(str(txt)):
                        self._emit(p, seg, "b" if is_bold else "", font)
        if widths:
            for row in t.rows:
                for c, w in zip(row.cells, widths):
                    c.width = Cm(w)
        return t

    def save(self, path):
        self.doc.save(path)
        return path
