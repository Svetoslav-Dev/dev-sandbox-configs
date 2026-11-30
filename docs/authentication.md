# Persistent sign-in for Codex and Claude

## Bash aliases do not preserve authentication

A line such as `alias chatgpt-safe="$HOME/.local/bin/chatgpt-safe"` is only a shortcut to a script. **Login persistence comes from Docker named volumes**, which survive container removal and restarts.

The repository should contain **only scripts that configure volumes**, not the volumes themselves, token files, `auth.json`, browser cookies, or sign-in codes.

## Codex: remember one ChatGPT login across projects

For the shared-login design used by the current `chatgpt-safe` launcher, use the same volume in every session:

```bash
VOLUME='chatgpt-safe-shared-home'
docker volume create "$VOLUME" >/dev/null
```

The main Codex `docker run` invocation must consistently include:

```bash
--mount "type=volume,src=$VOLUME,dst=/home/codex" \
--env HOME=/home/codex \
--env CODEX_HOME=/home/codex/.codex \
--workdir /workspace \
```

It must also mount only the selected project to `/workspace`. `CODEX_HOME` must exist **and be writable** by the actual container user. The image contains `/home/codex/.codex`; Docker normally copies the image directory into a newly created empty volume on first mount. An existing volume may not contain that directory, so check its configuration and permissions if startup fails. Do not mount your host's `~/.codex` or home directory. This behavior still needs a real Docker runtime test.

With a launcher that supports `login`, `status`, and normal startup:

```bash
cd ~/Desktop/Projects/project-a
chatgpt-safe login      # First sign-in via device authentication
chatgpt-safe status     # Should report login status
chatgpt-safe         # Normal start: no login command
```

Then change projects:

```bash
cd ~/Desktop/Projects/project-b
chatgpt-safe         # Reuses the same named-volume login
```

**Upgrading from the older `codex-safe-*` names:** the image is now `chatgpt-safe-dev` and the home volume `chatgpt-safe-shared-home`. Docker cannot rename volumes, so the first launch creates an empty volume and you sign in once with `chatgpt-safe login`. The old `codex-safe-shared-home` volume is left untouched; remove it yourself with `docker volume rm codex-safe-shared-home` only once the new login works and you no longer need it.

If it still prompts, check which volume name and `CODEX_HOME` each launch uses. If sign-in expires, the user logs out, or the server revokes credentials, a new login may legitimately be required.

**Security trade-off:** Every Codex session that mounts `chatgpt-safe-shared-home` can access the same Codex configuration and credentials. Separate source-code mounts do not protect that shared data from code executed within a container. For untrusted projects, prefer per-project volumes or separate identities.

## Claude: persistent settings and sign-in

The PHP and desktop launchers respectively use `claude-safe-php-home` and `claude-safe-desktop-home`, mounted at `/home/claude`:

```bash
--mount "type=volume,src=$VOLUME,dst=/home/claude" \
--env HOME=/home/claude \
```

Claude Code typically keeps settings in its home area; its exact configuration path can vary, and `CLAUDE_CONFIG_DIR` can override it. Ensure the actual settings location is within persistent storage, and avoid changing that path between launches. Never mount Codex's login volume into Claude.

If Claude's launchers use different volume names, they will not automatically share authentication. Sharing Claude's home volume across trusted projects gives similar convenience and credential-sharing risks to Codex.

## Diagnosing login issues safely

```bash
docker volume ls
docker volume inspect chatgpt-safe-shared-home
bash -n ~/.local/bin/chatgpt-safe
```

Inspect **volume metadata and script arguments**, not the authentication file contents. Avoid pasting one-time codes or token-bearing logs into GitHub or chats.

When a fresh project reports `CODEX_HOME ... path does not exist`, fix the launcher's volume initialization and user permissions; do not delete existing auth volumes. When Codex tries to open a `localhost` OAuth callback in a headless container, use the supported `codex login --device-auth` flow instead.

Never use `docker volume prune` or `docker system prune --volumes` as an authentication troubleshooting step.
