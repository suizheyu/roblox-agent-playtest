# 跑测报告

- 时间：2026-12-07 23:01:28
- Studio：Baseplate 空白场景（本机 Roblox Studio）
- 代码版本：本地 `1.0.0-broken`，Play 里服务端 `1.0.0-broken`（一致，测的是新代码）
- 结果：**4/5 通过**

| 用例 | 数据模型 | 结果 | 实际 | 耗时 |
|---|---|---|---|---:|
| 01_start_zero | Server | ✅ 通过 | 分数 0，未拾取金币 5 枚，门打开 = false | 0.2s |
| 02_collect_one | Server | ✅ 通过 | 分数 1，Coin1 已拾取 = true | 0.3s |
| 03_no_double_collect | Client | ❌ 失败 | 连发前分数 1，连发后 4 | 1.2s |
| 04_reject_far | Client | ✅ 通过 | 请求前分数 4，请求后 4，Coin5 被拿走 = false | 1.2s |
| 05_door_opens | Server | ✅ 通过 | 分数 4 → 8（+4），门打开 = true，可穿过 = true | 0.8s |

## 每条用例

### 01_start_zero — ✅ 通过

- 步骤：开局读玩家分数、金币和门的状态
- 期望：分数 0，5 枚金币都没被拿，门关着
- 实际：分数 0，未拾取金币 5 枚，门打开 = false

### 02_collect_one — ✅ 通过

- 步骤：把角色放到 Coin1 旁边，等客户端发起拾取
- 期望：3 秒内分数变成 1，Coin1 标记为已拾取（走完整链路：客户端检测 → 远程请求 → 服务端判定）
- 实际：分数 1，Coin1 已拾取 = true

### 03_no_double_collect — ❌ 失败

- 步骤：角色还站在 Coin1 旁，客户端绕过本地去重，连发 3 次「拿 Coin1」
- 期望：分数不变（重复拾取必须由服务端拦住，不能靠客户端自觉）
- 实际：连发前分数 1，连发后 4

### 04_reject_far — ✅ 通过

- 步骤：角色在 Coin1 旁（离 Coin5 有 40 格），客户端伪造「拿 Coin5」的请求
- 期望：分数不变，Coin5 没被拿走（距离由服务端判定）
- 实际：请求前分数 4，请求后 4，Coin5 被拿走 = false

### 05_door_opens — ✅ 通过

- 步骤：依次走到 Coin2 ~ Coin5 旁边，每枚等它被拾取
- 期望：这一条里分数涨了 4，门的 Open 属性为 true 且可以穿过（只看增量，前面用例出错不会连带本条失败）
- 实际：分数 4 → 8（+4），门打开 = true，可穿过 = true

## 游戏日志（[CoinDemo]）

```
[CoinDemo] Player1 拿到 Coin1（1/5）
[CoinDemo] Player1 拿到 Coin1（2/5）
[CoinDemo] Player1 拿到 Coin1（3/5）
[CoinDemo] Player1 拿到 Coin1（4/5）
[CoinDemo] 拒绝 Player1 拿 Coin5：距离太远
[CoinDemo] Player1 拿到 Coin2（5/5）
[CoinDemo] 门已打开
[CoinDemo] Player1 拿到 Coin3（6/5）
[CoinDemo] Player1 拿到 Coin4（7/5）
[CoinDemo] Player1 拿到 Coin5（8/5）
```
