# ollama-safe: a local coding agent on your own GPU

`ollama-safe` is a third agent launcher, alongside `chatgpt-safe` and `claude-safe`. It runs [OpenCode](https://opencode.ai), an open-source (MIT) autonomous coding agent similar to Claude Code, against models served **locally** by Ollama on your GPU. No OpenAI or Anthropic software is in its image, it needs no account, and it keeps working when the Anthropic and OpenAI services are down. It uses the same sandbox as the other agents: one project folder, read-only image, dropped capabilities, hidden secret files, and optional [VM mode](vm.md).

**Privacy is enforced by the network, not by trusting the agent.** The agent container is only on an internal network. It reaches the model server directly, and everything else goes through an **allowlist proxy** that forwards only to package registries and Git hosts. OpenCode's own services, model catalogs, AI vendors, analytics endpoints and everything else are refused, so your code and prompts stay on your machine. The model server is offline except while you run `ollama-safe server pull`.

```
 ┌ ollama-safe agent (OpenCode) ───┐   agent-ollama (internal)   ┌ ollama-server ───────────────┐
 │ /workspace = this project only  │──────────────────────────►  │ Ollama ROCm, :11434          │
 │ no GPU, no login, no ports      │                             │ GPU devices, models volume   │
 └───────────────┬─────────────────┘                             └──────────────┬───────────────┘
                 │ HTTP(S)_PROXY                              only during `server pull` ▼
                 ▼                                                  registry.ollama.ai ✓  LAN ✗
 ┌ agent-proxy (allowlist) ────────┐
 │ unprivileged, read-only         │──► npm, PyPI, Packagist, crates.io, GitHub, GitLab, Debian ✓
 └─────────────────────────────────┘──► opencode.ai, models.dev, AI vendors, anything else  ✗
                                         your LAN  ✗ (LAN filter)
```

- **Policy the project cannot change:** OpenCode's settings live in its *system* config, `/etc/opencode/opencode.json` in the read-only image, which project files cannot override. Updates are off (`"update": "disable"`), session sharing is off (`"share": "disabled"`), web search and web fetch are denied, and access outside `/workspace` is denied. Editing files and running commands inside the sandbox is allowed, because the container is the security boundary.
- **GPU access is limited to the model server.** The agent and the proxy never get a GPU device.
- **No ports on your machine.** Neither the server nor the proxy publishes ports. `claude-safe` and `chatgpt-safe` cannot reach either of them.
- **The agent stores no credentials.** Its home volume, `ollama-safe-home`, holds OpenCode's settings and session history only.

**Setting it up:** follow the step-by-step [Debian setup guide](ollama-setup-debian.md), and check progress with `scripts/ollama-safe-check`.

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
docker build -t ollama-safe-agent docker/ollama-agent           # OpenCode + local-only policy
docker build -t ollama-safe-server docker/ollama                # Ollama ROCm (AMD GPU)
docker build -t agent-safe-proxy docker/egress-proxy            # allowlist proxy
# Optional VM mode for the agent:
docker build --build-arg BASE=ollama-safe-agent -t ollama-safe-agent-vm docker/vm-tools
install -m 700 launchers/ollama-safe "$HOME/.local/bin/ollama-safe"
```

For a machine without an AMD GPU, build with `--build-arg OLLAMA_TAG=latest`. Pin a specific version tag once you have found one that works with your card.

## Run

```bash
ollama-safe server start          # GPU model server + allowlist proxy in the background
ollama-safe server status         # shows whether Ollama found the GPU (look for "rocm")
ollama-safe server pull qwen3.6:35b   # the default coding model (~23 GB); the only time the server goes online

cd ~/Desktop/Projects/myapp
ollama-safe                                   # interactive OpenCode session
ollama-safe exec "add tests for the parser"   # one-shot task (opencode run), then exit
OLLAMA_SAFE_MODEL=devstral-small-2:24b ollama-safe   # another model

ollama-safe server list | ps | run MODEL | stop
```

| Setting | Default | Meaning |
| --- | --- | --- |
| `OLLAMA_SAFE_MODEL` | `qwen3.6:35b` | Model the agent uses |
| `OLLAMA_SAFE_CONTEXT` | `32768` | Context window. Agents need a large one; lower it if the model no longer fits in VRAM |
| `OLLAMA_SAFE_SERVER_MEMORY` | `24g` | RAM limit for the server container; holds the part of the model that does not fit on the GPU |
| `OLLAMA_SAFE_GIT_NAME` / `OLLAMA_SAFE_GIT_EMAIL` | your host Git identity | Author of the agent's commits |

`AGENT_SAFE_SHOW`, `AGENT_SAFE_VM` and `AGENT_SAFE_KVM` work as for the other agents. `AGENT_SAFE_PORTS` is refused, because the agent is only on an internal network. Pull models with `ollama-safe server pull` before a session; the server is offline otherwise.

## The allowlist

The built-in list, in `docker/egress-proxy/allowlist`, allows these package registries and Git hosts:

- **JavaScript:** npm, Yarn, Node.js downloads
- **Python:** PyPI
- **PHP:** Packagist
- **Rust:** crates.io, rustup
- **Go:** the Go module proxy
- **Git hosts:** GitHub (including raw content), GitLab, Bitbucket
- **Debian:** Debian mirrors

To change it, copy that file to `~/.config/agent-safe/proxy-allowlist`, edit it (one extended regular expression per host, e.g. `(^|\.)example\.org$`), then run `ollama-safe server stop` and `ollama-safe server start`. Your file **replaces** the built-in list. Keep `^ollama-server$` in it. Refused requests appear in `docker logs agent-proxy`. Only tools that honour the standard `HTTP(S)_PROXY` variables (npm, pip, Composer, Cargo, Git over HTTPS, curl) can reach the internet. Anything else fails, which is intended.

Allowing GitHub means the agent could, in principle, upload content to GitHub. It has no GitHub credentials, so it cannot push to your repositories. Remove hosts you do not need.

## Working with OpenCode

OpenCode works like Claude Code: it explores the repository, edits files, runs commands and tests, and iterates on its own. Inside the sandbox it does this **without asking**, because the container limits what it can touch. Give it a task and review the result.

- **Commits:** ask it to commit when you are happy, or include "commit when done" in the task. Commits use your host Git identity (override with `OLLAMA_SAFE_GIT_NAME`/`OLLAMA_SAFE_GIT_EMAIL`; the fallback is `ollama-safe <ollama-safe@localhost>`).
- **Commit guard:** a guard hook refuses any commit that includes a file the launcher hid. Such files appear empty inside the sandbox, so committing them would wipe your real content. The project's own `pre-commit` hook still runs after the guard. The guard protects against mistakes, not deliberate bypasses (`git commit --no-verify`).
- **No pushing:** the container has no Git credentials. Review the changes and push them yourself.
- **More commands:** see `opencode --help` inside a session.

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

The images, ROCm detection of the GPU, GPU access under rootless Docker, OpenCode's Ollama configuration (`providers.ollama.settings.baseURL`, `{env:...}` substitution in the system config) and its behaviour when its own services are unreachable, the tinyproxy allowlist (`FilterType ere`) and proxy support in each tool, and the internal-network and pull-time connect/disconnect setup have only been checked with a simulated Docker command. Verify them with the [validation checklist](validation.md).

## Upgrading from the old `scripts/ollama-safe`

The server commands moved from `scripts/ollama-safe build|start|...` to `ollama-safe server ...`, and the image is now `ollama-safe-server` (built by hand as shown above). The container is now called `ollama-server`, so stop an old one with `docker stop ollama-safe`. Downloaded models stay in the same `ollama-safe-models` volume.
