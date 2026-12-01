# Helper scripts

- `test-launchers-with-mock-docker.py`: run `python3 scripts/test-launchers-with-mock-docker.py` from the repository to check launcher arguments, project boundaries, the LAN filter rules, secret hiding and `ollama-safe server`, using simulated `docker` and `nsenter` commands. It does not build images, start containers, or test authentication. It creates and removes its own temporary directory inside the repository.
- `ollama-safe-check`: read-only preflight check for the `ollama-safe` setup on Debian (packages, rootless Docker, GPU permissions, images, launcher). It changes nothing.

No automatic installer is bundled: overwriting launchers or modifying Docker setup should be an explicit choice.
