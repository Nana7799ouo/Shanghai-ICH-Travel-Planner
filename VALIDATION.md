# Release validation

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
