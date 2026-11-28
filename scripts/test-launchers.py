#!/usr/bin/env python3
"""Exercise launcher argument construction without running Docker."""
import csv
import os
from pathlib import Path
import subprocess
import tempfile

repo = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix=".launcher-test-", dir=repo) as tmp:
    base = Path(tmp)
    root = base / "projects"
    project = root / 'example, with "quotes"'
    project.mkdir(parents=True)
    docker = base / "docker"
    docker.write_text("#!/bin/sh\nif [ \"$1\" = info ]; then printf '[\"name=rootless\"]\\n'; else printf '%s\\n' \"$@\"; fi\n")
    docker.chmod(0o755)
    env = dict(os.environ, PATH=f"{base}:{os.environ['PATH']}", PROJECTS_ROOT=str(root))

    def run(name, cwd, *args):
        return subprocess.run([str(repo / "launchers" / name), *args], cwd=cwd,
                              env=env, text=True, capture_output=True, check=False)

    for name, image, volume in (
        ("chatgpt-safe", "codex-safe-dev", "codex-safe-shared-home"),
        ("claude-safe", "claude-safe-php:2", "claude-safe-php-home"),
        ("claude-desktop", "claude-safe-desktop", "claude-safe-desktop-home"),
    ):
        result = run(name, project)
        assert result.returncode == 0, result.stderr
        for value in (image, volume, "--read-only", "--cap-drop", "--pids-limit"):
            assert value in result.stdout, (name, value)
        args = result.stdout.splitlines()
        workspace = f"/workspace/{project.name}"
        mount = next(csv.reader([args[args.index("--mount") + 1]]))
        assert mount == ["type=bind", f"source={project}", f"target={workspace}"]
        assert args[args.index("--workdir") + 1] == workspace
        assert run(name, root).returncode != 0
        assert run(name, base).returncode != 0
    outside = base / "outside"
    outside.mkdir()
    escape = root / "escape"
    escape.symlink_to(outside, target_is_directory=True)
    escaped_env = dict(env, PWD=str(escape))
    for name in ("chatgpt-safe", "claude-safe", "claude-desktop"):
        result = subprocess.run([str(repo / "launchers" / name)], cwd=outside,
                                env=escaped_env, text=True, capture_output=True, check=False)
        assert result.returncode != 0, f"{name} accepted a symlink outside the root"
    result = run("chatgpt-safe", project, "login")
    assert result.returncode == 0 and "login\n--device-auth\n" in result.stdout
    result = run("chatgpt-safe", project, "status")
    assert result.returncode == 0 and "login\nstatus\n" in result.stdout
    docker.write_text("#!/bin/sh\nprintf '[\"name=seccomp\"]\\n'\n")
    assert run("chatgpt-safe", project).returncode != 0
print("Launcher checks passed (Docker simulated; no containers started).")
