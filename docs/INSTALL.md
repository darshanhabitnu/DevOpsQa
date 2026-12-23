# Install

Requirements: Docker Desktop/Engine, Python 3.12+ and Node 20+ (only for running tests locally).

1. `cp .env.example .env` and set real values:
   - `SECRET_KEY_FERNET`: `python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"`
   - `JWT_SECRET`, `WEBHOOK_SECRET`: long random strings
   - `PUBLIC_URL`: URL GitHub can reach (see Webhooks)
2. `docker compose up -d --build` (runs migrations automatically).
3. Open http://localhost:3000, choose "First time? Create admin account".
4. Repositories -> Connect with `owner/repo` and a GitHub token (repo + admin:repo_hook scopes).
5. Add a `Dockerfile` at the repo root. Optionally add `.devqa.yml`:
   ```yaml
   test: "pytest -q"   # runs inside the built image, no network, 1GB RAM, 1 CPU
   ```

## Webhooks
GitHub must reach `PUBLIC_URL/webhooks/github`. Locally use a tunnel (e.g. `cloudflared tunnel --url http://localhost:8000`, or smee.io), set `PUBLIC_URL` to the tunnel URL, restart, then reconnect the repo. If webhook registration fails, connect still succeeds with a warning; use "Sync" to pull commits.

## Tests
```
docker compose up -d postgres redis
docker exec <postgres-container> psql -U devqa -c "create database devqa_test"
cd backend && python -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest            # unit, integration and local e2e (needs Docker)
E2E_GITHUB_REPO=owner/repo E2E_GITHUB_TOKEN=... .venv/bin/pytest tests/e2e   # real GitHub (needs reachable PUBLIC_URL)
cd ../frontend && npm test
```

## Security notes
- The worker mounts the Docker socket: treat the worker host as trusted infrastructure. Untrusted repo code runs only inside containers with memory/CPU/pids limits, dropped capabilities and (for tests) no network. `docker build` of an untrusted Dockerfile only has a memory limit; run on a dedicated host.
- Tokens are Fernet-encrypted at rest and redacted from build logs.
- Not for production yet: no HTTPS termination, no rate limiting, JWT in localStorage.

## Startup safety and operations
- The API and worker **refuse to start** with default/placeholder/short secrets (`JWT_SECRET`, `WEBHOOK_SECRET` >= 32 chars, valid `SECRET_KEY_FERNET`). Tests set `ALLOW_INSECURE_DEFAULTS=1`; never set it in a real deployment.
- On worker start, builds stuck in `running` past their time budget are marked `error`, and `queued` builds are re-enqueued.
- Pull requests from forks are **not built** (untrusted code). Tag pushes are ignored.
- Postgres/Redis are published on 127.0.0.1 only. Build `RUN` steps have network access (needed for package installs): run the worker on a dedicated host, don't expose Postgres/Redis beyond loopback.
- Don't run the compose worker and the pytest e2e worker at the same time: they share one Redis queue.
