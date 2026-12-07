-- @datamodel Client
-- 步骤：角色还站在 Coin1 旁，客户端绕过本地去重，连发 3 次「拿 Coin1」
-- 通过：分数不变（重复拾取必须由服务端拦住，不能靠客户端自觉）
local remote = game:GetService("ReplicatedStorage").CoinDemo.RequestCollect
local before = T.coins()
for _ = 1, 3 do
	remote:FireServer("Coin1")
end
task.wait(1)
local after = T.coins()
return after == before, ("连发前分数 %d，连发后 %d"):format(before, after)
