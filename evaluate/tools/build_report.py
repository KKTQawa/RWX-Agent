#!/usr/bin/env python3
"""重建 `evaluate/report.md` 里的 Pi + DeepSeek V4.1 Flash 完整对局统计。

读 `evaluate/output/_v2-summary.json`（当前批语料）、每局 `meta.json` 与 `stage_3/score.json`、
`extra/score.json`、`_v21-summary.json`，生成：
1. 总表：8 行 × 4 统计 + IQR（Q1/Q3，线性插值）；
2. 明细：按**秩和法（Borda）升序**（第一名在最前）。

排序方向是本文件的核心约定，改动前先看 `RANK_METRICS`：资金 v2 / v3 是**扣分（越小越好）**，
流畅度 / Stage1 v2 是**得分（越大越好）**；四项各自按“越好名次越前”给秩，并列取平均秩，
秩和升序；秩和相同按流畅度降序。`self_check()` 会对每一对样本断言方向，方向写反直接抛错。

    python evaluate/tools/build_report.py            # 预览
    python evaluate/tools/build_report.py --apply    # 写 evaluate/report.md
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'output'
REPORT = ROOT / 'report.md'

# (字段, 表头, 方向说明, 是否越大越好)；前四项参与秩和，后四项只作参考/记录
RANK_METRICS = [('f2', '资金 v2 扣分 / 30', '扣分，越低越好', False),
                ('f3', '资金 v3 扣分 / 30', '扣分，越低越好', False),
                ('flu', '流畅度 得分 / 100', '得分，越高越好（附加分）', True),
                ('s1', 'Stage1 v2 得分 / 100', '得分，越高越好', True)]
EXTRA_METRICS = [('win', '时长 · 评分窗口（秒）', '—', None),
                 ('game', '时长 · 游戏（秒）', '—', None),
                 ('total', '总分 v2.1 得分 / 100', '得分，越高越好（参考）', True),
                 ('s3v3', 'Stage3 v2.1 得分 / 100', '得分，越高越好（参考）', True)]
COLUMNS = RANK_METRICS + EXTRA_METRICS


def norm(value) -> str:
    return ''.join(character for character in str(value).lower() if character.isalnum())


def quantile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * p
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def ranks(values: list[float], higher_better: bool) -> list[float]:
    """秩：越好越靠前；并列取平均秩（1 起）。"""
    order = sorted(range(len(values)), key=lambda index: values[index], reverse=higher_better)
    out = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        average = (start + 1 + end + 1) / 2
        for position in range(start, end + 1):
            out[order[position]] = average
        start = end + 1
    return out


def self_check(rows: list[dict]) -> None:
    """逐对断言：A 在某项上更好 ⇔ A 的该项秩更小。方向写反会在这里炸掉。"""
    for key, _, _, higher in RANK_METRICS:
        values = [row[key] for row in rows]
        got = ranks(values, higher)
        for left in range(len(rows)):
            for right in range(len(rows)):
                better = values[left] > values[right] if higher else values[left] < values[right]
                if better and not got[left] < got[right]:
                    raise AssertionError(f'{key}: 方向或秩错误 {values[left]} vs {values[right]} -> '
                                         f'{got[left]} vs {got[right]}')
        best = min(range(len(rows)), key=lambda index: got[index])
        wants = max(values) if higher else min(values)
        assert values[best] == wants, f'{key}: 秩 1 不是最优值'
        print(f'OK {key:5s} 秩1={values[best]:g} 方向={"越大越好" if higher else "越小越好"}')


def load_rows() -> list[dict]:
    summary = json.loads((OUTPUT / '_v2-summary.json').read_text(encoding='utf-8'))
    rows21 = {row['relativePath']: row
              for row in json.loads((OUTPUT / '_v21-summary.json').read_text(encoding='utf-8'))['rows']}
    rows = []
    for entry in summary['evaluated']:
        if entry['archive'] != 'current':
            continue
        folder = entry['relativePath']
        meta = json.loads((OUTPUT / folder / 'meta.json').read_text(encoding='utf-8'))
        if str((meta.get('tools') or {}).get('profile', '')).lower() != 'pi':
            continue
        if norm('deepseek v4.1 flash') not in [norm(model.get('id')) for model in (meta.get('models') or [])]:
            continue
        row21 = rows21[folder]
        stage3 = json.loads((OUTPUT / folder / 'stage_3' / 'score.json').read_text(encoding='utf-8'))
        extra = json.loads((OUTPUT / folder / 'extra' / 'score.json').read_text(encoding='utf-8'))
        funds_v2 = next((item.get('deduction') for item in stage3.get('breakdown', [])
                         if item.get('family') == 'STAGE3_FUNDS'), None)
        rows.append(dict(id=meta.get('id'), path=folder, map=(meta.get('map') or {}).get('name') or folder,
                         material=extra.get('material'),
                         outcome=(meta.get('result') or {}).get('label') or '未记录',
                         f2=funds_v2, f3=row21.get('fundsV3'), flu=extra.get('fluency'),
                         s1=entry.get('scores', {}).get('stage1v2'), s3v3=row21.get('stage3V3'),
                         win=row21.get('windowSeconds'), game=(meta.get('timing') or {}).get('gameSeconds'),
                         total=row21.get('totalV21')))
    for key, _, _, higher in RANK_METRICS:
        rows_seen = [row[key] for row in rows]
        assert all(isinstance(value, (int, float)) for value in rows_seen), f'{key} 有缺值'
    scores = [ranks([row[key] for row in rows], higher) for key, _, _, higher in RANK_METRICS]
    for row, *columns in zip(rows, *scores):
        row['ranks'] = columns
        row['rank_sum'] = sum(columns)
    rows.sort(key=lambda row: (row['rank_sum'], -row['flu'], -row['total'], row['id']))
    return rows


def render(rows: list[dict]) -> str:
    counts = Counter(row['outcome'] for row in rows)
    result_line = f"{counts.get('胜利', 0)} 胜 / {counts.get('战败', 0)} 负 / {counts.get('平局', 0)} 平"
    table = ['| 指标（满分 / 上限） | 方向 | 样本数（w/o IQR） | 平均数（w/o IQR） | 中位数（w/o IQR） | '
             'IQR 范围（Q1–Q3） | 极大值 | 极小值 |',
             '|---|---|---|---|---|---|---|---|']
    for key, label, direction, _ in COLUMNS:
        values = [row[key] for row in rows if isinstance(row[key], (int, float))]
        q1, q3 = quantile(values, .25), quantile(values, .75)
        # 去掉 IQR 之外的数据（含端点）后的子集：左侧数字是全集，右侧是子集。
        inside = [value for value in values if q1 <= value <= q3]
        table.append(f'| {label} | {direction} | {len(values)}/{len(inside)} | '
                     f'{statistics.mean(values):.3f}/{statistics.mean(inside):.3f} | '
                     f'{statistics.median(values):.3f}/{statistics.median(inside):.3f} | '
                     f'{q1:.3f}–{q3:.3f} | {max(values):.3f} | {min(values):.3f} |')
    detail = ['| 名次 | 秩和 | 单项秩 v2/v3/流畅/St1 | 对局 id | 胜负 | 对局目录 | 地图 | 资金 v2 /30 | '
              '资金 v3 /30 | 流畅度 /100 | Stage1 v2 /100 | 评分窗口 | 游戏时长 |',
              '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for position, row in enumerate(rows, 1):
        game = f"{row['game']:.1f}" if isinstance(row['game'], (int, float)) else '未记录'
        rank_text = ' / '.join(f'{value:g}' for value in row['ranks'])
        detail.append(f"| {position} | {row['rank_sum']:g} | {rank_text} | `{row['id']}` | {row['outcome']} | "
                      f"{row['path']} | {row['map']} | {row['f2']:.3f} | {row['f3']:.3f} | {row['flu']:.3f} | "
                      f"{row['s1']:.3f} | {row['win']} s | {game} |")
    live = sum(1 for row in rows if row['material'] == 'live')
    return f"""# 评测统计报告

> 本文件是评测统计信息表格的唯一存放处（2026-12-01 起约定）。网页（`web/`）只做逐局展示，统计数据一律写这里，不往 HTML 里加统计表。
> 由 `evaluate/tools/build_report.py` 生成，重新统计请改脚本再跑，不要手改表。

## Pi + DeepSeek V4.1 Flash · 完整对局统计

### 口径

- **语料**：`evaluate/output/_v2-summary.json` 中 `archive=current` 的完整对局（2026-12-01 抹掉 1 局后共 62 局）；筛 `meta.json` 里 `tools.profile` 为 `Pi` 且 `models[].id` 为 `deepseek-v4.1-flash` 的局，共 **{len(rows)} 局（{result_line}）**。每局目录名带 8 位 `id`，下表用它引用。
- **资金 v2 = 扣分 / 上限 30**：`stage_3/score.json` 的 `STAGE3_FUNDS`，越大越差。
- **资金 v3 = 扣分 / 上限 30**：`score_v21.json`（v2.1）的 `fundsV3`，越大越差。
- **流畅度 = 得分 / 100**：`extra/score.json` 的 `fluency`，越高越好；附加分，不计入总分。
- **Stage1 v2 = 得分 / 100**：`stage_1_v2/score.json`，越高越好；v2.1 沿用。
- **时长**：评分窗口 = `score_v21.windowSeconds`；游戏时长 = `meta.timing.gameSeconds`。
- **总分 v2.1 / Stage3 v2.1 = 得分 / 100**：只作对照，不属于本次要求的 4 项指标。
- **明细排序 = 秩和法（Borda）**：4 项指标**方向不同**——资金 v2 / v3 是扣分（越小越好，最小值秩 1），流畅度 / Stage1 v2 是得分（越大越好，最大值秩 1）；各自按“越好名次越前”给秩，并列取**平均秩**；四项秩相加后**升序**（秩和最小即第一名）。秩和相同则**流畅度降序**，再按总分降序、id 升序兜底。
- **IQR 范围**：给出 Q1–Q3 覆盖的区间（`x–y`），四分位按线性插值（`(n−1)·p`，与 numpy 默认一致）。
- **样本数 / 平均数 / 中位数标 `（w/o IQR）`**：写成 `全集/子集`，左侧是全部局，右侧是**只保留落在 Q1–Q3 闭区间内**的局（IQR 之外的极值被去掉）后重算的值。

### {len(rows)} 局 · 8 行 × 4 统计 = 32 个数值 + IQR 范围

胜负：{result_line}

{chr(10).join(table)}

### 逐局明细（{len(rows)} 局，按秩和升序 = 第一名在最前）

{chr(10).join(detail)}

### 备注

- **{live} 局是旧材料**（`Magma-Island-(4p)-20261107--09-46_pi` / `--21-50_pi`，2026-11-07 录制，工具栏已统一记作 `Pi`）：流畅度材料是 `live`（无坐标），μ/CV 与原生材料局不可直接比较，流畅度分数仍按同一公式；这两局的 `timing.gameSeconds` 是 2026-12-01 按 `replay/*.summary.txt` 的帧数（68,665 / 146,063 ticks × 16 ms = 1098.64 / 2337.008 s）补录的。
- 资金 v2 里多局恰好 8.000 是单次资金事件满档（每事件 8 分 × 严重度），不是缺值或常数；它们因此同秩（并列取平均秩）。
- 时长不参与秩和（只作记录与参考），秩和与名次只看 4 项指标。
- 数据不重算分数：读自已归档的 `evaluate/output/<局>/...` 与两份 summary；新增或删除对局后重跑本脚本。
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    rows = load_rows()
    self_check(rows)
    text = render(rows)
    print(f'{len(rows)} 局，第一名 {rows[0]["id"]}（秩和 {rows[0]["rank_sum"]:g}）')
    if args.apply:
        REPORT.write_text(text, encoding='utf-8', newline='\n')
        print(f'wrote {REPORT.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
