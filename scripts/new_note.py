#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新建一讲课的知识点总结源文件骨架（只写骨架，内容要自己填）。

用法：
    python3 new_note.py --course "FIN 101" --course-zh 示例课程 \
        --lecture 3 --title 利率风险管理基础 --title-en "Basics of Interest Rate Risk Management" \
        --dir "课程目录/知识点总结"

不传 --dir 时写到当前目录。已存在同名文件会拒绝覆盖（--force 可强制）。
"""
import argparse
import datetime
import pathlib
import sys

TEMPLATE = """---
course: {course}
course_zh: {course_zh}
lecture: {lecture}
title: {title}
title_en: {title_en}
date: {date}
source_note: 依据第 {lecture} 章课件整理
---

本章解决的问题是……（用三到五句话说清：这一讲在课程中的位置、要回答的核心问题、以及它与
前后章节的关系。方法论一句话：公式的源头是什么。）

与本章相关的习题/案例（题号）已归入对应知识点：**Q?** 见 §……。

## 第一节标题

### 知识点 1：先讲清「是什么」

用两三句话定义这个概念，然后给出核心公式。每个公式都要能回答「多少钱、什么时候、按什么
利率折」。

$$ 公式写在这里 $$ {{#eq:first}} 一句话说明这条公式在算什么（会进文末的公式速查表）

| 符号 | 含义 | 说明 |
| --- | --- | --- |
| $x$ | 变量含义 | 单位／取值范围 |

公式怎么来的、为什么成立、什么时候会失效；再给一个带数字的例子。

### 知识点 2：与知识点 1 的关系

……

## 第二节标题

### 知识点 3

:::exercise 习题 · Problem Set X Q?
题目摘要（一两句），然后写解法与结论。公式照常写，步骤要能自己复算。
:::
"""


def main():
    ap = argparse.ArgumentParser(description="新建知识点总结源文件骨架")
    ap.add_argument("--course", required=True, help="课程号，如 FIN 101")
    ap.add_argument("--course-zh", default="", help="课程中文名")
    ap.add_argument("--lecture", required=True, help="讲次/章号（整数）")
    ap.add_argument("--title", required=True, help="本章中文名")
    ap.add_argument("--title-en", default="", help="本章英文名")
    ap.add_argument("--dir", default=".", help="输出目录（默认当前目录）")
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--force", action="store_true", help="允许覆盖已存在的文件")
    args = ap.parse_args()

    out_dir = pathlib.Path(args.dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"L{int(args.lecture):02d}_{args.title}.md"
    path = out_dir / name
    if path.exists() and not args.force:
        raise SystemExit(f"已存在：{path}（要覆盖加 --force）")

    path.write_text(TEMPLATE.format(
        course=args.course, course_zh=args.course_zh, lecture=args.lecture,
        title=args.title, title_en=args.title_en, date=args.date), encoding="utf-8")
    print(f"· 已创建  {path}")
    print("· 下一步  填内容 → python3 <skill>/scripts/build_notes.py "
          f"\"{path}\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())