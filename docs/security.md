# Security notes

This repository contains **configuration examples**, not a guarantee of safe containment.

## Intended controls

- Rootless Docker, checked at launcher startup.
- A single project directory bind-mounted into each running container.
- No host Docker socket mounted into an AI coding agent's container.
- Dropped Linux capabilities and `no-new-privileges`.
- Read-only image filesystem with intentional writable mounts and temporary filesystems.
- Memory and process limits.
- Optional VM mode runs QEMU inside the same container. It adds a per-project disk volume at `/vm` and higher limits. `/dev/kvm` is passed only with a second opt-in (`AGENT_SAFE_KVM=1`) and exposes the host kernel's KVM interface to the agent. Agents never get the Docker socket or libvirt.

## Trust boundaries to check

- Source code, dependency install scripts and build tools can execute inside the sandbox.
- A mounted project directory is readable and often writable by the agent.
- Internet-enabled agents can transmit content from mounted files to their service provider.
- Host networking and access to loopback services are separate risks from filesystem mounts.
- Sharing one persistent authentication volume across projects means credentials and settings in that volume are accessible to each of those containers.
- A separate Linux user and separate rootless Docker daemon can improve host-side isolation, but require separate configuration and testing.

Never commit API keys, tokens, private keys, production `.env` files, Docker volumes or authentication stores. Review launchers for machine-specific paths and network permissions before sharing this repository publicly.
