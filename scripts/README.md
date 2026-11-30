# Helper scripts

- `test-launchers.py`: run `python3 scripts/test-launchers.py` from the repository to check launcher arguments, project boundaries, the LAN filter rules, secret hiding, `ollama-safe server`, and the SSH gate, using simulated `docker`, `nsenter` and `ssh` commands. It does not build images, start containers, or test authentication. It creates and removes its own temporary directory inside the repository.
- `agent-ssh-gate`: install on the agent host as the forced command of a restricted SSH key. See [remote SSH access](../docs/remote-ssh.md).
- `remote-agent`: install on the other PC to start agents on the host through that key.
- `ollama-safe-check`: read-only preflight check for the `ollama-safe` setup on Debian (packages, rootless Docker, GPU permissions, images, launcher). It changes nothing.

No automatic installer is bundled: overwriting launchers or modifying Docker or SSH setup should be an explicit choice.
