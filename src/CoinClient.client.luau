--[[
	金币客户端：靠近金币时向服务端请求拾取。
	客户端只负责「别重复发」，真正的去重和距离判定都在服务端。
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local demo = ReplicatedStorage:WaitForChild("CoinDemo")
local Config = require(demo:WaitForChild("Config"))
local requestCollect = demo:WaitForChild("RequestCollect")
local coins = workspace:WaitForChild("CoinDemo"):WaitForChild("Coins")

local player = Players.LocalPlayer
local CHECK_INTERVAL = 0.1
local range = Config.PICKUP_RANGE - 1 -- 比服务端判定小一点，避免网络延迟下在边缘反复被拒

local sent: { [string]: boolean } = {}
local elapsed = 0

RunService.Heartbeat:Connect(function(dt)
	elapsed += dt
	if elapsed < CHECK_INTERVAL then
		return
	end
	elapsed = 0

	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not root then
		return
	end
	for _, coin in coins:GetChildren() do
		if not sent[coin.Name] and not coin:GetAttribute("Collected")
			and (root.Position - coin.Position).Magnitude <= range then
			sent[coin.Name] = true
			requestCollect:FireServer(coin.Name)
		end
	end
end)
