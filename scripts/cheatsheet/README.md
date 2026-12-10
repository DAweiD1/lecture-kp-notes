# cheat sheet 流水线（可复制到课程目录使用）

把「公式表」压成 A4 双面 2 页的 cheat sheet。**用法：把本目录所有文件复制到
`<课程目录>/scripts/`，然后在该目录下跑**（脚本按 `scripts/..` 找课程根目录）。

## 目录约定

```
<课程目录>/
├── 公式表/L01..Lxx_*.md      # 公式表（带〔不考〕标记的公式会被剔除）
├── parts/Lxx.py              # 生成：每讲一个 part
├── .cache_formulas/          # 生成：公式图片缓存
└── scripts/                  # ← 本目录内容放这里
```

## 版式

- 每条公式：一行「**English（中文）**」标题（普通正文行、加粗 6.5 pt、左对齐）
  → 只含公式的细框 → 「式中」行；
- 标题里的〔备〕（备用公式）标记渲染时自动剥掉，只留公式名；
- 公式框左对齐，框宽随公式自然宽度；超过 `formulaimg.MAX_CM` 才等比缩到版心宽。
- 「式中」行：不截断、不加省略号（`trim_sym` 不再补点，`sheetbase.SYM_TAIL_DOTS` 会剥历史数据里的点）；
- 标题：`English（中文）` 一行，英文抄课件术语、中文可补口径；不写编号/页码/出处/`〔备〕`，纯文字不写 LaTeX，≤44 字符；章标题用 `--no-ch` 去掉「Ch N」。
- 条目类型：`F` 公式 / `T` 带 ▸ 的条目 / `TN` 无项目符、标签加粗，用来放和公式同等重要的流程注记
  （例：`("TN", r"**锁定 $t_1\to t_2$ 收益**：…")`，渲染出来像公式标题那一行）。
  行内公式的嵌套下标自动压平（`inline_scripts.flatten_nested`）；全表通用记号在末尾单独一行交代。

## 步骤

```bash
cd "<课程目录>"

# 1) 抽 parts（自动跳过 frontmatter exam: 不考 的讲次 + 说明以〔不考〕开头的公式）
python3 scripts/from_formula_sheets.py --write

# 2) 公式图片缓存（需要 playwright；只渲染新公式）
python3 scripts/render_formula_cache.py

# 3) docx → pdf → 自检（--no-ch：不收章节编号；--no-footer：不要末尾「套路/检查」两行）
bash scripts/build_pdf.sh --out cheat_sheet_A4.docx --no-ch --no-footer

# 4) 「式中」符号覆盖自查（列出公式里有、式中没解释的记号）
python3 scripts/audit_symbols.py
```

## 依赖

- Python 3：`python-docx`、`lxml`、`latex2mathml`、`PyMuPDF`、`playwright`
- LibreOffice（`soffice`）：docx → pdf
- KaTeX：设 `KATEX_DIR=/path/to/vendor/katex`，或把 `vendor/katex` 放到 `scripts/` 下
  （本 skill 自带 `scripts/vendor/katex`，MIT）

## 环境变量

| 变量 | 作用 |
|---|---|
| `CHEATSHEET_PYTHON` | 带 python-docx 的解释器（默认 `python3`） |
| `SOFFICE` | LibreOffice 可执行文件路径 |
| `KATEX_DIR` | KaTeX 目录 |

## 调整

- 公式表漏掉的公式 / 手写「式中」补充：改 `from_formula_sheets.py` 里的 `EXTRA`、`SUPPLEMENT_SYM`。
- 版面：`sheetbase.py` 的列宽 `COL_W`、`build_cheatsheet.py` 的 `FORMULA_PT`、`formulaimg.py` 的 `MAX_CM`。
- 2 页装不下：先用 `qa_pdf.py` 看哪栏溢出，再按 `references/cheat-sheet.md` 的压缩顺序删条目/压式中行。
