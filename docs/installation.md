# Linux setup: Debian, Ubuntu and Linux Mint

The Bash workflow is similar across these distributions. Install Docker Engine following its instructions for [Debian](https://docs.docker.com/engine/install/debian/) or [Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Mint is Ubuntu-derived: check its Ubuntu base release and Docker support before selecting packages. Follow the [rootless mode guide](https://docs.docker.com/engine/security/rootless/) for your distribution and user.

The repository includes Dockerfiles and launchers. Review them before building or launching, and do not put credentials or private project data in this repository.

## Verify Docker

In a terminal, check that your ordinary user can reach the intended rootless engine:

```bash
docker version
docker info --format '{{json .SecurityOptions}}'
```

Launchers requiring rootless Docker expect `name=rootless` in the security options. If Docker cannot connect, consult Docker's rootless documentation; do not bypass the launcher check.

## Review and build images

Review the Dockerfiles and launchers first, including image tags, allowed project paths, mounts, working directory, authentication volumes, and security limits. From the repository root, build only images whose Dockerfiles exist:

```bash
docker build --target claude -t claude-safe-php:2 docker/dev
docker build --target codex -t codex-safe-dev docker/dev
docker image ls
```

Use the image tags shown above because the launchers select images by tag. For WC3 Matchup Guide, add `--build-arg NODE_VERSION=20` to either coding-image build command to match the project’s declared Node version. Review base images and build steps, and keep credentials out of build contexts.

## Install and launch

From the repository root, install the launchers you plan to use:

```bash
mkdir -p "$HOME/.local/bin"
install -m 700 launchers/chatgpt-safe "$HOME/.local/bin/chatgpt-safe"
install -m 700 launchers/claude-safe "$HOME/.local/bin/claude-safe"
install -m 700 scripts/ollama-safe "$HOME/.local/bin/claude-ollama"
```

Installing a launcher overwrites any existing file of the same name. Preserve any local customizations first.

Add these lines to `~/.bashrc` for interactive Bash:

```bash
export PATH="$HOME/.local/bin:$PATH"
alias claude-safe="$HOME/.local/bin/claude-safe"
alias claude-ollama="$HOME/.local/bin/claude-ollama"
alias codex-safe="$HOME/.local/bin/chatgpt-safe"
```

Reload and verify the aliases:

```bash
source ~/.bashrc
type -a claude-safe claude-ollama codex-safe
```

A persistent login needs a writable, consistently mounted named volume; an alias does not save login. A shared authentication volume lets containers for all projects using it read those credentials. Separate volumes offer more separation and require separate sign-ins. Sessions can expire. See [authentication](../authentication.md), [security](security.md), and [troubleshooting](#troubleshooting).

For Windows, see the [WSL2 guide](../windows.md).

The launchers default to `~/Desktop/Projects`; create a project subdirectory there, or set `PROJECTS_ROOT` to an existing projects directory. For example:

```bash
mkdir -p "$HOME/Desktop/Projects/example"
cd "$HOME/Desktop/Projects/example"
codex-safe login
codex-safe status
codex-safe
```

Run `claude-safe` for PHP/Laravel, JavaScript, Python, or Rust/Tauri projects from the selected project directory, and follow Claude's sign-in prompts. The coding launchers mount that directory at `/workspace/<project-folder>` and start there. For example, a launch from `~/Desktop/Projects/example` starts in `/workspace/example`.

`claude-safe` shares its home volume across projects. The coding containers run as root inside the rootless Docker engine, which maps that user to the launching host user for workspace access. Build and run the images using the verified rootless engine. The containers have internet access, and mutable upstream tags and package versions can change on rebuild.

For the standalone Ollama server, run the following from the repository root after installation. The model is an example.

```bash
claude-ollama build docker/ollama
claude-ollama start
claude-ollama pull llama3.2
claude-ollama run llama3.2
claude-ollama stop
```

The `claude-ollama` alias runs Ollama's own model CLI in a separate rootless Docker container. Claude Code keeps its existing sign-in and uses its usual backend. See the [Ollama guide](ollama.md).

## Verify your setup

1. From the repository root, run `python3 scripts/test-launchers.py`. This checks launcher arguments using a Docker mock; it does not start a container.
2. Confirm `docker info --format '{{json .SecurityOptions}}'` includes `name=rootless`. Build both coding images using the commands in the installation guide. Record failures without sharing credentials or private data.
3. After installing the launchers, create an empty test project under the configured projects root, for example `mkdir -p "$HOME/Desktop/Projects/sandbox-test"`, and enter it. Run each launcher in turn and verify that it starts and sees the empty project. Exit each session normally. Check that the same launcher refuses to start from the projects root itself or a directory outside it.
4. While each test container is running, use `docker ps` and inspect its configuration locally to confirm the selected image, `/workspace/<project-folder>` working directory and matching project bind mount, expected named home volume, read-only root filesystem, capability drop, security options, and resource limits. Keep inspect output private because it may expose host paths or environment values. Confirm the project can be read and modified as intended.
5. For Codex, run `chatgpt-safe login`, follow the device-code instructions, and then run `chatgpt-safe status`. Exit and reopen a session to check persistence. For Claude, follow its sign-in prompts, exit, and reopen the same launcher. Check another disposable project only if you want to verify shared login; each launcher shares its home volume across projects. Do not share codes, credentials, session logs, or volume contents.

The Tauri toolchain targets Linux. Do not delete or prune volumes as part of these checks. If anything fails, record the command and a sanitized error, then investigate without weakening the launcher restrictions.

## Troubleshooting

- **Project blocked.** Run from a subdirectory of `PROJECTS_ROOT` (default `~/Desktop/Projects`). Check the directory name and capitalization.
- **Permission denied.** Check the installed launcher with `ls -l ~/.local/bin/chatgpt-safe` and restore executable permissions with `chmod 700 ~/.local/bin/chatgpt-safe`. Use the corresponding filename for Claude.
- **Launcher or image problem.** Use `bash -n` with the installed launcher path to check syntax and `docker image ls` to check the built image tag.
- **Storage usage.** Run `docker system df -v` and `docker volume ls`. Check whether volumes contain authentication or other persistent data before removing them.
- **Missing Codex home.** See [Diagnosing login issues](../authentication.md#diagnosing-login-issues-safely).
