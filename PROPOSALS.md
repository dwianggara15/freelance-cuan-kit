# Freelance Bid Playbook & Verified Opportunity Proposals

Tailored proposals and scope guardrails backed by the working portfolio in [`https://github.com/dwianggara15`](https://github.com/dwianggara15).

---

## Verified Live Opportunity Matrix

| Platform | Opportunity / ID | Verified Scope / Range | Client / Stack | Verdict | Strategy |
| --- | --- | --- | --- | --- | --- |
| **Projects.co.id** | [`8e691d` — Script Check ID Game](https://projects.co.id/public/browse_projects/view/8e691d/script-check-id-game) | `Rp 200,000 - 300,000` · `3 days` | Client: `ChannX` · Tags: `Laravel Framework`, `NodeJS`, `ReactJS`, `TypeScript` | **GO** | Use **Template A**: Pitch working Check-ID + Region API + Digiflazz-ready adapter demo; scope `Rp 200k–300k` strictly to ID Check + Region + API wrapper, price full PPOB top-up dashboard as **Phase 2**. |
| **Projects.co.id** | [`ab6a1d` — Modul payment gateway (Bank Jago)](https://projects.co.id/public/browse_projects/view/ab6a1d/modul-payment-gateway) | Custom / Bank Jago private mutasi | Payment Gateway Module | **NO-GO** (Conditional) | **Do not bid blind.** Only accept if client explicitly agrees to an **official payment aggregator** (Midtrans/Xendit/Duitku) or an **Android notification-listener bridge**. Never promise undocumented mobile banking scraping/login automation. |
| **Freelancer.com** | Python REST API / Automation / Microservice Gigs | `88` live Python jobs observed (`$16 - $703`) | Python, REST API, SQLite/PostgreSQL, Webhooks | **GO** | Use **Template C** with `game_id_ppob_kit` test suite & zero-bloat Python `3.12.10` architecture proof. |
| **Freelancer.com** | Roblox Luau Scripting (Obby / Round / DataStore) | `11` live Roblox jobs observed (`$22 - $432`) | Roblox Studio, Luau (`--!strict`), DataStore, Anti-Exploit | **GO** | Use **Template D** referencing [`RoundManager.luau`](roblox_luau_showcase/RoundManager.luau) & [`CheckpointDataService.luau`](roblox_luau_showcase/CheckpointDataService.luau). |
| **Fastwork** | Integrasi API & Payment Gateway / Webhook | *General service positioning only* (custom quote per scope) | REST API, Midtrans/Xendit/Digiflazz Webhooks | **GO** (Positioning) | Productize into clear scope tiers (Starter / Pro / Enterprise) and showcase [`webhook_verifier.py`](game_id_ppob_kit/webhook_verifier.py) (HMAC-SHA256 + replay window + SQLite idempotency). |

---

## Template A — Projects.co.id `8e691d`: Script Check ID Game (`ChannX`)

**Target URL:** `https://projects.co.id/public/browse_projects/view/8e691d/script-check-id-game`
**Target Budget:** `Rp 200,000 - 300,000` (`3` hari)
**Tags:** `Laravel Framework`, `NodeJS`, `ReactJS`, `TypeScript`

> Halo Kak **ChannX**,
>
> Saya siap mengerjakan **Script Check ID Game** dalam **1–3 hari** dengan struktur API yang bersih, cepat, dan langsung siap dikonsumsi dari stack **Laravel, NodeJS, ReactJS, maupun TypeScript**.
>
> Kebetulan saya sudah menyiapkan demo arsitektur **Game ID Checker + Region Mapper + Adapter PPOB Resmi (Digiflazz-ready)** di GitHub saya:
> 🔗 `https://github.com/dwianggara15`
>
> **Cakupan Fase 1 (sesuai budget Rp 200.000 – Rp 300.000):**
> 1. Endpoint REST API `GET` & `POST /api/check-id` untuk validasi format User ID & Zone ID (MLBB, Free Fire, Genshin Impact, Valorant, PUBG Mobile) + deteksi Region/Server Code otomatis.
> 2. Adapter provider modular (mode Mock untuk testing offline + adapter siap pakai untuk provider resmi seperti Digiflazz / VIP Reseller menggunakan API key milik Kakak — **tanpa scraping ilegal** yang rawan blokir Cloudflare).
> 3. Dokumentasi JSON request/response + contoh integrasi untuk **Laravel (`Http::post`), NodeJS/TypeScript (`fetch`), dan ReactJS**, lengkap dengan unit test terverifikasi.
>
> **Opsi Fase 2 (terpisah jika dibutuhkan nanti):**
> Jika ke depannya Kakak ingin lanjut ke **sistem top-up PPOB live penuh** (sinkronisasi katalog SKU, transaksi deposit, callback webhook HMAC-SHA256, serta dashboard order/mutasi), modulnya sudah tersedia di arsitektur yang sama dan bisa kita lanjutkan sebagai **Phase 2** dengan estimasi terpisah.
>
> Silakan chat jika ingin lihat demo live-nya dulu atau diskusi game apa saja yang perlu diprioritaskan. Terima kasih!

---

## Template B — Fastwork: Integrasi API & Payment Gateway / Webhook (Service Positioning)

> Halo Kak,
>
> Saya berpengalaman membangun integrasi **REST API, Payment Gateway Webhook (Midtrans, Xendit, Duitku), serta callback PPOB (Digiflazz)** dengan standar keamanan production.
>
> **Apa yang Kakak dapatkan (sudah ada blueprint & unit test di GitHub `https://github.com/dwianggara15`):**
> - **Verifikasi Signature HMAC-SHA256 Constant-Time** (`hmac.compare_digest`) + proteksi replay attack (`X-Timestamp` tolerance window) agar endpoint callback tidak bisa dipalsukan.
> - **Idempotent Order Settlement:** Setiap `event_id` dicatat di database (`webhook_events`) sehingga callback ganda dari payment gateway tidak akan memproses saldo/top-up dua kali.
> - **Clean Adapter Pattern:** Mudah disambungkan ke backend Python, Laravel, atau Node.js beserta simulasi testing lokal sebelum live.
>
> Kirimkan saja detail provider atau dokumentasi API yang ingin diintegrasikan, nanti saya bantu rekomendasikan paket yang paling pas dan hemat waktu.

### General Service Scope Positioning (Quote by Scope)

| Tier | Nama Paket | Estimasi Harga | Scope & Deliverables | Estimasi |
| --- | --- | --- | --- | --- |
| **Tier 1 (Starter)** | **Game ID Check / Single API Wrapper** | *Custom quote by scope* | 1–5 game ID & region checker endpoint (`GET/POST`), validasi input ketat, dokumentasi JSON + unit test. | 2 hari |
| **Tier 2 (Pro)** | **Payment / PPOB Webhook Handler** | *Custom quote by scope* | Endpoint webhook HMAC-SHA256 + timestamp guard, idempotent database log, order status updater, sandbox test. | 3–4 hari |
| **Tier 3 (Enterprise)** | **Full Top-Up API & Order Pipeline** | *Custom quote by scope* | Check ID + Region + Official PPOB Adapter (Digiflazz-ready) + Payment Webhook Verifier + SQLite/DB order audit + Admin demo UI. | 5–7 hari |

---

## Template C — Freelancer.com: Python REST API & Webhook Microservice (English)

> Hi there,
>
> I can build your Python REST API / webhook microservice cleanly with zero unnecessary dependencies, full input validation, and automated unit + HTTP integration tests.
>
> **Relevant Production Sample (`github.com/dwianggara15`):**
> I recently built a modular Python 3.12 service featuring:
> - Thread-safe `ThreadingHTTPServer` + SQLite repository with idempotent webhook processing (`orders` + `webhook_events` audit log).
> - Constant-time HMAC-SHA256 signature verification with timestamp replay protection.
> - Clean provider adapter abstraction (`BasePPOBProvider`) supporting both deterministic offline mocks and signed external REST calls, covered by an automated `unittest` suite.
>
> **How I deliver:**
> 1. Milestone 1: Core API schema, validation, and unit tests.
> 2. Milestone 2: External API / webhook integration, error handling, and deployment README.
>
> Happy to review your API docs or payload examples and start right away.

---

## Template D — Freelancer.com: Roblox Luau Server Scripting (English)

> Hi there,
>
> I specialize in **clean, server-authoritative Roblox Luau scripting** (`--!strict`) built to prevent client exploits and DataStore data loss.
>
> **Portfolio Showcase (`github.com/dwianggara15` — `roblox_luau_showcase`):**
> - **`RoundManager.luau`:** Deterministic server round state machine (`Lobby -> Countdown -> Active -> Intermission`) with safe player roster tracking and `RemoteEvent` state replication.
> - **`CheckpointDataService.luau`:** Resilient `DataStoreService` wrapper featuring exponential-backoff retries, dirty-flag autosave, `BindToClose` shutdown flush, and **anti-stage-skip validation** (sequential stage enforcement + server-side distance check).
>
> **Why this matters for your game:**
> - Zero client trust for rewards, checkpoints, or round timers.
> - Modular `ModuleScript` structure that drops cleanly into `ServerScriptService`.
>
> Share your game loop or existing place requirements, and I can propose a clear milestone breakdown today.

---

## Scope Guardrails (Anti-Scope-Creep Rules)

1. **Phase 1 vs. Phase 2 Separation (`8e691d` & Small Gigs):**
   - `Rp 200.000 - 300.000` covers **ID validation + region mapping + clean API wrapper** ONLY.
   - Live deposit balance management, multi-user admin dashboard, payment gateway checkout UI, and automated refund workflows are strictly **Phase 2** add-ons.
2. **Client-Owned Credentials & Legal Compliance:**
   - Client provides their own official Digiflazz / Midtrans / Xendit / VIP Reseller API keys and sandbox/production accounts.
   - **Never accept** requests to scrape third-party top-up websites (e.g., bypassing Cloudflare/Turnstile) or automate private mobile banking logins (`ab6a1d` Bank Jago mutasi scraping = **NO-GO** unless pivoted to official aggregator or client-hosted Android notification bridge).
3. **Revision Cap:**
   - Standard deliverables include **1 round of integration tweaks** within the agreed schema; adding new games/providers or UI redesigns after sign-off is quoted as a new milestone.

---

## Verified Local Environment Notes

- **Runtime Verified:** Local **Python `3.12.10`** runs the API server and `unittest` suite out-of-the-box with zero external dependencies.
- **No `node` / `git` Locally:** Neither `node` nor `git` is installed on the local machine; `game_id_ppob_kit` intentionally avoids Node/npm build steps, and publishing to `https://github.com/dwianggara15` should be done from a Git-enabled environment or via GitHub web upload.
