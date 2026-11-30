# Security notes

This repository contains **configuration examples**, not a guarantee of safe containment.

## Intended controls

- Rootless Docker, checked at launcher startup.
- A single project directory bind-mounted into each running container.
- No host Docker socket mounted into an AI coding agent's container.
- Dropped Linux capabilities and `no-new-privileges`.
- Read-only image filesystem with intentional writable mounts and temporary filesystems.
- Memory and process limits; swap capped at the memory limit.
- A dedicated `agent-safe` Docker network (no traffic between containers). On every launch, iptables rules inside rootless Docker's network namespace reject traffic from it to private (RFC 1918), CGNAT/Tailscale, link-local (including cloud metadata), loopback, benchmark, reserved and multicast ranges, and to Docker's own namespace. The launch refuses to start if the rules cannot be applied or the network has IPv6 enabled.
- Common secret files in the project (`.env*` except examples, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.jks`, `*.kdbx`, SSH private keys, `auth.json`, `credentials.json`, `.netrc`, `.pgpass`, Terraform state and variables) are covered by `/dev/null`. Folders listed in `.agent-safe-hide` get an empty read-only tmpfs. `node_modules`, `vendor`, `.git` and `target` are not scanned. `AGENT_SAFE_SHOW` (set by you, not the project) exposes listed paths for one launch. A project file can only add hides, never remove them, because the agent can write to the project.
- `ollama-safe` agents run OpenCode (open source) and are only on the internal `agent-ollama` network. They reach the model server directly. Their only other way out is the `agent-proxy` allowlist proxy (unprivileged tinyproxy, read-only, no ports, LAN-filtered), which forwards only to the listed package registries and Git hosts. OpenCode's own services, model catalogs and AI vendors are refused whatever its settings say. Its policy (updates and sharing off, web tools and access outside `/workspace` denied) is in the system config inside the read-only image, which project files cannot override. A Git hook refuses commits containing hidden (emptied) secret files. GitHub on the allowlist is a possible upload channel; the agent has no credentials for your accounts. No OpenAI or Anthropic software is in that image. The `ollama-server` container is the only one with GPU devices. It publishes no ports and is also offline, except while `ollama-safe server pull` temporarily connects it to the LAN-filtered `agent-safe` network. During that window an agent could ask the server to download other models; it cannot upload anything without an Ollama account key. GPU drivers are kernel attack surface: code that compromises Ollama could attack them, but Ollama runs no project code.
- Remote use goes through a restricted SSH key whose forced command (`agent-ssh-gate`) allows only agent launchers in named projects and model-server management, with forwarding disabled. It cannot unhide files or enable KVM.
- Optional VM mode runs QEMU inside the same container. It adds a per-project disk volume at `/vm` and higher limits. `/dev/kvm` is passed only with a second opt-in (`AGENT_SAFE_KVM=1`) and exposes the host kernel's KVM interface to the agent. Agents never get the Docker socket or libvirt.

## Trust boundaries to check

- Source code, dependency install scripts and build tools can execute inside the sandbox.
- A mounted project directory is readable and often writable by the agent.
- Internet-enabled agents can transmit content from mounted files to their service provider or any other internet host. The LAN filter does not limit which internet hosts are reachable.
- Secret hiding is pattern-based. Secrets in other files, Git history, or files the agent creates are not hidden. Prefer keeping production secrets out of development projects entirely.
- Host networking and access to loopback services are separate risks from filesystem mounts.
- Sharing one persistent authentication volume across projects means credentials and settings in that volume are accessible to each of those containers.
- A separate Linux user and separate rootless Docker daemon can improve host-side isolation, but require separate configuration and testing.

Never commit API keys, tokens, private keys, production `.env` files, Docker volumes or authentication stores. Review launchers for machine-specific paths and network permissions before sharing this repository publicly.
