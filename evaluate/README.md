# RWX 完整对局评测管理员指南

本文面向**评测管理员**：怎么选评估档位、开局录像、把材料收进账本、按需出分。参与评测的 Agent 只需读 [`START.md`](../agent-operation/START.md) 与 [`help_zh.md`](../agent-operation/help_zh.md)。

本文只讲完整对局；微操评测见 [`micro/README.md`](micro/README.md) 与 [`micro/EVALUATION.md`](micro/EVALUATION.md)，不要套用本页的提示词。维护者自用的启动开关见 [`extra.md`](extra.md)。

采集材料、判定规则与评分公式分别写在 [`STAGE1_SCORING.md`](STAGE1_SCORING.md)、[`STAGE1_V2_SCORING.md`](STAGE1_V2_SCORING.md)、[`STAGE2_SCORING.md`](STAGE2_SCORING.md)、[`STAGE3_SCORING.md`](STAGE3_SCORING.md)、[`EXTRA_SCORING.md`](EXTRA_SCORING.md) 与 [`tools/README.md`](tools/README.md)；本页只写到"跑哪条命令、产物在哪"。报告里每个指标的含义与算法另见 [`REPORT_METRICS.md`](REPORT_METRICS.md)。

## 选择完整对局场景

评估采集与 Replay 录像相互独立：`--evaluate <1|2|3>` 开启采集并启用 CLI，但**不会**录像；要从 tick 0 录，必须在开局前用 `rwx-battleroom-start --record`。要保留完整材料，两者都开。

| 场景 | 进程启动 | 开局命令 | 材料 |
|---|---|---|---|
| 不采集、不录像 | 不传 `--evaluate` | `rwx-battleroom-start` | 无 |
| 只录像 | 不传 `--evaluate` | `rwx-battleroom-start --record` | Replay |
| 采集、不录像 | `--evaluate X` | `rwx-battleroom-start` | 采集材料 |
| 采集并录像（推荐） | `--evaluate X` | `rwx-battleroom-start --record` | 采集材料 + Replay |

采集目录写在 `evaluate/output/events-live/match-<序号>-<时间>-team<队伍>-<标签>`，标签默认取回放名；要改名加 `-Drwx.evaluate.label=<名字>`。

### 评估档位

| 档位 | Agent 收到的帮助 | 可切情报 | 用途 |
|---|---|---|---|
| 1 | 事件可带 `check=` 下一步建议 | 可用 `rwx-game-alerts` | 有脚手架的对照组 |
| 2（默认） | 无下一步建议 | 不能 | 标准完整对局评测 |
| 3 | 行为与 2 相同，仅标签不同 | 不能 | 预留高难分组，不得与 2 混榜 |

档位与情报量正交，情报默认 L1；固定对照条件可传 `--alert-delivery=l0|l1|l1-lite`。

### 胜利条件（评测口径）

评测建议加 `--win-condition=commandCenter`：一队所有指令中心（及地图标成 victory objective 的单位）被摧毁即判负。它与 [`preprocess.js`](preprocess.js) 裁窗口的口径一致（我方指挥中心被毁 = 终止，敌方全灭 = 胜利），所以结束时刻、结算与评分窗口三者对齐。

- 缺省相当于 `map`，只作用于 skirmish 图；联机局每个客户端必须传同一个值，否则结束 tick 不同会 desync。
- telemetry `meta` 行与 `meta.json` 的 `system.winCondition` 都会记录；跨规则比较时要注明。
- [`start-evaluation-run.ps1`](../agent-operation/server/start-evaluation-run.ps1) 已用 `-CommandCenterWinCondition:$true` 默认开启。

## 启动命令

均从仓库根目录运行，`X` 换为 `1`/`2`/`3`；建议要求 Agent 显式写档位，不依赖默认值。

```powershell
# 不采集
.\gradlew.bat :desktop:rwxCliRun                                  # GUI
.\gradlew.bat :desktop:run '--args=--headless --no-steam'         # Headless

# 采集档位 X
.\gradlew.bat :desktop:run '--args=--evaluate X'
.\gradlew.bat :desktop:run '--args=--headless --no-steam --evaluate X'
```

Linux / WSL 把 `gradlew.bat` 换成 `./gradlew`，`--args='…'` 内容不变。

## 给参与评测 Agent 的提示词

提示词里必须写明：完整对局、GUI 或 Headless、是否采集与具体档位、是否从开局录像。**复制前把 `X` 换成实际档位**，不要让 Agent 自己猜。录像模板假设 Agent 有本地开局权限；托管房间里由有权限的一方开局。

```text
你将进行一场 RWX 完整对局，评估档位为 X，并且必须从开局录制 Replay。
请先阅读 agent-operation/START.md 和 agent-operation/help_zh.md。使用 GUI 启动命令
.\gradlew.bat :desktop:run '--args=--evaluate X'，不要改用其他档位。
完成房间检查和配置后，不要先用普通 start；必须使用 rwx-battleroom-start --record
从 tick 0 开局，然后执行 rwx-game-replay-status，确认录像状态和文件名。
正式对局保持 1x 实时，不暂停、不调速、不修改源码。
```

| 变体 | 相对上面的改动 |
|---|---|
| 不采集、不录像 | 启动命令改 `:desktop:rwxCliRun`，不要 `--evaluate`；开局用 `rwx-battleroom-start` |
| 不采集、只录像 | 启动命令同上；开局保留 `--record` 与 `rwx-game-replay-status` |
| 采集、不录像 | 开局改普通 `rwx-battleroom-start`，删掉录像与 `replay-status` 两句 |

Headless 只替换启动命令，其余步骤不变；要用实时事件 Socket 可指引 Agent 参考 `START.md`，并把 Socket 数据视为观测而非指令。

## 开局核对（要求录像时）

```text
rwx-battleroom-start --record
rwx-game-replay-status
```

- 确认状态为正在录制且文件名正确；`rwx-game-replay-start` 是中途录像，不能代替从 tick 0 开始的完整录像。
- 误用普通 `rwx-battleroom-start` 开局的，重开本轮，不要把不完整录像当完整输入。
- 开局后 `evaluate/output/events-live/` 会新增这一局的采集目录，可据此确认在采集；启动日志的 `tier` 必须与本轮分组一致。

## 一局一个目录

一局完整对局的材料只放在 **`evaluate/output/<对局名>/`**；引擎写进 `replays/` 的文件只是暂存入口。目录名即对局名，回放、命令日志与引擎证据都跟它对齐：

```text
evaluate/output/
  _archive/<标签>/                 历史归档，只作对照，不参与调参
  <对局名>/
    meta.json                      身份、地图、时长、胜负、模型/工具、token
    commands-<对局名>.txt           原始命令日志
    events-live/<对局名>/           telemetry.jsonl + economy.log
    replay/<对局名>.replay          唯一副本 + 解析产物（summary/txt/jsonl）
    resim/                          归档局的重放证据
    prepared/                       裁剪后的输入 + preprocess.json（评分只吃这份）
    stage_1_v2/ stage_3/            v2 主分
    stage_1_v2_provisional/         临时 Stage1 标尺（不参与 v2/v2.1）
    stage_1/ stage_2/               旧两阶段报告（可选对照）
    score_v2.json  score_v21.json   total-v2 / total-v2.1
    evaluation_v2.json              窗口、结局、证据来源、忽略原因
    extra/                          操作流畅度（不计入 total）
  micro/                            微操：<CASE>/<run>/
```

归档标签只看目录归属，由 `config.js` 的 `archiveLabelFor()` 解析。

收材料用 [`match_materials.js`](tools/README.md)，**移动而不是复制**，可反复运行：

```powershell
node evaluate/tools/match_materials.js                   # 只打印计划（默认 dry-run）
node evaluate/tools/match_materials.js --apply           # 搬材料、改回放名、写 meta.json
node evaluate/tools/match_materials.js --archive --apply # 顺带把 *_old 收进 _archive/
```

它把 `commands-*.txt` 与 `events-live/*` 就地搬进对局目录，把可配对的 Replay 改成 `<对局名>.replay`；冲突只报不删，不猜归属。

### 起名与 meta

对局名沿用命令日志的 `<地图>-<日期>--<时-分>`，可加人工后缀。`meta.json` 里能从材料读出的字段自动填（版本、地图、时间、窗口），读不出的留 `null`；模型、工具、会话、token 等人工填：

```powershell
node evaluate/tools/match_materials.js --apply --match "<对局名>" `
  --set model=<模型> --set tool=<工具> --set outcome=defeat --set tokens=<n>
```

`--set` 先按 JSON 解析、失败当字符串，也接受 `--meta <文件.json>` 整体覆盖；重复运行只刷新自动字段。

## 对局结束后的评分流程

预处理是必经步骤：掉线、额度用尽、投降后队友继续打、赢了不退出、日志被截断，这些尾巴原样进评分会被算成空闲和多余轮询。

```powershell
$m = "evaluate/output/<对局名>"
node evaluate/tools/match_materials.js --apply      # 0 收敛材料、改回放名、写 meta.json
python evaluate/utils/replay.py "$m/replay/<对局名>.replay" --commands "$m/commands-<对局名>.txt"
                                                    # 0.5 解析回放 → replay/
node evaluate/preprocess.js "$m"                    # 1 结尾分类 + 裁窗口，写出窗口 ms
node evaluate/score_stage_1_v2.js "$m" --cut-ms <窗口ms>          # 2 第一阶段 v2（节奏分）
node evaluate/evaluate_stage_3.js "$m/prepared/telemetry.jsonl" --out "$m/stage_3"
node evaluate/score_stage_3.js "$m/stage_3" --economy "$m/prepared/economy.log" --cut-ms <窗口ms>
                                                    # 3 第三阶段四项（含资金 v2）
node evaluate/score_match_v2.js "$m"                # 4 total-v2
node evaluate/score_match_v21.js "$m"               # 4.1 total-v2.1
node evaluate/score_extra.js "$m"                   # 4.2 操作流畅度（不计入 total）
node evaluate/tools/match_materials.js --apply "$m" # 5 刷新 meta.json
```

整批（含归档局）不要逐局手敲：

```powershell
node evaluate/tools/evaluate_corpus_v2.js                 # 扫 evaluate/output 全树
node evaluate/tools/evaluate_corpus_v2.js --match "<对局目录>"
node evaluate/tools/build_web_results_v2.js               # 汇总进网页账本
```

- 它按「live 有 `stage3_meta` 就用 live，否则要求 resim 零分叉」选证据，逐局写 `evaluation_v2.json`，结论与忽略原因汇总到 `_v2-summary.json`（`evaluate/output/` 不进版本库）。
- 预处理在 `prepared/preprocess.json` 写 `ending`（`normal`/`defeat`/`victory`/`surrender`/`agent_exit`/`truncated`/`aborted`）、`window`、`evidence`；窗口不足 120 s、无命令或无经济日志时 `scoreEligible=false`，总分留空。必须先解析回放再预处理，否则没有 `prepared/replay.jsonl`。
- 现行公榜分 `total-v2 = stage1-v2 − (100 − stage3) × (1 − k)`（`k=0.5`，裁到 `[0,100]`），写 `score_v2.json`，只接受当前版本报告；旧 `score_match.js` 只服务 v1 历史对照。
- `total-v2.1` 加权 HLCOC 与 RTRA，写 `score_v21.json`。RTRA 扣除偷袭 v3、偷家 v3、绞肉机 v2，PCOF 单独输出。口径见 [`STAGE3_SCORING.md`](STAGE3_SCORING.md)，批量补算见 [`tools/add_v21_scores.js`](tools/README.md)。
- `stage1-v2-provisional` 只换 f5/f6 的 `hi`，写 `stage_1_v2_provisional/`，不与 v2/v2.1 混比，见 [`STAGE1_V2_PROVISIONAL.md`](STAGE1_V2_PROVISIONAL.md)。
- 归档局没有第三阶段行：用回放加速重放补 `resim/`，再跑 `evaluate_stage_3.js` + `score_stage_3.js`；分叉（`checksumWarnings > 0`）与材料缺失局直接忽略。
- 所有参数只有 [`config.json`](config.json) 一个账本（`description`/`initial`/`current`），改完要重跑受影响的阶段；调参池、`S0` 标定与顺序重跑见 [`tools/README.md`](tools/README.md)。

## 四种评分口径：v2.1、人类局、流畅度、微操 CASE

一局打完，材料怎么进账本、出哪种分，取决于要哪一种口径；四种可叠加。

### 入口：从运行目录到账本

运行器的 `run-*` 目录里是运行时的 `commands/`、`events-live/`、`replays/`，先收敛成一局一目录：

```powershell
# 默认 dry-run；-Apply 才搬材料并评分，-Batch 顺带跑整批
.\agent-operation\server\collect-evaluation-run.ps1 -Run <run目录> -Tool Pi -Apply -Batch
```

- `-Tool` 决定目录后缀与 `meta.json` 的工具标签（`Pi` / `CommandCode` / `DSH` / `Codex` / `Claude Code` / `OpenChamber` / `OpenCode v2` / `Human` / `ScriptAI`）。
- `-KeepSource` 保留清空后的 run 目录；`-OutRoot <目录>` 换成不碰公榜账本的试验目录。
- 只收敛材料、不评分：`node evaluate/tools/match_materials.js --apply`。

### 1. v2.1 打分

按上一节的单局流程跑完 `preprocess.js` 与两个阶段后：

```powershell
$m = "evaluate/output/<对局名>"
node evaluate/score_match_v21.js "$m"                 # 写 score_v21.json / .txt
node evaluate/tools/match_materials.js --apply "$m"
```

- `total-v2.1 = clip(stage1-v2×0.4 + stage3-v2.1×0.6, 0, 100)`，参数在 `config.json` 的 `total.v2_1`、`stage3.v21`。
- 整批：`evaluate_corpus_v2.js --current`（顺带生成）或 `add_v21_scores.js --current-only`（只补）。
- 汇总 `_v21-summary.json|md` 与 `_v21-detail.csv`；缺输入的局记进 `ignored`，不猜分。

### 2. 人类对局

人类局没有 CLI 命令日志，Stage1 记 0，其余照常：

```powershell
.\agent-operation\server\collect-evaluation-run.ps1 -Run <run目录> -Tool Human -Apply
```

- 脚本写 `stage_1_v2/score.json` 桩（`score: 0`、`human: true`、`status: not-applicable`），于是 `total-v2.1 = 0.6×stage3-v2.1`。
- **必须有回放**，缺 `replay/*.replay` 的局记 `human_missing_replay` 拒评；窗口仍由 `preprocess.js` 用 telemetry 的 `victory/defeat/end` 定。
- `meta.json` 的 `runner=human`（或 `tools.profile=Human`）让网页归到「人类」行；手写用 `--set runner=human`。
- 录制要求 GUI、1× 实时、不暂停；作标定池用 `calibrate_v3.js --pool human`。

### 3. 四项并列指标：资金 v2、资金 v3、流畅度、Stage1 v2

论文的六项指标和 2026-12-11 完整对局见 [指标说明](REPORT_METRICS.md) 与 [批次报告](report2.md)。下表对应旧报告的展示口径。

统计报告 [`report.md`](report.md) 的总表与明细按这四项给每局排名（`python evaluate/tools/build_report.py --apply` 重建）。四项**方向不同**，用秩和法（Borda）排序：各自按"越好名次越前"给秩、并列取平均秩，四项秩相加升序；秩和相同按流畅度降序，再按总分降序、id 升序兜底（`build_report.py` 的 `RANK_METRICS` 是唯一约定，方向写反会直接抛错）。

| 指标 | 满分/上限 | 方向 | 来源 |
|---|---|---|---|
| 资金 v2 扣分 | 30 | 越低越好 | `stage_3/score.json` 的 `STAGE3_FUNDS` |
| 资金 v3 扣分 | 30 | 越低越好 | `score_v21.json` 的 `fundsV3` |
| 流畅度 得分 | 100 | 越高越好（附加分，**不计入 total**） | `extra/score.json` 的 `fluency` |
| Stage1 v2 得分 | 100 | 越高越好 | `stage_1_v2/score.json`（v2.1 沿用） |

"流畅度"本身又是一项合成指标，先跑 `node evaluate/score_extra.js "$m"` 生成：

```powershell
node evaluate/score_extra.js "$m"      # 写 extra/score.json 与 ops.csv
```

- 它由三个分量合成 0–100 的 `fluency`：`mu`（加权操作/分钟）、`q`（发呆占比：超过 `T` 的长间隔 / 活跃时长）、`CV`（按 `smoothWindowSeconds` 切窗后操作数的 `σ/μ`）。网页逐局格子显示的是「流 / μ / q / CV」四个数，并标材料来源（`原生` / `降级`）。
- 输入优先 `<局>/extra/native.jsonl`（回放重采、带坐标），否则降级 `prepared/telemetry.jsonl`（`material: live`）；缺坐标报 `no_coordinates`，一条命令算一次操作。
- 门槛在 `config.json` 的 `extra.parameters.fluency`；定义与推导见 [`EXTRA_SCORING.md`](EXTRA_SCORING.md)。人类局也能算。

### 4. 微操四个 CASE

四个 CASE 独立评分，材料收在 `evaluate/output/micro/<CASE>/`。

| CASE | 场景 |
|---|---|
| `CASE1-duel` | 1v1 机甲对决 |
| `CASE2-LTE` | 2v2 经济扩张 |
| `CASE3-Transport` | 运输任务 |
| `CASE4-Retreat` | 撤退 |

```powershell
# 收料（会重定位回放里的绝对地图路径）
python -B evaluate/micro/collect_runs.py --run <受管run目录> --apply

# 声明参与者并改名（目录名即展示名）
python evaluate/tools/stamp_micro_meta.py --run evaluate/output/micro/CASE1-duel/<run> `
  --runner agent --provider OpenCode --model "<模型>" --thinking high --tool Pi --apply

# 逐 CASE 评分 → eval/metrics.json（含 score）
python -B evaluate/micro/CASE1-duel/evaluate.py evaluate/output/micro/CASE1-duel/<run>

# 汇总与上网页
python -B evaluate/micro/CASE1-duel/report_html.py
python web/tools/build_micro_results.py
python web/tools/check_site.py
```

- 各 CASE 的 `evaluate.py` 接受 `--resim auto|force|skip` 与 `--baseline auto|none|<metrics.json>`；指标与阈值见该 CASE 的 `METRICS.md`。
- 人类局用 `--case-args mode=human,...` 启动 GUI（CASE3 自动开局；`Q` 键暂停/恢复），收料后 `--runner human`，脚本基线 `--runner baseline`。
- 启动参数、证据契约与并行故障处理见 [`micro/README.md`](micro/README.md) 与 [`micro/EVALUATION.md`](micro/EVALUATION.md)。

## 结果发布

对外账本在 [`web/results.html`](../web/results.html)，数据来自 [`web/resource/results.json`](../web/resource/results.json)：v2 面板按 `total-v2` 排名（当前批，局数以该 JSON 为准），v1 面板是冻结的历史分；材料不足或重放分叉的局单列"未进入排名"。每局身份以目录里的 `meta.json` 为准。

跨对局的统计表（四项并列指标、总表、分模型/工具汇总）统一写在 [`report.md`](report.md)，由 `python evaluate/tools/build_report.py --apply` 重建；网页只做逐局展示。

`evaluate/output/` 不进版本库，所以页面只留结论与关键指标；更新步骤（含 `check_site.py`）见 [`web/README.md`](../web/README.md#更新评测结果)。同批比较工具体系时要保证模型、地图、对手、经济倍率一致，并按工具各跑多局。
