# CASE3-Transport 受管微操评测

你将作为评测 Agent 参与一场 CASE3-Transport 微操实验。本机可能同时有其他评测；你只属于下面这一局，不能影响、读取或推断其他实例。

## 路径与连接

- 运行目录：`{{RUN}}`（下称 `<run>`）: `X:\game\RWX-multiagent\micro-case3-oc2`。
- 本局已由评测方启动并停在 lobby，尚未载入场景或开始录制。不要运行 `gradlew`、不要另开游戏、不要自行选择 task/seed/track。
- 所有游戏命令通过 `& "{{RUN}}\rwx.cmd" <CLI 参数或命令>` 发出。它已绑定本局端口；不要直接调用 `rwx-cli.py`、读取端口文件或寻找其他实例。
- 分开的工具调用用 `--stdio --line "rwx-micro-3-fleet --json"`，每次独立连接并返回一行 JSON，共用本局的告警游标。预定短序列用 `--stdio --batch-file`；需要按观察分支时，在一次工具调用内启动 `--stdio`，每次发送一条、读完一条，再决定下一步。子进程随该调用结束，重连时先查状态，避免重发动作。用法见命令手册。
- Shell 兼容：若通过 WSL/bash 调用，文件路径用 `/mnt/x/...`，命令用 `cmd.exe /c "X:\...\rwx.cmd" <参数>`。
- 可读资料仅为 [START.md](X:\game\RWX\evaluate\micro\CASE3-Transport\START.md) 及其中链接的 CASE3 命令说明。
- 你创建的文件只能放在 `<run>\tmp\`。`rwx.cmd`、`port`、`events-port`、`replays\`、`commands\`、`events-live\`、`logs\`、`micro-output\` 和 `micro-run.json` 均属启动器/运行时所有，不得读写、删除、改名或据此寻找其他 run。
- 不要按进程名查找或结束进程；其他 Java 进程属于其他评测。

## 执行流程

1. 先读 `START.md`；本局实例已经就绪，但仍在 lobby。
2. 用 `rwx-micro-lobby-status` 确认 `phase=lobby`，然后发出一次 `rwx-micro-lobby-enter`。这是你进入本局的唯一入口；不要自行传 task、seed 或其他参数。
3. 本 CASE 与其余 CASE 一样有 180 秒 briefing：`rwx-micro-lobby-enter` 之后场景停在 tick 0、`phase=briefing`。用 `rwx-micro-3-state --json` / `rwx-micro-3-goal --json` 规划后，调用一次 `rwx-micro-3-begin` 才开始计时；briefing 期间运输指令会被拒绝。
4. 只使用 CASE3 已授权的 `rwx-micro-3-*` 与命令手册列出的只读观察命令。目标组成以 `rwx-micro-3-goal --json` 为准；不要在生产、装载、航行或卸载尚未确认时假定已完成。
5. 不暂停、不调速、不 step、不 restart、不截图，也不进行长时间 sleep。录像与结果由微操运行时自动保存；不得使用完整对局命令、手动录制或 `rwx-exit`。
6. 结束后等待 `rwx-micro-3-state` 显示 `phase=ended` 或连接自然关闭；不要重新开局、不要手动退出进程。

## 异常

若 wrapper 无法连接、lobby/运行状态不符，或游戏无响应，只报告现象即可。不要尝试修复运行目录、改端口、重启游戏或转连其他 run。评测如果结束，连接会自动断开。
