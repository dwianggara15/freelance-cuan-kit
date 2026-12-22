--!strict
--[[
	RoundManager.luau
	Server-authoritative round lifecycle state machine for Obby / Tower / Minigame servers.
	States: "Lobby" -> "Countdown" -> "Active" -> "Intermission"
]]

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

export type RoundPhase = "Lobby" | "Countdown" | "Active" | "Intermission"

export type RoundSnapshot = {
	Phase: RoundPhase,
	TimeRemaining: number,
	ActivePlayers: number,
	RoundNumber: number,
}

local CONFIG = {
	MinPlayers = 2,
	CountdownSeconds = 8,
	ActiveSeconds = 120,
	IntermissionSeconds = 6,
}

local RoundManager = {}

local currentPhase: RoundPhase = "Lobby"
local timeRemaining = 0
local roundNumber = 0
local running = false
local activeRoster: { [Player]: boolean } = {}
local playerRemovingConn: RBXScriptConnection? = nil
local phaseCallbacks: { [RoundPhase]: { (RoundSnapshot) -> () } } = {
	Lobby = {},
	Countdown = {},
	Active = {},
	Intermission = {},
}

local function getStateRemote(): RemoteEvent?
	local remotes = ReplicatedStorage:FindFirstChild("Remotes")
	if remotes and remotes:IsA("Folder") then
		local event = remotes:FindFirstChild("RoundStateChanged")
		if event and event:IsA("RemoteEvent") then
			return event
		end
	end
	return nil
end

local function countActivePlayers(): number
	local total = 0
	for player, alive in pairs(activeRoster) do
		if alive and player.Parent == Players then
			total += 1
		else
			activeRoster[player] = nil
		end
	end
	return total
end

function RoundManager.GetSnapshot(): RoundSnapshot
	return {
		Phase = currentPhase,
		TimeRemaining = timeRemaining,
		ActivePlayers = countActivePlayers(),
		RoundNumber = roundNumber,
	}
end

local function broadcastState()
	local snapshot = RoundManager.GetSnapshot()
	local remote = getStateRemote()
	if remote then
		remote:FireAllClients(snapshot)
	end
end

local function setPhase(newPhase: RoundPhase, duration: number)
	currentPhase = newPhase
	timeRemaining = duration
	broadcastState()

	local snapshot = RoundManager.GetSnapshot()
	for _, callback in ipairs(phaseCallbacks[newPhase]) do
		task.spawn(callback, snapshot)
	end
end

function RoundManager.OnPhase(phase: RoundPhase, callback: (RoundSnapshot) -> ())
	table.insert(phaseCallbacks[phase], callback)
end

function RoundManager.EliminatePlayer(player: Player)
	if activeRoster[player] then
		activeRoster[player] = nil
		broadcastState()
	end
end

local function seedActiveRoster()
	table.clear(activeRoster)
	for _, player in ipairs(Players:GetPlayers()) do
		activeRoster[player] = true
	end
end

local function runTimedPhase(phase: RoundPhase, duration: number, earlyStop: (() -> boolean)?)
	setPhase(phase, duration)
	while timeRemaining > 0 and running do
		if earlyStop and earlyStop() then
			break
		end
		task.wait(1)
		timeRemaining -= 1
		broadcastState()
	end
end

function RoundManager.StartLoop()
	if running then
		return
	end
	running = true

	if not playerRemovingConn then
		playerRemovingConn = Players.PlayerRemoving:Connect(function(player)
			activeRoster[player] = nil
		end)
	end

	task.spawn(function()
		while running do
			if #Players:GetPlayers() < CONFIG.MinPlayers then
				if currentPhase ~= "Lobby" then
					table.clear(activeRoster)
					setPhase("Lobby", 0)
				end
				task.wait(1)
				continue
			end

			runTimedPhase("Countdown", CONFIG.CountdownSeconds, function()
				return #Players:GetPlayers() < CONFIG.MinPlayers
			end)
			if #Players:GetPlayers() < CONFIG.MinPlayers then
				continue
			end

			roundNumber += 1
			seedActiveRoster()
			runTimedPhase("Active", CONFIG.ActiveSeconds, function()
				return countActivePlayers() <= 0
			end)

			table.clear(activeRoster)
			if not running then
				break
			end
			runTimedPhase("Intermission", CONFIG.IntermissionSeconds, nil)
		end
	end)
end

function RoundManager.StopLoop()
	running = false
	if playerRemovingConn then
		playerRemovingConn:Disconnect()
		playerRemovingConn = nil
	end
end

return RoundManager
