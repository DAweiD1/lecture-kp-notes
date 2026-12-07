# -*- coding: utf-8 -*-
"""把「标签 + LaTeX 公式」渲染成带细框的高清 PNG（KaTeX + Playwright）。

为什么用图片：LibreOffice 导出 PDF 时把 OMML 公式固定按 12 pt 渲染（忽略 w:sz），
Word 又按 w:sz 走，两边版式对不上。图片则 Word / PDF 完全一致，字号可自由设定，
而且能把「标签 + 公式」作为一个整体对齐（不会出现公式浮在上一行、标签落在下一行）。

对外接口：
    fi = FormulaImages(cache_dir, font_pt=6.5, scale=6)
    info = fi.get(tex, label)   # {'png','w_cm','h_cm'}
    fi.close()

构建 docx 时用 FormulaCache（只读 meta.json，不需要 playwright）。
"""
import hashlib
import json
import os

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


MAX_CM = 9.02   # 成品版心宽 9.36cm，留余量；超过就改成「标题在上、公式在下」的两行框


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
         border:0.7px solid #444; padding:0.9px 3.5px 0.9px 3.2px;
         background:#fff; }
  .box.stack { flex-direction:column; align-items:flex-start; }
  .box.stack .lb { margin:0 0 0.8px 0; }
  .lb  { font-family:'Songti SC','STSong','Times New Roman',serif; font-weight:bold;
         font-size:%(pt)spt; margin-right:5px; white-space:nowrap; }
  .fm  { display:inline-block; font-size:%(pt)spt; line-height:1.15; }
</style>
<script src="file://%(k)s/katex.min.js"></script>
</head><body><div id="stage"></div></body></html>""" % {"k": KATEX_DIR, "pt": self.font_pt}
        page_path = os.path.join(self.cache_dir, "_render_page.html")
        with open(page_path, "w") as f:
            f.write(html)
        self.page.goto("file://" + page_path)
        self.page.wait_for_timeout(300)

    # ----------------------------------------------------------------- get
    def get(self, tex, label=""):
        key = hashlib.sha1(("%s|%s|%s" % (label, tex, self.font_pt)).encode("utf8")).hexdigest()[:16]
        if key in self._cache:
            return self._cache[key]
        self._n += 1
        eid = "b%d" % self._n
        info = self.page.evaluate("""(arg) => {
            const [tex, label, eid, maxPx] = arg;
            const box = document.createElement('div');
            box.className = 'box'; box.id = eid;
            if (label) {
                const lb = document.createElement('span');
                lb.className = 'lb'; lb.textContent = label;
                box.appendChild(lb);
            }
            const fm = document.createElement('span');
            fm.className = 'fm';
            box.appendChild(fm);
            document.getElementById('stage').appendChild(box);
            katex.render(tex, fm, {displayMode:false, throwOnError:true, strict:'ignore'});
            let r = box.getBoundingClientRect();
            let stacked = false;
            if (r.width > maxPx) {           // 太宽：标题换到公式上面一行（两行框）
                box.classList.add('stack');
                stacked = true;
                r = box.getBoundingClientRect();
            }
            return {w: r.width, h: r.height, stacked: stacked};
        }""", [tex, label, eid, MAX_CM / PX])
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
                "stacked": info.get("stacked", False)}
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
        return self.meta["%s\x00%s" % (label, tex)]
