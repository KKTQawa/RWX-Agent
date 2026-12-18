"""Build report2.md and report_metrics2.png from the full-match evaluations."""
import json
import re
import statistics
import subprocess
from collections import Counter
from pathlib import Path

from build_report_sections import config as match_config, q, ranks
from build_report_visuals import draw, iqr_mean, order_groups

EVALUATE = Path(__file__).resolve().parents[1]
OUTPUT = EVALUATE / "output"
AGENT_BATCH = "complete-20261211-opencode-go"
FOLLOWUP_BATCH = "complete-20261212-opencode-go"
HARDUP_BATCH = "complete-20261211-hardup-vs-hard"
HEADLESS_BATCH = "complete-20261212-dsh-headless"
HUMAN_BATCH = "complete-20261212-human"
HY4_BATCH = "complete-20261215-pi-hy4-flash"
QWEN_BATCH = "complete-20261215-pi-qwen3.8-flash-opencode-go"
PI_HY4 = "Pi + Hy4-flash"
PI_QWEN = "Pi + Qwen3.8-flash"
PI_BATCH_GROUPS = {HY4_BATCH: PI_HY4, QWEN_BATCH: PI_QWEN}
PI_MODELS = {PI_HY4: "Hy4-flash", PI_QWEN: "Qwen3.8-flash"}
HUMAN_MAPS = {"十字路口6p", "岩浆岛(去岛)4p", "火山(去岛)(8p)"}
SCORES = ("HOF", "PCOF", "LLCOC", "HLCOC", "RTRA")
WR_WEIGHT = 2
AGENTS = ("Pi", "OpenCode v2", "DSH", "CommandCode")
FOLLOWUP_AGENTS = ("OpenCode v2", "DSH")
HISTORICAL_BASELINES = ("人类", "NPC")
PANELS = [
    ("HOF / 100 ↑", "HOF", False, None),
    ("PCOF / 100 ↑", "PCOF", False, None),
    ("LLCOC / 100 ↑", "LLCOC", False, None),
    ("HLCOC / 100 ↑", "HLCOC", False, None),
    ("评分窗口（秒）↓", "windowSeconds", False, None),
    ("RTRA / 100 ↑", "RTRA", False, None),
]
MODEL = "Deepseek V4.1 Flash 1017"
PROVIDER = "opencode-go"
THINKING = "high"
THINKING_BY_GROUP = {PI_QWEN: "medium"}
REPORT_TOOL_NAMES = {"Pi": "Pi", "OpenCode v2": "Opencodev2", "DSH": "DSH",
                     "DSH Headless": "DSH Headless", "CommandCode": "Commandcode",
                     PI_HY4: "Pi", PI_QWEN: "Pi"}
LABELS = {"win": "胜", "defeat": "负", "draw": "平"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def new_groups():
    by_batch = {
        AGENT_BATCH: {agent: [] for agent in AGENTS},
        FOLLOWUP_BATCH: {agent: [] for agent in FOLLOWUP_AGENTS},
        HARDUP_BATCH: {"Hardup": []},
        HEADLESS_BATCH: {"DSH Headless": []},
        HUMAN_BATCH: {"Human": []},
        HY4_BATCH: {"Pi": []},
        QWEN_BATCH: {"Pi": []},
    }
    for saved in sorted(OUTPUT.glob("*/paper_metrics.json")):
        meta = read(saved.parent / "meta.json")
        evaluation = meta.get("evaluation", {})
        batch = evaluation.get("batch")
        if batch not in by_batch:
            continue
        row = read(saved)
        row["map"] = meta["map"]["name"]
        row["config"] = evaluation.get("configLabel") or match_config(dict(meta, _dir=saved.parent.name))
        if batch == HY4_BATCH:
            row["usage"] = meta["usage"]
        profile = "Hardup" if batch == HARDUP_BATCH else meta["tools"]["profile"]
        by_batch[batch][profile].append(row)
    expected_maps = {row["map"] for row in by_batch[AGENT_BATCH]["Pi"]}
    if len(expected_maps) != 12:
        raise ValueError("The original Pi batch must cover the 12 maps")
    groups = {}
    for batch, profiles in by_batch.items():
        for profile, rows in profiles.items():
            actual_maps = {row["map"] for row in rows}
            required_maps = HUMAN_MAPS if batch == HUMAN_BATCH else expected_maps
            if len(rows) != len(required_maps) or actual_maps != required_maps:
                raise ValueError(f"{batch} / {profile} has missing, duplicate, or unexpected maps")
            group = PI_BATCH_GROUPS.get(batch, "人类" if profile == "Human" else profile)
            groups.setdefault(group, []).extend(rows)
    return groups


def baseline_rows():
    report = (EVALUATE / "report.md").read_text(encoding="utf-8")
    baseline = report.split("\n### 人类\n", 1)[1].split("\n## CASE", 1)[0]
    human, npc = re.split(r"\n### NPC[^\n]*\n", baseline, maxsplit=1)
    rows = {}
    for label, section in zip(HISTORICAL_BASELINES, (human, npc)):
        rows[label] = []
        for line in section.splitlines():
            if not line.startswith("| `"):
                continue
            match_id, result, folder, map_name, config, _, _, llcoc, hlcoc, window, game = (
                value.strip() for value in line.strip("|").split("|")
            )
            rows[label].append(dict(id=match_id.strip("`"), match=folder, map=map_name,
                                    config=config, outcome={v: k for k, v in LABELS.items()}[result],
                                    metrics={"LLCOC": float(llcoc), "HLCOC": float(hlcoc),
                                             "WR": int(result == "胜")},
                                    windowSeconds=float(window.removesuffix(" s")),
                                    gameSeconds=None if game == "未记录" else float(game)))
    return rows


def score_baselines(groups):
    rows = [row for group in HISTORICAL_BASELINES for row in groups[group]]
    # Re-score the archived economy evidence with the same per-match HOF scale as the new matches.
    runner = """
const fs = require('node:fs');
const path = require('node:path');
const {scoreStage3V21} = require('./evaluate/score_stage_3_v21');
const {scoreEvents, defaultEconomy} = require('./evaluate/score_stage_3');
const {economySeconds} = require('./evaluate/score_stage_2');
const round = value => Number(value.toFixed(3));
(async () => {
  const result = {};
  for (const match of JSON.parse(fs.readFileSync(0, 'utf8'))) {
    const dir = path.resolve('evaluate/output', match);
    const stageDir = path.join(dir, 'stage_3');
    const summary = JSON.parse(fs.readFileSync(path.join(stageDir, 'summary.json'), 'utf8'));
    const economy = economySeconds(defaultEconomy(stageDir)).slice(0, Math.floor(summary.durationMs / 1000) + 1);
    const {breakdown} = scoreEvents([], summary, {}, economy);
    const hoarding = breakdown.find(item => item.family === 'STAGE3_FUNDS');
    const response = await scoreStage3V21(dir);
    result[match] = {metrics: {HOF: round(hoarding.cap - hoarding.deduction),
      PCOF: round(response.funds.singleMax - response.funds.deduction), RTRA: response.total},
      deductions: {AR: response.ambush.deduction, SR: response.barrage.deduction, IDL: response.grinder.deduction}};
  }
  console.log(JSON.stringify(result));
})().catch(error => { console.error(error.stack); process.exitCode = 1; });
"""
    result = subprocess.run(["node", "-e", runner], cwd=EVALUATE.parent,
                            input=json.dumps([row["match"] for row in rows]),
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    scores = json.loads(result.stdout)
    for row in rows:
        score = scores[row["match"]]
        row["metrics"].update(score["metrics"])
        row["deductions"] = score["deductions"]


def counts(rows):
    bins = Counter(row["outcome"] for row in rows)
    return [bins[outcome] for outcome in LABELS]


def values(rows, metric):
    return [row["metrics"][metric] for row in rows if row["metrics"][metric] is not None]


def table(headers, rows):
    return ["| " + " | ".join(headers) + " |",
            "| " + " | ".join("---" for _ in headers) + " |",
            *("| " + " | ".join(map(str, row)) + " |" for row in rows)]


def aggregate(label, nums):
    if not nums:
        return [label, "0/0", "—", "—", "—", "—", "—"]
    q1, q3 = q(nums, .25), q(nums, .75)
    inside = [value for value in nums if q1 <= value <= q3]
    mean = f"{statistics.mean(nums):.3f}/{statistics.mean(inside):.3f}" if inside else f"{statistics.mean(nums):.3f}/—"
    median = f"{statistics.median(nums):.3f}/{statistics.median(inside):.3f}" if inside else f"{statistics.median(nums):.3f}/—"
    return [label, f"{len(nums)}/{len(inside)}", mean, median, f"{q1:.3f}–{q3:.3f}",
            f"{max(nums):.3f}", f"{min(nums):.3f}"]


def group_title(group):
    if group in REPORT_TOOL_NAMES:
        model = PI_MODELS.get(group, MODEL)
        thinking = THINKING_BY_GROUP.get(group, THINKING)
        return f"{REPORT_TOOL_NAMES[group]} + {model}({PROVIDER},{thinking})"
    return group


def usage_table(rows):
    usage = [row["usage"] for row in rows]
    mean = lambda key: statistics.mean(row[key] for row in usage)
    total = lambda key: sum(row[key] for row in usage)
    return table(["指标", "12 局统计"], [
        ["Input Tokens (Avg.)", f"{mean('inputTokens'):,.2f}"],
        ["Output Tokens (Avg.)", f"{mean('outputTokens'):,.2f}"],
        ["Output Reasoning Tokens (Avg.)", f"{mean('reasoningTokens'):,.2f}"],
        ["Cache Hit Rate", f"{total('cacheReadTokens') / total('inputTokens'):.2%}"],
        ["Peak Context (Max.)", f"{max(row['peakContextTokens'] for row in usage):,} tokens"],
        ["LLM Calls (Avg.)", f"{mean('llmCalls'):.2f}"],
        ["Tool Calls (Avg.)", f"{mean('toolCalls'):.2f}"],
        ["Execution Time (Avg.)", f"{mean('executionMs') / 1000:.2f} s"],
        ["Inference Latency (Avg.)", f"{total('inferenceMs') / total('llmCalls') / 1000:.3f} s"],
    ])


def report(groups):
    lines = ["# 评测统计报告", "", "## 完整对局", "",
             "![完整对局指标分布与胜负构成](report_metrics2.png)", "", "### 总览（IQR 内均值）", ""]
    lines += table(["组别", "局数", *SCORES, "WR", "胜 / 负 / 平"], [
        [group_title(group), len(rows), *(display_score(iqr_mean(values(rows, metric))) for metric in SCORES),
         f"{statistics.mean(values(rows, 'WR')):.2%}", " / ".join(map(str, counts(rows)))]
        for group, rows in groups.items()
    ])
    lines += ["", "分组按 HOF、PCOF、LLCOC、HLCOC 的 IQR 内均值及全组胜率 WR 计秩。"
              f"WR 权重为 {WR_WEIGHT}，其余四项各为 1，并列比较 LLCOC。"
              "NPC 合并两批脚本基线。人类和 NPC 的 HLCOC 记 0。 [指标说明](REPORT_METRICS.md)"]
    for group, rows in groups.items():
        wins, defeats, draws = counts(rows)
        lines += ["", f"### {group_title(group)}", "", "#### 总表", "",
                  f"WR **{wins / len(rows):.2%}**（{wins} 胜 / {defeats} 负 / {draws} 平）", ""]
        aggregates = [aggregate(f"{metric} / 100 ↑", values(rows, metric)) for metric in SCORES]
        for key, label in (("windowSeconds", "评分窗口（秒）"), ("gameSeconds", "游戏时长（秒）")):
            aggregates.append(aggregate(label, [row[key] for row in rows if row[key] is not None]))
        lines += table(["指标", "样本数（全部 / IQR）", "平均数（全部 / IQR）", "中位数（全部 / IQR）",
                        "IQR（Q1–Q3）", "极大值", "极小值"], aggregates)
        ordered = rank_matches(rows)
        lines += ["", "#### 逐局明细", ""]
        lines += table(["对局 ID", "胜负", "地图", "对局配置",
                        *SCORES, "评分窗口（秒）", "游戏时长（秒）"], [
            [f"[{row['id']}](<output/{row['match']}/meta.json>)", LABELS[row["outcome"]], row["map"], row["config"],
             *(display_score(row["metrics"][metric]) for metric in SCORES),
             display_score(row["windowSeconds"]), display_score(row["gameSeconds"])]
            for row in ordered
        ])
        short = [row["map"] for row in rows if row["metrics"]["HLCOC"] is None and row["windowSeconds"] < 300]
        if short:
            lines += ["", f"{'、'.join(short)}的评分窗口不足 300 秒，HLCOC 按现行规则留空。"]
        if group == PI_HY4:
            lines += ["", "#### Pi 会话用量与时延", "", *usage_table(rows), "",
                      "Input 包含缓存读写，缓存命中率按全部输入 token 加权。Peak Context 取单次请求的最大输入加输出。"
                      "Output 包含推理 token。Tool Calls 按 Pi 记录的外层工具调用计数。"
                      "Execution Time 从评测提示发出算到最终回复写入。"
                      "Inference Latency 按模型调用的完整响应耗时计算，含一条用量为零的失败请求。"]
    lines += ["", "### RTRA 子项", "",
              "各列为全部样本的平均扣分 / 中位扣分 / 最大扣分。IDL 为较宽松的增补扣分项，"
              "仅对超出宽限期的有效危险区内建造者损失计分。", ""]
    lines += table(["组别", "AR / 50", "SR / 50", "IDL / 100"], [
        [group_title(group), *(deduction_summary(rows, item) for item in ("AR", "SR", "IDL"))]
        for group, rows in groups.items()
    ])
    (EVALUATE / "report2.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def display_score(value):
    return "—" if value is None else f"{value:.3f}"


def deduction_summary(rows, item):
    scores = [row["deductions"][item] for row in rows]
    return " / ".join(f"{value:.3f}" for value in (statistics.mean(scores), statistics.median(scores), max(scores)))


def rank_matches(rows):
    columns = [ranks([row["metrics"][key] if row["metrics"][key] is not None else -1
                      for row in rows], True) for key in SCORES[:4]]
    wr_ranks = ranks([row["metrics"]["WR"] for row in rows], True)
    return [rows[index] for index in sorted(range(len(rows)), key=lambda index: (
        sum(column[index] for column in columns) + WR_WEIGHT * wr_ranks[index],
        -rows[index]["metrics"]["LLCOC"],
        rows[index]["id"],
    ))]


def plotted_groups(groups):
    colors = {"Pi": "#1f77b4", "OpenCode v2": "#f28e2b", "DSH": "#2a9d8f", "CommandCode": "#d1495b",
              "DSH Headless": "#7b61a8", PI_HY4: "#ad6b32", PI_QWEN: "#b65794",
              "人类": "#8d99ae", "NPC": "#5c6370"}
    labels = {"人类": "人类（参照）", "NPC": "NPC（参照）"}
    outcomes = {"win": "胜利", "defeat": "战败", "draw": "平局"}
    plotted = []
    for group, rows in groups.items():
        reference = group in labels
        tool = "Pi" if group in PI_MODELS else group
        label = labels.get(group, f"{tool} · {PI_MODELS.get(group, MODEL)}")
        thinking = THINKING_BY_GROUP.get(group, THINKING)
        plotted.append(dict(
            group=group, label=label, sub="" if reference else f"{PROVIDER} · {thinking}",
            color=colors[group], ref=reference,
            rows=[dict(row["metrics"], windowSeconds=row["windowSeconds"], outcome=outcomes[row["outcome"]])
                  for row in rows],
        ))
    return plotted


if __name__ == "__main__":
    groups = new_groups()
    baselines = baseline_rows()
    score_baselines(baselines)
    groups["人类"].extend(baselines["人类"])
    groups["NPC"] = baselines["NPC"] + groups.pop("Hardup")
    plotted = order_groups(plotted_groups(groups), PANELS, iqr_mean, wr_weight=WR_WEIGHT)
    report({group["group"]: groups[group["group"]] for group in plotted})
    draw(plotted, panels=PANELS, out_file=EVALUATE / "report_metrics2.png", statistic=iqr_mean, mean_lines=True,
         show_right_counts=False, wr_weight=WR_WEIGHT, win_title="WR（胜负构成）",
         title=f"完整对局指标分布与胜负构成（WR 权重 {WR_WEIGHT}，HOF、PCOF、LLCOC、HLCOC 各 1）")
