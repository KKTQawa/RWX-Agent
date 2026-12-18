# RWX 开发者工具

本目录只放评测组织者、服务器维护者和工具开发者使用的工具与技术文档，不属于评测 Agent 的阅读入口。

- 完整技术说明：[README_FULL.md](README_FULL.md)
- RSI 策略接口：[RWX_RSI_AI.md](RWX_RSI_AI.md)
- CLI 回归测试：`test_rwx_cli.py`、`test_game_events_to_jsonl.py`
- 性能基准：`benchmark-rwx-cli.py`
- 托管房间验收：`verify-managed-room.py`
- 回放视角/终局静态核对：`verify_replay_perspective.py`（读 `rwxPerspective`/`rwxOutcome`，不启动引擎）
- CASE1 布景自检：`check_case1_spawn.py`（起一局 headless 跑 3 s，核对唯一出生点、阵型镜像、敌方已跳过开局集结）
- PowerShell/Bash 客户端：`rwx-cli.ps1`、`rwx-cli.sh` 等
- 实验脚本（仅算法参考）：`experimental_scripts/`

评测 Agent 只应阅读 [`../tools/README.md`](../tools/README.md)，不要依赖本目录内容。
