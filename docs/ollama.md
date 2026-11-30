# ollama-safe: a local coding agent on your own GPU

`ollama-safe` is a third agent launcher, alongside `chatgpt-safe` and `claude-safe`. It runs [Aider](https://aider.chat), an open-source (Apache-2.0) coding assistant with no ties to an AI vendor, against models served **locally** by Ollama on your GPU. No OpenAI or Anthropic software is in its image. It needs no account and no sign-in, and it keeps working when the Anthropic and OpenAI services are down. It uses the same sandbox as the other agents: one project folder, read-only image, dropped capabilities, hidden secret files, and optional [VM mode](vm.md).

**Network:** like the other agents, it can reach the internet but not your LAN (the LAN filter), so it can install packages and use Git remotes. It also joins an internal network that only it and the model server share. The model server itself stays offline except while you run `ollama-safe server pull`.

**Privacy:** Aider is configured for the local Ollama server only (`ollama_chat/<model>` via `OLLAMA_API_BASE`). Its optional analytics and its update check are switched off, so prompts and code go only to your own GPU.

```
 ┌ ollama-safe agent (Aider) ──────┐   agent-ollama (internal)   ┌ ollama-server ───────────────┐
 │ /workspace = this project only  │──────────────────────────►  │ Ollama ROCm, :11434          │
 │ no GPU, no login                │   only agent ↔ server       │ /dev/kfd + /dev/dri (GPU)    │
 └───────────────┬─────────────────┘                             │ models: volume               │
                 │ agent-safe (LAN filter)                       │   ollama-safe-models         │
                 ▼                                               └──────────────┬───────────────┘
          internet ✓  LAN ✗                           only during `server pull` ▼ (LAN filter)
                                                                   registry.ollama.ai ✓  LAN ✗
```

- **GPU access is limited to the model server.** The agent container never gets a GPU device.
- **The server opens no ports on your machine.** Only `ollama-safe` agents join its network; `claude-safe` and `chatgpt-safe` cannot reach it.
- **The agent stores no credentials.** Its home volume, `ollama-safe-home`, holds Aider settings and caches only. Aider also keeps its chat history in `.aider*` files in the project; it offers to add them to `.gitignore`.

## Requirements

- **GPU:** the server uses an AMD GPU automatically when `/dev/kfd` and `/dev/dri` exist (in-kernel `amdgpu` driver), and falls back to the CPU otherwise; there is nothing to configure. You do **not** need to install ROCm on the host; it comes in the container image.
- **Ollama image:** a release whose ROCm build supports your card. Check the Ollama release notes and pin that version when building.
- **GPU permissions under rootless Docker:** the container runs with your user's host permissions, but supplementary groups such as `render` and `video` are usually **not** carried into a rootless container. The GPU device nodes must therefore be accessible to your user directly. Check:

  ```bash
  ls -l /dev/kfd /dev/dri/renderD*
  getfacl /dev/kfd /dev/dri/renderD128 2>/dev/null | grep user:
  ```

  Desktop sessions often grant the logged-in user an ACL on `renderD*`, but that ACL disappears when nobody is logged in at the machine. This matters when you only use it over SSH. A reviewed option is a udev rule that grants **your user** access permanently. This changes OS configuration, so apply it yourself:

  ```bash
  # /etc/udev/rules.d/70-ollama-safe-gpu.rules   (replace YOURUSER)
  SUBSYSTEM=="kfd", KERNEL=="kfd", RUN+="/usr/bin/setfacl -m u:YOURUSER:rw /dev/kfd"
  SUBSYSTEM=="drm", KERNEL=="renderD*", RUN+="/usr/bin/setfacl -m u:YOURUSER:rw $env{DEVNAME}"
  # then: sudo udevadm control --reload && sudo udevadm trigger
  ```

  This gives your user, and anything running as your user, direct GPU access. GPU drivers are a kernel attack surface, which is why only the server container receives the devices.
- **Docker version:** Engine 26 or newer; the launcher checks it.

## Build

```bash
docker build -t ollama-safe-agent docker/ollama-agent           # Aider wired to the local server
docker build -t ollama-safe-server docker/ollama                # Ollama ROCm (AMD GPU)
# Optional VM mode for the agent:
docker build --build-arg BASE=ollama-safe-agent -t ollama-safe-agent-vm docker/vm-tools
install -m 700 launchers/ollama-safe "$HOME/.local/bin/ollama-safe"
```

For a machine without an AMD GPU, build with `--build-arg OLLAMA_TAG=latest`. Pin a specific version tag once you have found one that works with your card.

## Run

```bash
ollama-safe server start          # GPU server in the background
ollama-safe server status         # shows whether Ollama found the GPU (look for "rocm")
ollama-safe server pull qwen3.6:35b   # the default coding model (~23 GB); the only time the server goes online

cd ~/Desktop/Projects/myapp
ollama-safe                                   # interactive coding session
ollama-safe exec "add tests for the parser"   # one-shot: Aider applies the change and exits
ollama-safe src/parser.py                     # start with these files in Aider's context
OLLAMA_SAFE_MODEL=qwen3-coder:30b ollama-safe # another model

ollama-safe server list | ps | run MODEL | stop
```

| Setting | Default | Meaning |
| --- | --- | --- |
| `OLLAMA_SAFE_MODEL` | `qwen3.6:35b` | Model the agent uses |
| `OLLAMA_SAFE_CONTEXT` | `32768` | Context window. Agents need a large one; lower it if the model no longer fits in VRAM |
| `OLLAMA_SAFE_SERVER_MEMORY` | `24g` | RAM limit for the server container; holds the part of the model that does not fit on the GPU |
| `OLLAMA_SAFE_GIT_NAME` / `OLLAMA_SAFE_GIT_EMAIL` | your host Git identity | Author of Aider's commits (shown with "(aider)") |

`AGENT_SAFE_PORTS`, `AGENT_SAFE_SHOW`, `AGENT_SAFE_VM` and `AGENT_SAFE_KVM` work as for the other agents. Pull models with `ollama-safe server pull` before a session; the server is offline otherwise.

## How Aider differs from Claude Code and Codex

Aider edits the files you add to the chat (`/add path`, or list them on the command line) and proposes shell commands, which it runs after you confirm. It runs your tests with `/test` and your linter with `/lint`. It explores the repository less on its own than Claude Code does, so point it at the relevant files. **Aider commits its own edits** to the project's Git repository, one commit per change, with "(aider)" added to the author name. Undo the last one with `/undo` in the session, or with `git revert`/`git reset` afterwards. The commit identity is your host's `git config --global user.name`/`user.email`; set `OLLAMA_SAFE_GIT_NAME` and `OLLAMA_SAFE_GIT_EMAIL` to use another, or it falls back to `ollama-safe <ollama-safe@localhost>`. Aider does **not** commit files that were already modified before it started editing (`--no-dirty-commits`), so a tracked secret file that the launcher hides (shown as empty) is never committed. The container has no Git credentials, so it cannot push; push yourself after reviewing. In `exec` mode it answers every question with yes (`--yes-always`), so run one-shot tasks only in projects where that is acceptable. Type `/help` in a session for the full command list.

## Default model: `qwen3.6:35b` (Qwen3.6-35B-A3B)

Chosen in November 2026 from the Hugging Face model cards, as the strongest **coding** model that still runs at a usable speed on a 16 GB GPU:

| Model (Ollama tag) | Type | SWE-bench (vendor-reported) | Download | On a 16 GB GPU |
| --- | --- | --- | --- | --- |
| **`qwen3.6:35b`** (default) | MoE, 35B total / 3B active | 73.4 Verified | 23 GB | ~7 GB runs on the CPU; stays fast because only 3B parameters are active per token |
| `devstral-small-2:24b` | dense | 68.0 Verified | 15 GB | fits entirely on the GPU, but only with a short context (try `OLLAMA_SAFE_CONTEXT=16384`) |
| `qwen3.8:27b` | dense | 61.7 *Pro* (harder test) | 18 GB | strongest on paper, but dense: the part on the CPU makes it slow |
| `qwen3.6:27b` | dense | 77.2 Verified | 18–19 GB | same problem as above |

- **Requirements:** the default needs about 8 GB of free system RAM for the part that does not fit on the card. The server's limit is `24g`; 32 GB of system RAM is comfortable.
- **Faster fallback:** `devstral-small-2:24b` runs entirely on the GPU.
- **Comparing scores:** they come from the vendors' model cards with different test harnesses, so compare them roughly.
- **Choosing for your work:** try two models on the same task, and use `ollama-safe server ps` to see how much of each model is on the GPU.

Local models are still weaker than the cloud models on large refactors. They suit fallback work, routine changes and offline use.

## Not tested yet

The images, ROCm detection of the GPU, GPU access under rootless Docker, Aider's Ollama wiring (`OLLAMA_API_BASE`, `ollama_chat/` models), and the internal-network and pull-time connect/disconnect setup have only been checked with a simulated Docker command. Verify them with the [validation checklist](validation.md).

## Upgrading from the old `scripts/ollama-safe`

The server commands moved from `scripts/ollama-safe build|start|...` to `ollama-safe server ...`, and the image is now `ollama-safe-server` (built by hand as shown above). The container is now called `ollama-server`, so stop an old one with `docker stop ollama-safe`. Downloaded models stay in the same `ollama-safe-models` volume.
