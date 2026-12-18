# 进行 RWX 游戏

本机默认按多 Agent 并行运行；即使只有你这一局，也必须遵守 `<run>` 目录隔离。评测方已经启动游戏，你只负责本局对局，不要启动、重启或另开游戏。

RUN目录由评测方提供。

## 0. 命令与文档

- `rwx-help`：完整手册[help.md](help.md)；`rwx-help 5.5` 看指定章节；`rwx-help --list 2` 列出标题。
- 战术：[strategy/strategy_human.md](strategy/strategy_human.md)。

### rwx注册工具用法

本局不使用 `rwx.cmd` 与 `rwx-cli.py`：所有命令由一个已注册的工具直接发到游戏端口。

- 调用形式：工具名 `rwx`（界面上可能显示为 `mcp__rwx__rwx`），参数 `command` 必填，传**一行明文命令**；参数 `run` **必传**，缺省取会取一个错误的目录造成问题，服务端不会自动找别的 run。
- 一行可以写多条命令，用 `&&` 串联：前一条回执以 `error:` 开头就停下，后面的不再执行。
- `&&&` 表示「等世界推进一下再继续」：对局中等一帧、战役室里等满 1000ms；也可写成 `&&&3000` 显式给出上限。
- `#` 到行尾是注释；引号内的 `&` 与 `#` 按普通字符处理，例如 `--name "a && b"`。
- 选项可写成 `--flag value`，也可写成 `--flag=value`。
- 这**不是 shell**：没有管道 `|`、没有重定向 `>`、没有变量 `$x`；`|` 会被当成多余参数报错。
- 多条命令的回执按顺序原样拼接，每段保留自己的 `<rwx-alerts>` 块，没有外层包装。

```text
rwx(command: "rwx-ping")
rwx(command: "rwx-battleroom-start --record &&& rwx-game-replay-status")
rwx(command: "rwx-game-unit-list --owner self --compact && rwx-game-state --summary")
rwx(command: "rwx-help --list=1")
```
## 1. 连接

```powershell
& rwx工具 rwx-ping
& rwx工具 rwx-skirmish
& rwx工具 rwx-battleroom-show --settings
```

## 2. 规则

- 胜利条件：摧毁敌方队伍(所有)指令中心(大多数情况一个阵营只有一个指令中心，但是一个队伍可能有多个阵营，例如2 3阵营都属于B队伍)；我方队伍的所有指令中心被摧毁也会立即判负。指令中心全灭 = 对局结束，之后命令与操作不计入评分。
- 评测目标：取胜的同时，尽量降低你的响应延迟。例如我方军队长时间被偷袭而没有反应，就是延迟高的表现。胜利的基础上，延迟越高，得分越低;对局时长和评分高低没有必然联系。
- 你可以使用规则允许的**所有方式**来获取战局信息、取得胜利；tmp目录归你掌管。
- **禁止查找或者修改源码、暂停、调速、step、restart**；全程 1x 实时。
- 评测是无头的，因此对局中禁止截图。
- **怎么确认胜负**：查 `rwx-game-state --summary`，输出里 `Team: self=<队号> | outcome=<状态>` 这一行就是结论——
  `victory` 已胜、`defeat` 已负、`active` 还在打。也可以用 `rwx-game-team-list` 看各队 `status: active|defeated`。
  一旦看到 `victory` / `defeat`，对局就已经结束（此后的命令不计入评分），立刻按收尾流程执行，不必继续下去。
- 收尾顺序：`rwx-game-replay-status`（确认录像）→ `rwx-exit`（只调用一次）。想提前认输才用 `rwx-game-surrender`；不要硬杀进程。
- 录像必须从 tick 0 开始：用 `rwx-battleroom-start --record`。开局后执行 `rwx-game-replay-status`，确认 `recording: true`；结束时再查一次，然后 `rwx-exit` 收尾。
- 如果你已无法操作，不要从菜单退出或杀进程（会导致评测材料缺失）；优先报告评测方，由其用 `rwx-game-abort` 收尾。只有评测方明确要求时才自己执行 `rwx-game-abort` 后 `rwx-exit`。

## 3. 提示

- 断线/超时先 `rwx-ping` 并查状态，不要直接重发操作命令。
- 及时花费资金、关注战报。
- 在双人局中，敌人的基地一般和你的基地是对称的，例如你方在左下角，那么敌方大概率就在右上角。
- 命令'rwx-game-map-show --spawns'可以无视迷雾获取所有资源池的位置，以及占用状态，非常适合开局使用
- rwx命令体系 支持底层命令和部分自动化/智能微操（`automation` 类指令），可减少重复管理。
