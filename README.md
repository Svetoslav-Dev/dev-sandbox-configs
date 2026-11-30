# Dev Sandbox Configs

A collection of reproducible **rootless Docker** development environments and launcher scripts for AI coding agents on Debian, Ubuntu, Linux Mint, and Windows through WSL2, including Claude Code and ChatGPT's coding agent (OpenAI Codex CLI).

The repository includes Dockerfiles for ChatGPT/Codex, Claude PHP/Laravel, and Claude Rust/Tauri, plus rootless Docker launchers. Review them before use. No credentials or Docker volumes are included.

| Launcher | Image | Agent | Home volume (login) |
| --- | --- | --- | --- |
| `chatgpt-safe` | `chatgpt-safe-dev` | OpenAI Codex CLI (ChatGPT sign-in) | `chatgpt-safe-shared-home` |
| `claude-safe` | `claude-safe-php:2` | Claude Code + PHP/Laravel | `claude-safe-php-home` |
| `claude-desktop` | `claude-safe-desktop` | Claude Code + Rust/Tauri | `claude-safe-desktop-home` |

The PHP image includes PHP, Composer, Node.js 22 and common database extensions. The desktop image includes Rust, Node.js 22 and Linux Tauri build dependencies. The ChatGPT image includes Node.js, Git and ripgrep. The launchers share one script (`launchers/agent-safe`); the name it is installed under selects the image. Package versions and upstream image tags can change on rebuild; review updates before rebuilding.

The launchers use `~/Desktop/Projects` by default; set `PROJECTS_ROOT` to another existing projects directory if needed. Run them from a subdirectory of that root. Each launcher uses a persistent home volume shared by projects using that launcher, so those projects' containers can access the same credentials. Network access is enabled. These controls do not eliminate container escape or data exposure risks.

## How the agents are isolated from your machine

Each launch puts three layers between the agent and your machine:

1. **Rootless Docker.** The Docker daemon runs as your ordinary user inside a user namespace. "root" in a container is your unprivileged user on the host, not real root.
2. **Container restrictions.** Read-only image, all Linux capabilities dropped, `no-new-privileges`, and memory and process limits.
3. **Minimal mounts.** Only the current project folder and the agent's own login volume. Your home directory, SSH keys, other projects and the Docker socket are never mounted.

```
┌──────────────────────────────── Your machine (Debian / WSL2) ────────────────────────────────┐
│                                                                                              │
│  real root ── kernel, system files, other users            NOT reachable from containers     │
│                                                                                              │
│  your user ─┬─ ~/.ssh, ~/.bashrc, browser, other files      NOT mounted                      │
│             ├─ ~/Desktop/Projects/                          root itself is refused           │
│             │     ├─ project-a/  ◄──────── bind mount ──────────────┐   only the folder      │
│             │     └─ project-b/             (not mounted now)       │   you launched from    │
│             │                                                       │                        │
│             └─ rootless dockerd  (user namespace: container root = your user, no host root)  │
│                   │                                                 │                        │
│   ┌───────────────┴─────────────────────────────────────────────────┼─────────────────────┐  │
│   │ container: claude-safe / claude-desktop / chatgpt-safe          │                     │  │
│   │                                                                 ▼                     │  │
│   │   /workspace  ◄── project-a (read/write)        agent: claude  or  codex (ChatGPT)    │  │
│   │   /home/…     ◄── named volume: login + settings for this launcher only               │  │
│   │   /tmp        ◄── 1 GB tmpfs (gone on exit)                                           │  │
│   │   /  (image)  ◄── read-only                                                           │  │
│   │                                                                                       │  │
│   │   --cap-drop ALL   --security-opt no-new-privileges   --memory 4g   --pids-limit 512  │  │
│   │   no Docker socket   no --privileged   no host network   no devices                   │  │
│   └───────────────────────────────────────────┬───────────────────────────────────────────┘  │
│                                               │ outbound network (enabled)                   │
└───────────────────────────────────────────────┼──────────────────────────────────────────────┘
                                                ▼
                               Anthropic / OpenAI APIs, package registries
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
   docker run --rm --read-only --cap-drop ALL --security-opt no-new-privileges ...
              -v project-a:/workspace   -v <home volume>:/home/<agent>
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

**What this does *not* protect against:** the agent can read and change everything in the mounted project, including any secrets you keep there. It has internet access, so it can send project contents out. A kernel or container-runtime vulnerability could still allow an escape, which rootless mode limits to your user account. See [security](docs/security.md).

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

## Before committing or uploading to GitHub

1. Review every file for secrets, personal tokens, internal service addresses and other private data.
2. **Do not add** Docker volumes, `.env` files, ChatGPT/Codex/Claude authentication files, SSH keys, private project data or session logs.
3. Inspect staged files with `git diff --cached` before committing.
4. Keep the GitHub repository private initially, until you've completed a security review.
5. Don't assume these launchers provide a complete security boundary; assess network access, user namespaces, mounts and writable credential storage as part of your threat model.

See [Linux installation](docs/installation.md), [Windows WSL2 setup](docs/windows.md), [authentication](docs/authentication.md), [security](docs/security.md), [VM mode](docs/vm.md) and [troubleshooting](docs/troubleshooting.md).

For an optional local model server, see the [Ollama image and model guide](docs/ollama.md).
