#!/usr/bin/env python3
"""给 `evaluate/output/` 下每个对局目录分配 8 位随机 id，写进该局的 `meta.json`。

覆盖三类对局：
- 完整对局：`evaluate/output/<对局名>/`
- 归档对局：`evaluate/output/_archive/old_v1.*/<对局名>/`
- CASE 对局：`evaluate/output/micro/CASE*/<run>/`

规则：
- id 是小写字母 + 数字的 8 位随机串，全库唯一；已有合法 id 的目录**不重写**（可反复运行）。
- 没有 `meta.json` 的目录（old_v1.0 有 11 个）会补一个最小 `meta.json`，只写 id 与对局名，不伪造材料。
- 保留原来的排版：多行 meta 用 2 空格缩进，单行 compact meta（micro）保持单行。
- 默认 dry-run，加 `--apply` 才落盘。

用法：
    python evaluate/tools/assign_match_ids.py            # 预览
    python evaluate/tools/assign_match_ids.py --apply    # 写入
"""
from __future__ import annotations

import argparse
import json
import re
import secrets
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'output'
ALPHABET = string.ascii_lowercase + string.digits
ID_RE = re.compile(r'^[a-z0-9]{8}$')
# 这两个不是对局材料：RL 复现输入（纯 json）与散落的旧回放导出目录由归档流程管。
NOT_MATCHES = {'hardup-repro-20261123'}
GROUPS = ('_archive', 'micro')


def match_dirs(root: Path) -> list[Path]:
    dirs = [p for p in sorted(root.iterdir())
            if p.is_dir() and p.name not in GROUPS and p.name not in NOT_MATCHES]
    for group in GROUPS:
        base = root / group
        if not base.is_dir():
            continue
        for case in sorted(p for p in base.iterdir() if p.is_dir()):
            dirs.extend(sorted(p for p in case.iterdir() if p.is_dir()))
    return dirs


def read_meta(path: Path) -> tuple[dict, str]:
    """读 meta.json，返回 (内容, 原始文本)；不存在时返回空 dict。"""
    if not path.is_file():
        return {}, ''
    text = path.read_text(encoding='utf-8-sig')
    return json.loads(text), text


def dump_meta(meta: dict, original: str) -> str:
    """按原文件排版写回：micro 的 meta 是单行 compact，完整/归档对局用 2 空格缩进。"""
    micro = meta.get('schema') == 'rwx-micro-evidence/1'
    if micro or (original and '\n' not in original.rstrip('\n')):
        return json.dumps(meta, ensure_ascii=False, separators=(',', ':')) + '\n'
    return json.dumps(meta, ensure_ascii=False, indent=2) + '\n'


def new_id(used: set[str]) -> str:
    while True:
        candidate = ''.join(secrets.choice(ALPHABET) for _ in range(8))
        if candidate not in used:
            return candidate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--root', type=Path, default=ROOT, help='evaluate/output 目录')
    parser.add_argument('--apply', action='store_true', help='真正写盘（默认只预览）')
    args = parser.parse_args(argv)

    dirs = match_dirs(args.root)
    loaded = []
    used: set[str] = set()
    kept = 0
    for directory in dirs:
        meta_path = directory / 'meta.json'
        meta, text = read_meta(meta_path)
        current = meta.get('id')
        if isinstance(current, str) and ID_RE.fullmatch(current) and current not in used:
            used.add(current)
            kept += 1
            continue
        loaded.append((directory, meta, text))

    for directory, meta, text in loaded:
        match_id = new_id(used)
        used.add(match_id)
        fresh = {'id': match_id}
        fresh.update({key: value for key, value in meta.items() if key != 'id'})
        if not meta:
            fresh.update({'schema': 1, 'version': 'match-meta-v1',
                          'generatedBy': 'evaluate/tools/assign_match_ids.py',
                          'match': directory.name})
        action = '新建 meta.json' if not meta else ('替换非法 id' if meta.get('id') else '补 id')
        print(f'{match_id}  {action}  {directory.relative_to(args.root)}')
        if args.apply:
            meta_path = directory / 'meta.json'
            temporary = meta_path.with_suffix('.json.tmp')
            temporary.write_text(dump_meta(fresh, text), encoding='utf-8')
            temporary.replace(meta_path)

    print(f'\n对局目录 {len(dirs)} 个：保留 {kept}，处理 {len(loaded)}'
          f'（{"已写盘" if args.apply else "预览，加 --apply 落盘"}）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
