# Windows 11 setup with WSL2

Run the Linux Bash launchers inside Debian or Ubuntu on WSL2, not directly in PowerShell. Review the Dockerfiles and launchers before building or launching.

## 1. Install WSL2

In administrator PowerShell, run:

```powershell
wsl --install -d Debian
wsl --list --verbose
```

Restart if prompted, open Debian, and create a Linux user. Confirm the distribution shows version 2; if necessary, run `wsl --set-version Debian 2`. See [Microsoft's WSL installation guide](https://learn.microsoft.com/windows/wsl/install).

## 2. Configure Docker

In the WSL terminal, follow Docker's [rootless Engine setup](https://docs.docker.com/engine/security/rootless/) and prerequisites for the distribution. Check:

```bash
docker version
docker info --format '{{json .SecurityOptions}}'
```

For a launcher requiring rootless Docker, the options must include `name=rootless`. Docker Desktop's [WSL integration](https://docs.docker.com/desktop/features/wsl/) is a different setup and does not automatically satisfy that check. Do not bypass it; a different Windows launcher requires separate security review.

## 3. Build and launch inside WSL

Keep the repository and projects in the WSL Linux filesystem where practical. For example, `~/Desktop/Projects` in WSL is a Linux directory, not the Windows Desktop. Use the projects root configured in the actual launcher and select a project subdirectory within it.

Follow the [Linux guide](docs/installation.md) inside WSL to review the configuration, build images using the tags the launchers expect, install scripts and start a session. Bash aliases belong in WSL's shell configuration, not the PowerShell profile. Persistent login depends on the launcher's named-volume configuration; see [authentication](authentication.md).

Linux containers in WSL build and test Linux applications. They do not by themselves produce or test a native Windows executable or Windows WebView2 behavior. Avoid mounting the Windows user profile, drive root, or Docker socket to work around missing tools.
