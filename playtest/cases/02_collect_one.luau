-- @datamodel Server
-- 步骤：把角色放到 Coin1 旁边，等客户端发起拾取
-- 通过：3 秒内分数变成 1，Coin1 标记为已拾取（走完整链路：客户端检测 → 远程请求 → 服务端判定）
local coin = T.map().Coins.Coin1
T.teleportNear(coin)
local ok = T.waitUntil(function()
	return T.coins() == 1
end, 3)
return ok and coin:GetAttribute("Collected") == true,
	("分数 %d，Coin1 已拾取 = %s"):format(T.coins(), tostring(coin:GetAttribute("Collected")))
