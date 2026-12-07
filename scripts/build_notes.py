#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""知识点总结讲义构建器：Markdown 源文件 → 单文件 HTML → A4 论文式 PDF + 自检。

用法：
    python3 build_notes.py 源文件.md                   # 出 PDF（默认与源文件同目录的 out/）
    python3 build_notes.py 源文件.md --html-only       # 只出 HTML（调试版式用）
    python3 build_notes.py 源文件.md --out 指定.pdf
    python3 build_notes.py 源文件.md --open            # 构建完打开 PDF

产物：
    <out>                    最终 PDF
    <build>/preview.html     构建用 HTML（内嵌 KaTeX，离线可用）
    <build>/qa/page-XX.png   逐页位图（人工复核）
    <build>/qa/report.json   自检结果

自检项：公式渲染错误、公式/表格横向溢出、页码与页面尺寸、空白页、未闭合的 $、
未定义的公式引用。任一致命项失败 → 退出码 1（此时不要交付）。
"""
import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import katexkit  # noqa: E402
import mdrender  # noqa: E402

A4_W_MM, A4_H_MM = 210.0, 297.0
# compact = 默认：速查/汇总表式，紧一点、密一点；full = 讲解式（带导读、知识点一览、公式速查）
MARGINS = {
    "compact": {"top": 19.0, "bottom": 15.0, "left": 21.0, "right": 21.0},
    "full": {"top": 22.0, "bottom": 18.0, "left": 24.0, "right": 24.0},
    "formulas": {"top": 16.0, "bottom": 13.0, "left": 18.0, "right": 18.0},
}
DENSITY_DEFAULT = "compact"

# ------------------------------------------------------------------ 版式 CSS
CSS_TEMPLATE = r"""
@page { size: A4; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body {
  width: CONTENT_W_MMmm; margin: 0 auto; padding: 0;
  font-family: "Times New Roman", "Songti SC", "SimSun", serif;
  font-size: 10.5pt; line-height: 1.74; color: #000; background: #fff;
  text-align: left;
  -webkit-font-smoothing: antialiased;
}
p { margin: 0 0 2.1mm; text-indent: 2em; orphans: 2; widows: 2; }
strong { font-weight: 700; }
em { font-style: italic; }
code { font-family: "SF Mono", Menlo, monospace; font-size: 0.9em; }
sup, sub { line-height: 0; }

/* ---------------- 篇首 ---------------- */
.doc-head { text-align: center; border-bottom: 0.45pt solid #000;
            padding-bottom: 4.5mm; margin: 0 0 6.5mm; }
.doc-course { font-size: 9pt; letter-spacing: 0.14em; margin-bottom: 2.6mm; }
.doc-title { font-size: 17.5pt; font-weight: 700; line-height: 1.42;
             margin: 0 0 1.6mm; letter-spacing: 0.02em; }
.doc-subtitle { font-size: 10.5pt; font-style: italic; margin-bottom: 2.4mm; }
.doc-meta { font-size: 8.6pt; color: #333; letter-spacing: 0.02em; }

/* ---------------- 标题层级 ---------------- */
h2 { font-size: 13pt; font-weight: 700; line-height: 1.5;
     margin: 7.5mm 0 2.6mm; break-after: avoid; page-break-after: avoid; }
h3 { font-size: 11pt; font-weight: 700; line-height: 1.55;
     margin: 5.2mm 0 1.8mm; break-after: avoid; page-break-after: avoid; }
h2 .no, h3 .no { margin-right: 0.55em; }
h2.pb { break-before: page; page-break-before: always; margin-top: 0; }   /* :::pagebreak */
h2.plain { font-size: 13pt; margin-top: 9mm; }

/* ---------------- 公式 ---------------- */
.eq { display: inline-block; width: 100%; position: relative; padding-right: 15mm;
      margin: 2.8mm 0 1.4mm; break-inside: avoid; page-break-inside: avoid; }
.eq-body { text-align: center; break-inside: avoid; page-break-inside: avoid; }
.eq-no { position: absolute; right: 0; top: 50%; transform: translateY(-50%);
         font-size: 10pt; white-space: nowrap; }
.eq-plain { padding-right: 0; }
.eq-wrap { break-inside: avoid; page-break-inside: avoid; text-align: center; }
.eq-cap { font-size: 8.9pt; line-height: 1.5; color: #222; text-align: center;
          margin: 0 0 3.2mm; text-indent: 0; }
.math-display { font-size: 1.02em; }
.eqref { white-space: nowrap; }

/* 公式框：每条公式外面框一道细线，扫读、照抄 cheat sheet 时一眼定位
   padding 只用 longhand，保留 .eq 原有的右侧留白给公式编号 */
/* 公式框：只框公式本体（KaTeX 盒），说明与式中符号留在框外 */
.eq-body { text-align: center; }
.eq-body .katex-display { display: inline-block; margin: 0;
                          border: 0.55pt solid #4d4d4d; background: #fff;
                          padding: 1.0mm 2.4mm 1.0mm; }

/* ---------------- 表格（booktabs 风格） ---------------- */
table.tbl { border-collapse: collapse; margin: 2mm auto 4.6mm; font-size: 9.5pt;
            line-height: 1.55; border-top: 0.9pt solid #000; border-bottom: 0.9pt solid #000;
            break-inside: avoid; page-break-inside: avoid; }
table.tbl th { font-weight: 700; padding: 1.4mm 3.2mm; border-bottom: 0.45pt solid #000;
               text-align: left; }
table.tbl td { padding: 1.4mm 3.2mm; vertical-align: top; }
table.tbl tr:last-child td { border-bottom: none; }
table.tbl-sym td:first-child, table.tbl-sym th:first-child { white-space: nowrap; padding-right: 4.5mm; }
table.tbl.tbl-break { break-inside: auto; page-break-inside: auto; }
table.tbl thead { display: table-header-group; }
p.table-note { font-size: 8.8pt; text-align: left; text-indent: 0; margin: -2.6mm 0 4mm; color: #222; }

/* ---------------- 列表 ---------------- */
ul, ol { margin: 1.6mm 0 2.6mm; padding-left: 2.5em; }
li { margin: 0 0 1.1mm; orphans: 2; widows: 2; }

/* ---------------- 习题 / 说明 块 ---------------- */
.box { margin: 3.4mm 0 4.2mm; padding: 1.6mm 0 0.8mm 4mm;
       border-left: 0.9pt solid #000; font-size: 9.7pt; line-height: 1.66; }
.box-h { font-weight: 700; margin-bottom: 1.6mm; text-indent: 0;
          break-after: avoid; page-break-after: avoid; }
.box p { text-indent: 2em; margin-bottom: 1.7mm; }
.box .eq { margin: 2.2mm 0 1mm; }
.box table.tbl { font-size: 9.1pt; margin: 1.6mm auto 3mm; }

/* ---------------- 知识点一览 ---------------- */
.ov { margin: 1mm 0 5mm; }
.ov-h { font-size: 10.2pt; font-weight: 700; margin: 0 0 1.8mm; }
table.ov-tbl { width: 100%; font-size: 8.7pt; line-height: 1.4; break-inside: auto; }
table.ov-tbl td, table.ov-tbl th { padding: 0.4mm 2.2mm; }
table.ov-tbl tr.ov-sec td { font-weight: 700; padding-top: 1.9mm; padding-bottom: 0.6mm; }
table.ov-tbl td.ov-no, table.ov-tbl th { white-space: nowrap; }
table.ov-tbl td.ov-no { width: 13mm; padding-right: 1.5mm; }
table.ov-tbl .ov-no { margin-right: 0.9em; }
table.ov-tbl tr.ov-sec td .ov-no { margin-right: 1.3em; }
table.ov-tbl td.ov-n { width: 12mm; text-align: right; white-space: nowrap; }


/* ---------------- 索引说明 ---------------- */
p.idx-note { font-size: 9pt; color: #222; text-indent: 0; margin: -1mm 0 4mm; }

/* 备用公式：说明前加〔备〕触发；整条（框 / 公式 / 编号 / 说明 / 式中）浅灰 */
.eq-wrap.eq-dim .katex-display { border-color: #c9c9c9; color: #9c9c9c; }
.eq-wrap.eq-dim .eq-cap, .eq-wrap.eq-dim .eq-no { color: #9c9c9c; }
p.legend-dim { color: #9c9c9c; }

/* 考点状态标记（公式说明最前面的〔必考〕〔可能考〕〔了解〕〔不考〕〔基础〕） */
.eq-wrap.eq-req .katex-display { border-color: #1f4e9c; color: #1f4e9c; }
.eq-wrap.eq-req .eq-cap, .eq-wrap.eq-req .eq-no { color: #1f4e9c; }
.eq-wrap.eq-maybe .katex-display { border-color: #8a5a00; color: #8a5a00; }
.eq-wrap.eq-maybe .eq-cap, .eq-wrap.eq-maybe .eq-no { color: #8a5a00; }
.eq-wrap.eq-info .katex-display, .eq-wrap.eq-basic .katex-display { border-color: #5b6470; color: #5b6470; }
.eq-wrap.eq-info .eq-cap, .eq-wrap.eq-info .eq-no,
.eq-wrap.eq-basic .eq-cap, .eq-wrap.eq-basic .eq-no { color: #5b6470; }
.eq-wrap.eq-nopass .katex-display { border-color: #b3261e; color: #a4262c; }
.eq-wrap.eq-nopass .eq-cap, .eq-wrap.eq-nopass .eq-no { color: #a4262c; }
p.legend-status[data-status="〔必考〕"] { color: #1f4e9c; }
p.legend-status[data-status="〔可能考〕"] { color: #8a5a00; }
p.legend-status[data-status="〔了解〕"], p.legend-status[data-status="〔基础〕"] { color: #5b6470; }
p.legend-status[data-status="〔不考〕"] { color: #a4262c; }
p.status-legend { font-size: 8.0pt; color: #555; margin: 0 0 1.4mm; }
p.status-legend span.t { margin-right: 2.4mm; }
"""

# 紧凑档：为「公式 + 符号表 + 一两句」的汇总表式内容准备，间距整体收紧
COMPACT_CSS = r"""
body { font-size: 10pt; line-height: 1.6; text-align: left; }
p { margin: 0 0 1.2mm; }
.doc-head { display: none; }        /* 紧凑档不要篇首标题块：课程/章名只在页眉 */
.doc-course { font-size: 8.6pt; margin-bottom: 1.4mm; letter-spacing: 0.1em; }
.doc-title { font-size: 15pt; margin: 0 0 1.2mm; }
.doc-subtitle { font-size: 9.6pt; margin-bottom: 0; }
.doc-meta { display: none; }
h2 { font-size: 12pt; margin: 5mm 0 1.8mm; padding-bottom: 0.7mm;
     border-bottom: 0.4pt solid #000; }
h3 { font-size: 10.6pt; margin: 2.7mm 0 0.9mm; }
.eq { margin: 1.4mm 0 0.5mm; }
.eq-no { font-size: 9.2pt; }
.eq-cap { font-size: 8.2pt; margin: 0 0 0.8mm; }
p.legend { break-before: avoid; page-break-before: avoid; }
.math-display { font-size: 0.99em; }
table.tbl { font-size: 8.9pt; line-height: 1.4; margin: 0.9mm auto 1.9mm; }
table.tbl th { padding: 0.9mm 2.4mm; }
table.tbl td { padding: 0.9mm 2.4mm; }
ul, ol { margin: 0.9mm 0 1.6mm; padding-left: 2.2em; }
li { margin: 0 0 0.5mm; }
.box { margin: 1.6mm 0 2mm; padding: 0.3mm 0 0.2mm 3.2mm;
       font-size: 9.3pt; line-height: 1.55; }
.box-h { margin-bottom: 0.7mm; }
.box p { margin-bottom: 0.8mm; }
.box .eq { margin: 1.2mm 0 0.4mm; }
.box table.tbl { font-size: 8.6pt; margin: 1mm auto 1.8mm; }
"""


# 公式表档：只有公式 + 式中的符号含义，尽量省纸，方便拼 cheat sheet
# 说明行排在公式框上方、按「粗体名称 + 小一号解释」当小标题；整档纯黑，备用公式也不做浅灰
FORMULAS_CSS = r"""
body { font-size: 9.6pt; line-height: 1.5; text-align: left; }
.doc-head { display: none; }
p { margin: 0 0 0.8mm; }
h2 { font-size: 11.5pt; margin: 4mm 0 1.4mm; padding-bottom: 0.6mm;
     border-bottom: 0.4pt solid #000; break-after: avoid; }
.eq { margin: 0.9mm 0 0.25mm; padding-right: 13mm; }
.eq-no { font-size: 8.8pt; }
.math-display { font-size: 0.97em; }
p.legend { font-size: 8.3pt; color: #000; text-indent: 0; margin: 0 0 1.2mm; line-height: 1.42;
           break-before: avoid; page-break-before: avoid; }   /* 「式中」不要和公式分页 */
table.tbl { font-size: 8.4pt; margin: 0.6mm auto 1.4mm; }

/* 说明行当小标题：.eq-wrap 的 DOM 顺序是 [公式, 说明]，倒序即说明在上 */
.eq-wrap { display: flex; flex-direction: column-reverse; }
.eq-cap { font-size: 8.2pt; line-height: 1.42; text-align: left; color: #000;
          margin: 2.4mm 0 0; }
.eq-cap strong { font-size: 10.4pt; }

/* 纯黑：公式框线、编号、说明、式中一律 #000（覆盖〔备〕的 #9c9c9c / #c9c9c9） */
.eq-body .katex-display { border-color: #000; }
.eq-wrap.eq-dim .katex-display { border-color: #000; color: #000; }

/* 考点状态标记：公式表档也上色（覆盖上面的纯黑） */
.eq-wrap.eq-req .katex-display { border-color: #1f4e9c; color: #1f4e9c; }
.eq-wrap.eq-req .eq-cap, .eq-wrap.eq-req .eq-no { color: #1f4e9c; }
.eq-wrap.eq-maybe .katex-display { border-color: #8a5a00; color: #8a5a00; }
.eq-wrap.eq-maybe .eq-cap, .eq-wrap.eq-maybe .eq-no { color: #8a5a00; }
.eq-wrap.eq-info .katex-display, .eq-wrap.eq-basic .katex-display { border-color: #5b6470; color: #5b6470; }
.eq-wrap.eq-info .eq-cap, .eq-wrap.eq-info .eq-no,
.eq-wrap.eq-basic .eq-cap, .eq-wrap.eq-basic .eq-no { color: #5b6470; }
.eq-wrap.eq-nopass .katex-display { border-color: #b3261e; color: #a4262c; }
.eq-wrap.eq-nopass .eq-cap, .eq-wrap.eq-nopass .eq-no { color: #a4262c; }
p.legend-status { font-size: 8.0pt; }
p.legend-status[data-status="〔必考〕"] { color: #1f4e9c; }
p.legend-status[data-status="〔可能考〕"] { color: #8a5a00; }
p.legend-status[data-status="〔了解〕"], p.legend-status[data-status="〔基础〕"] { color: #5b6470; }
p.legend-status[data-status="〔不考〕"] { color: #a4262c; }
p.status-legend { font-size: 8.0pt; color: #555; margin: 0 0 1.4mm; }
p.status-legend span.t { margin-right: 2.4mm; }
"""


def css_for(density):
    """按密度生成 CSS：版心宽度 + compact 覆盖。"""
    margins = MARGINS[density]
    content_w = A4_W_MM - margins["left"] - margins["right"]
    css = CSS_TEMPLATE.replace("CONTENT_W_MM", f"{content_w:.0f}")
    css += {"compact": COMPACT_CSS, "formulas": FORMULAS_CSS}.get(density, "")
    return css

HEADER_TMPL = """<div style="width:100%;font-family:'Songti SC','Times New Roman',serif;
font-size:8pt;color:#000;padding:0 {pad}mm;display:flex;justify-content:space-between;">
<span>{left}</span><span>{right}</span></div>"""

FOOTER_TMPL = """<div style="width:100%;font-family:'Songti SC','Times New Roman',serif;
font-size:8.5pt;color:#000;text-align:center;">
第 <span class="pageNumber"></span> 页 / 共 <span class="totalPages"></span> 页</div>"""

FIT_JS = r"""
() => {
  const out = [];
  document.querySelectorAll('.eq-body, .fq-body').forEach((body) => {
    const kd = body.querySelector('.katex-display');
    if (!kd) return;
    const avail = body.getBoundingClientRect().width;
    const w = kd.getBoundingClientRect().width;
    if (w <= avail + 0.5) return;
    const scale = Math.max(0.72, avail / w);
    body.style.fontSize = (scale * 100) + '%';
    const eq = body.closest('.eq');
    out.push({ eq: eq ? eq.getAttribute('data-eq') : '?',
               avail: Math.round(avail * 10) / 10,
               width: Math.round(w * 10) / 10,
               scale: Math.round(scale * 100) });
  });
  return out;
}
"""

MEASURE_JS = r"""
() => {
  const MM = 25.4 / 96;
  const body = document.body;
  const bodyW = body.getBoundingClientRect().width;
  const res = { bodyW: Math.round(bodyW * MM * 10) / 10, overflows: [], math: 0,
                mathErrors: 0, headings: { h2: 0, h3: 0 }, tables: 0, eqs: 0 };
  res.math = document.querySelectorAll('.math[data-tex]').length;
  res.mathErrors = document.querySelectorAll('[data-rendered="error"], .katex-error').length;
  res.headings.h2 = document.querySelectorAll('h2').length;
  res.headings.h3 = document.querySelectorAll('h3').length;
  res.tables = document.querySelectorAll('table.tbl').length;
  res.eqs = new Set([...document.querySelectorAll('.eq[data-eq]')].map(e => e.getAttribute('data-eq'))).size;

  // 公式是否超出自己的公式栏（与公式编号重叠）
  document.querySelectorAll('.eq-body').forEach((b) => {
    const kd = b.querySelector('.katex-display');
    if (!kd) return;
    const bw = b.getBoundingClientRect().width;
    const kw = kd.getBoundingClientRect().width;
    if (kw - bw > 1.2) {
      const eq = b.closest('.eq');
      res.overflows.push({ what: '公式 (' + (eq ? eq.getAttribute('data-eq') : '?') + ') 压到编号',
                           px: Math.round(kw - bw), mm: 0 });
    }
  });

  const right = body.getBoundingClientRect().right;
  const label = (el) => {
    const eq = el.closest('.eq');
    if (eq) return '公式 (' + eq.getAttribute('data-eq') + ')';
    if (el.tagName === 'TABLE') return '表格';
    const box = el.closest('.box');
    if (box) return '块「' + (box.querySelector('.box-h')?.innerText || '').slice(0, 20) + '」';
    if (el.tagName === 'IMG') return '图片';
    return el.tagName.toLowerCase() + '「' + (el.innerText || '').slice(0, 16) + '」';
  };
  const seen = new Set();
  body.querySelectorAll('*').forEach((el) => {
    if (el.closest('.katex') || el.closest('[aria-hidden="true"]')) return;  // KaTeX 隐藏层不算
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const r = el.getBoundingClientRect();
    if (r.width === 0) return;
    const over = r.right - right;
    if (over > 1.2) {
      let node = el;
      // 只报最外层超宽节点，避免子元素重复
      while (node.parentElement && node.parentElement !== body) {
        const pr = node.parentElement.getBoundingClientRect();
        if (pr.right - right > 1.2) node = node.parentElement; else break;
      }
      if (seen.has(node)) return;
      seen.add(node);
      res.overflows.push({ what: label(node), px: Math.round(over * 10) / 10,
                           mm: Math.round(over * MM * 10) / 10 });
    }
  });
  // 页面高度参考：整篇内容高度（mm），便于预估页数
  res.docHeightMM = Math.round(body.getBoundingClientRect().height * MM);
  return res;
}
"""


# ------------------------------------------------------------------ 构建
def build(src_path, out_path=None, html_only=False, open_pdf=False, keep_qa=True):
    src = pathlib.Path(src_path).expanduser().resolve()
    text = src.read_text(encoding="utf-8")
    meta, body = mdrender.split_frontmatter(text)
    blocks = mdrender.parse_blocks(body.split("\n"))
    if not blocks:
        raise SystemExit(f"源文件没有正文：{src}")

    density = (meta.get("density", "").strip().lower() or DENSITY_DEFAULT)
    if density not in MARGINS:
        raise SystemExit(f"frontmatter 的 density 只能是 compact / full，收到：{density}")
    margins = MARGINS[density]
    content_w = A4_W_MM - margins["left"] - margins["right"]

    errors = []
    warnings = mdrender.lint(blocks)
    html_doc, stats = mdrender.build_html(
        meta, blocks, css_for(density), katexkit.head_snippets(),
        katexkit.body_snippets(), errors, density=density)
    if density in ("compact", "formulas") and stats.get("intro_blocks"):
        warnings.append("density: compact 不排版导读段（已忽略）；需要导读请写 density: full")
    if errors:
        for e in errors:
            print("✗", e, file=sys.stderr)
        raise SystemExit("公式引用错误：先修好再构建")

    build_dir = src.parent / ".build" / src.stem
    build_dir.mkdir(parents=True, exist_ok=True)
    html_path = build_dir / "preview.html"
    html_path.write_text(html_doc, encoding="utf-8")

    chapter = meta.get("lecture", "").strip()
    print(f"· 源文件  {src}")
    print(f"· 结构    {stats['sections']} 节 / {stats['kps']} 个知识点 / "
          f"{stats['equations']} 条编号公式" + (f" / {stats['calculations']} 条算例" if stats.get("calculations") else "")
          + f" · 版式 {density}")
    if density == "compact":
        print("· 版式    compact：无导读 / 无知识点一览 / 无文末公式速查（要旧的讲解版写 density: full）")
    elif density == "formulas":
        print("· 版式    formulas：只有公式 + 式中符号含义")
    for w in warnings:
        print("⚠", w, file=sys.stderr)
    print(f"· HTML    {html_path}（{len(html_doc) / 1024:.0f} KB，单文件离线）")

    if html_only:
        return None

    # ---- 输出路径
    if out_path is None:
        out_path = default_out_path(meta, src)
    out_pdf = pathlib.Path(out_path).expanduser().resolve()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    measure = print_pdf(html_path, out_pdf, meta, margins)
    qa = run_qa(out_pdf, measure, build_dir / "qa", content_w, margins, keep_png=keep_qa)
    print_report(out_pdf, measure, qa, content_w)
    if open_pdf:
        import subprocess
        subprocess.run(["open", str(out_pdf)], check=False)
    return 0 if qa["ok"] else 1


def default_out_path(meta, src):
    explicit = meta.get("out", "").strip()
    if explicit:                                  # frontmatter 可直接指定输出路径
        p = pathlib.Path(explicit)
        return p if p.is_absolute() else src.parent / p
    course = re.sub(r"[^0-9A-Za-z]+", "", meta.get("course", "")) or "COURSE"
    lecture = meta.get("lecture", "").strip()
    course = re.sub(r"([A-Za-z]+)(\d+)", r"\1\2", course)
    tag = f"L{int(lecture):02d}" if lecture.isdigit() else "L??"
    title = meta.get("title", "").strip() or src.stem
    doc_tag = meta.get("doc_tag", "").strip() or "知识点总结"
    name = f"{course}_{tag}_{title}_{doc_tag}.pdf"
    return src.parent / "out" / name


# ------------------------------------------------------------------ 打印
def print_pdf(html_path, out_pdf, meta, margins):
    from playwright.sync_api import sync_playwright

    left = " · ".join(x for x in (meta.get("course", ""), meta.get("course_zh", "")) if x)
    lecture = meta.get("lecture", "").strip()
    right = (f"第 {lecture} 章 " if lecture.isdigit() else "") + meta.get("title", "")
    tag = meta.get("doc_tag", "").strip()
    if tag and tag != "知识点总结":
        right += f" · {tag}"
    header = HEADER_TMPL.format(left=left, right=right, pad=margins["left"])

    with sync_playwright() as pw:
        browser = launch_browser(pw)
        page = browser.new_page(viewport={"width": 1400, "height": 1000})
        page.goto(html_path.as_uri(), wait_until="load")
        page.emulate_media(media="print")
        page.wait_for_timeout(300)
        try:
            page.wait_for_function("document.fonts.status === 'loaded'", timeout=20000)
            page.wait_for_function(
                "document.querySelectorAll('.math[data-tex]').length === "
                "document.querySelectorAll('.math[data-rendered]').length", timeout=20000)
        except Exception as exc:                       # noqa: BLE001
            print(f"⚠ 公式渲染等待超时：{exc}", file=sys.stderr)
        page.wait_for_timeout(500)
        shrunk = page.evaluate(FIT_JS)
        if shrunk:
            page.wait_for_timeout(150)
        measure = page.evaluate(MEASURE_JS)
        measure["shrunk"] = shrunk
        page.pdf(
            path=str(out_pdf),
            format="A4",
            print_background=True,
            display_header_footer=True,
            header_template=header,
            footer_template=FOOTER_TMPL,
            margin={k: f"{v}mm" for k, v in margins.items()},
            prefer_css_page_size=False,
        )
        browser.close()
    return measure


def launch_browser(pw):
    errors = []
    for kwargs in ({"channel": "chrome"}, {"channel": "msedge"}, {}):
        try:
            return pw.chromium.launch(**kwargs)
        except Exception as exc:                       # noqa: BLE001
            errors.append(f"{kwargs}: {exc}")
    raise RuntimeError("无法启动浏览器（Chrome/chromium）：\n" + "\n".join(errors))


# ------------------------------------------------------------------ 自检
def run_qa(pdf_path, measure, qa_dir, content_w, margins, keep_png=True):
    import fitz

    qa_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf_path)
    pages = []
    blank = []
    for i, page in enumerate(doc):
        rect = page.rect
        w_mm, h_mm = rect.width * 25.4 / 72, rect.height * 25.4 / 72
        text = page.get_text().strip()
        n_chars = len(re.sub(r"\s", "", text))
        pages.append({"n": i + 1, "w_mm": round(w_mm, 1), "h_mm": round(h_mm, 1),
                      "chars": n_chars})
        if n_chars < 60 and i < len(doc) - 1:
            blank.append(i + 1)

    # 分页处公式碎片：正常正文不会落在下页边距（18mm）之外，页脚除外
    fragments = []
    footer_re = re.compile(r"第\s*\d+\s*页\s*/\s*共\s*\d+\s*页")
    for i, page in enumerate(doc):
        H = page.rect.height
        content_bottom = H - margins["bottom"] * 72 / 25.4
        for blk in page.get_text("dict")["blocks"]:
            for line in blk.get("lines", []):
                for span in line["spans"]:
                    txt = span["text"].strip()
                    if not txt or footer_re.search(txt):
                        continue
                    y0, y1 = span["bbox"][1], span["bbox"][3]
                    if y1 > content_bottom + 1.5 and y0 < H - 25:
                        fragments.append({"page": i + 1, "text": txt[:20],
                                          "size": round(span["size"], 1)})
    # 元数据
    title = (measure or {}).get("title", "")
    doc.set_metadata({
        "title": pdf_path.stem.replace("_", " "),
        "subject": "课程知识点总结（公式与文字知识点）",
        "keywords": "知识点总结,复习,公式,课程笔记",
        "creator": "lecture-kp-notes",
    })
    doc.saveIncr()
    doc.close()

    if keep_png:
        doc2 = fitz.open(pdf_path)
        for i, page in enumerate(doc2):
            pix = page.get_pixmap(dpi=110)
            pix.save(qa_dir / f"page-{i + 1:02d}.png")
        doc2.close()

    bad_size = [p["n"] for p in pages
                if abs(p["w_mm"] - A4_W_MM) > 0.6 or abs(p["h_mm"] - A4_H_MM) > 0.6]
    overflows = (measure or {}).get("overflows", [])
    math_errors = (measure or {}).get("mathErrors", 0)
    ok = not (bad_size or blank or overflows or math_errors or fragments)

    report = {
        "ok": ok,
        "pdf": str(pdf_path),
        "pages": len(pages),
        "page_detail": pages,
        "bad_size": bad_size,
        "blank_pages": blank,
        "overflows": overflows,
        "math_errors": math_errors,
        "page_fragments": fragments,
        "shrunk": (measure or {}).get("shrunk", []),
        "body_width_mm": (measure or {}).get("bodyW"),
        "content_width_mm": content_w,
        "eqs": (measure or {}).get("eqs"),
        "tables": (measure or {}).get("tables"),
    }
    (qa_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    return report


def print_report(out_pdf, measure, qa, content_w):
    m = measure or {}
    print(f"· PDF     {out_pdf}")
    print(f"· 版心    {m.get('bodyW', '?')} mm（应为 {content_w:.0f} mm）"
          f" · 公式 {m.get('eqs', '?')} 条 · 表格 {m.get('tables', '?')} 张")
    print(f"· 页数    {qa['pages']} 页"
          + (f" · 空白页 {qa['blank_pages']}" if qa["blank_pages"] else ""))
    for sh in (qa.get("shrunk") or []):
        print(f"⚠ 公式 ({sh['eq']}) 超宽，已缩到 {sh['scale']}%：{sh['width']} px / 可用 {sh['avail']} px")
    for fr in qa.get("page_fragments") or []:
        print(f"✗ 第 {fr['page']} 页分页处有公式碎片：{fr['text']!r}（字号 {fr['size']}）")
    if qa["math_errors"]:
        print(f"✗ 公式渲染错误 {qa['math_errors']} 处（检查 TeX 语法）")
    for ov in qa["overflows"]:
        print(f"✗ 横向溢出 {ov['mm']} mm：{ov['what']}")
    if qa["bad_size"]:
        print(f"✗ 页面尺寸不是 A4：第 {qa['bad_size']} 页")
    if qa["ok"]:
        print("✓ 自检通过（逐页位图在 qa/ 目录，建议抽查）")
    else:
        print("✗ 自检未通过：按上面提示修，不要交付")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="知识点总结讲义：Markdown → PDF")
    ap.add_argument("src", help="Markdown 源文件")
    ap.add_argument("--out", help="PDF 输出路径（默认 <源文件目录>/out/课程_Lxx_标题_知识点总结.pdf）")
    ap.add_argument("--html-only", action="store_true", help="只出 HTML，不打印 PDF")
    ap.add_argument("--open", action="store_true", help="构建完打开 PDF")
    ap.add_argument("--no-png", action="store_true", help="不生成逐页位图")
    args = ap.parse_args()
    sys.exit(build(args.src, args.out, args.html_only, args.open, not args.no_png))