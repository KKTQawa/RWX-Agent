"""One combined chart for evaluate/report.md: six metric small-multiples + the
win/draw/loss stacked bar on the far right."""
import importlib.util
import os
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
import statistics as st

for _cand in ("Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Source Han Sans SC"):
    if any(_cand == f.name for f in fm.fontManager.ttflist):
        matplotlib.rcParams["font.sans-serif"] = [_cand, "DejaVu Sans"]
        break
matplotlib.rcParams["axes.unicode_minus"] = False

SPEC = importlib.util.spec_from_file_location(
    "br", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_report_sections.py"))
br = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(br)

OUT_PNG = br.ROOT / "evaluate"
OUT_FILE = OUT_PNG / "report_metrics.png"

# (harness, 副标题：提供方 · 推理档, section heading, colour, is-reference)
HARNESS = [
    ("Pi · DeepSeek V4.1 Flash", "opencode · high",
     "### Pi + DeepSeek V4.1 Flash(opencode,high)", "#1f77b4", False),
    ("Pi · DeepSeek V4.1 Flash-latest", "command-code · high",
     "### Pi + DeepSeek V4.1 Flash-latest(commandcode,high)", "#4f9ad6", False),
    ("CommandCode · DeepSeek V4.1 Flash-latest", "command-code · high",
     "### Commandcode + DeepSeek V4.1 Flash-latest(commandcode,high)", "#d1495b", False),
    ("OpenCode v2 · DeepSeek V4.1 Flash-latest", "command-code · high",
     "### Opencodev2 + DeepSeek V4.1 Flash-latest(commandcode,high)", "#f28e2b", False),
    ("DSH · DeepSeek V4.1 Flash-latest", "command-code · high",
     "### DSH + DeepSeek V4.1 Flash-latest(commandcode,high)", "#2a9d8f", False),
    ("人类（参照）", "", "### 人类", "#8d99ae", True),
    ("NPC Hard-up（参照）", "", "### NPC", "#5c6370", True),
]

PANELS = [("资金 v2 保留分（30 − 扣分）↑", "f2", True, 30.0),
          ("资金 v3 保留分（30 − 扣分）↑", "f3", True, 30.0),
          ("流畅度 / 100 ↑", "flu", False, None),
          ("Stage1 v2 / 100 ↑", "s1", False, None),
          ("评分窗口（秒）↓", "win", False, None),
          ("Stage3 v2.1 总分 / 100 ↑", "s3v3", False, None)]


def group_rows(rows):
    out = []
    for label, sub, heading, color, ref in HARNESS:
        pred = br.SECTIONS[heading]
        got = [r for r in rows if pred(r["meta"], r)]
        if got:
            out.append(dict(label=label, sub=sub, color=color, ref=ref, rows=got))
    return out


def metric(group, key, flip, base):
    vals = []
    for r in group["rows"]:
        v = r[key]
        if isinstance(v, (int, float)):
            vals.append(base - v if flip else v)
    return vals


def q(a, p):
    a = sorted(a)
    pos = (len(a) - 1) * p
    lo = int(pos)
    hi = min(lo + 1, len(a) - 1)
    return a[lo] + (a[hi] - a[lo]) * (pos - lo)


def inside_iqr(samples):
    if not samples:
        return []
    q1, q3 = q(samples, .25), q(samples, .75)
    return [sample for sample in samples if q1 <= sample <= q3]


def iqr_mean(samples):
    inside = inside_iqr(samples)
    return st.mean(inside) if inside else None


def order_groups(groups, panels=PANELS, statistic=st.median, *, wr_weight=0):
    """按前四项的组统计量及指定权重的全样本胜率计秩，并列时比较第三项。"""
    fields = panels[:4]
    weights = [1] * len(fields)
    if wr_weight:
        weights.append(wr_weight)
    key = lambda g: f'{g["label"]}|{g["sub"]}'
    scores = {}
    for g in groups:
        series = [metric(g, field, flip, base) for _, field, flip, base in fields]
        scores[key(g)] = [statistic(samples) if samples else None for samples in series]
        if wr_weight:
            scores[key(g)].append(st.mean(metric(g, "WR", False, None)))
    rank_sum = {}
    for g in groups:
        ranks = []
        for j, weight in enumerate(weights):
            col = [scores[key(x)][j] for x in groups if scores[key(x)][j] is not None]
            mine = scores[key(g)][j]
            rank = len(col) + 1 if mine is None else sorted(col, reverse=True).index(mine) + 1
            ranks.append(weight * rank)
        rank_sum[key(g)] = sum(ranks)
    flu = {key(g): scores[key(g)][2] for g in groups}
    return sorted(groups, key=lambda g: (rank_sum[key(g)], -(flu[key(g)] or 0)))


def draw(groups, *, panels=PANELS, out_file=OUT_FILE, statistic=st.median, mean_lines=False, show_right_counts=True,
         wr_weight=0,
         title=("完整对局：各 harness 指标分布 + 胜负构成（各轴按标题箭头方向更好，用时越短越好；"
                "行序 = 四项指标中位数的平均名次，并列比流畅度；缺数据按最后一名）"),
         win_title="胜负构成（按 Score=(胜+0.5×平)/局数）"):
    groups = order_groups(groups, panels, statistic, wr_weight=wr_weight)
    n = len(groups)
    ys = np.arange(n)[::-1]
    fig = plt.figure(figsize=(25, 1.15 * n + 3.1))
    gs = fig.add_gridspec(1, len(panels) + 1,
                          width_ratios=[1] * len(panels) + [1.55], wspace=.42)
    axes = [fig.add_subplot(gs[0, i]) for i in range(len(panels))]
    for ax in axes[1:]:
        ax.sharey(axes[0])

    for ax, (panel_title, field, flip, base) in zip(axes, panels):
        for y, g in zip(ys, groups):
            v = metric(g, field, flip, base)
            if not v:
                continue
            q1, q3 = q(v, .25), q(v, .75)
            inside = inside_iqr(v)
            col = "#c3c7cf" if g["ref"] else g["color"]
            ax.plot([min(v), max(v)], [y, y], color=col, lw=1, alpha=.55, zorder=1)
            ax.fill_betweenx([y - .22, y + .22], q1, q3, color=col, alpha=.85, lw=0, zorder=2)
            if mean_lines:
                ax.plot([st.mean(v)] * 2, [y - .26, y + .26], color="#111", lw=2.8,
                        ls=(0, (2, 2)), zorder=4)
                ax.plot(st.median(v), y, "D", ms=8, mfc="white", mec="#111", mew=1.2, zorder=5)
                if inside:
                    ax.plot([st.mean(inside)] * 2, [y - .26, y + .26], color="#111", lw=2, zorder=4)
                    ax.plot(st.median(inside), y, "D", ms=6, mfc="#111", mec="#111", zorder=6)
            else:
                ax.plot([st.median(v)] * 2, [y - .26, y + .26], color="#111", lw=2.2, zorder=4)
                ax.plot(st.mean(v), y, "D", ms=7, mfc="#111", mec="#111", zorder=6)
                if inside:
                    ax.plot([st.median(inside)] * 2, [y - .26, y + .26], color="#111", lw=1.2,
                            ls=(0, (2, 2)), zorder=4)
                    ax.plot(st.mean(inside), y, "D", ms=6, mfc="white", mec="#111", mew=1.2, zorder=5)
            ax.plot(v, y + np.linspace(-.32, .32, len(v)), "o", ms=3, color=col,
                    mec="#333", mew=.4, alpha=.9, zorder=3)
        ax.set_title(panel_title, fontsize=10, pad=8)
        ax.grid(axis="x", ls=":", color="#d6d6d6", lw=.8)
        ax.tick_params(axis="x", labelsize=8)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)

    axes[0].set_yticks(ys)
    axes[0].set_yticklabels([])
    axes[0].tick_params(axis="y", length=0)
    for y, g in zip(ys, groups):
        axes[0].annotate(f'{g["label"]}（N={len(g["rows"])}）', xy=(0, y), xycoords=("axes fraction", "data"),
                         ha="right", va="bottom", fontsize=9.5, xytext=(-7, 3),
                         textcoords="offset points")
        if g["sub"]:
            axes[0].annotate(f"（{g['sub']}）", xy=(0, y), xycoords=("axes fraction", "data"),
                             ha="right", va="top", fontsize=7.2, color="#555",
                             xytext=(-7, -3), textcoords="offset points")
    axes[0].set_ylim(-.6, n - .4)

    # 最右：胜负堆叠
    ax = fig.add_subplot(gs[0, len(panels)], sharey=axes[0])
    for y, g in zip(ys, groups):
        c = Counter(r["outcome"] for r in g["rows"])
        total = sum(c.values())
        left = 0.0
        for count, color, name in ((c.get("胜利", 0), "#2ca02c", "胜"),
                                   (c.get("平局", 0), "#ff7f0e", "平"),
                                   (c.get("战败", 0), "#d62728", "负")):
            share = count / total * 100 if total else 0
            if share <= 0:
                continue
            ax.barh(y, share, left=left, color=color, height=.62, edgecolor="white", lw=1)
            if share >= 7:
                narrow = not show_right_counts and share < 13
                label = f"{count}\n{share:.0f}%" if narrow else f"{count} ({share:.0f}%)"
                ax.text(left + share / 2, y, label, ha="center", va="center",
                        color="#1a1a1a" if color in ("#2ca02c", "#ff7f0e") else "white",
                        fontsize=8 if narrow else 9)
            left += share
        if show_right_counts:
            ax.text(102, y, f"N={total}", va="center", fontsize=9, color="#333")
    ax.set_yticks([])
    ax.set_xlim(0, 113 if show_right_counts else 100)
    ax.set_xlabel("对局占比（%）", fontsize=9)
    ax.set_title(win_title, fontsize=10, pad=8)
    ax.grid(axis="x", ls=":", color="#d6d6d6", lw=.8, zorder=0)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    handles = [plt.Line2D([], [], color="#999", lw=1, label="最小–最大"),
               plt.Line2D([], [], color="#999", lw=7, alpha=.85, label="IQR (Q1–Q3)"),
               plt.Line2D([], [], color="#111", lw=2.2, label="中位数（全部样本）"),
               plt.Line2D([], [], color="#111", lw=1.2, ls=(0, (2, 2)), label="中位数（仅 IQR 内）"),
               plt.Line2D([], [], color="#111", marker="D", ls="", ms=7, label="均值（全部样本）"),
               plt.Line2D([], [], color="#111", marker="D", mfc="white", mec="#111", ls="", ms=6,
                          label="均值（仅 IQR 内）")]
    if mean_lines:
        handles[2:] = [
            plt.Line2D([], [], color="#111", lw=2.8, ls=(0, (2, 2)), label="均值（全部样本）"),
            plt.Line2D([], [], color="#111", lw=2, label="均值（仅 IQR 内）"),
            plt.Line2D([], [], color="#111", marker="D", mfc="white", mec="#111", ls="", ms=8,
                       label="中位数（全部样本）"),
            plt.Line2D([], [], color="#111", marker="D", mfc="#111", mec="#111", ls="", ms=6,
                       label="中位数（仅 IQR 内）"),
        ]
    handles += [plt.Rectangle((0, 0), 1, 1, color=c) for c in ("#2ca02c", "#ff7f0e", "#d62728")]
    labels = [h.get_label() for h in handles[:6]] + ["胜", "平", "负"]
    fig.legend(handles, labels, loc="lower center", ncol=9, frameon=False, fontsize=8.5,
               bbox_to_anchor=(.5, .012))
    fig.suptitle(title, fontsize=12.5, y=.995)
    fig.subplots_adjust(left=.145, right=.995, top=.925, bottom=.10)
    fig.savefig(out_file, dpi=150)
    plt.close(fig)
    print("wrote", out_file)


def main():
    rows = br.load()
    groups = group_rows(rows)
    print("groups:", [(g["label"], g["sub"], len(g["rows"])) for g in groups])
    draw(groups)


if __name__ == "__main__":
    main()
