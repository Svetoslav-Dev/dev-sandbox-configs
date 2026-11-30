# Setting up ollama-safe on Debian

A step-by-step guide for Debian 12 (bookworm) and Debian 13 (trixie) with an AMD GPU. At the end you will have:

- the GPU model server;
- the allowlist proxy;
- the `ollama-safe` agent command.

All three run under **rootless Docker** as your normal user. For what each part does and why, see the [ollama-safe guide](ollama.md).

Steps marked **(admin)** change system configuration and need `sudo`. Review them before running; the repository never runs them for you. At any point, run the read-only check script to see what is still missing:

```bash
scripts/ollama-safe-check
```

## 1. System packages (admin)

```bash
sudo apt update
sudo apt install -y git curl ca-certificates uidmap dbus-user-session \
    slirp4netns iptables acl python3 tmux
```

- `uidmap`, `dbus-user-session`, `slirp4netns` and `iptables` are needed by rootless Docker. The launcher's LAN filter also uses `iptables` and `nsenter` (`nsenter` comes with Debian's base `util-linux`).
- `acl` is needed for the GPU permission rule in step 3.
- `python3` and `tmux` are only needed if you use [remote SSH access](remote-ssh.md).

## 2. Docker Engine 26 or newer, in rootless mode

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

**(admin)** Keep rootless Docker running when you are not logged in. This is needed for SSH use and for starting it at boot:

```bash
sudo loginctl enable-linger "$USER"
```

Check:

```bash
docker version --format '{{.Server.Version}}'                 # 26 or newer
docker info --format '{{json .SecurityOptions}}'              # must include "name=rootless"
ls "$XDG_RUNTIME_DIR/docker.pid"                               # used by the LAN filter
```

## 3. AMD GPU driver and permissions (admin)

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

## 4. Get the repository

```bash
git clone <your-repo-url> ~/dev-sandbox-configs
cd ~/dev-sandbox-configs
mkdir -p ~/Desktop/Projects          # default projects root (or set PROJECTS_ROOT)
```

## 5. Build the three images

Run these from the repository root as your normal user. The images and the default model need roughly 40 GB of disk under `~/.local/share/docker`.

```bash
docker build -t ollama-safe-server docker/ollama          # Ollama with ROCm (AMD GPU)
docker build -t agent-safe-proxy   docker/egress-proxy    # allowlist proxy
docker build -t ollama-safe-agent  docker/ollama-agent    # OpenCode with the local-only policy
```

- **Repeatable builds:** pin the versions once a combination works, for example `--build-arg OLLAMA_TAG=<version>-rocm` and `--build-arg OPENCODE_VERSION=<version>`.
- **No AMD GPU:** build the server with `--build-arg OLLAMA_TAG=latest`.
- **VM mode (optional):** `docker build --build-arg BASE=ollama-safe-agent -t ollama-safe-agent-vm docker/vm-tools`.

## 6. Install the launcher

```bash
mkdir -p ~/.local/bin
install -m 700 launchers/ollama-safe ~/.local/bin/ollama-safe
```

Debian's default `~/.profile` adds `~/.local/bin` to `PATH` when that directory exists, so log out and back in once if `ollama-safe` is not found. Then run `scripts/ollama-safe-check`; it should report no failures.

## 7. Start the server and download the model

```bash
ollama-safe server start                 # model server + allowlist proxy
ollama-safe server status                # look for "rocm" in the GPU lines
ollama-safe server pull qwen3.6:35b      # ~23 GB, the only time the server goes online
```

Machines with less than 32 GB of RAM should use a model that fits entirely on the GPU instead: `ollama-safe server pull devstral-small-2:24b`, then start sessions with `OLLAMA_SAFE_MODEL=devstral-small-2:24b`.

## 8. First session

```bash
mkdir -p ~/Desktop/Projects/hello && cd ~/Desktop/Projects/hello && git init
ollama-safe                                            # interactive
ollama-safe exec "create a small Python CLI that prints the date, with a test, and commit it"
git log --oneline
```

Work through the `ollama-safe` items of the [validation checklist](validation.md). They confirm that the agent reaches package registries but not `opencode.ai`, AI vendors or your LAN.

## 9. Optional: start automatically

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

## Updating later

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
| `npm install -g @opencode/cli` fails during the build | the package name or version changed upstream; check opencode.ai's install docs and adjust `docker/ollama-agent/Dockerfile` |
