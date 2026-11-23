# Helper scripts

Run `python3 scripts/test-launchers.py` from the repository to check launcher arguments and project boundaries using a simulated Docker command. This does not build images, start containers, or test authentication. The test creates and removes its own temporary directory inside the repository.

No automatic installer is bundled: overwriting launchers or modifying Docker setup should be an explicit choice.
