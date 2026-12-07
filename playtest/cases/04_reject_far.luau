-- @datamodel Client
-- 步骤：角色在 Coin1 旁（离 Coin5 有 40 格），客户端伪造「拿 Coin5」的请求
-- 通过：分数不变，Coin5 没被拿走（距离由服务端判定）
local remote = game:GetService("ReplicatedStorage").CoinDemo.RequestCollect
local coin5 = T.map().Coins.Coin5
local before = T.coins()
remote:FireServer("Coin5")
task.wait(1)
local after = T.coins()
local taken = coin5:GetAttribute("Collected") == true
return after == before and not taken, ("请求前分数 %d，请求后 %d，Coin5 被拿走 = %s"):format(before, after, tostring(taken))
