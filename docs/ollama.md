# ollama-safe: a local coding agent on your own GPU

`ollama-safe` is a third agent launcher, alongside `chatgpt-safe` and `claude-safe`. It runs the open-source Codex CLI against models served **locally** by Ollama on your GPU. It needs no account and no sign-in, and it keeps working when the Anthropic and OpenAI services are down. It uses the same sandbox as the other agents: one project folder, read-only image, dropped capabilities, hidden secret files, and optional [VM mode](vm.md).

**It is offline.** The Codex CLI is OpenAI software, so instead of trusting its settings, the agent container has **no route out at all**. Its only network is the internal one shared with the model server. Your code, prompts and the model's answers cannot reach OpenAI, any other internet host, or your LAN. The model server is offline too, except while you run `ollama-safe server pull`.

```
 ┌ ollama-safe agent (Codex CLI) ──┐   agent-ollama (internal)   ┌ ollama-server ───────────────┐
 │ /workspace = this project only  │──────────────────────────►  │ Ollama ROCm, :11434          │
 │ no GPU, no login                │   no internet, no LAN,      │ /dev/kfd + /dev/dri (GPU)    │
 └─────────────────────────────────┘   no DNS outside;           │ models: volume               │
         ✗ OpenAI   ✗ internet          only agent ↔ server      │   ollama-safe-models         │
         ✗ LAN      ✗ host ports                                 └──────────────┬───────────────┘
                                                      only during `server pull` ▼ (LAN filter)
                                                                   registry.ollama.ai ✓  LAN ✗
```

- **No way out:** the agent is attached only to `agent-ollama`, a Docker `--internal` network. The LAN filter additionally rejects anything on it that is not addressed to its own members. Docker 26 and newer do not resolve outside DNS names for such containers, which closes DNS as a leak channel. The launcher refuses older engines.
- **GPU access is limited to the model server.** The agent container never gets a GPU device.
- **The server opens no ports on your machine.** Only `ollama-safe` agents join its network; `claude-safe` and `chatgpt-safe` cannot reach it.
- **The agent stores no credentials.** Its home volume, `ollama-safe-agent-home`, holds Codex settings and session history only, and they stay on your machine.

**What offline means in practice:** the agent cannot download packages (`npm install`, `composer install`, `cargo fetch`) or push and pull Git remotes. Install dependencies before the session, for example with `claude-safe`/`chatgpt-safe` or on the host, so they are already in the project folder (`node_modules`, `vendor`, Cargo's `vendor/`). `AGENT_SAFE_PORTS` is not available, because the agent has no network your browser could reach. There is deliberately no switch to give `ollama-safe` internet access.

## Requirements: AMD Radeon RX 9060 XT (16 GB)

- **Host kernel:** the in-kernel `amdgpu` driver with RDNA 4 support. `/dev/kfd` and `/dev/dri/renderD*` must exist. You do **not** need to install ROCm on the host; it comes in the container image.
- **Ollama image:** a release whose ROCm build supports `gfx1200` (RDNA 4). Check the Ollama release notes and pin that version when building. If ROCm does not detect the card, try the Vulkan backend (`OLLAMA_SAFE_GPU=vulkan`, see below).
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
docker build -t chatgpt-safe-dev docker/chatgpt-dev           # base for the agent (skip if built)
docker build -t ollama-safe-agent docker/ollama-agent           # Codex CLI wired to the local server
docker build -t ollama-safe-server docker/ollama                # Ollama ROCm (AMD GPU)
# Optional VM mode for the agent:
docker build --build-arg BASE=ollama-safe-agent -t ollama-safe-agent-vm docker/vm-tools
install -m 700 launchers/ollama-safe "$HOME/.local/bin/ollama-safe"
```

For a CPU-only or Vulkan server, build with `--build-arg OLLAMA_TAG=latest`. Pin a specific version tag once you have found one that works with your card.

## Run

```bash
ollama-safe server start          # GPU server in the background
ollama-safe server status         # shows whether Ollama found the GPU (look for "rocm" / "gfx1200")
ollama-safe server pull gpt-oss:20b   # the only time the server goes online

cd ~/Desktop/Projects/myapp
ollama-safe                                   # interactive coding session
ollama-safe exec "add tests for the parser"   # one-shot, non-interactive
OLLAMA_SAFE_MODEL=qwen3-coder:30b ollama-safe # another model

ollama-safe server list | ps | run MODEL | stop
```

| Setting | Default | Meaning |
| --- | --- | --- |
| `OLLAMA_SAFE_MODEL` | `gpt-oss:20b` | Model the agent uses |
| `OLLAMA_SAFE_GPU` | `amd` | `amd` (ROCm: `/dev/kfd` + `/dev/dri`), `vulkan` (`/dev/dri` only), `none` (CPU) |
| `OLLAMA_SAFE_CONTEXT` | `32768` | Context window. Agents need a large one; lower it if the model no longer fits in VRAM |
| `OLLAMA_SAFE_SERVER_MEMORY` | `16g` | RAM limit for the server container (used for partial CPU offload) |

`AGENT_SAFE_SHOW`, `AGENT_SAFE_VM` and `AGENT_SAFE_KVM` work as for the other agents; `AGENT_SAFE_PORTS` is refused. Pull models before starting a session: the agent cannot download a missing model itself.

## Choosing a model for 16 GB VRAM

Coding agents need reliable **tool calling** and a **long context**. Small chat models fail at this even if they write decent code. Starting points (check current names on ollama.com):

- **`gpt-oss:20b`:** the default. Built for the Codex CLI's local mode, and fits in 16 GB with a 32k context.
- **Mixture-of-experts coding models around 30B, such as `qwen3-coder:30b`:** slightly larger than 16 GB at 4-bit, so some layers run on the CPU. That is still usable because only a few billion parameters are active per token.
- **Dense coding models of about 14B to 24B:** these fit fully on the GPU at 4-bit.

Expect local models to be noticeably weaker than the cloud models on large refactors. They suit fallback work, routine changes and offline use.

## Not tested yet

The images, ROCm detection of the RX 9060 XT, GPU access under rootless Docker, the Codex `--oss` wiring (`CODEX_OSS_BASE_URL`), Codex starting cleanly without internet, and the internal-network and pull-time connect/disconnect setup have only been checked with a simulated Docker command. Verify them with the [validation checklist](validation.md).

## Upgrading from the old `scripts/ollama-safe`

The server commands moved from `scripts/ollama-safe build|start|...` to `ollama-safe server ...`, and the image is now `ollama-safe-server` (built by hand as shown above). The container is now called `ollama-server`, so stop an old one with `docker stop ollama-safe`. Downloaded models stay in the same `ollama-safe-models` volume.
