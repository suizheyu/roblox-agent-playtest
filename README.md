# roblox-agent-playtest

**让 AI Agent 改完 Roblox 代码后，自己进 Studio 验收**：一条命令装代码、开 Play、核对跑的是新代码、按用例操作角色和发请求、读游戏状态判对错、停 Play、出带截图的报告。全程不用人点。

> 配套仓库 [ai-gamedev-kit](https://github.com/suizheyu/ai-gamedev-kit) 讲的是怎么管 AI（规则、分工、钩子）；这个仓库是其中「没实测不算完成」那一条的可运行实现。

![跑测演示](docs/demo.gif)

## 30 秒上手

环境：Windows / macOS，Python 3.10+，Roblox Studio（Assistant 设置里启用 MCP Server）。不需要 Rojo。

1. Studio 里新建一个 **Baseplate 空白场景**（不要用正式项目的场景）。
2. 跑：

```bash
python playtest/run_tests.py
```

输出：

```
[1/5] Studio：Baseplate (…) placeId=0
[2/5] 代码和地图已装进 Edit
[3/5] Play 已就绪，服务端版本 1.0.0，本地 1.0.0
  PASS  01_start_zero         分数 0，未拾取金币 5 枚，门打开 = false
  PASS  02_collect_one        分数 1，Coin1 已拾取 = true
  PASS  03_no_double_collect  连发前分数 1，连发后 1
  PASS  04_reject_far         请求前分数 1，请求后 1，Coin5 被拿走 = false
  PASS  05_door_opens         分数 5，门打开 = true，可穿过 = true
[4/5] 用例跑完
[5/5] 5/5 通过，报告：playtest/out/report.md
```

报告样例：[docs/report-sample.md](docs/report-sample.md)。

## 它真能抓 bug 吗

分支 [`demo/broken`](https://github.com/suizheyu/roblox-agent-playtest/tree/demo/broken) 删掉了服务端「同一枚金币只能拿一次」的判断（客户端的本地去重还在，正常玩看不出问题）。同样一条命令，第 3 条用例失败：

```
  FAIL  03_no_double_collect  连发前分数 1，连发后 4
```

报告：[docs/report-broken-sample.md](docs/report-broken-sample.md)。这正是「只在客户端防住、服务端没防」的典型漏洞，人肉点测很难发现。

## 原理

```
AI Agent（Claude Code / Cursor …）
   │  python playtest/run_tests.py
   ▼
run_tests.py ── studio_mcp.py ── stdio JSON-RPC ──▶ StudioMCP ──▶ Studio 插件
                                                                 ├ Edit：装代码、搭地图
                                                                 ├ Server：读权威状态、移动角色
                                                                 └ Client：以玩家身份发请求
```

1. **装代码**：把 `src/` 的源码写进 Edit 数据模型（`execute_luau` 设置 `Script.Source`），地图也在 Edit 里搭好。
2. **开 Play，核对新代码**：服务端脚本启动时把 `Config.VERSION` 写到 `workspace.CoinDemo` 的属性上；跑测前和本地版本比对，对不上直接停。
3. **跑用例**：每条用例是一个 `.luau` 文件，头部写数据模型、步骤、通过标准，最后 `return 是否通过, 实际情况`。脚本把 [`prelude.luau`](playtest/prelude.luau) 的小工具拼在前面，放进 `pcall` 执行，用标记串把结果取回来。
4. **截图、日志、报告**：每条用例后截一张图，收集 `[CoinDemo]` 开头的游戏日志，写 `playtest/out/report.md`。

## 写自己的用例

```lua
-- @datamodel Server
-- 步骤：把角色放到 Coin1 旁边，等客户端发起拾取
-- 通过：3 秒内分数变成 1
local coin = T.map().Coins.Coin1
T.teleportNear(coin)
local ok = T.waitUntil(function() return T.coins() == 1 end, 3)
return ok, ("分数 %d"):format(T.coins())
```

- `Server`：读权威状态、移动角色。`Client`：以玩家身份发远程请求，验证服务端会不会被骗。
- 只跑部分用例：`python playtest/run_tests.py 02 03`。
- 录下整局：`python playtest/run_tests.py --record`（Studio 窗口要在前台，否则 3D 视口不渲染，录像和截图都是白屏；脚本会检测白屏截图并在报告里标为无效）。

## 踩过的坑（都已在脚本里处理）

| 坑 | 处理 |
|---|---|
| 每次新起 StudioMCP 进程，Studio 插件要 3~4 秒才重连，期间调用报「没有连上的 Studio」 | `studio_mcp.py` 每次调用前等连接，掉线在同一时间预算内重试 |
| 改完代码马上开 Play，跑的还是旧代码 | 版本号写进属性，Play 里核对，不一致就停 |
| Play 里 `execute_luau` 的 `require` 拿到的是模块新副本，运行时状态是空的 | 用例只读实例、属性、leaderstats，不读模块里的表 |
| 角色靠物理走路，位置有误差，用例时好时坏 | 用 `PivotTo` 瞬移到目标旁边，拾取仍走真实的客户端检测和远程请求 |
| 误把测试代码装进正式项目场景（新版 Studio 新建场景也有 placeId，不能靠它判断） | 场景里已有别的脚本时默认拒绝安装 |
| 别人正在 Play 时被打断 | 发现 Studio 已在 Play 就退出，不去停别人的 Play |

## 给 AI Agent 的规则

把 [`AGENTS.snippet.md`](AGENTS.snippet.md) 的内容贴进你的 `AGENTS.md` / `CLAUDE.md`，Agent 改完代码就会自己跑测、按报告汇报。

## 目录

```
src/                      金币小游戏（Config、地图、服务端、客户端）
playtest/run_tests.py     一条命令跑测
playtest/studio_mcp.py    命令行连 Studio MCP（也可单独用：list / call / luau）
playtest/prelude.luau     用例里可用的小工具 T.*
playtest/cases/           5 条用例
docs/                     报告样例、演示动图
```

## 许可证

[MIT](LICENSE)
