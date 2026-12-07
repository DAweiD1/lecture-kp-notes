#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把一份公式表里的考点状态标记（〔必考〕〔可能考〕〔了解〕〔不考〕〔基础〕）
按 `{#eq:id}` 同步到另一份公式表 / 知识点总结。

用途：`formula_sheet.py` 从「知识点总结」重新抽取公式表时，手写的考点标记会丢；
重抽后用本脚本从旧公式表恢复。也可以把状态从公式表 sync 回知识点总结。

用法：
    # 单文件
    python3 sync_status.py --from 旧/公式表/L02.md --to 新公式表/L02.md

    # 批量（按文件名配对）
    python3 sync_status.py --from-dir 旧/公式表 --to-dir 新/公式表

    # 只看会改什么、不写文件
    python3 sync_status.py --from a.md --to b.md --dry-run
"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import mdrender  # noqa: E402

EQ = re.compile(r"\{#eq:([A-Za-z0-9_]+)\}")
ANY_MARK = re.compile(r"^〔(?:必考|可能考|了解|不考|基础)〕")


def apply_status(target_text, smap):
    """在 target 里给匹配到的公式补/换前置状态标记；返回 (新文本, 改动数, 未匹配 id 列表)。"""
    lines = target_text.split("\n")
    changed = 0
    hit = set()
    for i, line in enumerate(lines):
        if "$$" not in line:
            continue
        m = EQ.search(line)
        if not m:
            continue
        eid = m.group(1)
        marker = smap.get(eid)
        if not marker:
            continue
        hit.add(eid)
        m2 = ANY_MARK.match(line[m.end():].lstrip())
        if m2:
            if m2.group(0) == marker:
                continue
            rest = line[m.end():].lstrip()
            rest = rest[m2.end():].lstrip()
            lines[i] = line[:m.end()] + " " + marker + rest
            changed += 1
        else:
            lines[i] = line[:m.end()] + " " + marker + line[m.end():].lstrip()
            changed += 1
    missing = [eid for eid in smap if eid not in hit]
    return "\n".join(lines), changed, missing


def sync_file(ref, target, dry_run=False):
    ref_text = pathlib.Path(ref).read_text(encoding="utf-8")
    smap = mdrender.status_map(ref_text)
    if not smap:
        print("· %s 里没有状态标记，跳过" % pathlib.Path(ref).name)
        return 0
    tpath = pathlib.Path(target)
    new_text, changed, missing = apply_status(tpath.read_text(encoding="utf-8"), smap)
    print("· %s → %s：改 %d 条" % (pathlib.Path(ref).name, tpath.name, changed))
    if missing:
        print("  未在目标里找到的 id：%s" % "、".join(missing))
    if changed and not dry_run:
        tpath.write_text(new_text, encoding="utf-8")
    return changed


def main():
    ap = argparse.ArgumentParser(description="同步公式表的考点状态标记")
    ap.add_argument("--from", dest="ref", help="参考文件（带标记）")
    ap.add_argument("--to", dest="target", help="目标文件")
    ap.add_argument("--from-dir", help="参考目录（批量，按文件名配对）")
    ap.add_argument("--to-dir", help="目标目录（批量）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.ref and args.target:
        sync_file(args.ref, args.target, args.dry_run)
        return 0
    if args.from_dir and args.to_dir:
        total = 0
        for ref in sorted(pathlib.Path(args.from_dir).glob("L*.md")):
            target = pathlib.Path(args.to_dir) / ref.name
            if not target.exists():
                print("· 跳过（目标不存在）：%s" % target)
                continue
            total += sync_file(ref, target, args.dry_run)
        print("合计改 %d 条" % total)
        return 0
    raise SystemExit("用法见 --help：需要 --from/--to 或 --from-dir/--to-dir")


if __name__ == "__main__":
    sys.exit(main())
