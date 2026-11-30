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

The launchers share one script, `launchers/agent-safe`, and choose the image from the name they were started with. Install it as `chatgpt-safe`, `claude-safe` or `claude-desktop`; a copy under any other name, including `agent-safe`, refuses to start.

## Claude Code is out of date

The images disable Claude Code's auto-updater because the container filesystem is read-only. Rebuild the image to update (see the [installation guide](installation.md)); your sign-in stays in the home volume.

## Rust toolchain or target missing (`claude-desktop`)

The Rust toolchain lives in the read-only image, so `rustup` cannot install another toolchain, target or component at runtime, and a project `rust-toolchain.toml` requesting one will fail. Add what you need to `docker/claude-desktop/Dockerfile` (for example `RUN rustup target add <target>`) and rebuild. Cargo's registry and Git caches are kept in the home volume.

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
