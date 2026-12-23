# Phase 1+2 Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A working self-hosted platform where a real GitHub push triggers a sandboxed Docker build and test run, and a dashboard shows the true status across multiple repositories.

**Architecture:** FastAPI API + Celery worker share one Postgres (SQLAlchemy/Alembic) and Redis. Integrations sit behind small adapter modules (`app/integrations/`), so GitLab, Bitbucket and other tools can be added later. A Next.js dashboard consumes the REST API. Builds and tests run via the Docker CLI in resource-limited throwaway containers, and status comes only from real exit codes.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Celery, Redis, PostgreSQL 16, argon2-cffi, PyJWT, cryptography (Fernet), httpx, pytest; Next.js (App Router), TypeScript, Tailwind CSS; Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-23-phase1-2-design.md`

## Global Constraints

- Roles exactly: `admin`, `maintainer`, `viewer`.
- Build/test status values exactly: `queued`, `running`, `success`, `failed`, `error`. `success` only when exit code == 0.
- Repo tokens are encrypted at rest (Fernet, key `SECRET_KEY_FERNET` from env) and never appear in logs or API responses.
- Webhooks must be verified with HMAC-SHA256 (`X-Hub-Signature-256`); reject invalid with 401.
- Untrusted repo code only runs inside Docker with `--memory`, `--cpus`, `--pids-limit`, `--cap-drop ALL`, `--security-opt no-new-privileges`; never on the host.
- No seeded or fake dashboard numbers; all counts come from DB rows created by real events.
- Every state-changing endpoint writes an `audit_logs` row.
- Backend under `backend/`, frontend under `frontend/`; tests under `backend/tests/`.
- Verify the license of each dependency before distribution (record in `docs/LICENSES.md`).

## Review Focus

- Webhook delivered twice (GitHub redelivery): must not create two builds for the same commit SHA + repo.
- Push to a repo with no Dockerfile: build ends `error` with a clear message, never `success`.
- Test or build exceeds timeout: container killed, status `failed` with `timed_out` flag.
- Token revoked/invalid at connect time: connect returns 400 with message; nothing is stored.
- Viewer role calling a mutating endpoint: 403, and no audit row for a denied change.

---

### Task 1: Project scaffold, config, compose, health

**Files:**
- Create: `backend/app/main.py`, `backend/app/config.py`, `backend/pyproject.toml`, `backend/Dockerfile`, `docker-compose.yml`, `.env.example`, `.gitignore`
- Test: `backend/tests/test_health.py`

**Interfaces:**
- Produces: `app.config.settings` (pydantic-settings: `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET`, `SECRET_KEY_FERNET`, `WEBHOOK_SECRET`, `BUILD_WORKDIR`); FastAPI `app` with `GET /health -> {"status":"ok"}`.

- [ ] **Step 1:** `git init` in `devops-qa-platform/`; write `test_health_returns_ok` (TestClient GET /health -> 200, json `{"status":"ok"}`).
- [ ] **Step 2:** Run `cd backend && pytest tests/test_health.py -v`; expect FAIL (no app).
- [ ] **Step 3:** Implement `app` and `settings`; compose services `api`, `worker`, `web`, `postgres`, `redis` (worker mounts `/var/run/docker.sock`).
- [ ] **Step 4:** Run the test; expect PASS. Run `docker compose config -q`; expect exit 0.
- [ ] **Step 5:** Commit `scaffold backend, compose, health`.

### Task 2: Database models and migrations

**Files:**
- Create: `backend/app/db.py`, `backend/app/models.py`, `backend/alembic.ini`, `backend/migrations/…`
- Test: `backend/tests/test_models.py` (uses real Postgres from compose via `TEST_DATABASE_URL`)

**Interfaces:**
- Produces: `db.get_session() -> Iterator[Session]`; models `User(id, email, password_hash, role)`, `Repository(id, provider, full_name, default_branch, encrypted_token, webhook_secret, config_json)`, `Commit(id, repo_id, sha, message, author, branch, changed_files_json)`, `PullRequest(id, repo_id, number, title, state, head_sha)`, `Build(id, repo_id, commit_sha, status, log, started_at, finished_at, timed_out)`, `TestRun(id, build_id, status, log, started_at, finished_at, timed_out)`, `AuditLog(id, user_id, action, target, at)`. Unique constraint `Build(repo_id, commit_sha)`.

- [ ] **Step 1:** Test `test_build_unique_per_repo_commit`: inserting two `Build` rows with same `(repo_id, commit_sha)` raises `IntegrityError`.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement models; generate Alembic initial migration; test fixture runs `alembic upgrade head` on the test DB.
- [ ] **Step 4:** Run `pytest tests/test_models.py -v`; expect PASS.
- [ ] **Step 5:** Commit `add models and migration`.

### Task 3: Secret encryption

**Files:** Create `backend/app/security/crypto.py`; Test `backend/tests/test_crypto.py`

**Interfaces:**
- Produces: `encrypt(plaintext: str) -> str`, `decrypt(ciphertext: str) -> str`, `redact(text: str, secrets: list[str]) -> str` (replaces each secret with `***`).

- [ ] **Step 1:** Tests: round-trip equality; ciphertext != plaintext; `redact("tok abc123", ["abc123"]) == "tok ***"`.
- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement with Fernet. **Step 4:** PASS. **Step 5:** Commit.

### Task 4: Auth, RBAC, audit log

**Files:** Create `backend/app/security/auth.py`, `backend/app/routers/auth.py`, `backend/app/audit.py`; Test `backend/tests/test_auth.py`

**Interfaces:**
- Produces: `POST /auth/register` (first user becomes `admin`, later registration requires admin), `POST /auth/login -> {access_token}`; dependency `require_role(*roles) -> Callable` returning `User`; `audit.log(session, user, action: str, target: str) -> None`.

- [ ] **Step 1:** Tests: login success/failure (401 wrong password); `viewer` token on a route guarded by `require_role("admin")` -> 403; allowed role -> 200 and one `AuditLog` row; denied call writes no row.
- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement argon2 hashing, JWT (HS256, 60 min). **Step 4:** PASS. **Step 5:** Commit.

### Task 5: GitHub adapter and repository connection

**Files:** Create `backend/app/integrations/github.py`, `backend/app/routers/repos.py`; Test `backend/tests/test_github_adapter.py`, `backend/tests/test_repos_api.py`

**Interfaces:**
- Produces: `GitHubClient(token: str)` with `get_repo(full_name) -> dict`, `list_branches(full_name) -> list[str]`, `list_commits(full_name, branch) -> list[dict]`, `list_pull_requests(full_name) -> list[dict]`, `get_commit_files(full_name, sha) -> list[str]`, `create_webhook(full_name, url, secret) -> int`. Endpoints: `POST /repos` (admin/maintainer: validates token via `get_repo`, encrypts, stores, registers webhook, triggers sync), `GET /repos`, `GET /repos/{id}`, `POST /repos/{id}/sync`, `GET /repos/{id}/commits|pulls|builds`.

- [ ] **Step 1:** Tests using `respx`-mocked GitHub: invalid token (401 from GitHub) -> `POST /repos` returns 400 and stores nothing; valid -> token stored encrypted and never in response JSON; sync stores commits with `changed_files_json`.
- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement with httpx. **Step 4:** PASS. **Step 5:** Commit.

### Task 6: Webhook receiver

**Files:** Create `backend/app/routers/webhooks.py`; Test `backend/tests/test_webhooks.py`

**Interfaces:**
- Consumes: `Build` unique constraint (Task 2); `tasks.run_build.delay(build_id: int)` (Task 7).
- Produces: `POST /webhooks/github` handling `push` and `pull_request` events: verify signature, upsert `Commit` (with changed files), create `Build(status="queued")` once per `(repo, sha)`, enqueue build.

- [ ] **Step 1:** Tests: bad signature -> 401; valid push -> 1 commit + 1 queued build; same payload delivered twice -> still exactly 1 build; unknown repo -> 404.
- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5:** Commit.

### Task 7: Sandboxed build runner

**Files:** Create `backend/app/worker.py` (Celery app), `backend/app/runner/sandbox.py`, `backend/app/runner/build.py`, `backend/app/tasks.py`; Test `backend/tests/test_build_runner.py` (needs Docker), fixtures `backend/tests/fixtures/sample_repo_ok/` and `sample_repo_nodockerfile/`

**Interfaces:**
- Produces: `sandbox.run(cmd: list[str], image: str|None, workdir: Path, timeout: int, env: dict) -> RunResult(exit_code: int, output: str, timed_out: bool)`; `build.execute(build_id: int) -> None` (clone with token via `GIT_ASKPASS`-style env, never in URL logged; `docker build`; set status; redact token from log); Celery task `tasks.run_build(build_id)`.

- [ ] **Step 1:** Tests: sample repo with Dockerfile -> `success`, log contains build output; repo without Dockerfile -> `error` with message "Dockerfile not found"; Dockerfile with `RUN exit 1` -> `failed`; sleeping Dockerfile with timeout=5 -> `failed`, `timed_out=True`; token string absent from stored log.
- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement (status written only from exit code; throwaway dir removed in `finally`). **Step 4:** PASS. **Step 5:** Commit.

### Task 8: Test runner (`.devqa.yml`)

**Files:** Create `backend/app/runner/testrun.py`; Test `backend/tests/test_testrun.py`

**Interfaces:**
- Consumes: `sandbox.run`, `Build` (Task 7).
- Produces: `testrun.execute(build_id: int) -> None`: after a `success` build, read `.devqa.yml` (`test: "<command>"`) from the repo, run it in the built image with the sandbox flags, store a `TestRun`; no config -> no `TestRun`, build stays `success`.

- [ ] **Step 1:** Tests: command `exit 0` -> `TestRun.success`; `exit 3` -> `failed`; no `.devqa.yml` -> zero TestRun rows; malformed YAML -> `error`.
- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement; chain after build in `tasks.run_build`. **Step 4:** PASS. **Step 5:** Commit.

### Task 9: Dashboard stats API

**Files:** Create `backend/app/routers/stats.py`; Test `backend/tests/test_stats.py`

**Interfaces:**
- Produces: `GET /stats/overview -> {repositories, successful_builds, failed_builds, tests_passed, tests_failed}` computed by DB aggregates only.

- [ ] **Step 1:** Test: empty DB returns all zeros; after inserting 2 success + 1 failed builds returns those counts exactly.
- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5:** Commit.

### Task 10: Frontend dashboard

**Files:** Create `frontend/` (Next.js App Router, Tailwind): `app/login/page.tsx`, `app/page.tsx` (Overview), `app/repos/page.tsx` (list + connect form), `app/repos/[id]/page.tsx` (branches, commits, PRs, builds, build log viewer), `lib/api.ts`; Test `frontend/__tests__/api.test.ts`

**Interfaces:**
- Consumes: all endpoints from Tasks 4, 5, 9. Produces: `api.get<T>(path)`/`api.post<T>(path, body)` attaching the bearer token; redirect to `/login` on 401. Build statuses render as badges using the exact status values from Global Constraints; an empty state is shown when there are zero repos (no placeholder numbers).

- [ ] **Step 1:** Test: `api.get` adds `Authorization: Bearer <token>`; a 401 response triggers redirect to `/login`.
- [ ] **Step 2:** Run `npm test`; expect FAIL. **Step 3:** Implement pages and client. **Step 4:** Run `npm test` and `npm run build`; expect both succeed. **Step 5:** Commit.

### Task 11: End-to-end acceptance and docs

**Files:** Create `backend/tests/e2e/test_scenario1.py`, `README.md`, `docs/INSTALL.md`, `docs/LICENSES.md`

- [ ] **Step 1:** E2E test (marked `e2e`, skipped unless `E2E_GITHUB_REPO` and `E2E_GITHUB_TOKEN` set): connect repo -> push commit through the GitHub API -> wait for webhook -> assert Build `success` and TestRun present. A second, always-run variant posts a locally signed payload against a local sample repo.
- [ ] **Step 2:** `docker compose up -d --build`; run the local variant; expect PASS.
- [ ] **Step 3:** Manually connect two repos in the dashboard; confirm both show real build status (Scenario 7).
- [ ] **Step 4:** Write README/INSTALL (env setup, tunnel instructions for webhooks, running tests) and LICENSES (each dependency with verified license).
- [ ] **Step 5:** Commit `phase 1+2 acceptance and docs`.
