# Roblox Luau Showcase — Server-Authoritative Architecture

Production-ready Luau `ModuleScript` portfolio samples designed for **Freelancer.com** and **Fastwork** Roblox scripting contracts (Obby, Tower, Survival, and Minigame experiences).

## Modules Included

| File | Location in Studio | Purpose |
| --- | --- | --- |
| [`RoundManager.luau`](RoundManager.luau) | `ServerScriptService/Modules/RoundManager` | Deterministic server-authoritative round state machine (`Lobby` -> `Countdown` -> `Active` -> `Intermission`) with RemoteEvent replication and safe cleanup. |
| [`CheckpointDataService.luau`](CheckpointDataService.luau) | `ServerScriptService/Modules/CheckpointDataService` | `DataStoreService` persistence with exponential-backoff retries, dirty-flag autosave, `BindToClose` flush, and server-side anti-skip checkpoint validation. |

## Quick Integration in Roblox Studio

1. Create `ReplicatedStorage/Remotes` containing:
   - `RoundStateChanged` (`RemoteEvent`)
   - `CheckpointReached` (`RemoteEvent`)
2. Place both `.luau` files inside `ServerScriptService/Modules/`.
3. Require and initialize both modules from a single bootstrap `Script` in `ServerScriptService`:

```lua
--!strict
local Players = game:GetService("Players")
local ServerScriptService = game:GetService("ServerScriptService")

local RoundManager = require(ServerScriptService.Modules.RoundManager)
local CheckpointDataService = require(ServerScriptService.Modules.CheckpointDataService)

CheckpointDataService.Init()
RoundManager.StartLoop()

Players.PlayerAdded:Connect(function(player)
	CheckpointDataService.LoadPlayer(player)
end)

Players.PlayerRemoving:Connect(function(player)
	CheckpointDataService.UnloadPlayer(player)
end)
```

## Security & Engineering Guarantees
- **Zero client trust:** Clients never decide round transitions, stage numbers, or coin payouts.
- **Anti-skip validation:** `CheckpointDataService.TryAdvanceStage` enforces sequential progression (`nextStage == currentStage + 1`) and physical proximity to the checkpoint part.
- **Graceful shutdown:** `game:BindToClose` flushes all dirty player profiles before the server closes.
