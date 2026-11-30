# ollama-safe: a local coding agent on your own GPU

`ollama-safe` is a third agent launcher, alongside `chatgpt-safe` and `claude-safe`. It runs [OpenCode](https://opencode.ai), an open-source (MIT) autonomous coding agent similar to Claude Code, against models served **locally** by Ollama on your GPU. No OpenAI or Anthropic software is in its image, it needs no account, and it keeps working when the Anthropic and OpenAI services are down. It uses the same sandbox as the other agents: one project folder, read-only image, dropped capabilities, hidden secret files, and optional [VM mode](vm.md).

**Privacy is enforced by the network, not by trusting the agent.** The agent container is only on an internal network. It reaches the model server directly, and everything else goes through an **allowlist proxy** that forwards only to package registries and Git hosts. OpenCode's own services, model catalogs, AI vendors, analytics endpoints and everything else are refused, so your code and prompts stay on your machine. The model server is offline except while you run `ollama-safe server pull`.

```text
 ┌ ollama-safe agent (OpenCode) ───┐   agent-ollama (internal)   ┌ ollama-server ───────────────┐
 │ /workspace = this project only  │──────────────────────────>  │ Ollama ROCm, :11434          │
 │ no GPU, no login, no ports      │                             │ GPU devices, models volume   │
 └───────────────┬─────────────────┘                             └──────────────┬───────────────┘
                 │ HTTP(S)_PROXY                              only during `server pull` v
                 v                                                  registry.ollama.ai yes  LAN no
 ┌ agent-proxy (allowlist) ────────┐
 │ unprivileged, read-only         │──> npm, PyPI, Packagist, crates.io, GitHub, GitLab, Debian yes
 └─────────────────────────────────┘──> opencode.ai, models.dev, AI vendors, anything else  no
                                         your LAN  no (LAN filter)
```

- **Policy the project cannot change:** OpenCode's settings live in its *system* config, `/etc/opencode/opencode.json` in the read-only image, which project files cannot override. Updates are off (`"update": "disable"`), session sharing is off (`"share": "disabled"`), web search and web fetch are denied, and access outside `/workspace` is denied. Editing files and running commands inside the sandbox is allowed, because the container is the security boundary.
- **GPU access is limited to the model server.** The agent and the proxy never get a GPU device.
- **No ports on your machine.** Neither the server nor the proxy publishes ports. `claude-safe` and `chatgpt-safe` cannot reach either of them.
- **The agent stores no credentials.** Its home volume, `ollama-safe-home`, holds OpenCode's settings and session history only.

## Setup on Debian

These steps are for Debian 12 (bookworm) and Debian 13 (trixie) with an AMD GPU. At the end you will have the GPU model server, the allowlist proxy and the `ollama-safe` command, all running under **rootless Docker** as your normal user.

Steps marked **(admin)** change system configuration and need `sudo`. Review them before running; nothing in this repository runs them for you. At any point, `scripts/ollama-safe-check` shows what is still missing, without changing anything.

### 1. System packages (admin)

```bash
sudo apt update
sudo apt install -y git curl ca-certificates uidmap dbus-user-session \
    slirp4netns iptables acl
```

- `uidmap`, `dbus-user-session`, `slirp4netns` and `iptables` are needed by rootless Docker. The launcher's LAN filter also uses `iptables` and `nsenter` (`nsenter` comes with Debian's base `util-linux`).
- `acl` is needed for the GPU permission rule in step 3.

### 2. Docker Engine 26 or newer, in rootless mode

`ollama-safe` requires Docker Engine **26 or newer**. Debian 12's own `docker.io` package is older, so on Debian 12 use Docker's repository. On Debian 13, Docker's repository is also the simplest route to the rootless helper.

**(admin)** Install Docker CE with its rootless extras, following [Docker's Debian instructions](https://docs.docker.com/engine/install/debian/):

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-ce-rootless-extras
```

You only need the rootless daemon. **(admin)** Disable the root daemon so the two are not confused:

```bash
sudo systemctl disable --now docker.service docker.socket
```

As **your normal user** (not root), set up and start rootless Docker. These are the [rootless mode docs](https://docs.docker.com/engine/security/rootless/) steps:

```bash
dockerd-rootless-setuptool.sh install
systemctl --user enable --now docker
docker context use rootless
```

**(admin)** Keep rootless Docker running when you are not logged in. This is needed for starting it at boot (step 9):

```bash
sudo loginctl enable-linger "$USER"
```

Check:

```bash
docker version --format '{{.Server.Version}}'                 # 26 or newer
docker info --format '{{json .SecurityOptions}}'              # must include "name=rootless"
ls "$XDG_RUNTIME_DIR/docker.pid"                               # used by the LAN filter
```

### 3. AMD GPU driver and permissions (admin)

The kernel driver (`amdgpu`) is part of Debian's kernel, but the card's firmware is in `non-free-firmware`:

```bash
sudo apt install -y firmware-amd-graphics
sudo reboot
```

After rebooting, check that the card is recognised:

```bash
ls -l /dev/kfd /dev/dri/renderD*
sudo dmesg | grep -i amdgpu | head
```

If `/dev/kfd` is missing or `dmesg` shows that the card is unsupported, newer cards may need a newer kernel and firmware. On Debian 12 and 13 these come from backports:

```bash
sudo apt install -t "$(. /etc/os-release && echo "$VERSION_CODENAME")-backports" linux-image-amd64 firmware-amd-graphics
```

**Permissions.** Rootless containers usually lose your `render`/`video` group membership, so the GPU device files must be accessible to **your user** directly. This udev rule grants that to your user only. Replace `YOURUSER` before saving:

```bash
sudo tee /etc/udev/rules.d/70-ollama-safe-gpu.rules >/dev/null <<'EOF'
SUBSYSTEM=="kfd", KERNEL=="kfd", RUN+="/usr/bin/setfacl -m u:YOURUSER:rw /dev/kfd"
SUBSYSTEM=="drm", KERNEL=="renderD*", RUN+="/usr/bin/setfacl -m u:YOURUSER:rw $env{DEVNAME}"
EOF
sudo udevadm control --reload && sudo udevadm trigger
getfacl /dev/kfd | grep "user:$USER"        # should show rw-
```

This gives anything running as your user direct GPU access. In this setup, only the model server container receives the GPU devices.

You do **not** install ROCm on the host; it is inside the model server image. Without a usable GPU, the server falls back to the CPU automatically, which works but is slow.

### 4. Get the repository

```bash
git clone <your-repo-url> ~/dev-sandbox-configs
cd ~/dev-sandbox-configs
mkdir -p ~/Desktop/Projects          # default projects root (or set PROJECTS_ROOT)
```

### 5. Build the three images

Run these from the repository root as your normal user. The images and the default model need roughly 40 GB of disk under `~/.local/share/docker`.

```bash
docker build -t ollama-safe-server -f docker/ollama-safe-agent/Dockerfile.server docker/ollama-safe-agent  # Ollama with ROCm (AMD GPU)
docker build -t agent-safe-proxy   docker/egress-proxy        # allowlist proxy
docker build -t ollama-safe-agent  docker/ollama-safe-agent   # OpenCode with the local-only policy
```

- **Repeatable builds:** pin the versions once a combination works, for example `--build-arg OLLAMA_TAG=<version>-rocm` and `--build-arg OPENCODE_VERSION=<version>`.
- **No AMD GPU:** build the server with `--build-arg OLLAMA_TAG=latest`.
- **VM mode (optional):** `docker build --build-arg BASE=ollama-safe-agent -t ollama-safe-agent-vm docker/vm-tools`.

### 6. Install the launcher

```bash
mkdir -p ~/.local/bin
install -m 700 launchers/agent-safe ~/.local/bin/ollama-safe
```

Debian's default `~/.profile` adds `~/.local/bin` to `PATH` when that directory exists, so log out and back in once if `ollama-safe` is not found. Then run `scripts/ollama-safe-check`; it should report no failures.

### 7. Start the server and download the model

```bash
ollama-safe server start                 # model server + allowlist proxy
ollama-safe server status                # look for "rocm" in the GPU lines
ollama-safe server pull qwen3.6:35b      # ~23 GB, the only time the server goes online
```

Machines with less than 32 GB of RAM should use a model that fits entirely on the GPU instead: `ollama-safe server pull devstral-small-2:24b`, then start sessions with `OLLAMA_SAFE_MODEL=devstral-small-2:24b`.

### 8. First session

```bash
mkdir -p ~/Desktop/Projects/hello && cd ~/Desktop/Projects/hello && git init
ollama-safe                                            # interactive
ollama-safe exec "create a small Python CLI that prints the date, with a test, and commit it"
git log --oneline
```

Work through the `ollama-safe` items of the [validation checklist](validation.md). They confirm that the agent reaches package registries but not `opencode.ai`, AI vendors or your LAN.

### 9. Optional: start automatically

The containers are removed when Docker stops, for example after a reboot. To start them with your user's Docker, create a systemd user unit:

```bash
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/ollama-safe.service <<'EOF'
[Unit]
Description=ollama-safe model server and allowlist proxy
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
Environment=PATH=%h/.local/bin:%h/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=%h/.local/bin/ollama-safe server start
ExecStop=%h/.local/bin/ollama-safe server stop

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now ollama-safe
```

With lingering enabled (step 2), this runs at boot without anyone logging in.

## Everyday use

```bash
ollama-safe server start          # model server + allowlist proxy (if not started at boot)
cd ~/Desktop/Projects/myapp
ollama-safe                                   # interactive OpenCode session
ollama-safe exec "add tests for the parser"   # one-shot task (opencode run), then exit
OLLAMA_SAFE_MODEL=devstral-small-2:24b ollama-safe   # another model

ollama-safe server status | list | ps | pull MODEL | run MODEL | stop
```

| Setting | Default | Meaning |
| --- | --- | --- |
| `OLLAMA_SAFE_MODEL` | `qwen3.6:35b` | Model the agent uses |
| `OLLAMA_SAFE_CONTEXT` | `32768` | Context window. Agents need a large one; lower it if the model no longer fits in VRAM |
| `OLLAMA_SAFE_SERVER_MEMORY` | `24g` | RAM limit for the server container; holds the part of the model that does not fit on the GPU |
| `OLLAMA_SAFE_GIT_NAME` / `OLLAMA_SAFE_GIT_EMAIL` | your host Git identity | Author of the agent's commits |

`AGENT_SAFE_SHOW`, `AGENT_SAFE_VM` and `AGENT_SAFE_KVM` work as for the other agents. `AGENT_SAFE_PORTS` is refused, because the agent is only on an internal network. Pull models with `ollama-safe server pull` before a session; the server is offline otherwise.

### The allowlist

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

### Working with OpenCode

OpenCode works like Claude Code: it explores the repository, edits files, runs commands and tests, and iterates on its own. Inside the sandbox it does this **without asking**, because the container limits what it can touch. Give it a task and review the result.

- **Commits:** ask it to commit when you are happy, or include "commit when done" in the task. Commits use your host Git identity (override with `OLLAMA_SAFE_GIT_NAME`/`OLLAMA_SAFE_GIT_EMAIL`; the fallback is `ollama-safe <ollama-safe@localhost>`).
- **Commit guard:** a guard hook refuses any commit that includes a file the launcher hid. Such files appear empty inside the sandbox, so committing them would wipe your real content. The project's own `pre-commit` hook still runs after the guard. The guard protects against mistakes, not deliberate bypasses (`git commit --no-verify`).
- **No pushing:** the container has no Git credentials. Review the changes and push them yourself.
- **More commands:** see `opencode --help` inside a session.

## Choosing a model

The default, `qwen3.6:35b` (Qwen3.6-35B-A3B), was chosen in November 2026 from the Hugging Face model cards as the strongest **coding** model that still runs at a usable speed on a 16 GB GPU:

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

## Updating

- **OpenCode or Ollama:** rebuild the image (`docker build ...` as in step 5), then `ollama-safe server stop` and `ollama-safe server start`. Agent sessions use the new agent image the next time they start.
- **Launcher:** after `git pull`, repeat step 6.
- **Your data is kept:** models (`ollama-safe-models`) and the agent's settings (`ollama-safe-home`) are in named volumes that rebuilds do not touch. Do not prune Docker volumes.

## If something fails

Run `scripts/ollama-safe-check` first, then see the `ollama-safe` section in [troubleshooting](troubleshooting.md). Common first-run issues:

| Symptom | Likely cause |
| --- | --- |
| `A rootless Docker engine is required` | `docker` points at the root daemon; run `docker context use rootless` |
| `needs Docker Engine 26 or newer` | Debian's `docker.io` is installed; use Docker's repository (step 2) |
| `Cannot read the rootless dockerd PID` | rootless Docker is not running: `systemctl --user status docker` |
| GPU lines show no ROCm device | firmware, kernel or permissions (step 3), or the Ollama image's ROCm build does not support the card yet |
| `npm install -g @opencode/cli` fails during the build | the package name or version changed upstream; check opencode.ai's install docs and adjust `docker/ollama-safe-agent/Dockerfile` |

## Not tested yet

The images, ROCm detection of the GPU, GPU access under rootless Docker, OpenCode's Ollama configuration (`providers.ollama.settings.baseURL`, `{env:...}` substitution in the system config) and its behaviour when its own services are unreachable, the tinyproxy allowlist (`FilterType ere`) and proxy support in each tool, and the internal-network and pull-time connect/disconnect setup have only been checked with a simulated Docker command. Verify them with the [validation checklist](validation.md).

## Upgrading from the old `scripts/ollama-safe`

The server commands moved from `scripts/ollama-safe build|start|...` to `ollama-safe server ...`, and the image is now `ollama-safe-server` (built by hand as shown above). The container is now called `ollama-server`, so stop an old one with `docker stop ollama-safe`. Downloaded models stay in the same `ollama-safe-models` volume.
