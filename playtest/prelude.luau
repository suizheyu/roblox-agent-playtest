--[[
	每条用例前面都会拼上这段，提供几个小工具。
	Server 和 Client 数据模型里都能用（teleportNear 只在 Server 里有效）。
	注意：Play 里 require 到的是模块的新副本，读状态要读实例和属性，不读模块里的表。
]]
local Players = game:GetService("Players")

local T = {}

function T.player(): Player
	return Players.LocalPlayer or Players:GetPlayers()[1]
end

function T.map(): Folder
	return workspace:WaitForChild("CoinDemo")
end

function T.coins(): number
	return T.player():WaitForChild("leaderstats"):WaitForChild("Coins").Value
end

-- 每 0.1 秒查一次 fn()，timeout 秒内变成 true 就返回 true
function T.waitUntil(fn: () -> boolean, timeout: number?): boolean
	local deadline = os.clock() + (timeout or 3)
	while os.clock() < deadline do
		if fn() then
			return true
		end
		task.wait(0.1)
	end
	return fn()
end

-- 把角色瞬移到 part 旁边（offset 默认在 part 后方 3 格），面朝 part。只在 Server 里用。
function T.teleportNear(part: BasePart, offset: Vector3?)
	local character = T.player().Character
	assert(character, "角色还没生成")
	local pos = part.Position + (offset or Vector3.new(0, 0, -3))
	local target = Vector3.new(part.Position.X, pos.Y, part.Position.Z)
	character:PivotTo(CFrame.lookAt(pos, target))
end
