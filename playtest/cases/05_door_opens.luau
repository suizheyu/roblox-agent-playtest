-- @datamodel Server
-- 步骤：依次走到 Coin2 ~ Coin5 旁边，每枚等它被拾取
-- 通过：这一条里分数涨了 4，门的 Open 属性为 true 且可以穿过（只看增量，前面用例出错不会连带本条失败）
local coins = T.map().Coins
local before = T.coins()
local missed = {}
for i = 2, 5 do
	local coin = coins["Coin" .. i]
	T.teleportNear(coin)
	local ok = T.waitUntil(function()
		return coin:GetAttribute("Collected") == true
	end, 3)
	if not ok then
		table.insert(missed, coin.Name)
	end
end
local door = T.map().Door
T.waitUntil(function()
	return door:GetAttribute("Open") == true
end, 2)
local open = door:GetAttribute("Open") == true
local gained = T.coins() - before
local detail = ("分数 %d → %d（+%d），门打开 = %s，可穿过 = %s"):format(
	before, T.coins(), gained, tostring(open), tostring(not door.CanCollide))
if #missed > 0 then
	detail ..= "，没拿到：" .. table.concat(missed, "、")
end
return gained == 4 and open and not door.CanCollide, detail
