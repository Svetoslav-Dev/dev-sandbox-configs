# Dev Sandbox Configs

Run AI coding agents (**Claude Code**, **ChatGPT's Codex CLI**, and a **local model agent on your own GPU**) inside locked-down **rootless Docker** containers. Each agent sees only the project you start it in. It cannot reach your home directory, your other projects, your local network or the files it shouldn't read.

Targets Debian, Ubuntu and Linux Mint, plus Windows 11 through WSL2. The repository contains only Dockerfiles, launcher scripts and documentation: no credentials, volumes or project data.

> **Status:** the launchers are checked by an automated test suite that simulates Docker (`python3 scripts/test-launchers-with-mock-docker.py`). Building the images and running them on a real rootless Docker host, including the GPU parts, still needs the [validation checklist](docs/validation.md). Treat this as a reviewed configuration, not a guarantee.

## The agents

| Command | Agent | Image | Toolchain in the image | Login stored in |
| --- | --- | --- | --- | --- |
| `claude-safe` | Claude Code | `claude-safe` | PHP 8.3, Composer, Node.js 22 | `claude-safe-php-home` |
| `chatgpt-safe` | OpenAI Codex CLI (ChatGPT sign-in) | `codex-safe` | Node.js 22, Git, ripgrep | `chatgpt-safe-shared-home` |
| `ollama-safe` | [OpenCode](https://opencode.ai) on local models via Ollama | `ollama-safe` | Node.js, Python, Git | `ollama-safe-home` (no account) |

All three commands are one script, `launchers/agent-safe`, installed under each name; the name it is started as selects the image and login volume. Its sections are labelled `[ALL AGENTS]`, `[PER AGENT]`, `[ollama-safe ONLY]` or `[chatgpt-safe ONLY]`, so you can see which code applies to which agent. `ollama-safe` is the fallback for when the cloud services are down: it runs open models on your GPU, so your prompts and code are not sent to an AI vendor.

## Quick start (Claude or ChatGPT)

Requires rootless Docker; see the [Linux guide](docs/linux.md) or the [Windows WSL2 guide](docs/windows.md).

```bash
docker build -t claude-safe docker/claude-safe-agent    # build the images you need
docker build -t codex-safe  docker/chatgpt-safe-agent
mkdir -p ~/.local/bin
install -m 700 launchers/agent-safe ~/.local/bin/claude-safe    # one script, installed
install -m 700 launchers/agent-safe ~/.local/bin/chatgpt-safe   # under each name

# once: put ~/.local/bin on your PATH so the commands work from any folder
grep -qxF 'export PATH="$HOME/.local/bin:$PATH"' ~/.bashrc \
  || echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc                 # reload in this terminal (new terminals do it themselves)

mkdir -p ~/Desktop/Projects/myapp && cd ~/Desktop/Projects/myapp
claude-safe                      # sign in once; the login is kept in a Docker volume
chatgpt-safe login               # ChatGPT: device-code sign-in, once
chatgpt-safe
```

Run the launchers from a folder **inside** `~/Desktop/Projects` (or set `PROJECTS_ROOT`). They refuse to start anywhere else. After updating this repository, run the `install` lines again: the installed commands are copies. For the local GPU agent, follow the [ollama-safe guide](docs/ollama.md).

All three launchers start in `/workspace/<folder-name>` inside the container. For example, launch from `~/Desktop/Projects/my-app` to work in `/workspace/my-app`. To pick up this path change with an existing installation, reinstall the shared launcher under the names you use. The images can stay as they are.

## How the agents are isolated from your machine

Every launch puts four layers between the agent and your machine:

1. **Rootless Docker.** The Docker daemon runs as your ordinary user inside a user namespace, so "root" in a container is your unprivileged user on the host, not real root.
2. **Container restrictions.** Read-only image, all Linux capabilities dropped, `no-new-privileges`, and memory and process limits.
3. **Minimal mounts.** Only the current project folder and the agent's own login volume. Your home directory, SSH keys, other projects and the Docker socket are never mounted. Inside the project, `.env` files, private keys and credential files are covered by empty read-only files.
4. **Internet, but no local network.** Agents get their own Docker network. On every launch, firewall rules inside rootless Docker's network namespace reject traffic to your LAN, router, VPN/Tailscale ranges and host services. If the rules can't be applied, the launcher refuses to start.

```text
┌──────────────────────────────── Your machine (Debian / WSL2) ────────────────────────────────┐
│                                                                                              │
│  real root ── kernel, system files, other users            NOT reachable from containers     │
│                                                                                              │
│  your user ─┬─ ~/.ssh, ~/.bashrc, browser, other files      NOT mounted                      │
│             ├─ ~/Desktop/Projects/                          root itself is refused           │
│             │     ├─ project-a/  <──────── bind mount ──────────────┐   only the folder      │
│             │     │    └─ .env, *.pem, id_ed25519 ... hidden ───────┤   you launched from    │
│             │     └─ project-b/             (not mounted now)       │                        │
│             │                                                       │                        │
│             └─ rootless dockerd  (user namespace: container root = your user, no host root)  │
│                   │                                                 │                        │
│   ┌───────────────┴─────────────────────────────────────────────────┼─────────────────────┐  │
│   │ container: claude-safe / chatgpt-safe / ollama-safe             │                     │  │
│   │                                                                 v                     │  │
│   │   /workspace/project-a <── project-a (read/write, secrets shown as empty files)                │  │
│   │   /home/...   <── named volume: login + settings for this launcher only               │  │
│   │   /tmp        <── 1 GB tmpfs (gone on exit)                                           │  │
│   │   /  (image)  <── read-only                                                           │  │
│   │                                                                                       │  │
│   │   --cap-drop ALL   --security-opt no-new-privileges   --memory 4g   --pids-limit 512  │  │
│   │   no Docker socket   no --privileged   no host network   no devices                   │  │
│   └───────────────────────────────────────────┬───────────────────────────────────────────┘  │
│                                               │ network "agent-safe"                         │
│                               ┌───────────────┴───────────────┐                              │
│                               │ LAN filter (applied at launch)│                              │
│                               └───────┬───────────────┬───────┘                              │
│   router, NAS, printer, other PCs,    │               │                                      │
│   host services, Tailscale <── no ────┘               │                                      │
│   (10/8 172.16/12 192.168/16 100.64/10 169.254/16 127/8 multicast)                           │
└───────────────────────────────────────────────────────┼──────────────────────────────────────┘
                                                        v yes
                               internet: Anthropic / OpenAI APIs, package registries, Git hosts
```

`ollama-safe` works the same way. It also joins a private network to reach its local model server, described in [ollama-safe](#ollama-safe-local-agent-on-your-gpu) below.

### What happens when you run a launcher

```text
 $ cd ~/Desktop/Projects/project-a && claude-safe
                     │
                     v
   resolve real paths (symlinks followed) ── outside PROJECTS_ROOT, or the root itself? ──> refuse
                     │
                     v
   docker info reports name=rootless? ───────────────────────────────── no ──> refuse
                     │ yes
                     v
   installed name selects the image and home volume ── unknown name ───> refuse
     claude-safe    -> claude-safe   + claude-safe-php-home
     chatgpt-safe   -> codex-safe    + chatgpt-safe-shared-home
     ollama-safe    -> ollama-safe   + ollama-safe-home   (needs `ollama-safe server start`)
                     │
                     v
   apply LAN filter in rootless Docker's namespace ── fails or IPv6 on ─> refuse
                     │
                     v
   find .env / keys / credential files (+ .agent-safe-hide) -> cover with empty read-only files
                     │
                     v
   docker run --rm --read-only --cap-drop ALL --security-opt no-new-privileges ...
              --network agent-safe   -v project-a:/workspace/project-a   -v <home volume>:/home/<agent>
                     │
                     v
   agent runs in /workspace/project-a; the container is deleted on exit (the volumes stay)
```

### Each agent keeps its own login

```text
   claude-safe ───> claude-safe-php-home       (Claude login, PHP image)
   chatgpt-safe ──> chatgpt-safe-shared-home   (ChatGPT/Codex login)
   ollama-safe ───> ollama-safe-home           (settings only; no account)

   Volumes are never shared between launchers. Each one is shared across projects
   used with that launcher, so code in any of those projects can read that login.
```

### What the agent can still reach

- **Inside its container:** anything it starts there is reachable on `localhost`, such as `php artisan serve`, `npm run dev`, a test database process, or a VM guest.
- **From your browser:** to open a dev server it runs, publish the port to `127.0.0.1` only, for example `AGENT_SAFE_PORTS=8000,5173 claude-safe`, then open `http://localhost:8000`. The server inside the container must listen on `0.0.0.0`.
- **Hidden files:** to give the agent one specific hidden file for a session, set `AGENT_SAFE_SHOW=".env.testing"` (colon-separated). To hide more files or folders, list them in `.agent-safe-hide` in the project. That file can add hides but never remove them.

```text
  agent ──> localhost:8000 inside the container             yes  its own servers, DBs, VMs
  agent ──> api.anthropic.com / registry.npmjs.org          yes  internet
  agent ──> 192.168.1.1 (router), 192.168.1.20 (NAS)        no   rejected
  agent ──> your host's services, other containers' ports   no   rejected
  you   ──> http://127.0.0.1:8000  (AGENT_SAFE_PORTS=8000)  yes  only on this machine
```

### What this does *not* protect against

- **The project itself:** the agent can read and change everything in the mounted project except the hidden files. Hiding is pattern-based: `.env*` (except examples such as `.env.example`), `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.jks`, `*.kdbx`, SSH private keys, `auth.json`, `credentials.json`, `.netrc`, `.pgpass` and Terraform state and variables. `node_modules`, `vendor`, `.git` and `target` are not scanned. Secrets in other files, in Git history or in files the agent creates are not hidden, so keep production secrets out of development projects.
- **Code it runs:** dependency install scripts, build tools and tests run inside the sandbox with the agent's access.
- **Uploads:** agents with internet access can send project contents out, including `ollama-safe` (whose model runs locally, but which can still reach the internet).
- **IPv6:** the LAN filter covers IPv4, so the agent network refuses to start if IPv6 is enabled on it.
- **Container escapes:** a kernel or container-runtime vulnerability could still allow an escape. Rootless mode limits that to your user account.
- **KVM in VM mode:** `AGENT_SAFE_KVM=1` gives the agent the host kernel's KVM interface, which is extra kernel attack surface. Use it only when you need fast VMs.
- **GPU drivers:** the `ollama-safe` model server talks directly to the GPU driver in your kernel. It runs no project code, but a compromised Ollama could attack the driver.

## VM mode: testing operating systems

Set `AGENT_SAFE_VM=1` to give the agent QEMU inside its container, a large persistent disk volume for this project at `/vm`, and more memory. `AGENT_SAFE_KVM=1` additionally passes `/dev/kvm` for hardware acceleration. The guest runs *inside* the sandbox, so the agent never gets Docker or libvirt control of your host.

```text
  AGENT_SAFE_VM=1 [AGENT_SAFE_KVM=1] claude-safe
  ┌───────────────── container (same restrictions as above) ─────────────────┐
  │  /workspace/myos <── project folder: kernel, bootloader, ISO build output     │
  │  /vm        <── volume claude-safe-vm-<project>-<hash>: qcow2 disks      │
  │  /dev/kvm   <── only with AGENT_SAFE_KVM=1                               │
  │                                                                          │
  │   vmctl boot myos --iso /workspace/myos/os.iso                                │
  │     └─> qemu-system-x86_64 ─> ┌ guest OS ───────────────────────────┐    │
  │                               │ serial console -> agent terminal    │    │
  │                               │ user-mode NAT; no host ports opened │    │
  │                               └─────────────────────────────────────┘    │
  └──────────────────────────────────────────────────────────────────────────┘
```

See the [VM mode guide](docs/vm.md) for building the VM images, disk space, KVM under rootless Docker, and working with disk images without `mount`.

## ollama-safe: local agent on your GPU

When Anthropic or OpenAI is unavailable, `ollama-safe` gives you an autonomous coding agent backed by open models running on your own GPU, for example a 16 GB AMD card through ROCm. It needs no account. The agent is [OpenCode](https://opencode.ai), an open-source agent similar to Claude Code, locked to a policy the project cannot change. The default model is `qwen3.6:35b`.

**Your prompts and code go to a model on your own GPU, not to an AI vendor.** The agent otherwise has the same internet access and LAN filter as the other two agents. The model server is the only container with the GPU, it is reachable only by `ollama-safe` agents, and it goes online only while you run `ollama-safe server pull`.

```text
 ollama-safe server start                      cd ~/Desktop/Projects/myapp && ollama-safe
          │                                                    │
          v                                                    v
 ┌ ollama-server ─────────────┐  agent-ollama (internal) ┌ ollama-safe agent ───────────┐
 │ Ollama + ROCm, GPU devices │<─────────────────────────│ OpenCode, project only    │
 │ models volume              │                          │ no GPU, no login             │
 └────────────┬───────────────┘                          └──────────────┬───────────────┘
              v only during `server pull`                               v agent-safe (LAN filter)
        registry yes  LAN no                                    internet yes   your LAN no
```

The [ollama-safe guide](docs/ollama.md) covers step-by-step setup on Debian, model choice and settings. `scripts/ollama-safe-check` shows what is still missing.

## Documentation

| Guide | What it covers |
| --- | --- |
| [Linux](docs/linux.md) | Rootless Docker on Debian/Ubuntu/Mint, building images, installing launchers and adding them to `PATH` |
| [Windows 11 (WSL2)](docs/windows.md) | Running the Linux launchers inside WSL2 |
| [Authentication](docs/authentication.md) | How logins persist in Docker volumes, and the sharing trade-off |
| [VM mode](docs/vm.md) | QEMU, `vmctl`, disk space, KVM |
| [ollama-safe](docs/ollama.md) | Local agent: Debian setup, model server, model choice |
| [Validation](docs/validation.md) | Checklist for testing on a real host |
| [Troubleshooting](docs/troubleshooting.md) | Known errors and safe diagnostics |

## Contributing and keeping your copy clean

- **Never commit secrets:** no Docker volumes, `.env` files, Claude/ChatGPT authentication files, SSH keys, private project data or session logs. `.gitignore` covers the common ones; check `git diff --cached` before every commit.
- **Keep the protections:** changes must keep the protections described in [How the agents are isolated](#how-the-agents-are-isolated-from-your-machine). Run `python3 scripts/test-launchers-with-mock-docker.py` before sending them.
- **Dockerfile lint:** GitHub Actions checks every Dockerfile with hadolint on each push and pull request (`.github/workflows/lint.yml`).
- **Mind your commit email:** Git records your address in every commit. Use your GitHub `noreply` address if you don't want it published.

## License

[MIT](LICENSE)
