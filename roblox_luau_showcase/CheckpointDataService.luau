--!strict
--[[
	CheckpointDataService.luau
	Resilient DataStore checkpoint & coin persistence with retry backoff,
	BindToClose flush, and server-side anti-stage-skip validation.
]]

local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

export type PlayerProgress = {
	Stage: number,
	Coins: number,
	BestTimeSeconds: number?,
}

local STORE_NAME = "ObbyProgress_v1"
local MAX_RETRIES = 4
local AUTOSAVE_INTERVAL_SECONDS = 90
local MAX_TOUCH_DISTANCE_STUDS = 18
local STAGE_CLEAR_COIN_REWARD = 15

local CheckpointDataService = {}

local dataStore = DataStoreService:GetDataStore(STORE_NAME)
local profiles: { [number]: PlayerProgress } = {}
local dirtyFlags: { [number]: boolean } = {}
local loadFailed: { [number]: boolean } = {}
local initialized = false
local playerRemovingConn: RBXScriptConnection? = nil

local function defaultProfile(): PlayerProgress
	return {
		Stage = 1,
		Coins = 0,
		BestTimeSeconds = nil,
	}
end

local function keyForUser(userId: number): string
	return ("player_%d"):format(userId)
end

local function retryAsync<T>(operation: () -> T): (boolean, T?)
	for attempt = 1, MAX_RETRIES do
		local ok, result = pcall(operation)
		if ok then
			return true, result
		end
		if attempt < MAX_RETRIES then
			task.wait(2 ^ (attempt - 1))
		end
	end
	return false, nil
end

local function replicateStage(player: Player, progress: PlayerProgress)
	local leaderstats = player:FindFirstChild("leaderstats")
	if leaderstats then
		local stageVal = leaderstats:FindFirstChild("Stage")
		local coinsVal = leaderstats:FindFirstChild("Coins")
		if stageVal and stageVal:IsA("IntValue") then
			stageVal.Value = progress.Stage
		end
		if coinsVal and coinsVal:IsA("IntValue") then
			coinsVal.Value = progress.Coins
		end
	end

	local remotes = ReplicatedStorage:FindFirstChild("Remotes")
	if remotes and remotes:IsA("Folder") then
		local event = remotes:FindFirstChild("CheckpointReached")
		if event and event:IsA("RemoteEvent") then
			event:FireClient(player, progress.Stage, progress.Coins)
		end
	end
end

local function ensureLeaderstats(player: Player, progress: PlayerProgress)
	local leaderstats = Instance.new("Folder")
	leaderstats.Name = "leaderstats"
	leaderstats.Parent = player

	local stage = Instance.new("IntValue")
	stage.Name = "Stage"
	stage.Value = progress.Stage
	stage.Parent = leaderstats

	local coins = Instance.new("IntValue")
	coins.Name = "Coins"
	coins.Value = progress.Coins
	coins.Parent = leaderstats
end

function CheckpointDataService.LoadPlayer(player: Player): PlayerProgress
	local userId = player.UserId
	local ok, stored = retryAsync(function(): any
		local data: any = dataStore:GetAsync(keyForUser(userId))
		return data
	end)

	local profile = defaultProfile()
	if not ok then
		loadFailed[userId] = true
	else
		loadFailed[userId] = nil
		if type(stored) == "table" then
			local storedData: any = stored
			profile.Stage = math.max(1, tonumber(storedData.Stage) or 1)
			profile.Coins = math.max(0, tonumber(storedData.Coins) or 0)
			if type(storedData.BestTimeSeconds) == "number" then
				profile.BestTimeSeconds = storedData.BestTimeSeconds
			end
		end
	end

	if player.Parent ~= Players then
		loadFailed[userId] = nil
		return profile
	end

	profiles[userId] = profile
	dirtyFlags[userId] = false
	ensureLeaderstats(player, profile)
	return profile
end

function CheckpointDataService.SaveUserId(userId: number): boolean
	local profile = profiles[userId]
	if not profile or not dirtyFlags[userId] or loadFailed[userId] then
		return true
	end

	local ok = retryAsync(function()
		dataStore:UpdateAsync(keyForUser(userId), function()
			return {
				Stage = profile.Stage,
				Coins = profile.Coins,
				BestTimeSeconds = profile.BestTimeSeconds,
			}
		end)
		return true
	end)

	if ok then
		dirtyFlags[userId] = false
	end
	return ok
end

function CheckpointDataService.UnloadPlayer(player: Player)
	local userId = player.UserId
	if profiles[userId] == nil and dirtyFlags[userId] == nil and loadFailed[userId] == nil then
		return
	end
	CheckpointDataService.SaveUserId(userId)
	profiles[userId] = nil
	dirtyFlags[userId] = nil
	loadFailed[userId] = nil
end

function CheckpointDataService.TryAdvanceStage(
	player: Player,
	targetStage: number,
	checkpointPart: BasePart
): boolean
	local profile = profiles[player.UserId]
	if not profile then
		return false
	end

	-- Reject client/exploit stage skipping: only sequential next stage is valid.
	if targetStage ~= profile.Stage + 1 then
		return false
	end

	local character = player.Character
	local root = if character then character:FindFirstChild("HumanoidRootPart") else nil
	if not (root and root:IsA("BasePart")) then
		return false
	end

	if (root.Position - checkpointPart.Position).Magnitude > MAX_TOUCH_DISTANCE_STUDS then
		return false
	end

	profile.Stage = targetStage
	profile.Coins += STAGE_CLEAR_COIN_REWARD
	dirtyFlags[player.UserId] = true
	replicateStage(player, profile)
	return true
end

function CheckpointDataService.Init()
	if initialized then
		return
	end
	initialized = true

	if not playerRemovingConn then
		playerRemovingConn = Players.PlayerRemoving:Connect(function(player)
			CheckpointDataService.UnloadPlayer(player)
		end)
	end

	task.spawn(function()
		while initialized do
			task.wait(AUTOSAVE_INTERVAL_SECONDS)
			for _, player in ipairs(Players:GetPlayers()) do
				CheckpointDataService.SaveUserId(player.UserId)
			end
		end
	end)

	game:BindToClose(function()
		local dirtyUsers: { number } = {}
		for userId, isDirty in pairs(dirtyFlags) do
			if isDirty then
				table.insert(dirtyUsers, userId)
			end
		end

		local remaining = #dirtyUsers
		for _, userId in ipairs(dirtyUsers) do
			task.spawn(function()
				pcall(CheckpointDataService.SaveUserId, userId)
				remaining -= 1
			end)
		end

		while remaining > 0 do
			task.wait()
		end
	end)
end

return CheckpointDataService
