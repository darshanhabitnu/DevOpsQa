import httpx
import pytest
import respx

from app.integrations.github import GitHubClient, GitHubError

API = "https://api.github.com"


@respx.mock
def test_get_repo_ok_and_bad_token():
    respx.get(f"{API}/repos/o/r").mock(return_value=httpx.Response(200, json={"full_name": "o/r", "default_branch": "main"}))
    assert GitHubClient("t").get_repo("o/r")["default_branch"] == "main"
    respx.get(f"{API}/repos/o/bad").mock(return_value=httpx.Response(401, json={"message": "Bad credentials"}))
    with pytest.raises(GitHubError):
        GitHubClient("t").get_repo("o/bad")


@respx.mock
def test_commit_files_and_webhook():
    respx.get(f"{API}/repos/o/r/commits/abc").mock(
        return_value=httpx.Response(200, json={"files": [{"filename": "a.py"}, {"filename": "b/c.py"}]}))
    assert GitHubClient("t").get_commit_files("o/r", "abc") == ["a.py", "b/c.py"]
    route = respx.post(f"{API}/repos/o/r/hooks").mock(return_value=httpx.Response(201, json={"id": 7}))
    assert GitHubClient("t").create_webhook("o/r", "http://x/webhooks/github", "sec") == 7
    assert b'"secret":"sec"' in route.calls[0].request.content.replace(b" ", b"")
