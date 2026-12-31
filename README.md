# lecture-kp-notes

把课程材料（课件 PDF、习题、考试与案例）整理成「一讲两份」的复习材料，输出可直接打印的 A4 PDF：

1. **知识点总结**（4—8 页）：每个公式配符号逐项含义 + 一两句解释，文字型知识点单列，习题归到对应知识点，文末习题索引 + 术语表。
2. **公式表**（2—3 页）：只留「公式 + 一句说明 + 式中符号含义」，每条公式自动加细线小框，可直接拼 cheat sheet。
   可选给公式打考点状态标记（〔必考〕/〔可能考〕/〔了解〕/〔不考〕/〔基础〕），整条公式按状态上色。
3. **cheat sheet（可选，2 页）**：把全部公式表压成 A4 双面三栏细框；〔不考〕公式自动剔除。见 `references/cheat-sheet.md`。

一讲两份，**不做课程级合集**。论文式排版：A4 单栏、宋体正文、全黑、booktabs 三线表、KaTeX 真排版、单文件离线可用。

## 安装

```bash
git clone https://github.com/DAweiD1/lecture-kp-notes.git ~/.agents/skills/lecture-kp-notes
# Claude Code 用户也可以软链一份
ln -s ~/.agents/skills/lecture-kp-notes ~/.claude/skills/lecture-kp-notes
```

依赖：

```bash
python3 -m pip install pymupdf playwright
python3 -m playwright install chromium      # 用本机 Chrome 打印 PDF

# 可选：cheat sheet 阶段还需要
python3 -m pip install python-docx lxml latex2mathml
# 以及 LibreOffice（soffice，用于 docx -> pdf）
```

KaTeX 已随仓库附带（`scripts/vendor/katex/`，MIT），不需要 LaTeX、不需要联网。

## 快速开始

```bash
SKILL=~/.agents/skills/lecture-kp-notes

# 0) 扫课件：逐页文字 + 逐页位图（公式多为图片，必须看位图）
python3 $SKILL/scripts/scan_slides.py 课件.pdf --out .build/scan

# 1) 建源文件骨架
python3 $SKILL/scripts/new_note.py --course "FIN 101" --course-zh 示例课程 \
    --lecture 1 --title 现值与久期 --title-en "Present Value and Duration" \
    --dir "课程目录/知识点总结"

# 2) 写内容后构建知识点总结
python3 $SKILL/scripts/build_notes.py "课程目录/知识点总结/L01_现值与久期.md"

# 3) 从同一份源文件抽公式表
python3 $SKILL/scripts/formula_sheet.py \
    "课程目录/知识点总结/L01_现值与久期.md" --out-dir "课程目录/公式表"
```

产物：

- `知识点总结/out/<课程号>_L01_现值与久期_知识点总结.pdf`
- `公式表/out/<课程号>_L01_现值与久期_公式表.pdf`
- 构建目录 `.build/<文件名>/`：`preview.html`（单文件离线预览）+ `qa/page-XX.png`（逐页位图，交付前必须人工看）

## 目录

```
lecture-kp-notes/
├── SKILL.md                 主说明：工作流程、写作硬规则、版式、常见坑
├── references/
│   ├── syntax.md            源文件语法（frontmatter / 公式 / 交叉引用 / 习题块 / :::pagebreak）
│   ├── authoring-guide.md   写作规范（公式三件套、篇幅控制、习题归位）
│   ├── layout-spec.md       版式参数（compact / formulas / full 三档，公式框与分页）
│   └── qa-checklist.md      验收清单与故障排查
├── scripts/
│   ├── build_notes.py       Markdown → HTML → PDF + 自检（主入口）
│   ├── mdrender.py          解析、编号、交叉引用、公式框、pagebreak
│   ├── katexkit.py          KaTeX 内联（离线）
│   ├── scan_slides.py       课件 PDF → 逐页文字 + 位图
│   ├── new_note.py          新建一讲的源文件骨架
│   ├── formula_sheet.py     从知识点总结抽公式表
│   └── vendor/katex/        KaTeX 资源（MIT）
├── examples/                完整样例（一份源文件，两种产物）
├── LICENSE
└── THIRD-PARTY-NOTICES.md
```

## 和 bilingual-slide-handout 的分工

| | lecture-kp-notes | [bilingual-slide-handout](https://github.com/DAweiD1/bilingual-slide-handout) |
|---|---|---|
| 产物 | 按知识点重排的复习总结 + 公式表 | 逐页「截图 + 翻译 + 讲解」对照讲义 |
| 素材 | 课件 + 习题 + 考试 + 板书 | 只有课件 PDF |
| 用途 | 复习、速记、做题、拼 cheat sheet | 精读原文、逐页对照 |

## 复习时怎么搭配

- **练习**　用 [course-exercise-bank](https://github.com/DAweiD1/course-exercise-bank) 按题练习，遇到不熟悉的公式再回看对应知识点。
- **排版**　把选中的公式按 [handwritten-notes-codex](https://github.com/DAweiD1/handwritten-notes-codex) 的 JSON 格式整理成手写风格速查页。
- **归档**　每讲的原课件、总结和错题可以一起放在[全知领域知识库](https://github.com/DAweiD1/OmniRealm)的「学业 → 课程」里。

## 开源与脱敏

- 不要提交课件原文 PDF/PPT、习题与答案原件、学生名单/成绩、任何 token 或密钥。
- `.gitignore` 已排除构建产物与 PDF；提交前用 `git status` 再确认一遍。
- 示例文件使用 `FIN 101` / `示例课程` 这类占位，不含真实课程号、学校名或个人信息。

## License

MIT。KaTeX 部分见 `THIRD-PARTY-NOTICES.md`。