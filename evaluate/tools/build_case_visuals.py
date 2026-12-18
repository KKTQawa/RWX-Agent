"""One combined chart for the `## CASE` block of evaluate/report.md.

Seven metric columns + the CASE1/CASE4 win-share bar column. CASE1's three loss
ratios share one column as three 1/3-height strips per row (so a column rank of 1
is 1/3 each inside it); the win column stacks CASE1 over CASE4 at 1/2 each.
"""
import importlib.util
import os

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

_SPEC = importlib.util.spec_from_file_location(
    "bc", os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_case_sections.py"))
bc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(bc)

OUT_FILE = bc.ROOT / "evaluate" / "report_case_metrics.png"

COLORS = {"Pi + DeepSeek V4.1 Flash(opencode,high)": "#1f77b4",
          "Pi + DeepSeek V4.1 Flash-latest(commandcode,high)": "#4f9ad6",
          "Opencodev2 + DeepSeek V4.1 Flash-latest(commandcode,high)": "#f28e2b",
          "DSH + DeepSeek V4.1 Flash-latest(commandcode,high)": "#2a9d8f",
          "Commandcode + DeepSeek V4.1 Flash(opencode,high)": "#d1495b",
          "DSH + DeepSeek V4.1 Flash(opencode,high)": "#2a9d8f",
          "Codex + GPT-6.2 Sol(openai-official,medium)": "#7b5ea7",
          "人类": "#8d99ae",
          "脚本基线": "#5c6370"}

C1, C2, C3, C4 = "CASE1-duel", "CASE2-LTE", "CASE3-Transport", "CASE4-Retreat"


def only(case, get, higher):
    return lambda r: (get(r), higher) if r["case"] == case else None


def rate(r):
    return (r["alive"] / r["mechs"], True) if r.get("mechs") else None


def hp_loss(r):
    return (sum(r["hp"]) / r["max_hp"], False) if r.get("mechs") else None


def shield_loss(r):
    return (sum(r["shield"]) / r["max_shield"], False) if r.get("mechs") else None


# 一列 = 一个指标；`sub` 的成员平分这一列的权重，mini 列按 offsets 在行内竖排
# `w=0` 的列照样画，但不参与行序：两个分数列移到最左，胜率列留在最右
PANELS = [
    dict(w=0, sub=[("CASE1 分数 / 100 ↑", only(C1, lambda r: r["score"], True), True)]),
    dict(w=0, sub=[("CASE4 分数 / 100 ↑", only(C4, lambda r: r["score"], True), True)]),
    dict(mini=True, w=.5, offsets=(.30, 0, -.30),
         sub=[("存活率 a/b ↑", rate, True),
              ("血量损失率 x4/X4 ↓", hp_loss, False),
              ("护盾损失率 y4/Y4 ↓", shield_loss, False)]),
    dict(sub=[("CASE2 完成目标用时（秒）↓", only(C2, lambda r: r["seconds"], False), False)]),
    dict(sub=[("CASE3 完成目标用时（秒）↓", only(C3, lambda r: r["seconds"], False), False)]),
    dict(sub=[("CASE4 完成目标用时（秒）↓", only(C4, lambda r: r["seconds"], False), False)]),
    dict(bar=True, w=0, sub=[("CASE1 胜率", C1, True), ("CASE4 胜率", C4, True)]),
]


def key(g):
    return g["title"]


def series(group, sel):
    out = []
    for r in group["rows"]:
        got = sel(r)
        if got is not None and isinstance(got[0], (int, float)):
            out.append(float(got[0]))
    return out


def share(group, case):
    sub = [r for r in group["rows"] if r["case"] == case]
    if not sub:
        return None
    return sum(1 for r in sub if r["win"]) / len(sub)


def ranks(values, higher):
    """名次 1 = 最好：higher 真取大、假取小（用时类越短越好）；无数据排最后一名。"""
    have = {k: v for k, v in values.items() if v is not None}
    order = sorted(have, key=lambda k: have[k], reverse=higher)
    last = len(have) + 1
    return {k: (order.index(k) + 1 if k in have else last) for k in values}


def panel_ranks(groups, panel):
    """列内各子指标各自求秩后等权平均（三率 1/3，两条胜率 1/2）。"""
    parts = []
    for title, sel, higher in panel["sub"]:
        if panel.get("bar"):
            parts.append(ranks({key(g): share(g, sel) for g in groups}, higher))
        else:
            med = {key(g): (st.median(series(g, sel)) if series(g, sel) else None) for g in groups}
            parts.append(ranks(med, higher))
    out = {}
    for g in groups:
        got = [p[key(g)] for p in parts if key(g) in p]
        out[key(g)] = sum(got) / len(got) if got else None
    return out


def order_groups(groups):
    """行序 = 有权重列名次的加权平均（部队损失列 0.5，三个用时列各 1；分数列与胜率列 w=0 只画不排）。"""
    per_panel = [(p, panel_ranks(groups, p)) for p in PANELS]
    total = {}
    for g in groups:
        got = [(p.get("w", 1), r[key(g)]) for p, r in per_panel
               if p.get("w", 1) and r.get(key(g)) is not None]
        total[key(g)] = (sum(w * v for w, v in got) / sum(w for w, _ in got)) if got else 9e9
    return sorted(groups, key=lambda g: (total[key(g)], key(g)))


def glyphs(ax, y, values, color, scale):
    if not values:
        return
    q1, q3 = bc.q(values, .25), bc.q(values, .75)
    inside = [x for x in values if q1 <= x <= q3] or values  # N<=2 的 IQR 修剪会清空
    lw = lambda w: max(w * scale, .45)
    ms = lambda m: max(m * scale, 1.8)
    ax.plot([min(values), max(values)], [y, y], color=color, lw=lw(1), alpha=.55, zorder=1)
    ax.fill_betweenx([y - .22 * scale, y + .22 * scale], q1, q3, color=color, alpha=.85, lw=0, zorder=2)
    ax.plot([st.median(values)] * 2, [y - .26 * scale, y + .26 * scale], color="#111", lw=lw(2.2), zorder=4)
    ax.plot([st.median(inside)] * 2, [y - .26 * scale, y + .26 * scale], color="#111", lw=lw(1.2),
            ls=(0, (2, 2)), zorder=4)
    ax.plot(st.mean(values), y, "D", ms=ms(7), mfc="#111", mec="#111", zorder=6)
    ax.plot(st.mean(inside), y, "D", ms=ms(6), mfc="white", mec="#111", mew=lw(1.2), zorder=5)
    ax.plot(values, y + np.linspace(-.32 * scale, .32 * scale, len(values)), "o", ms=ms(3), color=color,
            mec="#333", mew=max(.4 * scale, .25), alpha=.9, zorder=3)


def style(ax, title, scale=1.0):
    ax.set_title(title, fontsize=7.6 if scale < 1 else 10, pad=4 if scale < 1 else 8,
                 linespacing=1.35)
    ax.grid(axis="x", ls=":", color="#d6d6d6", lw=.8)
    ax.tick_params(axis="x", labelsize=6.5 if scale < 1 else 8)
    ax.tick_params(axis="y", length=0, labelsize=7)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)


PALETTE = ["#1f77b4", "#4f9ad6", "#f28e2b", "#d1495b", "#2a9d8f", "#7b5ea7", "#b07aa1",
           "#8d99ae", "#5c6370", "#9c755f"]


def draw(groups):
    groups = order_groups(groups)
    fallback = {t: PALETTE[i % len(PALETTE)] for i, t in enumerate(sorted(key(g) for g in groups))}
    colour = lambda g: COLORS.get(key(g)) or fallback[key(g)]
    n = len(groups)
    ys = np.arange(n)[::-1]
    fig = plt.figure(figsize=(25, 1.35 * n + 3.4))
    gs = fig.add_gridspec(1, len(PANELS), width_ratios=[1] * (len(PANELS) - 1) + [1.55], wspace=.42)

    ax0 = None
    for i, panel in enumerate(PANELS[:-1]):
        ax = fig.add_subplot(gs[0, i])
        mini = bool(panel.get("mini"))
        for y, g in zip(ys, groups):
            for j, (title, sel, higher) in enumerate(panel["sub"]):
                dz = panel["offsets"][j] if mini else 0.0
                glyphs(ax, y + dz, series(g, sel), colour(g), .333 if mini else 1.0)
        if mini:
            style(ax, "CASE1 部队损失（自上而下）\n存活率 a/b · 血量 x4/X4 · 护盾 y4/Y4", .333)
            ax.set_xlim(0, 1)
            ax.set_xticks([0, .25, .5, .75, 1])
            ax.set_xticklabels(["0", ".25", ".5", ".75", "1"])
        else:
            style(ax, panel["sub"][0][0])
        ax.set_ylim(-.62, n - .38)
        if ax0 is None:
            ax0 = ax
        else:
            ax.sharey(ax0)

    ax0.set_yticks(ys)
    ax0.set_yticklabels([])
    for y, g in zip(ys, groups):
        ax0.annotate(f'{g["title"]}（N={len(g["rows"])}）', xy=(0, y), xycoords=("axes fraction", "data"),
                     ha="right", va="center", fontsize=8.4, xytext=(-6, 0),
                     textcoords="offset points")

    # 最右：CASE1（上）/ CASE4（下）两条堆叠胜率条拼成一格
    ax = fig.add_subplot(gs[0, len(PANELS) - 1], sharey=ax0)
    for y, g in zip(ys, groups):
        for dz, case, tag in ((.17, C1, "C1"), (-.17, C4, "C4")):
            sub = [r for r in g["rows"] if r["case"] == case]
            if not sub:
                continue
            win = sum(1 for r in sub if r["win"])
            drew = sum(1 for r in sub if r["draw"])
            loss = len(sub) - win - drew
            left = 0.0
            for count, color, ink in ((win, "#2ca02c", "#1a1a1a"),
                                      (drew, "#ff7f0e", "#1a1a1a"),
                                      (loss, "#d62728", "white")):
                part = count / len(sub) * 100
                if part <= 0:
                    continue
                ax.barh(y + dz, part, left=left, color=color, height=.27, edgecolor="white", lw=.6)
                if part >= 16:
                    ax.text(left + part / 2, y + dz, f"{part:.0f}%", ha="center", va="center",
                            color=ink, fontsize=6)
                left += part
            ax.text(101, y + dz, f"{tag} {win}/{drew}/{loss}", va="center", fontsize=6.5, color="#333")
    ax.set_yticks([])
    ax.set_xlim(0, 113)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("对局占比（%）", fontsize=9)
    ax.set_title("胜率构成（上 CASE1 / 下 CASE4）", fontsize=10, pad=8)
    ax.grid(axis="x", ls=":", color="#d6d6d6", lw=.8, zorder=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)

    handles = [plt.Line2D([], [], color="#999", lw=1, label="最小–最大"),
               plt.Line2D([], [], color="#999", lw=7, alpha=.85, label="IQR (Q1–Q3)"),
               plt.Line2D([], [], color="#111", lw=2.2, label="中位数（全部样本）"),
               plt.Line2D([], [], color="#111", lw=1.2, ls=(0, (2, 2)), label="中位数（仅 IQR 内）"),
               plt.Line2D([], [], color="#111", marker="D", ls="", ms=7, label="均值（全部样本）"),
               plt.Line2D([], [], color="#111", marker="D", mfc="white", mec="#111", ls="", ms=6,
                          label="均值（仅 IQR 内）")]
    handles += [plt.Rectangle((0, 0), 1, 1, color=c) for c in ("#2ca02c", "#ff7f0e", "#d62728")]
    labels = [h.get_label() for h in handles[:6]] + ["胜", "平", "负"]
    fig.legend(handles, labels, loc="lower center", ncol=9, frameon=False, fontsize=8.5,
               bbox_to_anchor=(.5, .012))
    fig.suptitle("CASE：各 harness 指标分布（各轴按箭头方向更好，用时越短越好；行序 = 加权平均名次："
                 "CASE1 部队损失 0.5 / CASE2·3·4 用时各 1；分数列（最左）与胜率列（最右）权重 0、只画不排序；"
                 "CASE1 三率各占该列 1/3、两条胜率各 1/2；缺数据排最后一名）", fontsize=12.5, y=.995)
    fig.subplots_adjust(left=.215, right=.995, top=.918, bottom=.095)
    fig.savefig(OUT_FILE, dpi=150)
    plt.close(fig)
    print("wrote", OUT_FILE)


def main():
    rows = bc.load()
    groups = [dict(title=t, rows=[r for r in rows if r["title"] == t])
              for _, t in sorted({r["group"] for r in rows})]
    print("groups:", [(g["title"], len(g["rows"])) for g in groups])
    draw(groups)


if __name__ == "__main__":
    main()
