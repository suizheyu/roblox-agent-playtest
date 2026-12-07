--[[
	金币小游戏的配置。装进 ReplicatedStorage.CoinDemo.Config。
	VERSION 每次改代码都要改：跑测前用它核对 Studio 里跑的是新代码。
]]
return {
	VERSION = "1.0.0-broken",
	COIN_COUNT = 5,
	PICKUP_RANGE = 8, -- 服务端判定拾取的最大距离（studs）
}
