#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公式排版支持（KaTeX，离线内嵌）。

源文件里直接写 TeX：
  * 行内公式：``$Z(t,T)$``
  * 独立公式：``$$ ... $$``（构建时自动编号，可加 ``{#eq:id}`` 供正文交叉引用）
  * 字面美元符号写 ``\\$``

构建时把公式输出成 ``<span class="math" data-tex="...">``，并把 KaTeX 的 CSS
（字体转 base64）与 JS 内联进 HTML；浏览器加载后渲染成真正的数学排版。整个产物
是单文件、离线可用的，Chrome 打印 PDF 前公式已经排好。

KaTeX 版本与许可见 ``scripts/vendor/katex/``（MIT）。
"""
import base64
import functools
import html
import pathlib
import re

VENDOR = pathlib.Path(__file__).resolve().parent / "vendor" / "katex"

FONT_URL_RE = re.compile(r"url\((['\"]?)fonts/([A-Za-z0-9_\-.]+)\.(woff2|woff|ttf)\1\)")


def _fallback(tex):
    """JS 未运行时的兜底：以等宽字体显示 TeX 源码（不会静默丢内容）。"""
    return f'<span class="math-src">{html.escape(tex, quote=False)}</span>'


def inline_tag(tex):
    """行内公式节点。"""
    return (f'<span class="math" data-tex="{html.escape(tex, quote=True)}" '
            f'data-display="0">{_fallback(tex)}</span>')


def display_tag(tex):
    """独立公式节点（编号由外层 .eq-body 负责）。"""
    return (f'<span class="math math-display" data-tex="{html.escape(tex, quote=True)}" '
            f'data-display="1">{_fallback(tex)}</span>')


@functools.lru_cache(maxsize=1)
def katex_css():
    """KaTeX 样式；woff2 字体转 data URI，woff/ttf 兜底项删掉（单文件离线）。"""
    css = (VENDOR / "katex.min.css").read_text(encoding="utf-8")

    def repl(m):
        if m.group(3) != "woff2":
            return ""
        p = VENDOR / "fonts" / f"{m.group(2)}.woff2"
        if not p.exists():
            return ""
        b64 = base64.b64encode(p.read_bytes()).decode()
        return f"url(data:font/woff2;base64,{b64})"

    css = FONT_URL_RE.sub(repl, css)
    css = re.sub(r",?\s*url\(['\"]?fonts/[^)]+\)\s*format\([^)]*\)", "", css)
    if "fonts/" in css:
        raise RuntimeError("KaTeX CSS 仍有未内嵌的字体引用，构建会依赖联网/本地文件")
    return css


@functools.lru_cache(maxsize=1)
def katex_js():
    return (VENDOR / "katex.min.js").read_text(encoding="utf-8")


# 公式覆盖样式：只调字号与间距，不改 KaTeX 自身的排版规则
MATH_CSS = r"""
.math { font-size: 0.96em; }
.math-src { font-family: ui-monospace, "SF Mono", Menlo, monospace; color: #777; }
.katex { color: inherit; }
.math .katex, .math-display .katex { white-space: nowrap; }   /* 行内公式不跨行断开 */
.katex .text, .katex .cjk_fallback, .katex .cjk,
.katex .mord.mtight { font-family: KaTeX_Main, "Songti SC", "SimSun", serif; }
.math-display .katex-display { margin: 0; }
"""

RENDER_JS = r"""
(function () {
  function renderMath() {
    var nodes = document.querySelectorAll('.math[data-tex]');
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      if (el.getAttribute('data-rendered')) continue;
      try {
        katex.render(el.getAttribute('data-tex'), el, {
          displayMode: el.getAttribute('data-display') === '1',
          throwOnError: false, strict: false, trust: false
        });
        el.setAttribute('data-rendered', '1');
        if (el.querySelector('.katex-error')) el.setAttribute('data-rendered', 'error');
        // KaTeX 在公式里插入零宽空格作为断行点；Chrome 两端对齐时会把它们当空格拉宽，
        // 导致「（ 2.00% ）」这种括号内凭空多出空隙，这里清掉（公式本来也不允许断行）。
        var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
        var n;
        while ((n = walker.nextNode())) {
          if (n.nodeValue.indexOf('\u200b') >= 0) n.nodeValue = n.nodeValue.split('\u200b').join('');
        }
      } catch (e) {
        el.setAttribute('data-rendered', 'error');
      }
    }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', renderMath);
  } else { renderMath(); }
})();
"""


def head_snippets():
    return f"<style>{katex_css()}</style><style>{MATH_CSS}</style>"


def body_snippets():
    return f"<script>{katex_js()}</script><script>{RENDER_JS}</script>"


if __name__ == "__main__":
    print("vendor:", VENDOR, VENDOR.exists())
    print("css bytes:", len(katex_css()), "js bytes:", len(katex_js()))