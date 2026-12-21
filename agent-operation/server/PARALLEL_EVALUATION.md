# Parallel evaluation runs

For the separate automatic-recording micro-evaluation workflow, use [PARALLEL_MICRO_EVALUATION.md](PARALLEL_MICRO_EVALUATION.md); this document is for full matches.

Each measured match has one directory outside the checkout. The directory is the match boundary: its port, player preferences, replay, command log, engine evidence and Agent scratch files never overlap another match.

## Start one run

Build the runtime once after code changes, then create a new run directory. Do not reuse an existing run directory.

```powershell

.\gradlew.bat :desktop:rwxCliRun

Set-Location X:\game\RWX
.\gradlew.bat :desktop:headlessDist
.\agent-operation\server\start-evaluation-run.ps1 -Run X:\game\RWX-multiagent\run-008 `
    -Headless:$true -CommandCenterWinCondition:$true

rwx rwx-skirmish
rwx rwx-game-map-show --spawns
rwx rwx-battleroom-start --record
rwx rwx-battleroom-start --cua --record
rwx rwx-game-state --summary
rwx rwx-game-surrender
rwx rwx-game-replay-status
rwx rwx-game-abort
rwx rwx-exit
```
```powershell
.\agent-operation\server\start-cua-evaluation-run.ps1 -Run X:\game\RWX-multiagent\cua-001 `
    -Match evaluate\CUA\match.example.json -ClientSize 1480x810 -Terminal

.\agent-operation\server\start-cua-evaluation-run.ps1 -Run X:\game\RWX-multiagent\cua-0015 `
     -ClientSize 1480x810 -Dataset -Map '2p_Mainkheim_byTeoshebo'
.\agent-operation\server\start-cua-evaluation-run.ps1 -Run X:\game\RWX-multiagent\cua-001 `
    -ClientSize 1480x810 -Map 'Whale_[2p]_[By Tstis]' 

python agent-operation\tools\rwx-cli.py --port-file "X:\game\RWX-multiagent\cua-001\port" rwx-battleroom-start --cua --record
```

The command waits for `rwx-ping`, then prints the printed object the Agent is given (`AgentPrompt`, `StartCommand`); each call needs a distinct, initially absent directory. `-Match` is a match config (map, seats, fog, income) — without it the CUA launcher only starts the client and the administrator configures the match. No tool ever moves the window: the launcher passes `--cua=<window.json>`, the game pins the client area. See [CUA match](#cua-match-mouse--keyboard).

A visible client (`-Headless:$false` or `-Window`) additionally opens a **client terminal** in the run directory: `<run>\rwx-shell.ps1`, where `rwx <命令>` and a `play <地图> [-Difficulty <难度>]` shortcut are defined. Closing that window does not touch the game process, the replay or the engine evidence. Pass `-NoTerminal` to suppress it.

## Campaign / challenge run (`-Mission`)

战役和挑战关卡按**单人地图**开局，不经过战役室：房间会用房间的起始资金 / 雾 / 收入盖掉关卡脚本，脚本引用的队伍也可能不存在。所以启动器只准备 run 目录、文档和客户端，**不建房间、不开局**；开局由 Agent 自己发一条命令完成。

```powershell
# 先看有哪些关卡（17 张：10 战役 + 7 挑战）
.\agent-operation\server\start-evaluation-run.ps1 -Run X:\game\RWX-multiagent\mission-001 -ListMaps -Mission

# 管理员起 run：只生成 run 目录并起客户端（AI 难度 -Difficulty 默认 medium，收入 -Income 默认 ×2）
.\agent-operation\server\start-evaluation-run.ps1 -Run X:\game\RWX-multiagent\mission-006 -Headless:$false -CommandCenterWinCondition:$true -Mission -Map 'l080;mission_8__-__Downstream'

# Agent 自己开局（启动器写好的零参数助手脚本）
& 'X:\game\RWX-multiagent\mission-001\start-mission.ps1'

# 等价命令（Agent 也可以直接发）：--income 覆盖收入倍率，--difficulty 覆盖 AI 难度
& 'X:\game\RWX-multiagent\mission-001\rwx.cmd' rwx-mission-start --name 'Flying Fortress.tmx' --record --income 2 --difficulty medium
& 'X:\game\RWX-multiagent\mission-001\rwx.cmd' rwx-mission-start --list
& 'X:\game\RWX-multiagent\mission-001\rwx.cmd' rwx-game-team-list
& 'X:\game\RWX-multiagent\mission-001\rwx.cmd' rwx-game-replay-status
& 'X:\game\RWX-multiagent\mission-001\rwx.cmd' rwx-exit
```

- `-Map` 认 `-ListMaps` 打印的名字，按显示名 / 文件名 / 资源路径匹配；找不到就报错退出。
- 关卡文件在 `assets\maps\normal|challenge`，**不复制**进 run（不必进 `mods\maps`）；`-MapsFrom` 只对非 `-Mission` 生效。
- 地图自己的配置原样生效：队伍、`team_info.credits`（如任务 2 玩家 6000 / 敌方 8000）、`fog=map`、触发器。
- 评测口径默认值：**AI 难度 medium（0）**、**收入 ×2**。两者都由启动器写进 Agent 的开局命令；`rwx-mission-start` 不带参数时也是 medium / ×2。收入倍率存进 `RwxIncomeOverride`，由 `GameLogic.loadLevel`（把 `roomSettings.incomeMultiplier` 固定成 1.0 的那处）和 `PlayerTeam.getEconomyMultiplier()`（单人局没有服务器时原本一律返回 1.0）两处取用——地图脚本的起始资金不动，持续收入按倍率放大，`rwx-game-restart` 沿用同一倍率。实测任务 2：×1 → 34.4 credits/s，×2 → 68.8 credits/s。
- `-CommandCenterWinCondition`（默认 `$true`）只覆盖战役与挑战的敌方判定。地图载入后，引擎检查敌方开局是否拥有指挥中心，再决定是否采用指挥中心胜利规则。敌方开局没有指挥中心时沿用地图规则，例如第 10 关 Carrier Group 要摧毁敌方所有主要建筑。玩家失败条件及生存图沿用地图规则。开局回执直接显示本局胜利条件。
- `rwx-mission-start` 默认禁核，生成的 `start-mission.ps1` 使用同一默认值。手动开局可加 `--noNukes false` 启用核武器，重开沿用本局的禁核设置。
- 开局后 `commands\` 只有 lobby / 命令日志一条，回放与证据照常写进 `replays\`、`events-live\`；收料和普通对局一样：`collect-evaluation-run.ps1 -Run <run> -Tool <工具名> -Apply -Batch`。
- Agent 拿到的提示词已在 `AgentPrompt` 里写明先跑 `start-mission.ps1`，其余命令仍走 `<run>\rwx.cmd`。
- 交给 Agent 的完整提示词用 [`../prompt_single_战役.md`](../prompt_single_战役.md)：把 `{{RUN}}`、`{{MISSION_FILE}}`、`{{INCOME}}`、`{{DIFFICULTY}}` 换成这一局的值；`{{MISSION_FILE}}` 就是 `rwx-mission-start --list` 左边一列的 tmx 文件名（带 `lNNN;` 前缀），与启动器 `-Mission -Map …` 保持一致（`<run>\start-mission.ps1` 里也有同一组参数）。该文件按设计**不复制**进 `<run>`。

## Human baseline match

A human match has **no `commands-<match>.txt`** (mouse orders never reach the CLI recorder), so Stage1-v2 is not evaluated: the pipeline writes `stage_1_v2/score.json` with `score: 0` and `human: true`, and `total-v2.1 = 0.4×0 + 0.6×stage3`. The match must be started with `--evaluate` (engine evidence on) or there is nothing to score.

One command, straight into a recorded match (`-Map` accepts a display name or file name; `-ListMaps` prints the candidates under `<repo>\mods\maps`):

```powershell
.\agent-operation\server\start-evaluation-run.ps1 -Run X:\game\RWX-multiagent\run-001 `
    -Human -Map 'Whale_[2p]_[By Tstis]' -Difficulty medium
```

`-Human` implies a visible client, copies just that `.tmx` (plus `_map.png`) into `<run>\mods\maps`, opens the client terminal, and drives `rwx-skirmish` → `rwx-battleroom-select-map` → `rwx-battleroom-add-ai` → `rwx-battleroom-start --record` so the replay starts at tick 0. Without `-Human`/`-Map` the same flow can be typed in the terminal (`play '<地图>' [-Difficulty hard]`).

After the match:

```powershell
.\agent-operation\server\collect-evaluation-run.ps1 -Run X:\game\RWX-multiagent\run-001 -Tool Human -Apply -Batch
```

That parses the replay without `--commands`, records Stage1 as 0, scores Stage3, writes `meta.json` (`tools.profile=Human`) and rebuilds the ledger. **材料不全的对局不评**：没有 `replays/` 的对局（`recording: false`）会被拒绝，`evaluate_corpus_v2.js` 报 `human_missing_replay`。

## CUA match (mouse + keyboard)

A CUA match is played the way a person would play it — screenshots in, mouse and keyboard out — by an Agent that has no CLI at all. Two things are kept apart on purpose:

- **window geometry** — `--cua=<window.json>` (`{"window": {"width": 1280, "height": 960, "x": 0, "y": 0}}`) makes the *game* pin its own client area and stop being resizable.
- **CUA match mode** — `rwx-battleroom-start --cua` (optionally with `--record`) puts the match into CUA mode: the map zoom is shown next to the fps text and the settings gear is removed.

### With a match config

The template lives at [`evaluate/CUA/match.example.json`](../../evaluate/CUA/match.example.json); copy it next to the launcher (or anywhere) and edit it.

```powershell
.\agent-operation\server\start-cua-evaluation-run.ps1 -Run X:\game\RWX-multiagent\cua-001 `
    -Match evaluate\CUA\match.example.json -ClientSize 1280x960 -ClientPos 0,0
```

```json
{
  "map": "Whale_[2p]_[By Tstis]",
  "seats": {
    "1": { "role": "rwx.original.hard", "team": 2 },
    "2": { "role": "Player", "team": 1 }
  },
  "fog": "los",
  "income": 2
}
```

| Field | Meaning |
|---|---|
| `map` | Map name / `.tmx` file name; the script copies it into `<run>\mods\maps` so the lobby can select it. |
| `seats` | Spawn point (1-based) → `{"role": …, "team": …}`. `role` is an AI id/name (same values as `--difficulty`) or `Player`; **exactly one `Player`** is required, unlisted spawns stay empty. |
| `seats.*.team` | Ally team, `1`–`10` (shown as `A`–`J`). **Mandatory**: with no team the room puts everybody in one team and the match has no opponent. |
| `fog` | `none` / `basic` / `los`; default `los` (重雾). |
| `income` | Income multiplier handed to the room, default `2`. |

With `-Match` the room is **configured but not started** — that is a separate, deliberate step:

```powershell
& 'X:\game\RWX-multiagent\cua-001\tool\start-match.ps1'
```

`start-match.ps1` lives in the run, takes **no arguments**, and its only payload is `rwx-battleroom-start --cua --record` sent to that run's `<run>\port`. Run it yourself when the Agent should be handed a running match, or let the Agent run it — `evaluate/CUA/prompt_CUA.md` §3 tells the Agent to do exactly that.

### Without a match config

Drop `-Match` and the run is only *launched*: the client is up, the window is pinned, and the administrator configures and starts the match.

```powershell
.\agent-operation\server\start-cua-evaluation-run.ps1 -Run X:\game\RWX-multiagent\cua-001 `
    -ClientSize 1480x810 -Map 'Whale_[2p]_[By Tstis]'
```

`-Map` copies that same-named `.tmx` (plus its `_map.png`) out of `-MapsFrom\maps` (default `<repo>\mods\maps`) into `<run>\mods\maps` — the game only lists maps that physically sit there. `-ListMaps` prints the names it accepts.

After launching, the script prints the exact commands that open the room and start the match (copy-paste from the repository root):

```text
python agent-operation\tools\rwx-cli.py --port-file "<run>\port" rwx-skirmish
python agent-operation\tools\rwx-cli.py --port-file "<run>\port" rwx-battleroom-select-map --name "Whale_[2p]_[By Tstis].tmx"
python agent-operation\tools\rwx-cli.py --port-file "<run>\port" rwx-battleroom-settings --fog los --income 2
python agent-operation\tools\rwx-cli.py --port-file "<run>\port" rwx-battleroom-add-ai --difficulty hard
python agent-operation\tools\rwx-cli.py --port-file "<run>\port" rwx-battleroom-set-player --player 1 --switch 1
python agent-operation\tools\rwx-cli.py --port-file "<run>\port" rwx-battleroom-set-player --player 2 --switch 2
& '<run>\tool\start-match.ps1'          # 只发 rwx-battleroom-start --cua --record
```

The two `--switch` lines are not optional: without a team per seat the room puts everybody in one team and `--win-condition=commandCenter` declares the match won at tick 0.

### Play by hand: `-Terminal`

Add `-Terminal` to open an interactive keyboard/mouse terminal in the run directory. One line = one action, sent once (no persistent connection), e.g.

```text
cua> MOVE_TO 640,480 && CLICK && CLICK 900,500 button=right
cua> shot
cua> !start     # 开局（只调用 tool\start-match.ps1）
cua> exit       # 结束终端；quit 才是关掉键鼠服务
```

The window starts `tool\cua_server.py` itself when no endpoint is running (log: `logs\cua.log`).

### What the Agent gets

| Path under `<run>` | Content | Agent rule |
|---|---|---|
| `docs\` | `prompt_CUA.md` (actions, coordinates, in-game keys) + `百科.md` (costs, HP, damage) + `strategy\` | Read; do not edit. |
| `tool\` | `cua_server.py` (the endpoint, **started by the Agent**) + `cua-cli.ps1` (its client) + `cua_link.py` (persistent-connection sample) + `start-match.ps1` | Start the server, then `.\tool\cua-cli.ps1 info` / `"CLICK 640,360"` / `shot` / `sync` / `quit`. |
| `cua-port`, `img\` | endpoint port file, screenshots named by seconds since the server started | Read the images; never write the port. |
| `replays\`, `commands\`, `events-live\`, `logs\` | match materials | Produced by the runtime; do not touch. |

`rwx.cmd`, `help_zh.md` and the map pack are deliberately **not** copied: the Agent's only channel is the mouse and the keyboard. The window may sit behind other windows — `PrintWindow` renders it anyway — but it must not be minimised. `-ClientSize`/`-ClientPos` are real client pixels (`-Dsun.java2d.uiScale=1`); without `-ClientPos` the client area is centred. Each visible client costs its own GL context and about 1 GB of RSS.

Collect a finished CUA match the way a human match is collected (no CLI command log → Stage1-v2 = 0):

```powershell
.\agent-operation\server\collect-evaluation-run.ps1 -Run X:\game\RWX-multiagent\cua-001 -Tool Human -Apply
```

`-Tool Human` also stamps the row as the human baseline; give the collector a dedicated `CUA` label before such a match goes into the public ledger.

## Headless versus visible clients

Headless is the default because parallel runs contend for the machine, not because a window breaks isolation. Use visible clients for one or two supervised runs, and headless for everything else; never start two clients against the same run directory.

A visible client adds four things to watch: **focus** (only the focused window gets keyboard/mouse — Agents are unaffected because they go through `rwx.cmd`), **overlap** (windows stack; the launcher stamps `RWX-<run directory name>` into the title), **occlusion throttling** (a covered or minimised window can stall), and **GPU/audio/memory** (each client is a separate GL context and audio device).

## Give the Agent only its boundary

Provide the prompt template in [`../prompt_single.md`](../prompt_single.md), replacing `{{RUN}}` with the printed run directory (战役/挑战局用 [`../prompt_single_战役.md`](../prompt_single_战役.md)，见上一节). The Agent starts by reading [`../START.md`](../START.md), issues every game command through `<run>\rwx.cmd`, and stores only its own scripts and notes in `<run>\tmp`. It never needs to read a port or evidence file.

## Ownership map

| Path under `<run>` | Owner | Agent rule |
|---|---|---|
| `rwx.cmd`, `port`, `events-port` | launcher/runtime | Invoke `rwx.cmd`; do not edit or select ports manually. |
| `tmp/` | Agent | Read/write its own scripts, logs and batch files only. |
| `replays/`, `commands/`, `events-live/`, `logs/` | game/runtime | Produced by the match; do not delete, rename or write them. |
| `preferences.toml` and other game state | game/runtime | Do not edit during a measured match. |

The repository's `agent-operation/tmp`, `agent-tmp` and `replays` are legacy single-instance locations. `evaluate/output/` is the evaluation batch; a finished run is imported into it deliberately (next section).

## Collect a finished run

One finished run is imported and scored with one command:

```powershell
# dry run: prints the match name it would use and the materials it would move
.\agent-operation\server\collect-evaluation-run.ps1 -Run X:\game\RWX-multiagent\run-003 -Tool Pi
# import + parse replay + preprocess + score + write meta.json
.\agent-operation\server\collect-evaluation-run.ps1 -Run X:\game\RWX-multiagent\run-003 -Tool Pi -Apply
```

`-Tool` picks the directory slug and the `meta.json` tool label (`Pi`, `CommandCode`, `DSH`, `Codex`, `Claude Code`, `OpenChamber`, `OpenCode v2`). The script names the match `<map>-<yyyyMMdd>--<HH-mm>_<tool-slug>`, moves `commands/`, `events-live/` and `replays/` into place, keeps the rest as `source-run/` and deletes the emptied run directory. `-OutRoot <dir>` scores a run **without** touching `evaluate/output`.

After one or more matches are imported, finish the batch:

```powershell
node evaluate/tools/evaluate_corpus_v2.js --current      # re-scores every current match, writes _v2-summary.json
node evaluate/tools/add_v21_scores.js --current-only     # refreshes _v21-summary.json
node evaluate/tools/build_web_results_v2.js              # updates web/resource/results.json
python web/tools/build_match_ids.py                      # assigns M-ids and writes meta.json.matchId
python web/tools/check_site.py                           # asserts ledger, ids and meta agree
```

Doing it by hand (same steps the script performs):

| From `<run>` | To `evaluate/output/<match>/` |
|---|---|
| `commands\commands-<map>-<stamp>.txt` | `commands-<match>.txt` |
| `events-live\match-…\` | `events-live\<match>\` |
| `replays\*.replay` | `replay\<match>.replay` |
| `logs\`, `mods\`, `saves\`, `tmp\`, `preferences.toml`, `p2p.toml`, locks | `source-run\` (kept as evidence) |

Then:

```powershell
$m = "evaluate/output/<match>"
python evaluate/utils/replay.py "$m/replay/<match>.replay" --commands "$m/commands-<match>.txt"
node evaluate/preprocess.js "$m"
node evaluate/tools/match_materials.js --apply --match "<match>" `
    --set model=deepseek-v4.1-flash --set provider=opencode --set thinking=high --set tool=CommandCode
```

…然后按上面的批量收尾命令跑 `--current` / `add_v21_scores` / `build_web_results_v2` / `build_match_ids` / `check_site`。注意 PowerShell 的 `Move-Item`/`Test-Path` 会把 `[2p]` 当通配符，手工搬材料时用 `-LiteralPath`。`evaluate_corpus_v2.js --match <dir>` 只重算一局却会重写整份 `_v2-summary.json`，所以最后一定要跟一次 `--current`。

## Human baseline match (collecting)

Once the human match is over, one command collects it — it takes the newest `X:\game\RWX-multiagent\run-*`, imports the materials, scores Stage3, and rebuilds the page:

```powershell
.\agent-operation\server\collect-evaluation-run.ps1 -Tool Human -Apply -Batch
```

Pass `-Run <目录>` to pick a specific run, drop `-Batch` to only score, and add `-OutRoot <目录>` to evaluate without publishing. The `commands\` folder of a human run holds only the lobby log and is never scored. A run that must **not** enter the public ledger is scored in a throwaway copy instead: build the same `<match>/{commands-<match>.txt, events-live/<match>, replay/, prepared/, stage_3/, score_v2.json, score_v21.json}` layout under `X:\game\RWX-multiagent\evaluated\<match>\` and score it with `node evaluate/tools/evaluate_corpus_v2.js --match <that dir>`, then restore with `--current` and delete the copy.

## Evidence and recovery

The launcher passes an explicit port, evidence directory, command-capture directory and log directory to the game. Replays remain under `<run>\replays` because the process working directory and `--data-dir` are both `<run>`.

If readiness times out, retain the run unchanged and inspect `logs\game.stdout.log` and `logs\game.stderr.log`. Do not point an Agent at another run or substitute a repository-level port file.
