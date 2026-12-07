--[[
	金币服务端（权威）：客户端只能「请求」拾取，拿不拿得到由服务端判。
	判定：金币存在 → 没被拿过 → 玩家离金币够近。三条都过才加分。
	集满 COIN_COUNT 枚，门打开（属性 Open = true）。
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local demo = ReplicatedStorage:WaitForChild("CoinDemo")
local Config = require(demo:WaitForChild("Config"))
local requestCollect = demo:WaitForChild("RequestCollect")

local map = workspace:WaitForChild("CoinDemo")
local coins = map:WaitForChild("Coins")
local door = map:WaitForChild("Door")

-- 跑测用：服务端脚本真正跑起来的版本，跑测前和本地 Config 核对
map:SetAttribute("ServerVersion", Config.VERSION)

local function onPlayerAdded(player: Player)
	local stats = Instance.new("Folder")
	stats.Name = "leaderstats"
	local count = Instance.new("IntValue")
	count.Name = "Coins"
	count.Parent = stats
	stats.Parent = player
end

local function openDoor()
	door:SetAttribute("Open", true)
	door.Transparency = 0.8
	door.CanCollide = false
	print("[CoinDemo] 门已打开")
end

local function onRequestCollect(player: Player, coinName: unknown)
	if typeof(coinName) ~= "string" then
		return
	end
	local coin = coins:FindFirstChild(coinName)
	if not coin or not coin:IsA("BasePart") then
		return
	end
	-- 【故意改坏】删掉了「同一枚金币只能拿一次」的判断。
	-- 客户端有本地去重，正常玩看不出问题；但客户端连发请求就能重复加分。

	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not root or (root.Position - coin.Position).Magnitude > Config.PICKUP_RANGE then
		warn(("[CoinDemo] 拒绝 %s 拿 %s：距离太远"):format(player.Name, coinName))
		return
	end

	coin:SetAttribute("Collected", true)
	coin.Transparency = 1

	local count = player.leaderstats.Coins
	count.Value += 1
	print(("[CoinDemo] %s 拿到 %s（%d/%d）"):format(player.Name, coinName, count.Value, Config.COIN_COUNT))

	if count.Value >= Config.COIN_COUNT and not door:GetAttribute("Open") then
		openDoor()
	end
end

Players.PlayerAdded:Connect(onPlayerAdded)
for _, player in Players:GetPlayers() do
	onPlayerAdded(player)
end
requestCollect.OnServerEvent:Connect(onRequestCollect)
