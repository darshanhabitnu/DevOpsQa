# DevOps & QA Platform: Master Direction and Phase 1+2 Design

Status: DRAFT, awaiting approval. Nothing is built.

## Intent
One self-hosted dashboard that orchestrates best-in-class open-source tools (not rebuilds them) to act as QA engineer, DevOps engineer and bug tracker. Users want to trust it: an operation is "successful" only when the integrated service confirms it; AI findings stay "suspected" until a reproducible test confirms them.

## Approaches considered
1. **Orchestrate existing tools (chosen, per user: "gather all in one").** Our code = dashboard, webhook->build->test pipeline, dedup, ticket lifecycle, quality gates, agents. Tools wrapped behind adapter interfaces: Playwright, Schemathesis, Appium/Maestro, Semgrep, Trivy, SonarQube CE, Coolify/Docker/Argo CD, Prometheus/Grafana/Loki/OTel, GlitchTip or Sentry. Trade-off: depends on external tools' APIs and licenses; far faster and more credible.
2. Build everything in-house. Rejected: months of work reimplementing Coolify, Schemathesis etc.; likely ends as a mock-data prototype, which the spec forbids.
3. Fork one existing platform (e.g. Coolify) and add QA. Rejected: locks us to its stack (PHP) and its model of repos/tickets.

## Master roadmap (each phase = working feature + automated tests + demo)
1. Repos, auth/RBAC, dashboard, GitHub webhooks  | 2. Sandboxed Docker builds + CI status (Scenarios 1, 7)
3. Web/API/mobile testing adapters | 4. LLM test generation + exploratory agent
5. Bug detection, dedup, tickets (Scenarios 2, 3) | 6. Staging/prod deploy + approvals (4, 5, 6)
7. Post-deploy tests, monitoring, rollback | 8. Advanced agents, analytics

## Phase 1+2 scope (this document's build target)
- Backend: Python FastAPI, PostgreSQL (SQLAlchemy + Alembic), Redis + Celery.
- Frontend: Next.js, TypeScript, Tailwind. Pages: Overview, Repositories, Repo detail (branches, commits, PRs, builds).
- Auth: email/password (argon2), JWT, roles Admin/Maintainer/Viewer; audit log table.
- Secrets: repo tokens encrypted at rest (Fernet, key from env); never logged.
- GitHub integration: connect via personal access token (GitHub App later); sync branches/commits/PRs; receive signed webhooks (HMAC verified); detect changed files.
- Build runner: on push, Celery job clones repo into a throwaway directory, runs `docker build` (Dockerfile required) in a resource-limited container-based sandbox, stores logs and status. Status is recorded only from the real exit code; failures are shown as failed.
- Auto-run tests: if repo has a configured test command (default in `.devqa.yml`), run it in the sandbox after a successful build and store results.
- Config: `.env.example`, `docker-compose.yml` (api, worker, web, postgres, redis).
- Tests: pytest unit + integration (real Postgres/Redis in compose); webhook signature tests; sandbox build test against a tiny sample repo.
- Docs: README install, OpenAPI at /docs.

## Non-goals (this slice)
GitLab/Bitbucket, mobile, LLM features, ticketing, deployments, monitoring.

## Anti-goals
Fake/seeded dashboard numbers; marking a build passed without a real exit code; running untrusted repo code on the host; secrets in logs.

## Constraints
Permissive licenses where possible (verify each dependency before distribution). Local-first (Ollama default) when LLMs arrive in Phase 4. macOS dev host with Docker.

## Decisions made by me (correct freely)
Stack as spec'd; PAT before GitHub App; docker-build sandbox via Docker CLI with CPU/memory/network limits; Next.js talks to API via REST; folder `devops-qa-platform/` with its own git repo.

## Acceptance for this slice
Connect a real GitHub repo -> push -> webhook arrives -> build runs in sandbox -> tests run -> dashboard shows true status. Two repos managed in one dashboard.

## Open item (needs user)
A GitHub test repo + token, and a way to receive webhooks locally (smee.io or ngrok/cloudflared tunnel). Without it I can only verify webhooks with signed simulated payloads and polling.
