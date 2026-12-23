import os
import signal
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

MAX_OUTPUT = 200_000


@dataclass
class RunResult:
    exit_code: int
    output: str
    timed_out: bool


def run(cmd: list[str], image: str | None = None, workdir: Path | None = None, timeout: int = 600,
        env: dict | None = None, network: str = "none") -> RunResult:
    """Run a command. With `image`, run inside a resource-limited throwaway container
    (untrusted code). Without, run on the host (only for commands the platform controls,
    e.g. git clone and docker build)."""
    name = None
    if image:
        name = f"devqa-{uuid.uuid4().hex[:12]}"
        full = ["docker", "run", "--rm", "--name", name, "--memory", "1g", "--cpus", "1",
                "--pids-limit", "256", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                "--network", network]
        for k, v in (env or {}).items():
            full += ["-e", f"{k}={v}"]
        full += [image, *cmd]
        host_env = None
    else:
        full = cmd
        host_env = {**os.environ, **(env or {})}
    proc = subprocess.Popen(full, cwd=workdir, env=host_env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
    timed_out = False
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        if name:
            subprocess.run(["docker", "kill", name], capture_output=True)
        out, _ = proc.communicate()
    return RunResult(proc.returncode if not timed_out else 124, (out or "")[-MAX_OUTPUT:], timed_out)
