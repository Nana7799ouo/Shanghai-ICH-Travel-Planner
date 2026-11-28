# Reproduce ngrok sharing on your own computer

First download and run the complete repository using [README.md](README.md). This optional procedure reproduces how the team shared the application with remote testers. Use **your own computer, ngrok account and forwarding URL**. Assessment does not depend on the team's computer or its former public address.

```text
Browser / phone -> your ngrok HTTPS URL -> localhost:18781
                                         compiled UI + API + map
                                         local SQLite, Ollama and Chroma
                                         configured DeepSeek / AMap / live services
```

## 1. Prepare the complete app

Finish README installation, configure `.env`, download `qwen3-embedding:4b`, and run `run.py --prepare-ai`. Create the assessment accounts:

```powershell
.\.venv\Scripts\python.exe run.py --setup-assessment
```

ngrok provides a network entry. The complete AI and route workflow still uses the locally configured Ollama/index, DeepSeek key, AMap key and network access.

## 2. Build and start the compiled gateway

From repository root:

```powershell
cd demo/frontend
npm run build
cd ../..
.\.venv\Scripts\python.exe run.py --share
```

Keep this terminal open. Open **http://127.0.0.1:18781** and check the English homepage and login. Check **http://127.0.0.1:18781/share-health** for gateway health and **http://127.0.0.1:18781/health** for API health.

This mode serves the compiled frontend and API together. It needs neither Vite nor a separately started backend. You may stop the development `run.py` session before using it; the same local database and accounts remain. Rebuild after frontend changes.

On macOS/Linux use `.venv/bin/python run.py --share`. To change ports, use `run.py --share --share-port 19881` and substitute 19881 below.

## 3. Configure your ngrok agent

Create/sign in to your [ngrok account](https://dashboard.ngrok.com/) and install the agent using the [official download instructions](https://ngrok.com/download). In a second terminal:

```powershell
ngrok config add-authtoken YOUR_NGROK_AUTHTOKEN
ngrok config check
ngrok http http://127.0.0.1:18781 --inspect=false
```

Replace `YOUR_NGROK_AUTHTOKEN` with your dashboard token. The generated configuration belongs to your computer; keep it outside the repository. Open the **HTTPS forwarding URL printed by ngrok**. To select a domain assigned to your own account, use:

```powershell
ngrok http http://127.0.0.1:18781 --url https://YOUR-ASSIGNED-DOMAIN --inspect=false
```

Forward the compiled gateway on **18781**. Its same-origin `/api` and `/map` routes handle login, generation streams and maps. Ollama stays local. This route does not use Vite's development-host allowlist.

Both terminals and Ollama must remain running while remote visitors use the application. The public address is allocated to your ngrok account. On a free endpoint, the first visit may show ngrok's introduction; select **Visit Site** to continue.

## Accounts when sharing

| Role | Username | Password |
| --- | --- | --- |
| Guest | `assessment_guest` | `ICH-Guest-2026!` |
| Administrator | `assessment_admin` | `ICH-Admin-2026!` |

The same accounts work locally and through your tunnel because both reach your local database. Use separate browser sessions to check the guest and administrator workflows.

These demonstration credentials are public. Before leaving administrative access available through a public tunnel, change the administrator password in Profile and keep your replacement locally. Give visitors a guest account while you process requests in your own administrator session. To restore the documented passwords afterwards, stop sharing and run `run.py --setup-assessment --reset-assessment-passwords`. Saved plans remain; previous sessions for those two accounts are signed out.

## 4. Check the remote workflow

On another browser or phone, open your forwarding URL and:

1. Choose **English**, log in as the guest and inspect Heritage venues and Hotels & map.
2. Ask the guide a question and wait for its answer and source references.
3. Generate a future-dated itinerary, review/save it and reopen My travel plans.
4. Submit assistance, process it in a separate administrator session, and reopen the guest checklist.
5. Refresh a deep link such as `/planner` or `/plans`.

Public `/share-health` and `/health` should return the app's health responses. A 200 response containing the ngrok introduction is not the app response. Optional automated HTTP checks can send `ngrok-skip-browser-warning`. For an independent access check, record the date, device, steps completed and questions encountered.

## 5. Stop and troubleshoot

Press **Ctrl+C** in the ngrok terminal to close the tunnel, then in the gateway terminal to stop the application it started. Ollama remains managed by its own app.

| Symptom | Check |
| --- | --- |
| Compiled frontend missing | Run `npm ci` if needed, then `npm run build` in `demo/frontend`. |
| Port occupied | Choose another `--share-port` and use it in the ngrok command. The launcher leaves existing services running. |
| Local page fails | Resolve the gateway error and check local health before opening a tunnel. |
| ngrok authentication fails | Check your account token with `ngrok config check`. |
| Tunnel reports an unavailable upstream | Confirm the gateway is running and the forwarding port matches. |
| Login fails | Run account setup; if a password was changed, explicitly restore it. Sign out of any old browser session. |
| AI/routes fail | Check `.env`, DeepSeek quota/network, AMap, Ollama and the completed index. |
| Basemap or hotel rates fail | Check access to the corresponding external provider. |
| Public access is slow/unavailable | Compare local access, the current tunnel and the client network; check the account's current plan limits. |

References: [ngrok quickstart](https://ngrok.com/docs/start), [agent CLI](https://ngrok.com/docs/gateway/agent/cli), [free-plan limits](https://ngrok.com/docs/pricing-limits/free-plan-limits).

中文：先按README下载并安装完整项目，创建明示的评审账号，构建前端并运行`run.py --share`。确认本地18781端口正常，再用自己的ngrok账号配置令牌和转发。老师可以在自己的电脑上复现当时的远程分享方式。
