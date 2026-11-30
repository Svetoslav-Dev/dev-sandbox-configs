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
    # Docker mock: rootless info, an existing agent-safe network, and run args echoed.
    docker.write_text("""#!/bin/sh
case "$1 $2" in
  "info "*) printf '["name=rootless"]\\n' ;;
  "network inspect") if [ "$3" = -f ]; then
      if [ "$5" = agent-ollama ]; then printf '%s\\n' "${MOCK_OLLAMA_NET:-false 172.31.0.0/16 }"
      else printf '%s\\n' "${MOCK_NET:-false 172.30.0.0/16 }"; fi
    fi ;;
  "version -f") printf '%s\\n' "${MOCK_DOCKER_VERSION-27.3.1}" ;;
  "inspect -f") if [ "$4" = agent-proxy ]; then printf '%s\\n' "${MOCK_PROXY_RUNNING:-${MOCK_OLLAMA_RUNNING:-true}}"
    else printf '%s\\n' "${MOCK_OLLAMA_RUNNING:-true}"; fi ;;
  "network create") echo create >>"$MOCK_LOG" ;;
  *) printf '%s\\n' "$@" ;;
esac
""")
    docker.chmod(0o755)
    # nsenter mock: records its arguments and the firewall script it receives.
    nsenter = base / "nsenter"
    nsenter.write_text('#!/bin/sh\nprintf \'%s\\n\' "$@" >"$MOCK_LOG.ns"; cat >>"$MOCK_LOG.ns"; exit "${MOCK_NSENTER_RC:-0}"\n')
    nsenter.chmod(0o755)
    runtime = base / "runtime"
    runtime.mkdir()
    (runtime / "docker.pid").write_text("4242\n")
    log = base / "mock.log"
    env = dict(os.environ, PATH=f"{base}:{os.environ['PATH']}", PROJECTS_ROOT=str(root), GIT_CONFIG_GLOBAL="/dev/null",
               XDG_RUNTIME_DIR=str(runtime), MOCK_LOG=str(log))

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

    # Network: dedicated bridge, LAN filter applied in dockerd's namespace, swap capped.
    def launch(cwd, extra=None, name="claude-safe"):
        return subprocess.run([str(repo / "launchers" / name)], cwd=cwd, env=dict(env, **(extra or {})),
                              text=True, capture_output=True, check=False, stdin=subprocess.DEVNULL)
    result = launch(project)
    lines = result.stdout.splitlines()
    assert result.returncode == 0, result.stderr
    assert lines[lines.index("--network") + 1] == "agent-safe"
    assert lines[lines.index("--memory-swap") + 1] == "4g"
    fw = Path(str(log) + ".ns").read_text()
    for value in ("-U\n", "-n\n", "-t\n4242\n", "172.30.0.0/16", "192.168.0.0/16", "10.0.0.0/8",
                  "100.64.0.0/10", "169.254.0.0/16", "DOCKER-USER", "INPUT", "REJECT"):
        assert value in fw, ("firewall", value)
    assert "--publish" not in lines, "no ports by default"
    for extra in ({"MOCK_NSENTER_RC": "1"}, {"XDG_RUNTIME_DIR": str(base / "missing")},
                  {"MOCK_NET": "true 172.30.0.0/16 fd00::/64 "}, {"MOCK_NET": "false 172.30.0.0/16 172.31.0.0/16 "},
                  {"MOCK_NET": "false "}, {"MOCK_NET": "false not-a-subnet "}):
        assert launch(project, extra).returncode != 0, ("must fail closed", extra)
    result = launch(project, {"AGENT_SAFE_PORTS": "8000,5173"})
    assert result.returncode == 0 and "127.0.0.1:8000:8000" in result.stdout and "127.0.0.1:5173:5173" in result.stdout
    for bad in ("80;id", "70000", "0", "8000,", "-p"):
        assert launch(project, {"AGENT_SAFE_PORTS": bad}).returncode != 0, ("ports", bad)
    # Secrets: covered by /dev/null or a read-only tmpfs; examples and dependencies untouched.
    demo = root / "secrets-demo"
    for rel in (".env", ".env.local", ".env.example", "keys/server.pem", "ssh/id_ed25519", "ssh/id_ed25519.pub",
                "node_modules/pkg/.env", "private/notes.txt", "src/app.py", "auth.json"):
        (demo / rel).parent.mkdir(parents=True, exist_ok=True)
        (demo / rel).write_text("x")
    (demo / "linked").symlink_to(outside, target_is_directory=True)
    (demo / ".agent-safe-hide").write_text("private/   # my notes\n\n../outside\nlinked\nmissing.txt\nsrc/app.py\n.env\n")
    result = launch(demo)
    assert result.returncode == 0, result.stderr
    out = result.stdout
    for rel in (".env", ".env.local", "keys/server.pem", "ssh/id_ed25519", "auth.json", "src/app.py"):
        assert f"type=bind,source=/dev/null,target=/workspace/{rel},readonly" in out, ("hidden", rel)
    assert out.count("target=/workspace/.env,") == 1, "no duplicate mask"
    assert "/workspace/private:ro,size=4k" in out
    for rel in (".env.example", "id_ed25519.pub", "node_modules", "linked", "outside", "missing.txt"):
        assert f"/workspace/{rel}" not in out and f"/{rel}," not in out, ("not hidden", rel)
    result = launch(demo, {"AGENT_SAFE_SHOW": ".env:keys/server.pem"})
    assert "target=/workspace/.env," not in result.stdout and "target=/workspace/keys/server.pem," not in result.stdout
    assert "target=/workspace/.env.local," in result.stdout
    (demo / "a,b.key").write_text("x")
    assert launch(demo).returncode != 0, "comma in hidden name must refuse"
    assert launch(demo, {"AGENT_SAFE_SHOW": "a,b.key"}).returncode == 0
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
    # ollama-safe agent (OpenCode): internal network only; internet only via the allowlist proxy.
    result = launch(project, name="ollama-safe")
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    nets = [lines[i + 1] for i, l in enumerate(lines) if l == "--network"]
    assert nets == ["agent-ollama"], nets
    for value in ("ollama-safe-agent", "type=volume,source=ollama-safe-home,target=/home/opencode",
                  "OPENCODE_MODEL=ollama/qwen3.6:35b", "OLLAMA_BASE_URL=http://ollama-server:11434/v1",
                  "HTTPS_PROXY=http://agent-proxy:8888", "https_proxy=http://agent-proxy:8888",
                  "HTTP_PROXY=http://agent-proxy:8888", "NO_PROXY=ollama-server,localhost,127.0.0.1",
                  "GIT_CONFIG_KEY_2=core.hooksPath", "GIT_CONFIG_VALUE_2=/etc/agent-safe/hooks"):
        assert value in lines, ("ollama-safe", value)
    assert not any("AIDER" in l or "aider" in l for l in lines)
    assert not any("/dev/kfd" in l or "/dev/dri" in l for l in lines)
    assert not any("CODEX" in l or "codex" in l for l in lines), "no Codex in ollama-safe"
    # Git identity for the agent's commits: fallback, host config, explicit override, no injection.
    assert "GIT_CONFIG_VALUE_0=ollama-safe" in lines and "GIT_CONFIG_VALUE_1=ollama-safe@localhost" in lines
    gitcfg = base / "gitconfig"
    gitcfg.write_text("[user]\n\tname = Test User\n\temail = test@example.invalid\n")
    out = launch(project, {"GIT_CONFIG_GLOBAL": str(gitcfg)}, "ollama-safe").stdout.splitlines()
    assert "GIT_CONFIG_VALUE_0=Test User" in out and "GIT_CONFIG_VALUE_1=test@example.invalid" in out
    out = launch(project, {"OLLAMA_SAFE_GIT_NAME": "Bot", "OLLAMA_SAFE_GIT_EMAIL": "bot@example.invalid"}, "ollama-safe").stdout
    assert "GIT_CONFIG_VALUE_0=Bot\n" in out and "GIT_CONFIG_VALUE_1=bot@example.invalid\n" in out
    assert launch(project, {"OLLAMA_SAFE_GIT_NAME": "a\nb"}, "ollama-safe").returncode != 0
    fw = Path(str(log) + ".ns").read_text()
    assert "172.31.0.0/16" in fw and "AGENT-SAFE-LOCAL" in fw
    assert "OPENCODE_MODEL=ollama/qwen3-coder:30b" in launch(project, {"OLLAMA_SAFE_MODEL": "qwen3-coder:30b"}, "ollama-safe").stdout
    for extra in ({"OLLAMA_SAFE_MODEL": "x; rm -rf /"}, {"MOCK_OLLAMA_RUNNING": "false"},
                  {"MOCK_PROXY_RUNNING": "false"}, {"AGENT_SAFE_PORTS": "8000"},
                  {"MOCK_DOCKER_VERSION": "25.0.5"}, {"MOCK_DOCKER_VERSION": ""},
                  {"MOCK_OLLAMA_NET": "true 172.31.0.0/16 fd01::/64 "}):
        assert launch(project, extra, "ollama-safe").returncode != 0, extra
    # Hidden files are passed to the commit guard (ollama-safe only).
    result = launch(root / "secrets-demo", {"AGENT_SAFE_SHOW": "a,b.key"}, "ollama-safe")
    assert result.returncode == 0, result.stderr
    hidden_env = [l for l in result.stdout.splitlines() if l.startswith("AGENT_SAFE_HIDDEN=")]
    assert len(hidden_env) == 1 and ".env" in hidden_env[0].split("=", 1)[1].split(":"), hidden_env
    assert "AGENT_SAFE_HIDDEN" not in launch(root / "secrets-demo", {"AGENT_SAFE_SHOW": "a,b.key"}).stdout
    # Other agents never join the model network.
    assert "agent-ollama" not in launch(project).stdout
    result = launch(project, {"AGENT_SAFE_VM": "1"}, "ollama-safe")
    assert result.returncode == 0 and "ollama-safe-agent-vm" in result.stdout.splitlines()
    # ollama-safe server: works outside projects; GPU only for the server.
    def server(*args, extra=None):
        return subprocess.run([str(repo / "launchers" / "ollama-safe"), "server", *args], cwd=base,
                              env=dict(env, **(extra or {})), text=True, capture_output=True,
                              check=False, stdin=subprocess.DEVNULL)
    # GPU is detected automatically: AMD devices when present, otherwise CPU.
    def runs(stdout):  # split the mock's echoed `docker run` invocations
        out, cur = [], None
        for l in stdout.splitlines():
            if l == "run":
                cur = []; out.append(cur)
            elif cur is not None:
                cur.append(l)
        return out
    result = server("start", extra={"MOCK_OLLAMA_RUNNING": "false"})
    assert result.returncode == 0, result.stderr
    server_run, proxy_run = runs(result.stdout)
    lines = server_run
    has_gpu = os.path.exists("/dev/kfd") and os.path.isdir("/dev/dri")
    assert ("/dev/kfd" in lines and "/dev/dri" in lines) == has_gpu, "GPU devices only when present"
    if not has_gpu:
        assert "CPU" in result.stderr
    assert not any(l.startswith("/dev/") and l not in ("/dev/kfd", "/dev/dri") for l in lines)
    nets = [lines[i + 1] for i, l in enumerate(lines) if l == "--network"]
    assert nets == ["agent-ollama"], ("server is offline by default", nets)
    for value in ("--detach", "ollama-server", "ollama-safe-server", "--read-only", "--cap-drop",
                  "OLLAMA_HOST=0.0.0.0:11434", "OLLAMA_CONTEXT_LENGTH=32768",
                  "OLLAMA_FLASH_ATTENTION=1", "OLLAMA_KV_CACHE_TYPE=q8_0",
                  "type=volume,source=ollama-safe-models,target=/root/.ollama"):
        assert value in lines, ("server", value)
    assert "--publish" not in lines
    # The allowlist proxy: internet (LAN-filtered) + internal network, unprivileged, no devices, no ports.
    pnets = [proxy_run[i + 1] for i, l in enumerate(proxy_run) if l == "--network"]
    assert pnets == ["agent-safe", "agent-ollama"], pnets
    for value in ("agent-proxy", "agent-safe-proxy", "--read-only", "--cap-drop", "ALL", "256m"):
        assert value in proxy_run, ("proxy", value)
    assert "--publish" not in proxy_run and not any(l.startswith("/dev/") for l in proxy_run)
    allow = base / "config" / "agent-safe" / "proxy-allowlist"
    allow.parent.mkdir(parents=True)
    allow.write_text("(^|\\.)example\\.org$\n")
    result = server("start", extra={"MOCK_OLLAMA_RUNNING": "false", "XDG_CONFIG_HOME": str(base / "config")})
    assert f"type=bind,source={allow},target=/etc/tinyproxy/allowlist,readonly" in runs(result.stdout)[1]
    allow.unlink(); allow.symlink_to(base / "gitconfig")
    assert server("start", extra={"MOCK_OLLAMA_RUNNING": "false", "XDG_CONFIG_HOME": str(base / "config")}).returncode != 0
    allow.unlink()
    result = server("start", extra={"MOCK_PROXY_RUNNING": "false"})
    assert "already running" in result.stdout and len(runs(result.stdout)) == 1, "restarts a missing proxy only"
    assert "already running" in server("start").stdout and not runs(server("start").stdout)
    assert server("stop").stdout.splitlines() == ["stop", "ollama-server"]
    for bad in ({"OLLAMA_SAFE_CONTEXT": "lots"}, {"OLLAMA_SAFE_SERVER_MEMORY": "16"}):
        assert server("start", extra=dict(bad, MOCK_OLLAMA_RUNNING="false")).returncode != 0, bad
    # pull: online only while downloading, then disconnected again.
    result = server("pull", "qwen3.6:35b")
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == ["network", "connect", "agent-safe", "ollama-server",
                                          "exec", "ollama-server", "ollama", "pull", "qwen3.6:35b"], result.stdout
    assert server("pull", "qwen3.6:35b", extra={"MOCK_OLLAMA_RUNNING": "false"}).returncode != 0
    assert server("start", extra={"MOCK_OLLAMA_RUNNING": "false", "MOCK_DOCKER_VERSION": "24.0.9"}).returncode != 0
    for bad in (("pull",), ("pull", "-x"), ("pull", "a b"), ("bogus",), ("list", "extra")):
        assert server(*bad).returncode != 0, bad
    assert run("claude-safe", base, "server", "start").returncode != 0, "only ollama-safe has a server mode"
    # SSH gate: forced command for a restricted key.
    bindir = base / "gatebin"
    bindir.mkdir()
    for name in ("ollama-safe", "claude-safe"):
        stub = bindir / name
        stub.write_text('#!/bin/sh\nprintf "%s\\n" "PWD=$PWD" "MODEL=${OLLAMA_SAFE_MODEL:-}" "VM=${AGENT_SAFE_VM:-}" "$@"\n')
        stub.chmod(0o755)
    gate_env = dict(env, AGENT_SAFE_BIN=str(bindir), XDG_STATE_HOME=str(base / "state"),
                    SSH_CONNECTION="192.0.2.5 5000 192.0.2.1 22")
    def gate(request):
        return subprocess.run([str(repo / "scripts" / "agent-ssh-gate")], cwd=base,
                              env=dict(gate_env, SSH_ORIGINAL_COMMAND=request), text=True,
                              capture_output=True, check=False, stdin=subprocess.DEVNULL)
    result = gate("projects")
    assert result.returncode == 0 and "example" in result.stdout.split() and "secrets-demo" in result.stdout.split()
    result = gate("ollama-safe example exec 'fix the tests; rm -rf ~'")
    assert result.returncode == 0, result.stderr
    out = result.stdout.splitlines()
    assert out[0] == f"PWD={project}" and out[3:] == ["exec", "fix the tests; rm -rf ~"], out
    result = gate("--vm --model=qwen3-coder:30b ollama-safe example")
    assert "MODEL=qwen3-coder:30b" in result.stdout and "VM=1" in result.stdout
    result = gate("ollama-safe server status")
    assert result.returncode == 0 and result.stdout.splitlines()[-2:] == ["server", "status"]
    for bad in ("", "bash", "ollama-safe ../outside", "ollama-safe /etc", "ollama-safe missing",
                "rm -rf ~", "ollama-safe", "--shell ollama-safe example", "--model=$(id) ollama-safe example",
                "ollama-safe 'example", "chatgpt-safe example", "projects extra"):
        assert gate(bad).returncode != 0, ("gate must refuse", bad)
    ssh_log = (base / "state" / "agent-safe" / "ssh.log").read_text()
    assert "192.0.2.5 ollama-safe example" in ssh_log and "rm -rf" not in ssh_log, "log omits prompts"
    # remote-agent quotes each argument so the gate sees the original words.
    ssh = base / "ssh"
    ssh.write_text('#!/bin/sh\nshift 3\nexport SSH_ORIGINAL_COMMAND="$1"\nexec "$GATE"\n')
    ssh.chmod(0o755)
    result = subprocess.run([str(repo / "scripts" / "remote-agent"), "host", "ollama-safe", "example",
                             "exec", "it's \"quoted\" $HOME `id`"], cwd=base,
                            env=dict(gate_env, GATE=str(repo / "scripts" / "agent-ssh-gate")),
                            text=True, capture_output=True, check=False, stdin=subprocess.DEVNULL)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == "it's \"quoted\" $HOME `id`", result.stdout
    docker.write_text("#!/bin/sh\nprintf '[\"name=seccomp\"]\\n'\n")
    assert run("chatgpt-safe", project).returncode != 0
print("Launcher checks passed (Docker simulated; no containers started).")
