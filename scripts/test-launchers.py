#!/usr/bin/env python3
"""Exercise launcher argument construction without running Docker."""
import os
from pathlib import Path
import subprocess
import tempfile

repo = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix=".launcher-test-", dir=repo) as tmp:
    base = Path(tmp)
    root = base / "projects"
    project = root / "example"
    project.mkdir(parents=True)
    docker = base / "docker"
    docker.write_text("#!/bin/sh\nif [ \"$1\" = info ]; then printf '[\"name=rootless\"]\\n'; else printf '%s\\n' \"$@\"; fi\n")
    docker.chmod(0o755)
    env = dict(os.environ, PATH=f"{base}:{os.environ['PATH']}", PROJECTS_ROOT=str(root))

    def run(name, cwd, *args):
        return subprocess.run([str(repo / "launchers" / name), *args], cwd=cwd,
                              env=env, text=True, capture_output=True, check=False,
                              stdin=subprocess.DEVNULL)

    for name, image, volume in (
        ("chatgpt-safe", "chatgpt-safe-dev", "chatgpt-safe-shared-home"),
        ("claude-safe", "claude-safe-php:2", "claude-safe-php-home"),
        ("claude-desktop", "claude-safe-desktop", "claude-safe-desktop-home"),
    ):
        result = run(name, project)
        assert result.returncode == 0, result.stderr
        for value in (image, volume, "target=/workspace", "--read-only", "--cap-drop", "--pids-limit", "--workdir"):
            assert value in result.stdout, (name, value)
        lines = result.stdout.splitlines()
        assert "-i" in lines and "-t" not in lines and "-it" not in lines, (name, "tty without a terminal")
        assert "/tmp:rw,exec,nosuid,nodev,size=1g" in lines, (name, "tmpfs options")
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
    assert run("agent-safe", project).returncode != 0, "unnamed launcher must refuse to start"
    # Installed copies (as made by `install`) must keep working under each name.
    bindir = base / "bin"
    bindir.mkdir()
    for name in ("chatgpt-safe", "claude-safe", "claude-desktop"):
        copy = bindir / name
        copy.write_bytes((repo / "launchers" / name).read_bytes())
        copy.chmod(0o700)
        result = subprocess.run([str(copy)], cwd=project, env=env, text=True,
                                capture_output=True, check=False, stdin=subprocess.DEVNULL)
        assert result.returncode == 0, (name, result.stderr)
    docker.write_text("#!/bin/sh\nprintf '[\"name=seccomp\"]\\n'\n")
    assert run("chatgpt-safe", project).returncode != 0
print("Launcher checks passed (Docker simulated; no containers started).")
