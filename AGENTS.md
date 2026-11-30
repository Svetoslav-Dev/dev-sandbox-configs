# AGENTS.md — Dev Sandbox Configs

## Local handoff

If `.ai-handoff.md` exists, read it for the latest local progress and outstanding checks. It is Git-ignored and may be absent in another checkout. Verify its claims against the repository.

## Purpose

This repository documents and versions **development containers and restricted launchers for AI coding agents**, including Claude Code, OpenAI Codex, and a local Ollama-backed agent (`ollama-safe`, using OpenCode). The host is primarily Debian Linux; Windows 11 users should follow the WSL2 guidance. The Docker images provide tools; the launchers enforce the intended project-scoped runtime policy.

This is a **configuration repository**, not a place to store AI account credentials, private workspaces, or live Docker volumes.

## Documentation examples and images

Include practical, copyable examples when they help explain installation, launch commands, or troubleshooting. Use placeholder values and clearly state any prerequisites. Add diagrams or images when they make a workflow or security boundary easier to understand, and provide descriptive text so the guidance remains accessible without them. Never include credentials, private project data, or machine-specific secrets in examples or images.

## Repository layout

- `docker/claude-php/Dockerfile`: PHP / Laravel Claude toolchain (locally built as `claude-safe-php:2`).
- `docker/claude-desktop/Dockerfile`: Rust / Tauri toolchain (locally built as `claude-safe-desktop`).
- `docker/chatgpt-dev/Dockerfile`: Codex development toolchain (locally built as `chatgpt-safe-dev`).
- `docker/vm-tools/Dockerfile` and `vmctl`: optional QEMU/OS-build layer built on top of each agent image (`<image>-vm`), used only when a launcher runs with `AGENT_SAFE_VM=1`.
- `docker/ollama/Dockerfile`: Ollama model server (ROCm by default; built as `ollama-safe-server`), managed by `ollama-safe server ...`. Only this container receives GPU devices.
- `docker/ollama-agent/`: `ollama-safe-agent` image, OpenCode with its policy in the system config `/etc/opencode/opencode.json` (updates and sharing off, web tools and external directories denied), `opencode-local` wrapper, and a `pre-commit` guard (via `core.hooksPath`) that refuses commits of hidden files.
- `docker/egress-proxy/`: `agent-safe-proxy` allowlist proxy (tinyproxy), the only way out for `ollama-safe` agents; `~/.config/agent-safe/proxy-allowlist` replaces the built-in list.
- `scripts/agent-ssh-gate` and `scripts/remote-agent`: restricted-key SSH access from another PC (forced command on the host, client wrapper).
- `launchers/agent-safe`: the shared launcher script. `chatgpt-safe`, `claude-safe`, `claude-desktop` and `ollama-safe` are symlinks to it; the invoked name selects image, home and volume. Install copies under those names in `~/.local/bin/`.
- `scripts/test-launchers.py`: launcher checks against a simulated Docker command.
- `docs/installation.md`: Debian setup, image builds, Bash aliases, and launch instructions.
- `docs/validation.md`: real-host validation checklist.
- `docs/vm.md`: VM mode (QEMU inside the sandbox, `/vm` disk volume, opt-in `/dev/kvm`).
- `docs/ollama.md`: ollama-safe agent, GPU model server, model choice.
- `docs/ollama-setup-debian.md`: step-by-step Debian setup for ollama-safe; `scripts/ollama-safe-check` is its read-only preflight check.
- `docs/remote-ssh.md`: restricted SSH access from another PC.
- `docs/windows.md`: Windows 11 + WSL2 setup, path considerations, and shell commands.
- `docs/authentication.md`: persistent sign-in, Docker named volumes, and auth troubleshooting.
- `docs/security.md`: trust boundaries and hardening rules.
- `docs/troubleshooting.md`: known errors and safe diagnostics.

**Check the actual Dockerfile and launcher before using an image name above.** An existing workstation may use a different image name or configuration.

## Non-negotiable safeguards for agents working in this repository

1. **Inspect first.** Read the exact scripts and Dockerfiles before proposing changes; do not assume a launcher matches a previous version.
2. **Never inspect, print, copy, commit, or archive credentials.** This includes Codex/Claude auth files, Docker volume contents, API keys, `.env` files, SSH keys, account tokens, chat history, or private project data.
3. **Do not weaken isolation without explicit human approval.** Do not add `--privileged`, `--network host`, Docker socket mounts, host home mounts, `sudo` privileges, or unrestricted bind mounts. Existing `claude-ollama` host networking, if present, requires a separate risk review. GPU devices (`/dev/kfd`, `/dev/dri`) go only to the `ollama-server` container, never to an agent; the model server publishes no ports and is reachable only on the internal `agent-ollama` network. `ollama-safe` agents are only on `agent-ollama` and reach the internet solely through the `agent-proxy` allowlist (package registries, Git hosts); never add AI vendors or the agent's own services to it, and never attach the agent to `agent-safe` directly. The model server stays offline except during `ollama-safe server pull`. `ollama-safe` must use only local models via Ollama: no OpenAI/Anthropic software or cloud model providers in its image (user decision). The SSH gate must never accept options that weaken protections (`AGENT_SAFE_SHOW`, `AGENT_SAFE_KVM`, arbitrary commands). Device passthrough stays opt-in: `/dev/kvm` only with `AGENT_SAFE_VM=1 AGENT_SAFE_KVM=1`; never add other devices, loop/NBD access or `CAP_SYS_ADMIN` for VM work.
4. **Keep the project boundary.** Resolve the selected host path before mounting it. Only allow a subdirectory of the configured projects root, not the projects root itself. Prefer a single bind mount at `/workspace`; set `--workdir /workspace` to match.
5. **Preserve rootless Docker checks** on Linux launchers. Never remove or bypass the check just to make Docker Desktop work on Windows; document the difference instead.
6. **Preserve container limits:** dropped capabilities, `no-new-privileges`, read-only root filesystem, temporary writable directories where needed, memory/process limits, the `agent-safe` network with its fail-closed LAN filter, and secret-file hiding. Never let a file inside the project disable a hide or the filter.
7. **Treat saved authentication as sensitive.** A persistent named volume avoids repeated logins, but reusing one auth volume across projects permits all those containers to read the same credentials. Explain the trade-off; never mount that volume in an unrelated tool container.
8. **Do not delete images, volumes, login directories, or user files automatically.** In particular, avoid `docker system prune --volumes` and any destructive Docker cleanup without user consent.
9. **Do not change the user's `.bashrc`, PowerShell profile, Docker contexts, firewall, SSH settings, or OS configuration unless explicitly requested.** Provide reviewed commands first.
10. **No unsupported security guarantees.** Project-only mounts do not eliminate network exposure, vulnerable build steps, container escapes, or the risks of secrets inside a project.

## Expected installation and authentication behavior

### Debian / Linux Bash

Install executable launchers to `~/.local/bin/`, and add their names to the user's `~/.bashrc` if desired. Example (adapt to installed filenames):

```bash
# ~/.bashrc — convenience shortcuts, NOT credentials
export PATH="$HOME/.local/bin:$PATH"
alias chatgpt-safe="$HOME/.local/bin/chatgpt-safe"
alias claude-safe="$HOME/.local/bin/claude-safe"
alias claude-desktop="$HOME/.local/bin/claude-desktop"
```

After updating `.bashrc`, run `source ~/.bashrc` in the current Bash session, or open a new terminal. Verify with `type -a chatgpt-safe claude-safe claude-desktop`.

**An alias never saves your login.** Persistent authentication requires a correctly configured, writable Docker named volume mounted at a consistent location each time the launcher starts.

### Codex: one login across projects (opt-in)

A shared-volume launcher uses a stable name such as `chatgpt-safe-shared-home`, mounted at `/home/codex` inside the container, with `HOME=/home/codex` and `CODEX_HOME=/home/codex/.codex`. The `.codex` directory must exist and be writable by the container's runtime user. For the existing launcher described in `docs/authentication.md`, `chatgpt-safe login` triggers device-code authentication, `chatgpt-safe status` checks login state, and `chatgpt-safe` starts a session. Do not run sign-in on every normal launch. A token can still expire or be revoked.

**Alternative:** Use separate named volumes per project for stronger separation, accepting a separate sign-in for each volume.

### Claude: persistent login

Use a stable, dedicated Claude home volume mounted at `/home/claude` and set `HOME=/home/claude`, or configure a supported Claude configuration directory on persistent storage. Verify against the actual launcher. Do not share a Codex home volume with Claude, and do not promise that an auth session never expires.

### Windows 11

The documented approach is **WSL2 with a Debian/Ubuntu Linux distribution** and Bash launchers inside that distribution—not native Windows Bash scripts executed directly in PowerShell. Place projects in WSL's Linux filesystem when possible; `~/Desktop/Projects` inside WSL is **not** the Windows Desktop directory. WSL2 + Docker Desktop integration is not automatically Docker Engine rootless mode, so an unchanged launcher that requires `name=rootless` may refuse to run. Preserve that check and configure a supported rootless engine or explicitly design and review a separate Windows launcher with its own threat model.

See `docs/windows.md` for actual steps; do not tell Windows users that Docker Desktop alone satisfies the existing rootless requirements.

## Change and verification workflow

1. Identify which Docker image and launcher are affected; state all files to be changed.
2. Make the minimum change consistent with the current security boundaries.
3. Validate Bash scripts with `bash -n launchers/<name>` and review `shellcheck` output where available.
4. Inspect Dockerfiles for pinned/supported runtimes, build correctness, and accidental credential copying. Build and test only when tooling is actually available.
5. Validate the intended launcher's *real* working directory, mount set, image selection, and volume name. Never claim successful runtime testing from syntax checks alone.
6. Update README and operating-system docs when command names, paths, authentication behavior, or image tags change.
7. Summarize what changed, what was tested, what was not tested, and the remaining security trade-offs.

## Useful checks

```bash
bash -n launchers/agent-safe
python3 scripts/test-launchers.py
docker image ls
docker volume ls
docker info --format '{{json .SecurityOptions}}'
```

Use only checks whose target files exist. A healthy rootless Linux setup should report `name=rootless` among Docker's security options.

## Relevant documentation

- Docker rootless mode: https://docs.docker.com/engine/security/rootless/
- Docker Desktop with WSL2: https://docs.docker.com/desktop/features/wsl/
- Claude Code settings: https://code.claude.com/docs/en/settings
- Codex: https://developers.openai.com/codex/

Never embed real usernames, authentication codes, access tokens, machine-specific secrets, or live volume contents in examples or commits.
