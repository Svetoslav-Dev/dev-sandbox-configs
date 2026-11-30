# Dev Sandbox Configs

A collection of reproducible **rootless Docker** development environments and launcher scripts for AI coding agents on Debian, Ubuntu, Linux Mint, and Windows through WSL2, including Claude Code, ChatGPT's coding agent (OpenAI Codex CLI), and a local fallback agent that runs open models on your own GPU through Ollama.

The repository includes Dockerfiles for ChatGPT/Codex, Claude PHP/Laravel, Claude Rust/Tauri, and the local Ollama agent and model server, plus rootless Docker launchers. Review them before use. No credentials or Docker volumes are included.

| Launcher | Image | Agent | Home volume (login) |
| --- | --- | --- | --- |
| `chatgpt-safe` | `chatgpt-safe-dev` | OpenAI Codex CLI (ChatGPT sign-in) | `chatgpt-safe-shared-home` |
| `claude-safe` | `claude-safe-php:2` | Claude Code + PHP/Laravel | `claude-safe-php-home` |
| `claude-desktop` | `claude-safe-desktop` | Claude Code + Rust/Tauri | `claude-safe-desktop-home` |
| `ollama-safe` | `ollama-safe-agent` | OpenCode (open source) on local Ollama models, GPU via `ollama-safe server` | `ollama-safe-home` (no login) |

The PHP image includes PHP, Composer, Node.js 22 and common database extensions. The desktop image includes Rust, Node.js 22 and Linux Tauri build dependencies. The ChatGPT image includes Node.js, Git and ripgrep. The launchers share one script (`launchers/agent-safe`); the name it is installed under selects the image. Package versions and upstream image tags can change on rebuild; review updates before rebuilding.

The launchers use `~/Desktop/Projects` by default; set `PROJECTS_ROOT` to another existing projects directory if needed. Run them from a subdirectory of that root. Each launcher uses a persistent home volume shared by projects using that launcher, so those projects' containers can access the same credentials. Agents can reach the internet but not your local network, and common secret files in the project are hidden from them. These controls do not eliminate container escape or data exposure risks.

## How the agents are isolated from your machine

Each launch puts three layers between the agent and your machine:

1. **Rootless Docker.** The Docker daemon runs as your ordinary user inside a user namespace. "root" in a container is your unprivileged user on the host, not real root.
2. **Container restrictions.** Read-only image, all Linux capabilities dropped, `no-new-privileges`, and memory and process limits.
3. **Minimal mounts.** Only the current project folder and the agent's own login volume. Your home directory, SSH keys, other projects and the Docker socket are never mounted. Inside the project, `.env` files, private keys and credential files are covered by empty read-only files.
4. **Internet, but no local network.** Agents use their own Docker network. On every launch, firewall rules inside rootless Docker's network namespace reject traffic to your LAN, router, VPN/Tailscale ranges and host services. If the rules can't be applied, the launcher refuses to start.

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
│   │ container: claude-safe / claude-desktop / chatgpt-safe / ollama │                     │  │
│   │                                                                 ▼                     │  │
│   │   /workspace  ◄── project-a (read/write, secrets shown as empty files)                │  │
│   │                                                 agent: claude  or  codex (ChatGPT)    │  │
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
     chatgpt-safe   → chatgpt-safe-dev     + chatgpt-safe-shared-home
     claude-safe    → claude-safe-php:2    + claude-safe-php-home
     claude-desktop → claude-safe-desktop  + claude-safe-desktop-home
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

### Claude and ChatGPT are kept apart from each other too

```
   chatgpt-safe ──► chatgpt-safe-shared-home   (ChatGPT/Codex login)
   claude-safe ───► claude-safe-php-home       (Claude login, PHP image)
   claude-desktop ► claude-safe-desktop-home   (Claude login, Rust image)

   Volumes are never shared between launchers. Each one is shared across projects
   used with that launcher, so code in any of those projects can read that login.
```

### What the agent can still reach

- **Inside its container:** anything it starts there is reachable on `localhost`, such as `php artisan serve`, `npm run dev`, a test database process, or a VM guest. This works as usual.
- **From your browser:** to open a dev server it runs, publish the port to `127.0.0.1` only, for example `AGENT_SAFE_PORTS=8000,5173 claude-safe`, then open `http://localhost:8000`. Use `--host 0.0.0.0` inside the container so the server listens on more than the container's own loopback.
- **Hidden files:** to give the agent one specific hidden file for a session, set `AGENT_SAFE_SHOW=".env.testing"` (colon-separated). To hide more files or folders, list them in `.agent-safe-hide` in the project.

```
  agent ──► localhost:8000 inside the container            ✓  its own servers, DBs, VMs
  agent ──► api.anthropic.com / registry.npmjs.org          ✓  internet
  agent ──► 192.168.1.1 (router), 192.168.1.20 (NAS)        ✗  rejected
  agent ──► your host's services, other containers' ports   ✗  rejected
  you   ──► http://127.0.0.1:8000  (AGENT_SAFE_PORTS=8000)  ✓  only on this machine
```

**What this does *not* protect against:** the agent can read and change everything in the mounted project except the hidden files. Secrets inside ordinary files, such as hard-coded keys or Git history, are not detected. It has internet access, so it can send project contents out. The LAN filter covers IPv4; the agent network refuses to start with IPv6 enabled. A kernel or container-runtime vulnerability could still allow an escape, which rootless mode limits to your user account. See [security](docs/security.md).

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

## ollama-safe: local fallback agent on your GPU

When Anthropic or OpenAI is unavailable, `ollama-safe` gives you an autonomous coding agent backed by models running on your own GPU (for example a 16 GB AMD card through ROCm). It needs no account. The agent is [OpenCode](https://opencode.ai), an open-source agent similar to Claude Code, locked to a policy the project cannot change. **Privacy is enforced by the network:** the agent sits on an internal network with the model server. Its only way out is an allowlist proxy that reaches package registries and Git hosts, never AI vendors or OpenCode's own services. The model server is the only container with the GPU, and it goes online only while you run `ollama-safe server pull`.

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

See the [Debian setup guide](docs/ollama-setup-debian.md) to install it, and the [ollama-safe guide](docs/ollama.md) for how it works, model choice and settings.

## Using the agents from another PC over SSH

A second computer can start agents on this machine through a **restricted SSH key**. That key can only run the agent launchers in a named project and manage the model server: no shell, no file access, no port forwarding into your LAN.

```
 other PC                                     this machine
 remote-agent host ollama-safe myapp ──ssh──► agent-ssh-gate ──► cd Projects/myapp ──► ollama-safe
                                              (forced command)     (sandboxed as usual)
              ✗ shell   ✗ scp/sftp   ✗ -L/-R/-D tunnels   ✗ unhide secrets / KVM
```

See [remote access over SSH](docs/remote-ssh.md).

## Before committing or uploading to GitHub

1. Review every file for secrets, personal tokens, internal service addresses and other private data.
2. **Do not add** Docker volumes, `.env` files, ChatGPT/Codex/Claude authentication files, SSH keys, private project data or session logs.
3. Inspect staged files with `git diff --cached` before committing.
4. Keep the GitHub repository private initially, until you've completed a security review.
5. Don't assume these launchers provide a complete security boundary; assess network access, user namespaces, mounts and writable credential storage as part of your threat model.

See [Linux installation](docs/installation.md), [Windows WSL2 setup](docs/windows.md), [authentication](docs/authentication.md), [security](docs/security.md), [VM mode](docs/vm.md), [ollama-safe](docs/ollama.md), [remote SSH access](docs/remote-ssh.md) and [troubleshooting](docs/troubleshooting.md).
