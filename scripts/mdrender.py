#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""知识点总结讲义的 Markdown 解析与 HTML 组装。

源文件语法（详见 references/syntax.md）：

    ---
    course: FIN 101
    course_zh: 固定收益分析
    lecture: 2
    title: 固定收益证券基础
    title_en: Basics of Fixed Income Securities
    date: 2026-11-30
    ---

    （这里到第一个 `## ` 之前是「导读」正文）

    ## 折现因子                     -> 一级小节，自动编号 1
    ### 折现因子的定义与两种读法      -> 知识点，自动编号 1.1
    正文段落，行内公式 $Z(t,T)$。

    $$ Z(t,T) = e^{-r(t,T)(T-t)} $$ {#eq:df} 折现因子：t 时点对 T 到期的零息债券价格
                                      ^ 公式：自动编号 (2.1)，{#id} 供 {{eq:df}} 引用，
                                        行尾文字是公式说明（compact/full 在框下小字，
                                        formulas 在框上方当小标题；并进速查表）

    | 符号 | 含义 |
    | --- | --- |
    | $Z(t,T)$ | 折现因子 |

    :::exercise 习题 · Problem Set I Q1
    题干摘要与分析段落（可以用公式、列表、表格）。
    :::

    {{formula_index}} 之类不需要手写：公式速查表在文末自动生成。
"""
import html
import re

import katexkit

# ---------------------------------------------------------------- 考点状态标记
# 公式说明最前面写〔必考〕/〔可能考〕/〔了解〕/〔不考〕/〔基础〕，标记保留显示，
# 整条公式（框线/公式/编号/说明/式中行）按状态上色；见 build_notes.py 的 CSS。
STATUS_MARKERS = ("〔必考〕", "〔可能考〕", "〔了解〕", "〔不考〕", "〔基础〕")

STATUS_CLASS = {"〔必考〕": " eq-req", "〔可能考〕": " eq-maybe", "〔了解〕": " eq-info",
                "〔不考〕": " eq-nopass", "〔基础〕": " eq-basic"}


def eq_status_class(b):
    return STATUS_CLASS.get(b.get("status", ""), "")


# ---------------------------------------------------------------- 正则
INLINE_MATH = re.compile(r"(?<!\\)\$(?!\$)((?:\\.|[^$\\])+?)(?<!\\)\$")
EQ_ID = re.compile(r"\{#(?:[a-z]+:)?([A-Za-z0-9_.-]+)\}")
EQ_REF = re.compile(r"\{\{eq:([A-Za-z0-9_.-]+)\}\}")
TABLE_SEP = re.compile(r"^\s*\|?[\s:|-]+\|?\s*$")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
BOX_OPEN = re.compile(r"^:::\s*([A-Za-z\u4e00-\u9fff_-]+)\s*(.*)$")
CJK = r"\u3000-\u303f\u4e00-\u9fff\uff00-\uffef"
CJK_SPACE = re.compile(rf"(?<=[{CJK}]) +(?=[{CJK}])")

BOX_TYPES = {
    "exercise": ("习题", "exercise"),
    "note": ("说明", "note"),
    "example": ("例", "example"),
    "warning": ("易错", "warning"),
}
SYMBOL_HEADS = {"符号", "记号", "symbol", "notation", "变量"}


# ---------------------------------------------------------------- frontmatter
def split_frontmatter(text):
    """拆出 --- 包裹的键值头；返回 (meta dict, 正文)。"""
    meta = {}
    text = text.replace("\r\n", "\n")
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            head = text[4:end]
            body = text[end + 4:]
            for line in head.split("\n"):
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                v = v.strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                    v = v[1:-1]
                meta[k.strip()] = v
            return meta, body.lstrip("\n")
    return meta, text


# ---------------------------------------------------------------- 块解析
def _is_table_line(line):
    s = line.strip()
    return s.startswith("|") and s.count("|") >= 2


def _split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def parse_blocks(lines):
    """把行列表解析成块列表（h2/h3/p/eq/table/ul/ol/box）。"""
    blocks = []
    i, n = 0, len(lines)
    pending_pb = False          # :::pagebreak 标记，作用到下一个二级标题
    while i < n:
        line = lines[i]
        s = line.strip()

        if not s:
            i += 1
            continue

        if s == ":::pagebreak":
            pending_pb = True
            i += 1
            continue

        # 标题
        if s.startswith("### "):
            blocks.append({"k": "h3", "text": s[4:].strip()})
            i += 1
            continue
        if s.startswith("## "):
            blocks.append({"k": "h2", "text": s[3:].strip(), "pb": pending_pb})
            pending_pb = False
            i += 1
            continue
        if s.startswith("# "):
            blocks.append({"k": "h2", "text": s[2:].strip(), "pb": pending_pb})
            pending_pb = False
            i += 1
            continue

        # 独立公式：$$ 开头，到出现 $$ 的行
        if s.startswith("$$"):
            first = s[2:]
            tex_lines, tail = [], ""
            if "$$" in first:                       # 单行 $$ ... $$
                body, tail = first.split("$$", 1)
                tex_lines.append(body)
                i += 1
            else:
                if first.strip():
                    tex_lines.append(first)
                i += 1
                while i < n:
                    cur = lines[i]
                    if "$$" in cur:
                        body, tail = cur.split("$$", 1)
                        if body.strip():
                            tex_lines.append(body)
                        i += 1
                        break
                    tex_lines.append(cur)
                    i += 1
            eq = {"k": "eq", "tex": " ".join(t.strip() for t in tex_lines).strip(),
                  "id": None, "cap": tail.strip()}
            m = EQ_ID.search(eq["cap"])
            if m:
                eq["id"] = m.group(1)
                eq["cap"] = EQ_ID.sub("", eq["cap"]).strip()
            # 说明句以「〔备〕」开头 = 备用公式：整条渲染成浅灰，标记本身不显示
            eq["dim"] = eq["cap"].startswith("〔备〕")
            if eq["dim"]:
                eq["cap"] = eq["cap"][len("〔备〕"):].strip()
            # 可选：考点状态标记（标记保留显示，由渲染层上色）
            for _mk in STATUS_MARKERS:
                if eq["cap"].startswith(_mk):
                    eq["status"] = _mk
                    break
            blocks.append(eq)
            continue

        # 指令块
        m = BOX_OPEN.match(s)
        if m:
            btype = m.group(1).lower()
            title = m.group(2).strip()
            inner = []
            i += 1
            while i < n and lines[i].strip() != ":::":
                inner.append(lines[i])
                i += 1
            i += 1
            blocks.append({"k": "box", "type": btype, "title": title,
                           "blocks": parse_blocks(inner)})
            continue

        # 表格
        if _is_table_line(line):
            rows, aligns = [], []
            while i < n and _is_table_line(lines[i]):
                if i + 1 < n and _is_table_line(lines[i + 1]) and TABLE_SEP.match(lines[i + 1].strip()):
                    rows.append(_split_row(lines[i]))
                    cells = _split_row(lines[i + 1])
                    for c in cells:
                        c = c.strip()
                        if c.startswith(":") and c.endswith(":"):
                            aligns.append("center")
                        elif c.endswith(":"):
                            aligns.append("right")
                        else:
                            aligns.append("left")
                    i += 2
                    while i < n and _is_table_line(lines[i]):
                        rows.append(_split_row(lines[i]))
                        i += 1
                    break
                rows.append(_split_row(lines[i]))
                i += 1
            if rows:
                blocks.append({"k": "table", "rows": rows,
                               "align": aligns or ["left"] * len(rows[0])})
            continue

        # 列表
        m = LIST_RE.match(line)
        if m:
            ordered = not m.group(2)[0] in "-*+"
            items = []
            while i < n:
                mm = LIST_RE.match(lines[i])
                if mm and (not mm.group(2)[0] in "-*+" ) == ordered:
                    items.append(mm.group(3).strip())
                    i += 1
                elif (i < n and lines[i].strip() and lines[i].startswith("  ")
                      and not _is_table_line(lines[i]) and items):
                    items[-1] += " " + lines[i].strip()
                    i += 1
                else:
                    break
            blocks.append({"k": "ol" if ordered else "ul", "items": items})
            continue

        # 段落（到空行/下一个块起始为止）
        buf = []
        while i < n:
            cur = lines[i]
            cs = cur.strip()
            if not cs:
                break
            if (cs.startswith("#") or cs.startswith("$$") or cs.startswith(":::")
                    or _is_table_line(cur) or LIST_RE.match(cur)):
                break
            buf.append(cs)
            i += 1
        para = " ".join(buf)
        para = CJK_SPACE.sub("", para)
        blocks.append({"k": "p", "text": para})
    return blocks


# ---------------------------------------------------------------- 行内渲染
def _inline_text(text, eqmap, errors):
    """一段纯文本 → HTML（先转义，再处理代码/交叉引用/粗体/斜体）。"""
    s = html.escape(text, quote=False)
    s = s.replace("\\$", "\x00DOLLAR\x00")
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)

    def ref(m):
        key = m.group(1)
        if key in eqmap:
            return f'<span class="eqref">({eqmap[key]})</span>'
        errors.append(f"未定义的公式引用：{{{{eq:{key}}}}}")
        return f'<span class="eqref eqref-bad">??</span>'

    s = EQ_REF.sub(ref, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    return s.replace("\x00DOLLAR\x00", "$")


def render_inline(text, eqmap, errors):
    """行内：公式与文本混排。

    先把公式换成占位符，再整段做粗体/斜体/代码替换，最后把占位符换回公式节点——
    这样 ``**关键一点：$d$ 不是收益率**`` 这类「粗体跨过公式」的写法才不会把 ** 漏在正文里。
    """
    math_nodes = []

    def stash(m):
        math_nodes.append(katexkit.inline_tag(m.group(1).strip()))
        return f"\x02M{len(math_nodes) - 1}\x02"

    masked = INLINE_MATH.sub(stash, text)
    out = _inline_text(masked, eqmap, errors)
    for i, node in enumerate(math_nodes):
        out = out.replace(f"\x02M{i}\x02", node)
    return out


# ---------------------------------------------------------------- 编号
def assign_numbers(blocks, chapter=""):
    """给 h2/h3/公式编号；返回 (eqmap, sections)。chapter 用于公式编号 (2.1) 的前缀。"""
    state = {"sec": 0, "sub": 0, "eq": 0}
    eqmap, sections = {}, []

    def walk(bs, chapter):
        for b in bs:
            if b["k"] == "h2":
                state["sec"] += 1
                state["sub"] = 0
                b["no"] = str(state["sec"])
                sections.append({"no": b["no"], "title": b["text"], "kps": []})
            elif b["k"] == "h3":
                state["sub"] += 1
                b["no"] = f"{state['sec']}.{state['sub']}"
                if sections:
                    sections[-1]["kps"].append({"no": b["no"], "title": b["text"], "eqs": 0})
            elif b["k"] == "eq":
                if not (b["cap"] or b["id"]):
                    b["no"] = None            # 无说明 = 算例，不编号、不进速查表
                    continue
                state["eq"] += 1
                b["no"] = f"{chapter}.{state['eq']}" if chapter else str(state["eq"])
                if b["id"]:
                    if b["id"] in eqmap:
                        raise SystemExit(f"公式 id 重复：{b['id']}")
                    eqmap[b["id"]] = b["no"]
                if sections and sections[-1]["kps"]:
                    sections[-1]["kps"][-1]["eqs"] += 1
            elif b["k"] == "box":
                walk(b["blocks"], chapter)

    walk(blocks, chapter)
    return eqmap, sections


# ---------------------------------------------------------------- HTML 片段
def _align_style(align, idx):
    a = align[idx] if idx < len(align) else "left"
    return f' style="text-align:{a}"' if a != "left" else ""


def render_blocks(blocks, eqmap, errors):
    out = []
    for idx, b in enumerate(blocks):
        k = b["k"]
        if k == "h2":
            pbc = ' class="pb"' if b.get("pb") else ""
            out.append(f'<h2{pbc}><span class="no">{b["no"]}</span>{render_inline(b["text"], eqmap, errors)}</h2>')
        elif k == "h3":
            out.append(f'<h3><span class="no">{b["no"]}</span>{render_inline(b["text"], eqmap, errors)}</h3>')
        elif k == "p":
            legend = b["text"].startswith(("式中", "符号："))
            cls = ' class="legend"' if legend else ""
            if legend and idx > 0 and blocks[idx - 1].get("k") == "eq" and blocks[idx - 1].get("dim"):
                cls = ' class="legend legend-dim"'
            elif legend and idx > 0 and blocks[idx - 1].get("k") == "eq" and blocks[idx - 1].get("status"):
                cls = ' class="legend legend-status" data-status="%s"' % blocks[idx - 1]["status"]
            out.append(f'<p{cls}>{render_inline(b["text"], eqmap, errors)}</p>')
        elif k == "eq":
            body = katexkit.display_tag(b["tex"])
            dimcls = (" eq-dim" if b.get("dim") else "") + eq_status_class(b)
            if b.get("no") is None:
                out.append(f'<div class="eq-wrap{dimcls}"><div class="eq eq-plain">'
                           f'<div class="eq-body">{body}</div></div></div>')
                continue
            cap = ""
            if b["cap"]:
                cap = f'<div class="eq-cap">{render_inline(b["cap"], eqmap, errors)}</div>'
            out.append(f'<div class="eq-wrap{dimcls}"><div class="eq" data-eq="{b["no"]}">'
                       f'<div class="eq-body">{body}</div>'
                       f'<div class="eq-no">({b["no"]})</div></div>{cap}</div>')
        elif k == "table":
            rows = b["rows"]
            head = rows[0]
            sym = head and head[0].strip().lower() in {h.lower() for h in SYMBOL_HEADS}
            # 术语表（四列 英/中 对照）永远不跨页拆开：拆出三五行的碎片比多一页更难看
            glossary = bool(head) and head[0].strip().lower() in {"英文", "english"}
            long_tbl = len(rows) >= 10 and not glossary
            cls = "tbl" + (" tbl-sym" if sym else "") + (" tbl-break" if long_tbl else "")
            h = [f'<table class="{cls}"><thead><tr>']
            for j, c in enumerate(head):
                h.append(f"<th{_align_style(b['align'], j)}>{render_inline(c, eqmap, errors)}</th>")
            h.append("</tr></thead><tbody>")
            for r in rows[1:]:
                h.append("<tr>")
                for j, c in enumerate(r):
                    h.append(f"<td{_align_style(b['align'], j)}>{render_inline(c, eqmap, errors)}</td>")
                h.append("</tr>")
            h.append("</tbody></table>")
            out.append("".join(h))
        elif k in ("ul", "ol"):
            tag = k
            items = "".join(f"<li>{render_inline(it, eqmap, errors)}</li>" for it in b["items"])
            out.append(f"<{tag}>{items}</{tag}>")
        elif k == "box":
            label, cls = BOX_TYPES.get(b["type"], (b["type"], b["type"]))
            title = b["title"] or label
            inner = render_blocks(b["blocks"], eqmap, errors)
            out.append(f'<div class="box box-{cls}"><div class="box-h">{render_inline(title, eqmap, errors)}</div>'
                       f'<div class="box-b">{inner}</div></div>')
    return "\n".join(out)


def render_overview(sections, eqmap, errors):
    """知识点一览：双栏排版，一页放下全章 20 个左右的知识点。"""
    if not sections:
        return ""
    rows = []
    for sec in sections:
        if not sec["kps"]:          # 没有知识点的节（如术语表）不进一览
            continue
        rows.append(f'<tr class="ov-sec"><td colspan="4">'
                    f'<span class="ov-no">{sec["no"]}</span>'
                    f'{render_inline(sec["title"], eqmap, errors)}</td></tr>')
        kps = sec["kps"]
        for i in range(0, len(kps), 2):
            pair = kps[i:i + 2]
            cells = []
            for kp in pair:
                cells.append(f'<td class="ov-no">{kp["no"]}</td>'
                             f'<td>{render_inline(kp["title"], eqmap, errors)}</td>')
            if len(pair) == 1:
                cells.append('<td class="ov-no"></td><td></td>')
            rows.append("<tr>" + "".join(cells) + "</tr>")
    return ('<div class="ov"><div class="ov-h">本章知识点一览</div>'
            '<table class="tbl ov-tbl"><thead><tr><th>编号</th><th>知识点</th>'
            '<th>编号</th><th>知识点</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def collect_eqs(blocks, acc):
    for b in blocks:
        if b["k"] == "eq":
            acc.append(b)
        elif b["k"] == "box":
            collect_eqs(b["blocks"], acc)
    return acc


def render_formula_index(eqs, eqmap, errors):
    """文末自动生成的公式速查：编号与正文一致，方便当考前速查表用。"""
    if not eqs:
        return ""
    rows = []
    for b in eqs:
        if not b.get("no"):
            continue
        cap = f'<div class="eq-cap">{render_inline(b["cap"], eqmap, errors)}</div>' if b["cap"] else ""
        cls = eq_status_class(b)
        rows.append(f'<div class="eq-wrap{cls}"><div class="eq" data-eq="{b["no"]}">'
                    f'<div class="eq-body">{katexkit.display_tag(b["tex"])}</div>'
                    f'<div class="eq-no">({b["no"]})</div></div>{cap}</div>')
    return ('<h2 class="plain">附　公式速查</h2>'
            '<p class="idx-note">按正文顺序列出本章全部公式；编号与正文一致，便于回查。</p>'
            + "".join(rows))


# ---------------------------------------------------------------- 整篇
def build_html(meta, blocks, css, katex_head, katex_body, errors, density="full"):
    """组装整篇 HTML；返回 (html, stats)。"""
    chapter = meta.get("lecture", "").strip()
    chapter = chapter if re.fullmatch(r"\d+", chapter or "") else ""
    eqmap, sections = assign_numbers(blocks, chapter)

    # 导读：第一个 h2 之前的块
    intro, rest = [], []
    seen_h2 = False
    for b in blocks:
        if b["k"] == "h2":
            seen_h2 = True
        (rest if seen_h2 else intro).append(b)

    eqs = collect_eqs(blocks, [])

    title = meta.get("title", "").strip() or "知识点总结"
    title_en = meta.get("title_en", "").strip()
    course = meta.get("course", "").strip()
    course_zh = meta.get("course_zh", "").strip()
    date = meta.get("date", "").strip()
    source_note = meta.get("source_note", "").strip()

    head = ['<header class="doc-head">']
    crumb = " · ".join(x for x in (course, course_zh) if x)
    if crumb:
        head.append(f'<div class="doc-course">{html.escape(crumb)}</div>')
    no_prefix = f"第 {chapter} 章 " if chapter else ""
    head.append(f'<h1 class="doc-title">{html.escape(no_prefix + title)}</h1>')
    if title_en:
        head.append(f'<div class="doc-subtitle">{html.escape(title_en)}</div>')
    meta_bits = [x for x in ("知识点总结", date, source_note) if x]
    head.append(f'<div class="doc-meta">{" · ".join(html.escape(x) for x in meta_bits)}</div>')
    head.append("</header>")

    body = list(head)
    # 可选：考点状态标记说明行（frontmatter status_legend: on 时显示在正文最前）
    _statuses = []
    for _b in blocks:
        if _b.get("k") == "eq" and _b.get("status") and _b["status"] not in _statuses:
            _statuses.append(_b["status"])
    if _statuses and meta.get("status_legend", "").strip().lower() in ("on", "auto", "1", "true"):
        _label = {"〔必考〕": "必考", "〔可能考〕": "可能考", "〔了解〕": "了解",
                  "〔不考〕": "不考（跳过）", "〔基础〕": "前置"}
        body.append('<p class="status-legend">标记：'
                    + "".join('<span class="t">%s %s</span>' % (_s, _label.get(_s, "")) for _s in _statuses)
                    + "</p>")
    if density == "full" and intro:
        body.append('<h2 class="plain">导读</h2>')
        body.append(render_blocks(intro, eqmap, errors))
    if density == "full":
        body.append(render_overview(sections, eqmap, errors))
    body.append(render_blocks(rest, eqmap, errors))
    if density == "full":
        body.append(render_formula_index(eqs, eqmap, errors))

    kp_count = sum(len(s["kps"]) for s in sections)
    doc_html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{html.escape(course + " " + title)}</title>
<style>{css}</style>
{katex_head}
</head>
<body>
{chr(10).join(body)}
{katex_body}
</body>
</html>
"""
    numbered = [e for e in eqs if e.get("no")]
    calc = len(eqs) - len(numbered)
    stats = {"sections": len(sections), "kps": kp_count,
             "equations": len(numbered), "calculations": calc,
             "intro_blocks": len(intro)}
    return doc_html, stats

# ---------------------------------------------------------------- 源文件自检
def _lint_text(text, where, out):
    s = (text or "").replace("\\$", "")
    s = INLINE_MATH.sub("", s)
    if "$" in s:
        out.append(f"{where}：可能有未闭合或未转义的行内公式「$」→ {text[:60]}")


def lint(blocks):
    """构建前的源文件体检：未闭合的 $、公式 TeX 里混入的 $。返回提醒列表。"""
    out = []
    for b in blocks:
        k = b["k"]
        if k in ("h2", "h3"):
            _lint_text(b["text"], "标题", out)
        elif k == "p":
            _lint_text(b["text"], "段落", out)
        elif k == "eq":
            if "$" in b["tex"].replace("\\$", ""):   # \$ 是美元符号的转义，不算未闭合
                out.append(f"公式 {b.get('no', '?')} 的 TeX 里有 $，去掉（$ 只用来包住行内公式）")
            if b["cap"]:
                _lint_text(b["cap"], "公式说明", out)
        elif k == "table":
            for row in b["rows"]:
                for cell in row:
                    _lint_text(cell, "表格", out)
        elif k in ("ul", "ol"):
            for it in b["items"]:
                _lint_text(it, "列表", out)
        elif k == "box":
            if b["title"]:
                _lint_text(b["title"], "块标题", out)
            out.extend(lint(b["blocks"]))
    return out


def status_map(text):
    """提取 {eq-id: 状态标记}；用于重新抽取公式表后恢复考点标记（见 sync_status.py）。"""
    _meta, body = split_frontmatter(text)
    out = {}
    for b in parse_blocks(body.split("\n")):
        if b.get("k") == "eq" and b.get("id") and b.get("status"):
            out[b["id"]] = b["status"]
    return out
