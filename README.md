# Dev Sandbox Configs

A collection of reproducible **rootless Docker** development environments and launcher scripts for AI coding agents on Debian, Ubuntu, Linux Mint, and Windows through WSL2, including Claude Code and OpenAI Codex.

The repository includes Dockerfiles for Codex, Claude PHP/Laravel, and Claude Rust/Tauri, plus rootless Docker launchers. Review them before use. No credentials or Docker volumes are included.

The PHP image includes PHP, Composer, Node.js 22 and common database extensions. The desktop image includes Rust, Node.js 22 and Linux Tauri build dependencies. The launchers share one script (`launchers/agent-safe`); the name it is installed under selects the image. The Codex image includes Node.js, Git and ripgrep. Package versions and upstream image tags can change on rebuild; review updates before rebuilding.

The launchers use `~/Desktop/Projects` by default; set `PROJECTS_ROOT` to another existing projects directory if needed. Run them from a subdirectory of that root. Each launcher uses a persistent home volume shared by projects using that launcher, so those projects' containers can access the same credentials. Network access is enabled. These controls do not eliminate container escape or data exposure risks.

## Before committing or uploading to GitHub

1. Review every file for secrets, personal tokens, internal service addresses and other private data.
2. **Do not add** Docker volumes, `.env` files, Codex/Claude authentication files, SSH keys, private project data or session logs.
3. Inspect staged files with `git diff --cached` before committing.
4. Keep the GitHub repository private initially, until you've completed a security review.
5. Don't assume these launchers provide a complete security boundary; assess network access, user namespaces, mounts and writable credential storage as part of your threat model.

See [Linux installation](docs/installation.md), [Windows WSL2 setup](docs/windows.md), [authentication](docs/authentication.md), [security](docs/security.md) and [troubleshooting](docs/troubleshooting.md).

For an optional local model server, see the [Ollama image and model guide](docs/ollama.md).
