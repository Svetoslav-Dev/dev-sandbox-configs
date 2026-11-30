# Troubleshooting

## Check launcher syntax

```bash
bash -n ~/.local/bin/chatgpt-safe
bash -n ~/.local/bin/claude-safe
```

## Check installed images

```bash
docker image ls
```

## Missing Codex home directory

If you see `CODEX_HOME points to ... but that path does not exist`, inspect the launcher's `HOME`, `CODEX_HOME` and named volume mount. The configuration directory must exist and be writable by the container user. Avoid deleting or recreating authentication volumes before understanding where credentials are stored.

## Project blocked

The launcher runs only from a subdirectory of the projects root: `~/Desktop/Projects/` by default, or the directory in `PROJECTS_ROOT` if set. It refuses the root itself and anything outside it, including paths reached through a symlink. Linux filenames are case-sensitive; check with `echo "${PROJECTS_ROOT:-$HOME/Desktop/Projects}"` and `ls` that directory.

## Unknown launcher name

The launchers share one script, `launchers/agent-safe`, and choose the image from the name they were started with. Install it as `chatgpt-safe`, `claude-safe`, `claude-desktop` or `ollama-safe`; a copy under any other name, including `agent-safe`, refuses to start.

## Claude Code is out of date

The images disable Claude Code's auto-updater because the container filesystem is read-only. Rebuild the image to update (see the [installation guide](installation.md)); your sign-in stays in the home volume.

## Rust toolchain or target missing (`claude-desktop`)

The Rust toolchain lives in the read-only image, so `rustup` cannot install another toolchain, target or component at runtime, and a project `rust-toolchain.toml` requesting one will fail. Add what you need to `docker/claude-desktop/Dockerfile` (for example `RUN rustup target add <target>`) and rebuild. Cargo's registry and Git caches are kept in the home volume.

## Network and hidden files

- `Could not apply the LAN filter` or `Cannot read the rootless dockerd PID`: the launcher needs `nsenter` (util-linux) and `iptables` on the host, and `$XDG_RUNTIME_DIR/docker.pid` from a running rootless dockerd. The launcher refuses to start rather than run without the filter.
- `... has IPv6 enabled` or `... exactly one IPv4 subnet`: the `agent-safe` network was created by hand with other options. Remove it while no agent is running (`docker network rm agent-safe`); the launcher recreates it.
- The agent can't reach a database or API on your LAN: this is intended. Run the service inside the container, or use a public or tunnelled endpoint.
- The app fails because `.env` is empty: the launcher printed which paths it hid. Expose one for a session with `AGENT_SAFE_SHOW=.env`, or better, give the project a development-only `.env` without real credentials and keep the real one elsewhere.
- Can't open the dev server from the browser: start with `AGENT_SAFE_PORTS=8000` and make the server listen on `0.0.0.0` inside the container.

## ollama-safe

- `The local model server or allowlist proxy is not running`: run `ollama-safe server start`. It starts whichever of the two is missing.
- A package install or `git clone` fails with a 403 or "access denied" from the proxy: the host is not on the allowlist. Check `docker logs agent-proxy`, add the host to `~/.config/agent-safe/proxy-allowlist` (see the [ollama-safe guide](ollama.md)), and restart with `ollama-safe server stop` and `ollama-safe server start`.
- A tool ignores the proxy and times out: only tools that honour `HTTP(S)_PROXY` can get out. Configure that tool's proxy setting to `http://agent-proxy:8888`, or install its dependencies with another launcher.
- OpenCode reports errors reaching its own services or model catalogs: expected. They are deliberately not on the allowlist. The local Ollama model still works.
- `ollama-safe server status` shows CPU only, or "no compatible GPUs": check that `/dev/kfd` and `/dev/dri/renderD*` are accessible to **your user** without group membership (see the GPU permissions section of the [ollama-safe guide](ollama.md)), and that the Ollama image's ROCm build supports your card. The server falls back to the CPU automatically when the GPU devices are missing.
- The model is slow and VRAM is full: lower `OLLAMA_SAFE_CONTEXT` (for example `16384`) or choose a smaller model.
- `ollama-safe needs Docker Engine 26 or newer`: older engines forward outside DNS lookups for containers on internal networks only (the model server), so the launcher refuses them. Upgrade Docker.
- The agent can't download a missing model: the server is offline except during `ollama-safe server pull`, so pull it first.
- Over SSH, `Cannot connect to the Docker daemon`: enable lingering (`loginctl enable-linger`) so rootless `dockerd` keeps running without a desktop session; see [remote SSH access](remote-ssh.md).

## VM mode

- `Unable to find image '...-vm'`: build the VM layer for that launcher; see the [VM mode guide](vm.md).
- `AGENT_SAFE_KVM=1 needs /dev/kvm ...`: your user cannot open `/dev/kvm`. Run without `AGENT_SAFE_KVM` (software emulation), or review the device permissions yourself.
- Guest killed or the container exits under load: the guest's `--mem` plus the agent must fit `AGENT_SAFE_VM_MEMORY` (default `12g`).
- `mount: permission denied`: expected. Use `debugfs`, `mtools`, `mkfs.ext4 -d` or `xorriso`, as listed in the VM guide.

## Permission denied when running the launcher

```bash
ls -l ~/.local/bin/chatgpt-safe
chmod 700 ~/.local/bin/chatgpt-safe
```

## Storage review

```bash
docker system df -v
docker volume ls
```

Do not use broad volume cleanup commands without checking whether the volumes hold authentication or other persistent data.
