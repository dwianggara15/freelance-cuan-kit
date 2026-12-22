# Freelance Cuan Kit — Game ID / PPOB Webhook API & Roblox Luau Portfolio

Production-ready freelance portfolio kit by **Dwi Anggara** ([github.com/dwianggara15](https://github.com/dwianggara15)), built to close paid contracts on **Projects.co.id**, **Fastwork**, and **Freelancer.com** without fragile web scraping or third-party dependency bloat.

---

## Project Overview

This repository contains two immediately demoable, revenue-oriented codebases:

1. **`game_id_ppob_kit/` (Python 3.12+ Stdlib Only)**
   - **Game ID & Region Checker:** Deterministic validation & server/region mapping for **Mobile Legends (`mlbb`)**, **Free Fire (`ff`)**, **Genshin Impact (`genshin`)**, **Valorant (`valorant`)**, and **PUBG Mobile (`pubgm`)** — zero checkout scraping.
   - **Official PPOB Adapter Architecture:** Clean `BasePPOBProvider` interface with an offline `MockPPOBProvider` for instant demos and an `OfficialPPOBProvider` (Digiflazz-compatible `/price-list` and `/transaction` MD5 signing via `urllib.request`).
   - **HMAC-SHA256 Webhook Verifier:** Constant-time `hmac.compare_digest` signature check, timestamp replay-window guard (`X-Timestamp`), and idempotent SQLite `OrderStore` audit log (`orders` + `webhook_events`).
   - **Zero-Dependency Dashboard:** Built-in interactive dark-mode UI served at `GET /`.

2. **`roblox_luau_showcase/` (Strict Roblox Luau)**
   - `RoundManager.luau`: Server-authoritative round state machine (`Lobby` -> `Countdown` -> `Active` -> `Intermission`).
   - `CheckpointDataService.luau`: `DataStoreService` persistence with exponential-backoff retries, dirty-flag autosave, `BindToClose` flush, and anti-skip distance validation.

---

## Quickstart

Requires **Python 3.12+** (verified locally on **Python `3.12.10`**, zero `pip install` needed, and runs without `node` or `git` installed):

```bash
# 1. Inspect CLI options
python -m game_id_ppob_kit --help

# 2. Run the full unit + live HTTP integration test suite
python -m unittest discover -s game_id_ppob_kit/tests -v

# 3. Start the local demo server (Mock mode on http://127.0.0.1:8000)
python -m game_id_ppob_kit --host 127.0.0.1 --port 8000
```

### Environment Variables (Official Mode)

Set environment variables instead of hardcoding secrets:

```bash
set PPOB_PROVIDER=official
set PPOB_USERNAME=your_digiflazz_username
set PPOB_API_KEY=your_digiflazz_api_key
set PPOB_WEBHOOK_SECRET=your_strong_hmac_secret
set PPOB_DB_PATH=data/orders.sqlite3
python -m game_id_ppob_kit
```

---

## REST API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Interactive HTML dashboard (ID Check, Order Sim, Webhook Tester) |
| `GET` | `/health` | Health check, active provider mode, supported games |
| `GET` | `/api/games` | Supported games and input format rules |
| `GET` | `/api/check-id?game=mlbb&user_id=123456789&zone_id=2145` | Validate ID, detect region/server code, return lookup result |
| `POST` | `/api/check-id` | JSON body equivalent for Laravel / Node.js / React clients |
| `GET` | `/api/catalog?game=mlbb` | List top-up SKUs and IDR pricing |
| `GET` | `/api/orders` | List persisted orders from SQLite |
| `GET` | `/api/orders/<ref_id>` | Fetch single order by reference ID |
| `POST` | `/api/orders` | Create top-up order (`PENDING`) via active provider adapter |
| `POST` | `/api/webhooks/payment` | Verify `X-Signature` + `X-Timestamp` and settle order idempotently |
| `GET` | `/api/webhooks/events` | Inspect verified webhook audit trail |
| `POST` | `/api/webhooks/sign-demo` | Generate test HMAC headers (enabled in `mock` mode only) |

---

## Roblox Luau Showcase

See [`roblox_luau_showcase/README_ROBLOX.md`](roblox_luau_showcase/README_ROBLOX.md) for Studio placement (`ServerScriptService/Modules`) and bootstrap script wiring:
- [`RoundManager.luau`](roblox_luau_showcase/RoundManager.luau)
- [`CheckpointDataService.luau`](roblox_luau_showcase/CheckpointDataService.luau)

---

## 7-Day Monetization Roadmap

| Day | Action | Target Platform |
| --- | --- | --- |
| **Day 1** | Upload/push this repository to `https://github.com/dwianggara15` (from a Git-enabled environment or GitHub web upload, as `git` is not installed locally) and verify live README + test output. | GitHub |
| **Day 2** | Bid on **Script Check ID Game (`8e691d`)** using `PROPOSALS.md` Template A with strict Phase 1 (`Rp 200,000 - 300,000`) vs Phase 2 PPOB scoping. | Projects.co.id |
| **Day 3** | Publish general service positioning gigs for **Integrasi API & Payment Gateway / HMAC Webhook** (Starter / Pro / Enterprise — scope-based quote). | Fastwork |
| **Day 4** | Submit targeted bids on Python REST API / automation / webhook jobs (verified pool: `88` jobs, `$16 - $703`) using Template C + GitHub profile link. | Freelancer.com |
| **Day 5** | Submit targeted bids on Roblox Obby / Round / DataStore scripting jobs (verified pool: `11` jobs, `$22 - $432`) using Template D + `roblox_luau_showcase`. | Freelancer.com |
| **Day 6** | Follow up active chats with 2-minute live local screen-share / Loom demo of `http://127.0.0.1:8000` and `RoundManager.luau`. | All Platforms |
| **Day 7** | Convert first Phase 1 Check-ID or Webhook client into Phase 2 (Full Digiflazz PPOB Top-Up + Admin Dashboard retainer). | Direct / Repeat |

---

## Bid Playbook

Ready-to-paste Indonesian & English proposals, scope guardrails, and verified live URLs are documented in [`PROPOSALS.md`](PROPOSALS.md).
