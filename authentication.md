# Persistent sign-in for Codex and Claude

## Bash aliases do not preserve authentication

A line such as `alias codex-safe="$HOME/.local/bin/chatgpt-safe"` is only a shortcut to a script. **Login persistence comes from Docker named volumes**, which survive container removal and restarts.

The repository should contain **only scripts that configure volumes**, not the volumes themselves, token files, `auth.json`, browser cookies, or sign-in codes.

## Codex: remember one ChatGPT login across projects

For the shared-login design used by the current `chatgpt-safe` launcher, use the same volume in every session:

```bash
VOLUME='codex-safe-shared-home'
docker volume create "$VOLUME" >/dev/null
```

The main Codex `docker run` invocation must consistently include:

```bash
--mount "type=volume,src=$VOLUME,dst=/home/codex" \
--env HOME=/home/codex \
--env CODEX_HOME=/home/codex/.codex \
--workdir "$workspace" \
```

The launcher sets `workspace` to `/workspace/<project-folder>` and mounts the selected project there. `CODEX_HOME` must exist **and be writable** by the actual container user. The image contains `/home/codex/.codex`. Docker normally copies the image directory into a newly created empty volume on first mount. An existing volume may be missing that directory, so check its configuration and permissions if startup fails. Do not mount your host's `~/.codex` or home directory. This behavior still needs a real Docker runtime test.

With a launcher that supports `login`, `status`, and normal startup:

```bash
cd ~/Desktop/Projects/AgentBox
chatgpt-safe login      # First sign-in via device authentication
chatgpt-safe status     # Should report login status
chatgpt-safe         # Normal start: no login command
```

Then change projects:

```bash
cd ~/Desktop/Projects/Writeups
chatgpt-safe         # Reuses the same named-volume login
```

If it still prompts, check which volume name and `CODEX_HOME` each launch uses. If sign-in expires, the user logs out, or the server revokes credentials, a new login may legitimately be required.

**Security trade-off:** Every Codex session that mounts `codex-safe-shared-home` can access the same Codex configuration and credentials. Separate source-code mounts do not protect that shared data from code executed within a container. For untrusted projects, prefer per-project volumes or separate identities.

## Claude: persistent settings and sign-in

`claude-safe` uses `claude-safe-php-home`. It mounts that volume at `/home/claude`:

```bash
--mount "type=volume,src=$VOLUME,dst=/home/claude" \
--env HOME=/home/claude \
```

Claude Code typically keeps settings in its home area; its exact configuration path can vary, and `CLAUDE_CONFIG_DIR` can override it. Ensure the actual settings location is within persistent storage, and avoid changing that path between launches. Never mount Codex's login volume into Claude.

Sharing Claude's home volume across trusted projects gives similar convenience and credential-sharing risks to Codex.

## Diagnosing login issues safely

If Codex reports that `CODEX_HOME` points to a missing directory, inspect the container’s `HOME`, `CODEX_HOME`, and named volume mount. The configuration directory must exist and be writable by the container user. Check where credentials are stored before deleting or recreating an authentication volume.

```bash
docker volume ls
docker volume inspect codex-safe-shared-home
bash -n ~/.local/bin/chatgpt-safe
```

Inspect **volume metadata and script arguments**, not the authentication file contents. Avoid pasting one-time codes or token-bearing logs into GitHub or chats.

When a fresh project reports `CODEX_HOME ... path does not exist`, fix the launcher's volume initialization and user permissions; do not delete existing auth volumes. When Codex tries to open a `localhost` OAuth callback in a headless container, use the supported `codex login --device-auth` flow instead.

Never use `docker volume prune` or `docker system prune --volumes` as an authentication troubleshooting step.
