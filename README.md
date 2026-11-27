# Shanghai Living Heritage Travel Planner

Vue 3 + FastAPI application for exploring Shanghai hotels and intangible cultural heritage venues, asking source-grounded cultural questions, and creating, saving and revising travel plans. Includes Chinese/English interfaces, resource maps, user accounts and an administrator service-assistance workflow.

**Start here:** [complete user journey](USER_GUIDE.md) · [data and attribution](DATA_NOTICE.md).

## Requirements

- Windows 10/11, Python **3.12**, Node.js **22 LTS or 24 LTS**, npm and a current Edge/Chrome browser. macOS/Linux commands are provided; this release is validated on Windows only.
- Internet access for installing dependencies and for live services. Allow localhost ports **5174** (frontend), **18780** (backend), **11434** (Ollama).
- For all AI features: Ollama with **qwen3-embedding:4b**, your own **DeepSeek API key** with available quota, and an **AMap Web Service key** for live public-transport/route calculations. API usage may incur charges from the provider. Never put keys in frontend code.
- For local embeddings, allow several GB for model weights and the index. 16 GB RAM and 10 GB free disk are practical starting estimates, not measured minimum requirements; CPU inference works but may be slow. A GPU is optional.

The app and bundled source data are included. Model weights, installed dependencies, generated vector indexes, existing user accounts, passwords and API keys are created/configured locally. You do not need the authors' machine, private MCP server or coursework files.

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

## Start and sign in

```powershell
.\.venv\Scripts\python.exe run.py
```

Or double-click `START_WINDOWS.cmd` after installation. On macOS/Linux: `.venv/bin/python run.py`.

Open **http://127.0.0.1:5174**. Keep the terminal open. Press **Ctrl+C** to stop both application services. Ollama remains managed by its own app. If the default ports are occupied, use `run.py --backend-port 19880 --frontend-port 15174` and open http://127.0.0.1:15174 instead. The launcher refuses occupied ports and does not stop existing services.

Select **Create account / 创建你的账号**. Choose a username with 3–50 letters, digits, dots, underscores or hyphens, a password of at least 8 characters, a display name and a phone-format value. Registration has no SMS step. For local assessment you may enter the synthetic placeholder `10000000000`; it is not a real contact. Email is optional. Your chosen username/password are your local login details. There are no inherited team accounts or shared passwords.

To try administrator features, in a separate terminal from repository root:

```powershell
.\.venv\Scripts\python.exe demo/backend/bootstrap_admin.py --phone 10000000000
```

Read the generated username and random password in `demo/data/database/local-admin-credentials.json` locally, then sign in with that account. Existing accounts/credential files are not overwritten. Do not upload this file. Administrator screens include hotel/venue/plan/user management and service-assistance handling.

## Try these three features first

1. **Resources and map:** search a hotel, browse/filter heritage venues by category/district, inspect visitor information and map markers.
2. **Cultural guide:** select a venue and ask a question; inspect the cited sources and distinguish venue-specific information from general heritage background.
3. **Trip planner:** enter a hotel, future travel dates, group size, interests, time and distance constraints; generate a proposal, review evidence and limitations, explicitly confirm/save it, then reopen it under My Plans. See [the full walkthrough](USER_GUIDE.md) for revisions and assistance.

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

`demo/frontend/`: Vue UI and frontend tests. `demo/backend/`: business API and AI workflows. `demo/data/`: public location snapshots, cultural/operations knowledge, translations and attribution. `demo/docs/prompts/`: prompt resources actually read by the application. `demo/tools/`: self-contained DeepSeek transport. `demo/scripts/`: knowledge preparation. `demo/tests/`: automated verification. Coursework reports, weekly logs, group process materials, recordings and private databases are intentionally excluded.

The Windows/Python 3.12 dependency resolution is pinned in `demo/backend/requirements-lock.txt`; direct application dependencies are listed in `requirements.txt`.

Initialize the application once before the tests (the map test reads its generated local map):

```powershell
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'demo/backend'); from app.import_data import initialize_data; initialize_data()"
cd demo/frontend
npm test
npm run build
cd ../..
.\.venv\Scripts\python.exe -m unittest discover -s demo/tests -p test_business.py -v
.\.venv\Scripts\python.exe demo/tests/test_ai_workflow.py
node --test tests/public_transport.test.mjs
```

Automated tests use fixtures/mocks where external services are involved. They do not prove current provider uptime or real-world booking outcomes. See [VALIDATION.md](VALIDATION.md) for this release's actual checks and remaining verification.

中文：这是供评审下载运行的独立公开版。按上述步骤安装依赖、配置本机密钥及 Ollama 后可体验完整功能；课程过程文档、真实账号、密码和模型权重不随仓库发布。完整用户体验见 USER_GUIDE.md。
