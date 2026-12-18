# RWX CUA 评测：键鼠接口

你通过键鼠操作一局 RTS 对局。

以下所有命令，**默认你的run目录和根目录都为** `X:\game\RWX-multiagent\cua-003`。所有操作请在run目录下完成。遇到任何自己无法解决的异常直接报告管理员即可。

## 1. 动作

| 来源 | 动作 | 参数 |
|---|---|---|
| 鼠标移动 | `MOVE_TO` | `x,y` |
| 鼠标移动 | `MOVE_BY` | `dx,dy` |
| 鼠标点击 | `CLICK` | `x,y`，可选 `button=left/right`（默认左键）、`n=次数`（默认 1） |
| 鼠标拖拽 | `DRAG_TO` | `x1,y1 x2,y2`，可选 `button=left/right`（默认左键） |
| 鼠标滚轮 | `SCROLL` | `档位`：`-5`…`5` 的整数，正数放大、负数缩小 |
| 键盘 | `KEY_DOWN` | `按键名` |
| 键盘 | `KEY_UP` | `按键名` |
| 键盘 | `SHIFT` | `按键名` |
| 键盘 | `PRESS` | `按键名`，可选 `n=次数`（默认 1），同一个键连按几次 |
| 键盘 | `HOTKEY` | 组合键，如 `ctrl+1` |

- **右键**就是 `CLICK x,y button=right`；**双击**就是 `CLICK x,y n=2`。
- **拖拽**自己带起点和终点，不需要先按下再松开。
- **滚轮**只有档位，没有时长：`SCROLL 3` 是向上三档，`SCROLL -2` 是向下两档。
- 按键名：`a`–`z`、`0`–`9`、`space`、`ctrl`、`up/down/left/right`，对于大小写不敏感。

## 2. 交互方式

- 窗口/截图左上角是 `(0, 0)`，命令里面要求输入的坐标就是截图的像素坐标。窗口的**位置和尺寸由游戏自己钉住**，整局不会变。
- 一次可以发一条或一串动作，用 `&&` 串联按顺序执行(灵活运用以提高效率)。
- **每条命令执行完会自动截图**，回执里带 `img` 与 `path`，不需要自己截图。
- 图片按“计时零点之后的秒数”命名，例如 `img/732.15.png`。零点默认是服务启动的那一刻；
  用 `SYNC` 可以在你认为该归零的时刻（比如对局开始）把它重新设成 0。

## 3. 工具

拿到这个 run 目录之后，按下面顺序做（目录里有 `docs/`、`tool/`、`img/`，**所有命令都在 run 目录里执行**）：

1. **起服务**（后台常驻，别让它占住你这个终端）：

   ```powershell
   Start-Process python -ArgumentList 'tool\cua_server.py' -RedirectStandardOutput 'logs\cua.log' -RedirectStandardError 'logs\cua.err.log' -WorkingDirectory (Get-Location)
   ```

   它会找到这局的游戏窗口，并把端口写进 `.\cua-port`。等文件出现，或不断重试第 2 步直到成功。
2. **自检**：`.\tool\cua-cli.ps1 info` → 回执里必须 `"ok": true`，`screen` 就是画布尺寸（窗口位置和尺寸
   已被游戏钉死，整局不变），`regions` 给出 `G`（战场）/`M`（小地图）/`C`（右侧面板）三块。
3. **读文档和操作命令**，了解游戏单位建筑数值(百科.md)和测量(strategy.md)，同时阅读第4、5章节，了解CUA形式的游戏操作，做足前期准备。
4. **看第一张画面**：`.\tool\cua-cli.ps1 shot` → 回执里的 `path` 就是 `img\<秒>.png`，读它。
   之后每条动作命令都会自动附带一张新截图，不需要另外 `shot`。正常情况你看到的会是战役室已经被管理员配置好的状态。**请不要再修改任何房间配置**.这张图片里面你可以直接获取**对局的配置**、**地图的全貌**，**出生点大概位置**等关键信息。
5. **开局**（前提：**如果你准备好了,游戏机制和操作都了解了**）：`& '.\tool\start-match.ps1'`回执出现「已请求开始游戏」，最多等 5 秒就能进战场。你可以直接读取返回的截图看是否进入了游戏或者运行`.\tool\cua-cli.ps1 shot`主动截图看。
6. **操作游戏**：`.\tool\cua-cli.ps1 "MOVE_TO 640,480 && CLICK && CLICK 900,500 button=right"`，一串动作用 `&&`串联，回执里带新的截图路径；动作表见第 1 节，坐标用第 2 节和 `info.regions`,经典命令示例用法见第 5 节。
7. **收尾**：`.\tool\cua-cli.ps1 quit`（只关服务，不影响对局与材料）。

`.\tool\cua-cli.ps1` 每次调用都会新起一个 PowerShell 进程，适合一步步看；**连续几十步操作请自己维持一条连接**
（回环 TCP、一行一条、单行 JSON 回执，`tool/cua_link.py` 里的 `CuaLink` 就是个示例）：

```powershell
$port = [int](Get-Content .\cua-port -Raw).Trim()
$client = [System.Net.Sockets.TcpClient]::new('127.0.0.1', $port)
$writer = [System.IO.StreamWriter]::new($client.GetStream(), [System.Text.UTF8Encoding]::new($false)); $writer.NewLine = "`n"
$reader = [System.IO.StreamReader]::new($client.GetStream(), [System.Text.UTF8Encoding]::new($false))
$writer.WriteLine('CLICK 640,480'); $writer.Flush(); $reader.ReadLine()   # 每行一次请求
```

单位价格/血量/伤害查 `docs/百科.md`。

`info` 的回执形如：

```json
{"ok":true,"mode":"external","screen":[1280,960],
 "regions":{"G":[0,0,934,960],"M":[934,0,1280,346],"C":[934,0,1280,960]},
 "focused":true,"state":"running"}
```

- `G` 游戏主区域：选中、下命令、看战场都在这里。
- `M` 小地图：红点敌对、黄点友军、绿点自己，白点是资源池。
- `C` 右侧操控面板：选中对象的信息、指令按钮、编队按钮。
- `state`：`running` / `gone`（窗口没了）。
- 所有黑色区域（小地图、大地图）都表示迷雾，只有我方单位在才能看清。
- 大地图中那些**深绿色圆形**的区域就是资源池，无需翻找各种文件找坐标。

## 4. 游戏内操作

| 操作 | 效果 |
|---|---|
| 左键单击 | 选中单位或建筑 |
| 左键双击（`n=2`） | 选中画面内同类单位 |
| 左键拖拽 | 框选 |
| 右键拖拽 |平移画面 |
| 右键单击 | 移动 / 攻击该点；选中工厂时设置集结点 |
| 右键双击（`button=right n=2`） | 攻击移动（边走边打） |
| 按住shift+左键点击| 如果选中了建造单位，就是依次在 多个位置建造|
| 按住shift+右键点击| 如果选中了移动单位，就是依次沿着多个点a->b->c->...移动|
| 空格 | 取消所有选中 |
| `Ctrl` + `0`–`9` | 把当前选中编成该队伍 |
| `0`–`9` | 选中该队伍 |
| 滚轮 | 缩放画面 |
| `U` | 升级选中的建筑 |
| `G` 再左键点目标 | 守护该单位 |
| `S` | 停止当前行动 |
| `P` 再依次左键点若干点 | 按顺序循环巡逻 |

- **指令按钮**：选中单位后，`C` 面板里每个按钮左上角印着一个字母（默认Z X C V B N M J K L分别代指单位或者建筑的第i个操作面板里面通用的可执行的动作）按那个字母就是执行它；也可以直接点按钮。面板内容随选中对象变化，**以截图为准**。

## 5. 常用游戏操作示例

这里要求输入的坐标就是你在截图里面看到的图片的像素坐标，左上角为0,0

```text
# 开局必做：选中指令中心并且生产3个建造者
CLICK x,y && PRESS Z n=3
#选中所有建造者,让其移动至(c,d)处探索迷雾，然后在附近的a,b的资源池建立一个资源提取器
CLICK x,y n=2 && click c,d button=right && press z/click c,d && click a,b #(c,d)是操作面板处资源提取器一格的坐标
#选中所有建造者 在(a1,b1)的资源池造一个资源提取器，然后在旁边(a1+20,b1+20)造一个普通炮塔，这里切换建造者的持有状态需要松开shift才能切换
CLICK a,b n=2 && press z && key_down shift && click a1,b1 && key_up shift && press x && key_down shift && click a1+20,b1+20 && key_up shift

# 界面缩放：
SCROLL -2 #将画面缩放到70%左右
SCROLL 2 #将画面放大回原始100%尺寸

# 集结点：选中指令中心并且设置集结点到前方约5格,100像素的位置
CLICK x,y && CLICK x,<y+100> button=right 

# 取消选中的单位或者建筑
press space 

# 框选 然后编成 1 队
DRAG_TO a1,b1 a2,b2 && HOTKEY ctrl+1 
# 选择1号队伍，然后以attack move模式移动至屏幕中心
press 1 && click <screen_width/2>,<screen_height/2> n=2 button=right
# 选择2号队伍，让其移动到小地图右上角偏移120，120的地图的位置
press 2 && click <screen_width-120>,<screen_height-120> button=right
# 重新编队1队，然后先普通移动到(x1,y1),然后以attack_move的方式移动到(x2,y2),然后攻击(x3,y3)的敌方建筑（敌方单位会移动，所以最好指定不会动的建筑）
DRAG_TO a1,b1 a2,b2 && HOTKEY ctrl+1 && key_down && click x1,y1 button=right && click x2,y2 n=2 button=right && click x3,y3 button=right && key_up shift
# 框选所有建造者 直接从(x1,y2)到(x1+20,y2+200)铺满普通炮塔，200大约是10格=5个炮塔
DRAG_TO a1,b1 a2,b2 && press x && key_down shift && DRAG_TO x1,y2 x1+20,y2+100 && key_up shift
# 让队伍停下来
press s

# 拖拽画面：向左侧移动1/4的屏幕宽度
DRAG_TO screen_width*1/4,screen_height*0.5 screen_width*2/4,screen_height*0.5 button=right
# 或者直接让画面向左滑动约300像素，15格
press left n=10 

# 升级：如果升级路径只有一个
PRESS u #例如陆军工厂、空军工厂、机甲工厂、资源提取器等
# 如果升级路径不止一个那么
PRESS z/x/c/v #普通炮塔分别升级为T2机枪/火炮/喷火器/电击塔
PRESS z/x #防空炮分别升级为T2防空炮/高射炮

# 巡逻：框选区域内的队伍然后进行从(a2,b2)到(a3,b3)的巡逻循环，最后按 S 停止巡逻
DRAG_TO a1,b1 a2,b2  && PRESS p && CLICK a2,b2 && CLICK a3,b3 && PRESS s

# 守卫：让1号队守护单位k 
press 1 && press g && CLICK k_x,k_y

# 辅助维修：让x,y处的建造者维修或者建造 a,b处的建筑、工事或者单位
click x,y && click a,b button=right
```

## 6. tip

- 你无需担心游戏GUI被遮挡、失去焦点等情况，工具已经处理了这些情况。
- 左上角 fps 文字后面跟着 `zoom …%`，那就是当前画面缩放比例；齿轮/设置入口在评测里是关掉的。
- 游戏中1格约为zoom=100%下的20x20像素，建筑的占用格子面积的情况参见 `docs/百科.md`的'## 单位建筑数值简表'。
- 单位或者建筑周围出现了绿色的圆圈或者方框，表示你当前选中了他们
- 最好减少使用scroll缩放画面的次数，一般50%-100%比较合适。
- **尽量不要自己再对图片做各种crop**，很浪费时间，这对于RTS游戏是致命的，直接查看原始截图会更快
- 虽然大地图的坐标都是相对于GUI窗口而非游戏内部的绝对坐标，但是小地图的尺寸、偏移量是**始终不变的**，你可以利用这一点进行**视角复原、战局观查、单位移动**等操作

