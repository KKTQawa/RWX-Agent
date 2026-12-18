#!/usr/bin/env python3
"""规范 `evaluate/output` 里对局目录名：`<地图-时间>_<模型>_<工具>_<对局 id>`。

修复三类历史遗留：
- 有工具没模型（`..._codex_4hywk5rf`）
- 有工具没 id（`..._pi`）
- NPC 用的是旧工具名（`scriptai` → `npc-hardup`）

`human` / `npc-hardup` 没有模型，只有 `_<工具>_<id>`。
默认 dry-run，`--apply` 才落盘；同步改 meta.json 与所有汇总产物的路径段。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assign_match_ids import match_dirs  # noqa: E402
from rename_matches_with_ids import (ARTIFACTS, rename_inner,  # noqa: E402
                                     replace_segments, ROOT)

STAMP = re.compile(r'^(.*-\d{8}--\d{2}-\d{2})_(.+)$')
ID8 = re.compile(r'^[a-z0-9]{8}$')
MATCH_ID = re.compile(r'^(?:[a-z0-9]{8}|M\d+)$')
TOOL_ALIAS = {'scriptai': 'npc-hardup'}
TOOLS = {'pi', 'dsh', 'commandcode', 'opencodev2', 'human', 'scriptai',
         'npc-hardup', 'codex', 'openchamber', 'claude-code'}
NO_MODEL = {'human', 'npc-hardup'}


def slug(text: str) -> str:
    """模型显示名 -> 目录里用的 slug（DeepSeek V4.1 Flash -> deepseek-v4.1-flash）。"""
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9.]+', '-', text.lower())).strip('-')


def split_name(name: str):
    """剥出 (base, model, tool)。兼容 `<base>_<tool>[_<id>]` 与 `<base>_<model>_<tool>[_<id>]`。"""
    m = STAMP.match(name)
    if not m:
        return None, None, None
    base, rest = m.group(1), m.group(2)
    if MATCH_ID.match(rest.rsplit('_', 1)[-1]) and '_' in rest:
        rest = rest.rsplit('_', 1)[0]
    tool = rest.rsplit('_', 1)[-1]
    if tool not in TOOLS:
        return base, None, None
    model = rest[:-(len(tool) + 1)] or None
    return base, model, TOOL_ALIAS.get(tool, tool)


def meta_of(d: Path) -> dict:
    p = d / 'meta.json'
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding='utf-8-sig'))


def target_name(d: Path):
    meta = meta_of(d)
    base, name_model, tool = split_name(d.name)
    if not base or not tool:
        return None
    if tool in NO_MODEL:
        model = None
    else:
        models = meta.get('models') or []
        raw = name_model or next((str(m.get('id')) for m in models
                                  if isinstance(m.get('id')) and m.get('id')), None)
        if not raw:
            return None
        model = slug(raw)
    mid = meta.get('id')
    if not (isinstance(mid, str) and ID8.match(mid)):
        return None
    parts = [base] + ([model] if model else []) + [tool, mid]
    name = '_'.join(parts)
    return None if name == d.name else name


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--root', type=Path, default=ROOT)
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args(argv)

    plan, skipped = [], []
    for d in match_dirs(args.root):
        new = target_name(d)
        if new is None:
            if split_name(d.name)[2] is None:
                skipped.append((d, '无法解析'))
            continue
        plan.append((d, d.name, new))
    print(f'{len(plan)} 个目录待改名，{len(skipped)} 个跳过')
    for d, why in skipped:
        print(f'  跳过 {d.name}：{why}')
    for d, old, new in plan[:5]:
        print(f'  {old}\n    -> {new}')
    if not args.apply:
        print('\n（预览，加 --apply 落盘）')
        return 0

    for d, old, new in plan:
        rename_inner(d, old, new, True)
        d.rename(d.with_name(new))
        rewrite_meta(d.with_name(new), old, new)
    print(f'已改名 {len(plan)} 个目录')

    touched = 0
    for name in ARTIFACTS:
        p = args.root / name
        if not p.is_file():
            continue
        text = p.read_text(encoding='utf-8')
        upd = text
        for _, old, new in plan:
            upd = replace_segments(upd, old, new)
        if upd != text:
            p.write_text(upd, encoding='utf-8', newline='')
            touched += 1
    for cfg in sorted((args.root.parent / 'micro').glob('*/config.json')):
        text = cfg.read_text(encoding='utf-8')
        upd = text
        for _, old, new in plan:
            upd = replace_segments(upd, old, new)
        if upd != text:
            cfg.write_text(upd, encoding='utf-8', newline='')
            touched += 1
    print(f'{touched} 个汇总/配置文件已更新路径')
    return 0


def rewrite_meta(d: Path, old: str, new: str) -> bool:
    p = d / 'meta.json'
    if not p.is_file():
        return False
    text = p.read_text(encoding='utf-8-sig')
    upd = replace_segments(text, old, new)
    if upd != text:
        p.write_text(upd, encoding='utf-8', newline='\n')
        return True
    return False


if __name__ == '__main__':
    sys.exit(main())
