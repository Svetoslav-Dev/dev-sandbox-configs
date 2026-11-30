# Dev Sandbox Configs

Run AI coding agents (**Claude Code**, **ChatGPT's Codex CLI**, and a **local model agent on your own GPU**) inside locked-down **rootless Docker** containers. Each agent sees only the project you start it in. It cannot reach your home directory, your other projects, your local network or the files it shouldn't read.

Targets Debian, Ubuntu and Linux Mint, plus Windows 11 through WSL2. The repository contains only Dockerfiles, launcher scripts and documentation: no credentials, volumes or project data.

> **Status:** the launchers are checked by an automated test suite that simulates Docker (`python3 scripts/test-launchers.py`). Building the images and running them on a real rootless Docker host, including the GPU and SSH parts, still needs the [validation checklist](docs/validation.md). Treat this as a reviewed configuration, not a guarantee.

## The agents

| Command | Agent | Toolchain in the image | Login stored in |
| --- | --- | --- | --- |
| `claude-safe` | Claude Code | PHP 8.3, Composer, Node.js 22 | `claude-safe-php-home` |
| `claude-desktop` | Claude Code | Rust, Tauri build deps, Node.js 22 | `claude-safe-desktop-home` |
| `chatgpt-safe` | OpenAI Codex CLI (ChatGPT sign-in) | Node.js, Git, ripgrep | `chatgpt-safe-shared-home` |
| `ollama-safe` | [OpenCode](https://opencode.ai) on local models via Ollama | Node.js, Python, Git | `ollama-safe-home` (no account) |

All four commands are the same script (`launchers/agent-safe`); the name it is installed under selects the image and login volume. `ollama-safe` is the fallback for when the cloud services are down. It runs open models on your GPU and keeps your code on your machine.

## Quick start (Claude or ChatGPT)

Requires rootless Docker; see the [Linux installation guide](docs/installation.md) or the [Windows WSL2 guide](docs/windows.md).

```bash
docker build -t claude-safe-php:2 docker/claude-php          # build the images you need
docker build -t chatgpt-safe-dev  docker/chatgpt-dev
mkdir -p ~/.local/bin
install -m 700 launchers/claude-safe  ~/.local/bin/claude-safe
install -m 700 launchers/chatgpt-safe ~/.local/bin/chatgpt-safe

mkdir -p ~/Desktop/Projects/myapp && cd ~/Desktop/Projects/myapp
claude-safe                      # sign in once; the login is kept in a Docker volume
chatgpt-safe login               # ChatGPT: device-code sign-in, once
chatgpt-safe
```

Run the launchers from a folder **inside** `~/Desktop/Projects` (or set `PROJECTS_ROOT`). They refuse to start anywhere else. For the local GPU agent, follow the [Debian setup guide for ollama-safe](docs/ollama-setup-debian.md).

## How the agents are isolated from your machine

Every launch puts four layers between the agent and your machine:

1. **Rootless Docker.** The Docker daemon runs as your ordinary user inside a user namespace, so "root" in a container is your unprivileged user on the host, not real root.
2. **Container restrictions.** Read-only image, all Linux capabilities dropped, `no-new-privileges`, and memory and process limits.
3. **Minimal mounts.** Only the current project folder and the agent's own login volume. Your home directory, SSH keys, other projects and the Docker socket are never mounted. Inside the project, `.env` files, private keys and credential files are covered by empty read-only files.
4. **Internet, but no local network.** Agents get their own Docker network. On every launch, firewall rules inside rootless Docker's network namespace reject traffic to your LAN, router, VPN/Tailscale ranges and host services. If the rules can't be applied, the launcher refuses to start.

```
┌──────────────────────────────── Your machine (Debian / WSL2) ────────────────────────────────┐
│                                                                                              │
│  real root ── kernel, system files, other users            NOT reachable from containers     │
│                                                                                              │
│  your user ─┬─ ~/.ssh, ~/.bashrc, browser, other files      NOT mounted                      │
│             ├─ ~/Desktop/Projects/                          root itself is refused           │
│             │     ├─ project-a/  ◄──────── bind mount ──────────────┐   only the folder      │
│             │     │    └─ .env, *.pem, id_ed25519 …  hidden ────────┤   you launched from    │
│             │     └─ project-b/             (not mounted now)       │                        │
│             │                                                       │                        │
│             └─ rootless dockerd  (user namespace: container root = your user, no host root)  │
│                   │                                                 │                        │
│   ┌───────────────┴─────────────────────────────────────────────────┼─────────────────────┐  │
│   │ container: claude-safe / claude-desktop / chatgpt-safe          │                     │  │
│   │                                                                 ▼                     │  │
│   │   /workspace  ◄── project-a (read/write, secrets shown as empty files)                │  │
│   │   /home/…     ◄── named volume: login + settings for this launcher only               │  │
│   │   /tmp        ◄── 1 GB tmpfs (gone on exit)                                           │  │
│   │   /  (image)  ◄── read-only                                                           │  │
│   │                                                                                       │  │
│   │   --cap-drop ALL   --security-opt no-new-privileges   --memory 4g   --pids-limit 512  │  │
│   │   no Docker socket   no --privileged   no host network   no devices                   │  │
│   └───────────────────────────────────────────┬───────────────────────────────────────────┘  │
│                                               │ network "agent-safe"                         │
│                               ┌───────────────┴───────────────┐                              │
│                               │ LAN filter (applied at launch)│                              │
│                               └───────┬───────────────┬───────┘                              │
│   router, NAS, printer, other PCs,    │               │                                      │
│   host services, Tailscale ◄── ✗ ─────┘               │                                      │
│   (10/8 172.16/12 192.168/16 100.64/10 169.254/16 127/8 multicast)                           │
└───────────────────────────────────────────────────────┼──────────────────────────────────────┘
                                                        ▼ ✓
                               internet: Anthropic / OpenAI APIs, package registries, Git hosts
```

`ollama-safe` uses the same container restrictions but a stricter network, described in [ollama-safe](#ollama-safe-local-agent-on-your-gpu) below.

### What happens when you run a launcher

```
 $ cd ~/Desktop/Projects/project-a && claude-safe
                     │
                     ▼
   resolve real paths (symlinks followed) ── outside PROJECTS_ROOT, or the root itself? ──► refuse
                     │
                     ▼
   docker info reports name=rootless? ───────────────────────────────── no ──► refuse
                     │ yes
                     ▼
   installed name selects the image and home volume ── unknown name ───► refuse
     claude-safe    → claude-safe-php:2    + claude-safe-php-home
     claude-desktop → claude-safe-desktop  + claude-safe-desktop-home
     chatgpt-safe   → chatgpt-safe-dev     + chatgpt-safe-shared-home
     ollama-safe    → ollama-safe-agent    + ollama-safe-home   (needs `ollama-safe server start`)
                     │
                     ▼
   apply LAN filter in rootless Docker's namespace ── fails or IPv6 on ─► refuse
                     │
                     ▼
   find .env / keys / credential files (+ .agent-safe-hide) → cover with empty read-only files
                     │
                     ▼
   docker run --rm --read-only --cap-drop ALL --security-opt no-new-privileges ...
              --network agent-safe   -v project-a:/workspace   -v <home volume>:/home/<agent>
                     │
                     ▼
   agent runs in /workspace; the container is deleted on exit (the volumes stay)
```

### Each agent keeps its own login

```
   claude-safe ───► claude-safe-php-home       (Claude login, PHP image)
   claude-desktop ► claude-safe-desktop-home   (Claude login, Rust image)
   chatgpt-safe ──► chatgpt-safe-shared-home   (ChatGPT/Codex login)
   ollama-safe ───► ollama-safe-home           (settings only; no account)

   Volumes are never shared between launchers. Each one is shared across projects
   used with that launcher, so code in any of those projects can read that login.
```

### What the agent can still reach

- **Inside its container:** anything it starts there is reachable on `localhost`, such as `php artisan serve`, `npm run dev`, a test database process, or a VM guest.
- **From your browser:** to open a dev server it runs, publish the port to `127.0.0.1` only, for example `AGENT_SAFE_PORTS=8000,5173 claude-safe`, then open `http://localhost:8000`. The server inside the container must listen on `0.0.0.0`. This is not available for `ollama-safe`.
- **Hidden files:** to give the agent one specific hidden file for a session, set `AGENT_SAFE_SHOW=".env.testing"` (colon-separated). To hide more files or folders, list them in `.agent-safe-hide` in the project. That file can add hides but never remove them.

```
  agent ──► localhost:8000 inside the container            ✓  its own servers, DBs, VMs
  agent ──► api.anthropic.com / registry.npmjs.org          ✓  internet
  agent ──► 192.168.1.1 (router), 192.168.1.20 (NAS)        ✗  rejected
  agent ──► your host's services, other containers' ports   ✗  rejected
  you   ──► http://127.0.0.1:8000  (AGENT_SAFE_PORTS=8000)  ✓  only on this machine
```

### What this does *not* protect against

- **The project itself:** the agent can read and change everything in the mounted project except the hidden files. Hiding is pattern-based, so secrets in ordinary files or in Git history are not detected.
- **Uploads:** agents with internet access can send project contents out. `ollama-safe` is limited to its allowlist.
- **IPv6:** the LAN filter covers IPv4, so the agent network refuses to start if IPv6 is enabled on it.
- **Container escapes:** a kernel or container-runtime vulnerability could still allow an escape. Rootless mode limits that to your user account.

See [security](docs/security.md) for the full trust model.

## VM mode: testing operating systems

Set `AGENT_SAFE_VM=1` to give the agent QEMU inside its container, a large persistent disk volume for this project at `/vm`, and more memory. `AGENT_SAFE_KVM=1` additionally passes `/dev/kvm` for hardware acceleration. The guest runs *inside* the sandbox, so the agent never gets Docker or libvirt control of your host.

```
  AGENT_SAFE_VM=1 [AGENT_SAFE_KVM=1] claude-safe
  ┌───────────────── container (same restrictions as above) ─────────────────┐
  │  /workspace ◄── project folder: kernel, bootloader, ISO build output     │
  │  /vm        ◄── volume claude-safe-vm-<project>-<hash>: qcow2 disks      │
  │  /dev/kvm   ◄── only with AGENT_SAFE_KVM=1                               │
  │                                                                          │
  │   vmctl boot myos --iso /workspace/os.iso                                │
  │     └─► qemu-system-x86_64 ─► ┌ guest OS ───────────────────────────┐    │
  │                               │ serial console → agent's terminal   │    │
  │                               │ user-mode NAT; no host ports opened │    │
  │                               └─────────────────────────────────────┘    │
  └──────────────────────────────────────────────────────────────────────────┘
```

See the [VM mode guide](docs/vm.md) for building the VM images, disk space, KVM under rootless Docker, and working with disk images without `mount`.

## ollama-safe: local agent on your GPU

When Anthropic or OpenAI is unavailable, `ollama-safe` gives you an autonomous coding agent backed by open models running on your own GPU, for example a 16 GB AMD card through ROCm. It needs no account. The agent is [OpenCode](https://opencode.ai), an open-source agent similar to Claude Code, locked to a policy the project cannot change. The default model is `qwen3.6:35b`.

**Privacy is enforced by the network, not by trusting the agent.** The agent sits on an internal network with the model server. Its only way out is an allowlist proxy that reaches package registries and Git hosts, never AI vendors or OpenCode's own services. The model server is the only container with the GPU, and it goes online only while you run `ollama-safe server pull`.

```
 ollama-safe server start                      cd ~/Desktop/Projects/myapp && ollama-safe
          │                                                    │
          ▼                                                    ▼
 ┌ ollama-server ─────────────┐  agent-ollama (internal) ┌ ollama-safe agent ───────────┐
 │ Ollama + ROCm, GPU devices │◄─────────────────────────│ OpenCode, /workspace only    │
 │ models volume              │                          │ no GPU, no login             │
 └────────────┬───────────────┘                          └──────────────┬───────────────┘
              ▼ only during `server pull`                               ▼ HTTP(S)_PROXY
        registry ✓  LAN ✗                                ┌ agent-proxy (allowlist) ─────┐
                                                         │ registries, Git hosts ✓      │
                                                         │ AI vendors, anything else ✗  │
                                                         └──────────────────────────────┘
```

- **Set it up:** the [Debian setup guide](docs/ollama-setup-debian.md), with `scripts/ollama-safe-check` to see what is still missing.
- **How it works:** the [ollama-safe guide](docs/ollama.md) covers model choice, the allowlist and settings.

## Using the agents from another PC over SSH

A second computer can start agents on this machine through a **restricted SSH key**. That key can only run the agent launchers in a named project and manage the model server: no shell, no file access, no port forwarding into your LAN.

```
 other PC                                     this machine
 remote-agent host ollama-safe myapp ──ssh──► agent-ssh-gate ──► cd Projects/myapp ──► ollama-safe
                                              (forced command)     (sandboxed as usual)
              ✗ shell   ✗ scp/sftp   ✗ -L/-R/-D tunnels   ✗ unhide secrets / KVM
```

See [remote access over SSH](docs/remote-ssh.md).

## Documentation

| Guide | What it covers |
| --- | --- |
| [Linux installation](docs/installation.md) | Rootless Docker on Debian/Ubuntu/Mint, building images, installing launchers |
| [Windows 11 (WSL2)](docs/windows.md) | Running the Linux launchers inside WSL2 |
| [Authentication](docs/authentication.md) | How logins persist in Docker volumes, and the sharing trade-off |
| [Security](docs/security.md) | Intended controls and trust boundaries |
| [VM mode](docs/vm.md) | QEMU, `vmctl`, disk space, KVM |
| [ollama-safe](docs/ollama.md) | Local agent, model server, allowlist proxy, model choice |
| [ollama-safe on Debian](docs/ollama-setup-debian.md) | Step-by-step setup for the local agent |
| [Remote SSH access](docs/remote-ssh.md) | Restricted key, gate script, client script |
| [Validation](docs/validation.md) | Checklist for testing on a real host |
| [Troubleshooting](docs/troubleshooting.md) | Known errors and safe diagnostics |

## Contributing and keeping your copy clean

- **Never commit secrets:** no Docker volumes, `.env` files, Claude/ChatGPT authentication files, SSH keys, private project data or session logs. `.gitignore` covers the common ones; check `git diff --cached` before every commit.
- **Keep the protections:** changes must keep the safeguards listed in [`AGENTS.md`](AGENTS.md). Run `python3 scripts/test-launchers.py` before sending them.
- **Mind your commit email:** Git records your address in every commit. Use your GitHub `noreply` address if you don't want it published.

## License

[MIT](LICENSE)
