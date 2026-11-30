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
    # Default mode: no VM volume, no KVM device, normal limits.
    result = run("claude-safe", project)
    assert "/vm" not in result.stdout and "/dev/kvm" not in result.stdout
    assert "4g\n" in result.stdout and "512\n" in result.stdout
    # VM mode: VM image, per-project disk volume at /vm, larger limits, still no KVM.
    vm_env = dict(env, AGENT_SAFE_VM="1")
    for name, vm_image in (
        ("chatgpt-safe", "chatgpt-safe-dev-vm"),
        ("claude-safe", "claude-safe-php-vm:2"),
        ("claude-desktop", "claude-safe-desktop-vm"),
    ):
        result = subprocess.run([str(repo / "launchers" / name)], cwd=project, env=vm_env,
                                text=True, capture_output=True, check=False, stdin=subprocess.DEVNULL)
        assert result.returncode == 0, (name, result.stderr)
        lines = result.stdout.splitlines()
        assert vm_image in lines, (name, "vm image")
        vm_mounts = [l for l in lines if l.endswith(",target=/vm")]
        assert len(vm_mounts) == 1 and vm_mounts[0].startswith(f"type=volume,source={name}-vm-example-"), (name, vm_mounts)
        assert "12g" in lines and "2048" in lines and "/dev/kvm" not in lines, (name, "vm limits")
        assert "target=/workspace" in result.stdout and "--read-only" in lines and "--cap-drop" in lines
    # Same project, same volume; a different project gets a different volume.
    other = root / "other project"
    other.mkdir()
    def vm_mount(cwd, extra=None):
        out = subprocess.run([str(repo / "launchers" / "claude-safe")], cwd=cwd, env=dict(vm_env, **(extra or {})),
                             text=True, capture_output=True, check=False, stdin=subprocess.DEVNULL)
        return out, [l for l in out.stdout.splitlines() if l.endswith(",target=/vm")]
    assert vm_mount(project)[1] == vm_mount(project)[1]
    out, mounts = vm_mount(other)
    assert out.returncode == 0 and mounts and mounts != vm_mount(project)[1]
    assert "source=claude-safe-vm-other-project-" in mounts[0], mounts
    out, _ = vm_mount(project, {"AGENT_SAFE_VM_MEMORY": "20g"})
    assert out.returncode == 0 and "20g" in out.stdout.splitlines()
    for bad in ("20", "lots", "0g", "4g --privileged"):
        assert vm_mount(project, {"AGENT_SAFE_VM_MEMORY": bad})[0].returncode != 0, bad
    # KVM is refused outside VM mode, and refused when /dev/kvm is not usable.
    assert subprocess.run([str(repo / "launchers" / "claude-safe")], cwd=project, env=dict(env, AGENT_SAFE_KVM="1"),
                          capture_output=True, check=False, stdin=subprocess.DEVNULL).returncode != 0
    if not (os.path.exists("/dev/kvm") and os.access("/dev/kvm", os.R_OK | os.W_OK)):
        assert vm_mount(project, {"AGENT_SAFE_KVM": "1"})[0].returncode != 0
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
