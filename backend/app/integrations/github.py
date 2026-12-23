import httpx


class GitHubError(Exception):
    pass


class GitHubClient:
    def __init__(self, token: str, base_url: str = "https://api.github.com"):
        self._http = httpx.Client(
            base_url=base_url, timeout=20,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
        )

    def _req(self, method: str, path: str, **kw):
        try:
            r = self._http.request(method, path, **kw)
        except httpx.HTTPError as e:
            raise GitHubError(str(e))
        if r.status_code >= 300:
            msg = r.json().get("message", r.text) if r.headers.get("content-type", "").startswith("application/json") else r.text
            raise GitHubError(f"GitHub {r.status_code}: {msg}")
        return r.json()

    def get_repo(self, full_name: str) -> dict:
        return self._req("GET", f"/repos/{full_name}")

    def list_branches(self, full_name: str) -> list[str]:
        return [b["name"] for b in self._req("GET", f"/repos/{full_name}/branches", params={"per_page": 100})]

    def list_commits(self, full_name: str, branch: str) -> list[dict]:
        data = self._req("GET", f"/repos/{full_name}/commits", params={"sha": branch, "per_page": 30})
        return [{"sha": c["sha"], "message": c["commit"]["message"],
                 "author": (c["commit"].get("author") or {}).get("name", "")} for c in data]

    def list_pull_requests(self, full_name: str) -> list[dict]:
        data = self._req("GET", f"/repos/{full_name}/pulls", params={"state": "all", "per_page": 30})
        return [{"number": p["number"], "title": p["title"], "state": p["state"], "head_sha": p["head"]["sha"]} for p in data]

    def get_commit_files(self, full_name: str, sha: str) -> list[str]:
        return [f["filename"] for f in self._req("GET", f"/repos/{full_name}/commits/{sha}").get("files", [])]

    def create_webhook(self, full_name: str, url: str, secret: str) -> int:
        body = {"name": "web", "active": True, "events": ["push", "pull_request"],
                "config": {"url": url, "content_type": "json", "secret": secret}}
        return self._req("POST", f"/repos/{full_name}/hooks", json=body)["id"]
