# Shanghai Living Heritage Travel Planner

Vue 3 + FastAPI application for exploring Shanghai hotels and intangible cultural heritage venues, asking source-grounded cultural questions, and creating, saving and revising travel plans. Includes Chinese/English interfaces, resource maps, user accounts and an administrator service-assistance workflow.

**Assessment starts with downloading this complete repository and running it on your own computer.** Follow the installation below, create the documented assessment accounts, then use the [complete assessment walkthrough](USER_GUIDE.md). The Shanghai pilot contains **234 hotels, 125 active heritage venues and 283 spatial links**.

To reproduce the remote-sharing setup used during the project, run the compiled application locally and configure your own ngrok tunnel using [NGROK_SETUP.md](NGROK_SETUP.md). The assessment does not depend on a team-hosted URL.

**Start here:** [installation](#download-and-install) · [assessment accounts](#assessment-accounts) · [three core features](#try-these-three-core-features-first) · [ngrok reproduction](NGROK_SETUP.md) · [data and attribution](DATA_NOTICE.md).

```mermaid
flowchart TD
    A[Chinese / English browser interface] --> B[FastAPI business API and LangGraph planning workflow]
    B --> C[SQLite: users, hotels, venues, plans, revisions and assistance]
    B --> D[Qwen3 embeddings through Ollama + Chroma cultural retrieval]
    B --> E[DeepSeek generation through the bundled transport]
    B --> F[AMap routes, Open-Meteo weather and WeHotel rates]
    G[Optional assessor-owned ngrok tunnel] --> H[Local compiled frontend and API gateway]
    H --> B
```

## Requirements

- Windows 10/11, Python **3.12**, Node.js **22 LTS or 24 LTS**, npm and a current Edge/Chrome browser. macOS/Linux commands are provided; this release is validated on Windows only.
- Internet access for installing dependencies and for live services. Allow localhost ports **5174** (frontend), **18780** (backend), **11434** (Ollama).
- For all AI features: Ollama with **qwen3-embedding:4b**, your own **DeepSeek API key** with available quota, and an **AMap Web Service key** for live public-transport/route calculations. API usage may incur charges from the provider. Never put keys in frontend code.
- For local embeddings, allow several GB for model weights and the index. 16 GB RAM and 10 GB free disk are practical starting estimates, not measured minimum requirements; CPU inference works but may be slow. A GPU is optional.

The app and bundled source data are included. Model weights, installed dependencies, generated vector indexes and API keys are configured locally. The assessment accounts below are created by an explicit setup command. You do not need the authors' machine, private MCP server or coursework files.

## Download and install

Download **Code → Download ZIP**, extract it, and open a terminal in the extracted repository folder (the folder containing this README). Alternatively:

```powershell
git clone https://github.com/Nana7799ouo/Shanghai-ICH-Travel-Planner.git
cd Shanghai-ICH-Travel-Planner
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r demo/backend/requirements-lock.txt
cd demo/frontend
npm ci
cd ../..
Copy-Item .env.example .env
```

macOS/Linux (Python 3.12 and Node 22 installed):

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r demo/backend/requirements-lock.txt
(cd demo/frontend && npm ci)
cp .env.example .env
```

## Enable the complete AI and route workflow

1. Install [Ollama](https://ollama.com/download) and leave its service running on its standard local port 11434.
2. Download the embedding model:

   ```powershell
   ollama pull qwen3-embedding:4b
   ```

3. Edit the local `.env` file with a text editor. Set `DEEPSEEK_API_KEY` to your own key and `ENT205_AMAP_WEB_KEY` to your own AMap **Web Service** key. Keep `ENT205_OLLAMA_URL=http://127.0.0.1:11434` unless using another local Ollama address. DeepSeek model is configurable; the default is `deepseek-flash`. See the [official DeepSeek API contract](https://api-docs.deepseek.com/api/create-chat-completion/).
4. Build the local knowledge database and vector index from the bundled snapshots (no source recollection required):

   ```powershell
   .\.venv\Scripts\python.exe run.py --prepare-ai
   ```

   On macOS/Linux use `.venv/bin/python run.py --prepare-ai`. Leave the process running until all documents finish indexing. The first run can take several minutes or longer on CPU. An interruption can be retried; indexing is incremental.

## Assessment accounts

From the repository root, create the local data and both assessment accounts:

```powershell
.\.venv\Scripts\python.exe run.py --setup-assessment
```

On macOS/Linux use `.venv/bin/python run.py --setup-assessment`.

| Role | Username | Password | What to assess |
| --- | --- | --- | --- |
| Guest | `assessment_guest` | `ICH-Guest-2026!` | Discovery, map, cultural guide, planning, saving, revisions and assistance requests. |
| Administrator | `assessment_admin` | `ICH-Admin-2026!` | Hotel/venue/plan/user management and service-assistance replies. |

These are public demonstration credentials for your own assessment installation. Setup is explicit, can be repeated and preserves existing resources, profiles and saved plans. It does not modify accounts from the original project. If you change these passwords and later want to restore the documented values, run:

```powershell
.\.venv\Scripts\python.exe run.py --setup-assessment --reset-assessment-passwords
```

This resets only the two assessment passwords and signs out their previous sessions. For optional public ngrok sharing, see the [account and tunnel steps](NGROK_SETUP.md#accounts-when-sharing).

## Start and sign in

```powershell
.\.venv\Scripts\python.exe run.py
```

Or double-click `START_WINDOWS.cmd` after installation. On macOS/Linux: `.venv/bin/python run.py`.

Open **http://127.0.0.1:5174**. Keep the terminal open. Press **Ctrl+C** to stop both application services. Ollama remains managed by its own app. If the default ports are occupied, use `run.py --backend-port 19880 --frontend-port 15174` and open http://127.0.0.1:15174 instead. The launcher refuses occupied ports and does not stop existing services.

Choose **English**, then sign in as `assessment_guest` using the password above. Use a separate browser profile or private window for `assessment_admin` when checking the two sides of service assistance.

To test registration, select **Create account / 创建你的账号**. Choose a username with 3–50 letters, digits, dots, underscores or hyphens, a password of at least 8 characters, a display name and a phone-format value. Registration has no SMS step. For local assessment you may enter the synthetic placeholder `10000000000`; email is optional. Newly registered accounts have the guest role.

To try administrator features, in a separate terminal from repository root:

```powershell
.\.venv\Scripts\python.exe demo/backend/bootstrap_admin.py --phone 10000000000
```

This optional command creates a separate `demo_admin` with a random password in `demo/data/database/local-admin-credentials.json`. It is not required for the documented `assessment_admin` login. Existing accounts/credential files are not overwritten.

## Try these three core features first

1. **Connected resource discovery:** search a hotel, browse/filter heritage venues, inspect visitor information and compare their positions on the map.
2. **Source-based guidance and an editable itinerary:** ask the cultural guide and inspect sources; enter a hotel, future travel dates, group size, interests and daily constraints; review and adjust the proposal, explicitly confirm/save it, then reopen and revise it under My Plans.
3. **Saved-plan service assistance:** from a confirmed plan, request help with a venue or visit condition. In a separate administrator session, open Guest cultural service assistance, enter a demonstration response and send its checklist. Return to the guest's plan to inspect the reply.

The [walkthrough](USER_GUIDE.md) supplies the full scenario, routes, inputs and expected results. Quick trip planning and themed experiences provide additional entry points.

## Optional: reproduce ngrok sharing locally

Build the frontend and start the single-origin compiled gateway:

```powershell
cd demo/frontend
npm run build
cd ../..
.\.venv\Scripts\python.exe run.py --share
```

Open **http://127.0.0.1:18781**. In a second terminal, install/configure ngrok with your own account and forward that gateway using `ngrok http http://127.0.0.1:18781 --inspect=false`. See [NGROK_SETUP.md](NGROK_SETUP.md) for token configuration, your own public URL, account handling, mobile checks and troubleshooting. The gateway serves the compiled UI, API and map through one origin; the local DeepSeek/Ollama configuration remains on your computer.

## Feature dependencies and known issues

| Function | Required services / behavior |
| --- | --- |
| Registration, local resource lists, category filters, profiles, saved-plan management and admin UI | Python backend and Node frontend; bundled SQLite is initialized locally. Existing saved plans start empty. |
| Knowledge ingestion / vector search | Local Ollama model and generated Chroma index. Model/index failure is reported; no fabricated vectors. |
| AI guide, proposal generation and revisions | DeepSeek key, network and sufficient quota; some retrieval paths also require embeddings. Allow up to a few minutes for generation. |
| Route/public-transport planning | AMap Web Service key and network. Missing/invalid key or service failure produces unavailable/blocked status. |
| Map basemaps, external map viewer and external source links | Internet; third-party browser/network policies can restrict embeds. Local venue coordinates remain in the resource data. |
| Live room rates | WeHotel public website availability and chosen future stay dates. Captcha, rate limits or upstream changes can block lookup; unknown is not a zero/free rate. |
| Forecast | Open-Meteo and an eligible near-term date (up to 15 days ahead); unavailable forecasts are shown as such. |

This is a decision-support prototype. It does not make hotel bookings or venue reservations. Service-assistance responses are entered by a local administrator; no real staff/venue is contacted automatically. Travel times and suggested durations are estimates. Snapshots carry source/as-of dates; historical events are not current availability promises. Source citations support inspection, not a guarantee that every generated sentence is correct.

Without the optional service configuration you can explore the local business functions, but **the complete AI/route workflow requires the services above**. A ZIP alone cannot contain transferable API credentials or live-service access.

Common fixes: use Node 22 if `npm ci` reports engine incompatibility; check Ollama and the model if indexing fails; use an unused localhost port setup or stop the conflicting service if launch reports a port in use; verify `.env` is at repository root and start through `run.py` so variables are loaded. A blank map may indicate blocked basemap domains. Clear browser storage/sign out if you previously used another local instance on port 5174.

## Project contents and verification

`demo/frontend/`: Vue UI and frontend tests. `demo/backend/`: business API, assessment-account setup and AI workflows. `demo/data/`: public location snapshots, cultural/operations knowledge, translations and attribution. `demo/docs/prompts/`: prompt resources actually read by the application. `demo/tools/`: self-contained DeepSeek transport. `demo/scripts/`: knowledge preparation. `demo/tests/`: automated verification. Coursework reports, weekly logs, group process materials, recordings and private databases are intentionally excluded.

The Windows/Python 3.12 dependency resolution is pinned in `demo/backend/requirements-lock.txt`; direct application dependencies are listed in `requirements.txt`.

Initialize the application once before the tests (the map test reads its generated local map):

```powershell
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'demo/backend'); from app.import_data import initialize_data; initialize_data()"
cd demo/frontend
npm test
npm run build
cd ../..
.\.venv\Scripts\python.exe -m unittest discover -s demo/tests -p test_business.py -v
.\.venv\Scripts\python.exe -m unittest discover -s demo/tests -p test_assessment_accounts.py -v
.\.venv\Scripts\python.exe -m unittest discover -s demo/tests -p test_share.py -v
.\.venv\Scripts\python.exe demo/tests/test_ai_workflow.py
node --test tests/public_transport.test.mjs
```

Automated tests use fixtures/mocks where external services are involved. They do not prove current provider uptime or real-world booking outcomes. See [VALIDATION.md](VALIDATION.md) for this release's actual checks and remaining verification.

中文：评审请下载完整代码，在自己的电脑上安装依赖并配置 DeepSeek、AMap 和 Ollama，运行 `run.py --setup-assessment` 创建上表明示的普通/管理员评审账号，再启动应用。管理员为 `assessment_admin`，密码为 `ICH-Admin-2026!`。如需复现当时的远程分享方式，请按 NGROK_SETUP.md 在本地启动编译网关并配置自己的 ngrok；本仓库不要求访问小组电脑。完整操作见 USER_GUIDE.md。
