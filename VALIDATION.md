# Release validation

## Local assessment and ngrok reproduction update — 28 November 2026

The assessment entry is now a download-and-run installation. README and USER_GUIDE document both assessment logins, and NGROK_SETUP describes an assessor-owned tunnel to the compiled local gateway. No team-hosted service is required.

Checked on Windows with Python 3.12 and Node 24:

- Production frontend build: passed. Existing Vite large-chunk advisories remain.
- Assessment-account suite: **4 tests passed**, covering the documented passwords, guest/admin role isolation, repeat setup, explicit password reset/session invalidation and username collision handling.
- Business suite: **9 tests passed**; compiled sharing-gateway suite: **6 tests passed**; saved-plan revision test: **1 passed**; user/admin assistance round trip: **1 passed**. External-provider calls in these suites use fixtures.
- Actual `run.py --setup-assessment` and a repeated setup succeeded against a disposable local SQLite database. Both documented accounts authenticated through the running compiled gateway.
- Actual `run.py --share --share-port <unused-local-port>` started the compiled UI and API. Homepage, login, planner, plans, administrator deep links, both health routes and an ngrok-style Host header were checked over HTTP.
- The running gateway returned **234 hotels, 125 active venues and 283 spatial links**. Anonymous account access returned 401, guest access to the administrator API returned 403, and private/source paths returned 404.
- Validation stopped only its own application processes and retained the original application database and services.

The ngrok instructions follow the official agent CLI. This update checked the local tunnel upstream; it did not open a public tunnel or repeat live paid AI/provider calls. Use the remote checklist in NGROK_SETUP to record a separate real-device tunnel or independent assessor check.

## Original standalone release — 27 November 2026

Checked on 2026-11-27 (Asia/Shanghai) in an isolated release directory on Windows, using Python 3.12 and Node 24.22.0. The original application and coursework workspace were retained.

- Official PyPI dependency resolution with `--ignore-installed --dry-run`: successful. The complete resolved set is recorded in `demo/backend/requirements-lock.txt`. This is dependency resolution, not a completed clean-machine installation.
- Fresh frontend `npm ci`: successful; production build: successful. Vite reports large-chunk advisory warnings.
- `npm test`: exit 0 across the frontend test chain. Some component fixtures report unregistered Element Plus component warnings and Vite test-server teardown messages; these did not fail the assertions.
- Backend business suite: 9 tests passed (authentication/roles, password/session invalidation, CRUD/soft deletion, source/hash validation, map and price fixtures).
- AI workflow suite: 8 tests passed (validation, graph transitions, ownership, confirmation and bounded citation repair).
- Saved-plan revisions: 1 test passed with SQLite and deterministic model output.
- User/admin service-assistance round trip: 1 test passed.
- Bundled public DeepSeek adapter: 3 tests passed, including synchronous response handling, actual stream-delta protocol behavior using fixtures, missing credentials and incomplete-stream rejection. This does not claim a live paid DeepSeek API call through the new adapter.
- Actual `run.py --backend-port 19880 --frontend-port 15174` startup succeeded. HTTP checks through the frontend proxy registered and authenticated a fresh synthetic local user, queried hotels (234) and active venues (125), and loaded the three map layers (234/125/283).
- Knowledge preparation from bundled snapshots initialized 846 documents without the parent project. All 846 vectors were successfully rebuilt using the existing `qwen3-embedding:4b` Ollama service; weights/index/database are excluded from Git.

A full fresh-machine installation and an independent external assessor's browser walkthrough have not been completed in this release. Live model output, AMap routing, WeHotel rates, forecast availability and third-party map embeds depend on the evaluator's credentials, network and current upstream services. The end-to-end scenario in USER_GUIDE.md is a walkthrough, not evidence of real external user testing.
