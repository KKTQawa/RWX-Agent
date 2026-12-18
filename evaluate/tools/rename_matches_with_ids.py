#!/usr/bin/env python3
"""把 `evaluate/output` 里每个对局的目录名改成 `<旧名>_<8 位 id>`，并同步所有引用它的路径。

配套 `assign_match_ids.py`（先分配 id，再跑本脚本）。做三件事：
1. 目录改名：对局目录本身 + 目录内与旧名同名的子目录（如 `events-live/<旧名>`）；
2. `meta.json` 里的路径：只改“路径段”形式的旧名（后面紧跟 `\\` `/` 或字符串结尾），
   不动 `<旧名>.replay` / `commands-<旧名>.txt` 这类**文件名**引用（内层文件名保持不变）；
3. 汇总产物里的同一套路径段替换：`_v2-summary.json`、`_extra-summary.*`、`_final-scores.*`、
   `_v21-*`、`_stage3-v2-*`、以及 `evaluate/micro/CASE*/config.json` 的 baseline `run` 值。

默认 dry-run，`--apply` 才落盘。可重复运行：已经带 `_<id>` 的目录跳过。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assign_match_ids import match_dirs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1] / 'output'
SEPARATORS = '\\/"[], \n\t\r'
ARTIFACTS = ('_v2-summary.json', '_extra-summary.json', '_final-scores.json', '_v21-summary.json',
             '_extra-summary.csv', '_final-scores.csv', '_funds-v2-intervals.csv',
             '_funds-v2-summary.csv', '_stage3-v2-ambush-detail.csv', '_stage3-v2-barrage-detail.csv',
             '_stage3-v2-summary.csv', '_stage3-v2-detail.md', '_v21-detail.csv', '_v21-summary.md')


def replace_segments(text: str, old: str, new: str) -> str:
    """只替换作为“路径段”出现的 old：前一个字符是分隔符，后一个字符是分隔符或结尾。"""
    out, index = [], 0
    while True:
        hit = text.find(old, index)
        if hit < 0:
            out.append(text[index:])
            return ''.join(out)
        before = text[hit - 1] if hit else ''
        after = text[hit + len(old)] if hit + len(old) < len(text) else ''
        if (hit == 0 or before in SEPARATORS) and (not after or after in SEPARATORS):
            out.append(text[index:hit])
            out.append(new)
            index = hit + len(old)
        else:
            out.append(text[index:hit + len(old)])
            index = hit + len(old)


def meta_id(directory: Path) -> str | None:
    path = directory / 'meta.json'
    if not path.is_file():
        return None
    match_id = json.loads(path.read_text(encoding='utf-8-sig')).get('id')
    return match_id if isinstance(match_id, str) and len(match_id) == 8 else None


def rename_inner(directory: Path, old: str, new: str, apply: bool) -> list[str]:
    """目录内与旧名同名的子目录跟着改；文件不动（`<旧名>.replay` 等仍是有效引用）。"""
    done = []
    for current, dirs, _ in os.walk(directory, topdown=False):
        for name in dirs:
            if name == old:
                path = Path(current) / name
                done.append(str(path.relative_to(directory)))
                if apply:
                    path.rename(path.with_name(new))
    return done


def rewrite_meta(directory: Path, old: str, new: str) -> bool:
    path = directory / 'meta.json'
    if not path.is_file():
        return False
    text = path.read_text(encoding='utf-8-sig')
    updated = replace_segments(text, old, new)
    if updated == text:
        return False
    path.write_text(updated, encoding='utf-8', newline='\n')
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)

    plan = []
    for directory in match_dirs(args.root):
        match_id = meta_id(directory)
        if not match_id:
            print(f'跳过（没有 id）：{directory.relative_to(args.root)}')
            continue
        if directory.name.endswith(f'_{match_id}'):
            continue
        plan.append((directory, directory.name, f'{directory.name}_{match_id}'))
    if not plan:
        print('没有需要改名的对局目录。')
        return 0

    renamed = 0
    for directory, old, new in plan:
        inner = rename_inner(directory, old, new, args.apply)
        if args.apply:
            directory.rename(directory.with_name(new))
        print(f'{old}  ->  {new}' + (f'  [内部同名子目录 {len(inner)} 个]' if inner else ''))
        renamed += 1
        if args.apply:
            rewrite_meta(directory.with_name(new), old, new)

    if not args.apply:
        print(f'\n{renamed} 个目录待改名（预览，加 --apply 落盘）')
        return 0

    touched = 0
    for name in ARTIFACTS:
        path = args.root / name
        if not path.is_file():
            continue
        text = path.read_text(encoding='utf-8')
        updated = text
        for _, old, new in plan:
            updated = replace_segments(updated, old, new)
        if updated != text:
            path.write_text(updated, encoding='utf-8', newline='')
            touched += 1
    micro = args.root.parent / 'micro'
    for config in sorted(micro.glob('*/config.json')):
        text = config.read_text(encoding='utf-8')
        updated = text
        for _, old, new in plan:
            updated = replace_segments(updated, old, new)
        if updated != text:
            config.write_text(updated, encoding='utf-8', newline='')
            touched += 1
    print(f'{renamed} 个目录已改名，{touched} 个汇总/配置文件已更新路径')
    return 0


if __name__ == '__main__':
    sys.exit(main())
