-- @datamodel Server
-- 步骤：开局读玩家分数、金币和门的状态
-- 通过：分数 0，5 枚金币都没被拿，门关着
local untouched = 0
for _, coin in T.map().Coins:GetChildren() do
	if not coin:GetAttribute("Collected") then
		untouched += 1
	end
end
local count = T.coins()
local open = T.map().Door:GetAttribute("Open") == true
return count == 0 and untouched == 5 and not open,
	("分数 %d，未拾取金币 %d 枚，门打开 = %s"):format(count, untouched, tostring(open))
