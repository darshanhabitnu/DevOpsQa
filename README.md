# DevQA Platform (Phase 1+2)

Self-hosted dashboard that connects GitHub repositories, receives push/PR webhooks, builds each commit in a Docker sandbox, runs the repo's tests, and shows true status. Later phases (AI testing, bug tickets, deployments, monitoring) are in `docs/superpowers/specs/`.

Quick start: see [docs/INSTALL.md](docs/INSTALL.md). API docs: http://localhost:8000/docs once running.

Status values are exactly `queued | running | success | failed | error`; `success` is recorded only from a real zero exit code.
