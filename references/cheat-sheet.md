# cheat sheet 流水线（A4 双面 2 页）

目标：把一学期十几讲的公式表压成**一张 A4 双面、2 页、三栏、细框**的速查表。
公式用 PNG（KaTeX 渲染）而不是 OMML，保证 Word 里看到的版式和 LibreOffice 导出的 PDF 完全一致。

## 1. 输入与目录

```
<课程目录>/
├── 公式表/L01..Lxx_*.md      # 公式表（源）
├── scripts/                  # 从本 skill 复制 scripts/cheatsheet/* 进来
├── parts/Lxx.py              # 生成：每讲一个 part
└── .cache_formulas/          # 生成：公式图片（PNG + meta.json）
```

- 公式表里带 **〔不考〕** 标记的公式自动剔除；
- 公式表 frontmatter 写 **`exam: 不考`** 的讲次整讲跳过（第 10 章这类）；
- 剩下的公式按 `parts/Lxx.py` 顺序拼版（`L*.py` 自动发现、按编号排序）。

## 2. 生成 parts

```bash
python3 scripts/from_formula_sheets.py --write
```

每行一个公式：

```python
("F", r"Duration（久期）", r"D=-\frac{1}{P}\frac{dP}{dr}", None, r"$D$ 久期；$P$ 价格；$r$ 利率"),
#  类型  标题                LaTeX                         note  式中符号说明
```

- `F` 公式、`H` 小标题、`L` 普通行、`T`（带 ▸ 的条目）、`TN`（无项目符，样式与公式标题平级，
  用于「必考流程」这类和公式同等重要的注记，标签写 `**…**` 加粗）、`K` 坑、`S` 小字、`TB` 表格等，见 `sheetbase.py`。
- 想要公式表之外的内容（老师口述的算法、补充公式）：写在 `from_formula_sheets.py` 的
  `EXTRA`（按 eq id 插在指定公式后）和 `SUPPLEMENT_SYM`（补式中说明）。
  **直接手改 `parts/*.py` 会在下次重抽时丢失。**

### 2.1 「式中」写法（2026-12 起）

「式中」是 cheat sheet 上唯一解释符号的地方，按这五条写：

1. **符号要全**：公式里出现的每个记号都要有对应解释（下标也算，`$D_{A}$` 不等于 `$D$`）。
   写完跑 `python3 scripts/audit_symbols.py` 自查——它把公式 LaTeX 里的记号与「式中」正文比对，列出漏解的条目。
2. **不写出处**：课件页码、课件笔误注记、案例数字（「课件取 100」「案例 100 份」）都不要上纸。
   考场上没有课件可翻，这些字只占版面，还容易让人以为漏了条件。
3. **不截断、不加省略号**：抽取脚本不再往末尾补 `…`；渲染时 `sheetbase.SYM_TAIL_DOTS` 也会把历史数据里的
   `；…`、`；…$` 剥掉。省略号在纸上读起来像「还有内容没写」。
4. **嵌套下标自动压平**：`$V_{T_{2}}$` 印成 V 下标 T₂，`$V^{\mathrm{net}}_{T_{2}}$` 印成上标 net + 下标 T₂
   （Word 没有「下标的下标」，由 `inline_scripts.flatten_nested` 压平）。
5. **通用记号单独一行**：`Z` 折现因子、`P` 价格、`N` 本金、`Δ` 期长、`t/T` 时点、`i,j` 期数这类全表通用的记号，
   在末尾写一行「**通用记号**：…」统一交代，不要每条重复解释。

### 2.2 标题怎么写

每条公式的标题是一行普通正文（不是公式框里的一部分），格式固定：

```
English（中文）
```

- **英文**：抄公式表/课件里的术语原词，首词与专有名词首字母大写、介词连词小写
  （`Swap Value by FRAs`、`Zero-Investment Dollar Duration`、`Monotonicity of Z`）；
  同一术语全表只留一种写法（`Forward Discount Factor` 不要混写 `Forward DF`）。
- **中文**：全角括号，必须是**能独立读懂**的译名；可以在译名后补口径或用途，帮考场定位
  （`（复利报价与折现因子互转）`、`（一阶近似与 DV01）`、`（互换债券法估值）`）。
  中文里可以保留英文缩写（DV01、FRA、FRN、CTD），但不要整条留英文。
- **一条公式一个标题**，只写「这条公式算什么」。不要写：章节编号（`Ch 2`）、公式编号（`(3.8)`）、
  页码、课件出处、例题编号；也不要把 `〔备〕`／`〔不考〕` 这类筛选标记写进标题
  （渲染时会剥掉，但重抽时容易带丢）。
- **纯文字，不写 LaTeX**：标题来自公式表，抽取时 `clean_label()` 会把行内公式压成裸字母
  （`$p^{*}$` → `p`、`$Z(t,T)$` → `Z(t,T)`），所以标题里要写「风险中性概率」而不是 `$p^{*}$`。
  标题也不用 Markdown（本来就会加粗，别写 `**`）。
- **长度 ≤ 44 个字符**（中英混排）：栏宽 9.36 cm、6.5 pt 一行大约就这么多，超了会折成两行、
  白占高度；`validate_part.py` 的 `MAX_LABEL` 就卡在 44，超了会 warn。
- **排版不用管**：`sheetbase.fml()` 已把标题行设为加粗、6.5 pt（小六）、左对齐、`keep_with_next`，
  紧贴公式框上方；公式框里只放公式本身。
- **章节大标题**：`Lxx 中文章名`（`L02 固定收益证券基础`），默认后面跟 `Ch 2` 编号；
  考场版用 `bash scripts/build_pdf.sh --out … --no-ch` 去掉编号。

## 3. 公式图片缓存

```bash
python3 scripts/render_formula_cache.py
```

- KaTeX + Playwright；**框里只画公式**，标题由 docx 正文行承担；按 `tex`（+ `CACHE_VERSION`）的
  hash 缓存，只渲染新增/改动的公式。
- 字号 `FORMULA_PT = 6.5`、`scale=6`（约 576 dpi）；框宽随公式自然宽度，`MAX_CM = 9.02`，
  超过就由构建器等比缩到版心宽（构建日志打印 `[shrink]`）。
- 版式：`sheetbase.py` 的 `fml()` 先输出标题行（左对齐、加粗、6.5 pt = 小六、`keep_with_next`），
  再输出只含公式图片的段落（左对齐）；标题里的〔备〕标记在渲染时剥掉。
- KaTeX 目录：`KATEX_DIR` 环境变量，或 `<课程目录>/scripts/vendor/katex`，或用本 skill 自带
  `scripts/vendor/katex`。

## 4. 拼 docx → pdf → 自检

```bash
bash scripts/build_pdf.sh --out cheat_sheet_A4.docx
# 章标题默认印成「L02 固定收益证券基础  Ch 2」；考场版一般不要编号，加 --no-ch 去掉后半截
bash scripts/build_pdf.sh --out cheat_sheet_A4.docx --no-ch
# 末尾默认有「套路 / 检查」两行总结；不要就加 --no-footer（腾出的高度留给「式中」的解释）
bash scripts/build_pdf.sh --out cheat_sheet_A4.docx --no-ch --no-footer
```

`build_pdf.sh` 做四件事：渲染新公式 → `build_cheatsheet.py` 拼 docx → `soffice` 转 pdf →
`qa_pdf.py` 检查。通过标准：

- 页数正好 **2**；
- `overflow problems: 0`；
- 各栏底部 <98%（太低会浪费，太高容易压线）。

## 5. 依赖与环境

| 依赖 | 用途 |
|---|---|
| python3 + `python-docx` + `lxml` + `latex2mathml` | 生成 docx（`build_cheatsheet.py`） |
| python3 + `playwright`（chromium） | 公式 PNG（`render_formula_cache.py`） |
| python3 + `PyMuPDF` | 版式自检（`qa_pdf.py`） |
| LibreOffice `soffice` | docx → pdf |
| KaTeX（`scripts/vendor/katex`） | 公式渲染 |

环境变量：`CHEATSHEET_PYTHON`（带 docx/latex2mathml 的解释器）、`CHEATSHEET_PYTHONPATH`
（追加 site-packages）、`SOFFICE`、`KATEX_DIR`。不同 Python 环境混用时，用前两个变量把
「生成 docx 的 Python」和「跑 playwright / fitz 的系统 python3」分开。

## 6. 压缩到 2 页的顺序

1. 先删**〔了解〕/〔可能考〕** 的公式（按标记）；
2. 「式中」说明只留符号，删长解释；
3. 合并同一主题的弱相关公式（同一条只留主干）；
4. 调 `sheetbase.py` 三栏的列宽/行距（`COL_W`、字号）；
5. 最后才考虑 `FORMULA_PT` 降到 6.0 pt（再小考场看不清）。

## 7. 常见坑

| 问题 | 原因 | 处理 |
|---|---|---|
| Word 与 PDF 版式不一致 | 用了 OMML 公式 | 统一走公式图片（`FormulaCache`） |
| 公式框压到相邻行 | 框上下 padding 太小 / 行距太紧 | 调 `formulaimg.py` 框样式或 `FORMULA_PT` |
| 重抽后手写的符号说明没了 | 改了 `parts/*.py` | 改写进 `SUPPLEMENT_SYM`/`EXTRA` |
| 明明删了公式还是 2 页半 | 缓存的旧公式图片还在 | 重抽 parts 后重跑 `render_formula_cache.py`，再 `build_pdf.sh` |
| 某一栏底部 100%+ | 该栏超了 | `qa_pdf.py` 打印会指出 column 与溢出量，删该栏对应的 part 条目 |
| 标题和公式框左边缘对不上（整图右移约 9 pt） | LibreOffice 把 `wp:inline` 缺省的 `distL` 当 0.125 in | `sheetbase.py` 把 `distT/distB/distL/distR` 显式清零（已内置） |
| 旧缓存把标题画进了框里 | 版式改了但 `CACHE_VERSION` 没变 | 改 `formulaimg.py` 的 `CACHE_VERSION` 后重跑 `render_formula_cache.py` |
| 式中把 `V_{T_{2}}` 印成代码 | 行内转换器原先只认一层花括号 | 已内置 `flatten_nested`；仍出现就把 `inline_scripts.py` 升级后重新生成 docx |
| 式中末尾出现「…」 | 旧 `trim_sym` 截断时补点 | 2026-12 起不补点；旧数据由 `sheetbase.SYM_TAIL_DOTS` 渲染时剥掉 |
| 公式里某个符号式中没解释 | 抽取时按 58 字截断，尾部符号被砍 | 跑 `scripts/audit_symbols.py` 查漏，补进 `SUPPLEMENT_SYM` 或对应 part |
