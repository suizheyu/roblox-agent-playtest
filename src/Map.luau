--[[
	在 Edit 里搭地图：5 枚金币排成一行，尽头一扇门。
	由 playtest/install.py 在 Edit 数据模型里执行，结果是编辑态的普通零件，可直接保存进场景。
]]
local old = workspace:FindFirstChild("CoinDemo")
if old then
	old:Destroy()
end

local map = Instance.new("Folder")
map.Name = "CoinDemo"

local coins = Instance.new("Folder")
coins.Name = "Coins"
coins.Parent = map

for i = 1, 5 do
	local coin = Instance.new("Part")
	coin.Name = "Coin" .. i
	coin.Shape = Enum.PartType.Cylinder
	coin.Size = Vector3.new(0.4, 3, 3)
	coin.CFrame = CFrame.new(i * 10, 3, 20) * CFrame.Angles(0, 0, math.rad(90))
	coin.Anchored = true
	coin.CanCollide = false
	coin.Material = Enum.Material.Neon
	coin.Color = Color3.fromRGB(255, 200, 40)
	coin.Parent = coins
end

local door = Instance.new("Part")
door.Name = "Door"
door.Size = Vector3.new(12, 10, 1)
door.CFrame = CFrame.new(30, 5, 40)
door.Anchored = true
door.Color = Color3.fromRGB(200, 60, 60)
door.Parent = map

local spawn = workspace:FindFirstChildOfClass("SpawnLocation")
if spawn then
	spawn.CFrame = CFrame.new(30, 0.5, 0)
end

map.Parent = workspace
return "map ok"
