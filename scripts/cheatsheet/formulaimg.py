# -*- coding: utf-8 -*-
"""把 LaTeX 公式渲染成带细框的高清 PNG（KaTeX + Playwright）。

为什么用图片：LibreOffice 导出 PDF 时把 OMML 公式固定按 12 pt 渲染（忽略 w:sz），
Word 又按 w:sz 走，两边版式对不上。图片则 Word / PDF 完全一致，字号可自由设定。

版式约定（v2.5 起）：
- **框里只放公式本身**，不再把「English（中文）标题」烘进图片；
  标题由 sheetbase.Sheet.fml 作为 6.5 pt 加粗正文行放在公式框上方左侧。
- 公式天然宽度超过版心（9.02 cm）时不再「标题一行 + 公式一行」，
  而是照常返回宽度，由构建器等比缩到版心宽（会打印 [shrink] 警告）。

对外接口：
    fi = FormulaImages(cache_dir, font_pt=6.5, scale=6)
    info = fi.get(tex)          # {'png','w_cm','h_cm'}
    fi.close()

构建 docx 时用 FormulaCache（只读 meta.json，不需要 playwright）。
"""
import hashlib
import json
import os

# 版式/渲染参数一变就改这个，避免命中旧图（旧图可能是「标题烘进框里」的版本）
CACHE_VERSION = "v2-nolabel"


def _find_katex_dir():
    """KaTeX 目录：环境变量 KATEX_DIR 优先；否则在 scripts/vendor/katex、../vendor/katex 里找。"""
    env = os.environ.get("KATEX_DIR")
    if env and os.path.isdir(env):
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(here, "vendor", "katex"),
                 os.path.join(os.path.dirname(here), "vendor", "katex")):
        if os.path.isdir(cand):
            return cand
    raise SystemExit(
        "找不到 KaTeX：设置环境变量 KATEX_DIR，或把 vendor/katex 放到 scripts/ 下。\n"
        "KaTeX 可随本 skill 的 scripts/vendor/katex 一起复制（MIT 许可）。")


KATEX_DIR = _find_katex_dir()

PX = 2.54 / 96.0  # CSS px -> cm

MAX_CM = 9.02   # 成品版心宽 9.36cm，留余量

# 框内纵向留白（CSS px）：标题移出后压到 0.5px，给 2 页排版省高度
PAD_TB = 0.5
PAD_LR = 3.1


class FormulaImages:
    def __init__(self, cache_dir, font_pt=6.5, scale=6):
        from playwright.sync_api import sync_playwright
        self.font_pt = float(font_pt)
        self.scale = int(scale)
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self._cache = {}
        self._playwright = sync_playwright().start()
        self.browser = self._playwright.chromium.launch()
        self.ctx = self.browser.new_context(
            device_scale_factor=self.scale,
            viewport={"width": 1400, "height": 900})
        self.page = self.ctx.new_page()
        self._n = 0
        self._setup_page()

    # ------------------------------------------------------------------ page
    def _setup_page(self):
        html = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="file://%(k)s/katex.min.css">
<style>
  html,body { margin:0; padding:0; background:#fff; color:#000; }
  #stage { padding: 2px; }
  .box { display:inline-flex; align-items:baseline; box-sizing:border-box;
         border:0.7px solid #444; padding:%(ptb)spx %(plr)spx %(ptb)spx %(plr)spx;
         background:#fff; }
  .fm  { display:inline-block; font-size:%(pt)spt; line-height:1.15; }
</style>
<script src="file://%(k)s/katex.min.js"></script>
</head><body><div id="stage"></div></body></html>""" % {
            "k": KATEX_DIR, "pt": self.font_pt,
            "ptb": PAD_TB, "plr": PAD_LR}
        page_path = os.path.join(self.cache_dir, "_render_page.html")
        with open(page_path, "w") as f:
            f.write(html)
        self.page.goto("file://" + page_path)
        self.page.wait_for_timeout(300)

    # ----------------------------------------------------------------- get
    def get(self, tex, label=""):
        """渲染公式（只框公式）。label 仅为兼容旧调用保留，不再画进图片。"""
        key = hashlib.sha1(("%s|%s|%s|%s" % (CACHE_VERSION, tex, self.font_pt,
                                             self.scale)).encode("utf8")).hexdigest()[:16]
        if key in self._cache:
            return self._cache[key]
        self._n += 1
        eid = "b%d" % self._n
        info = self.page.evaluate("""(arg) => {
            const [tex, eid, maxPx] = arg;
            const box = document.createElement('div');
            box.className = 'box'; box.id = eid;
            const fm = document.createElement('span');
            fm.className = 'fm';
            box.appendChild(fm);
            document.getElementById('stage').appendChild(box);
            katex.render(tex, fm, {displayMode:false, throwOnError:true, strict:'ignore'});
            const r = box.getBoundingClientRect();
            return {w: r.width, h: r.height, tooWide: r.width > maxPx};
        }""", [tex, eid, MAX_CM / PX])
        el = self.page.query_selector("#" + eid)
        png = el.screenshot()
        path = os.path.join(self.cache_dir, key + ".png")
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(png)).convert("L")
        inv = Image.eval(im, lambda v: 255 - v)
        bbox = inv.getbbox()
        if bbox:
            l, t, r, b = bbox
            m = 2
            im = im.crop((max(0, l - m), max(0, t - m),
                          min(im.width, r + m), min(im.height, b + m)))
        im.save(path, optimize=True)
        meta = {"png": path,
                "w_cm": round(im.width / self.scale * PX, 4),
                "h_cm": round(im.height / self.scale * PX, 4),
                "too_wide": bool(info.get("tooWide"))}
        self.page.evaluate("() => { const n = document.querySelectorAll('#stage > div'); if (n.length) n[n.length-1].remove(); }")
        self._cache[key] = meta
        return meta

    def close(self):
        try:
            self.browser.close()
        finally:
            self._playwright.stop()


class FormulaCache:
    """构建 docx 时使用：从 meta.json 查公式图片（不需要 playwright）。"""

    def __init__(self, cache_dir):
        self.cache_dir = cache_dir
        self.meta = {}
        path = os.path.join(cache_dir, "meta.json")
        if os.path.exists(path):
            with open(path) as f:
                self.meta = json.load(f)

    def get(self, tex, label=""):
        return self.meta[tex]
