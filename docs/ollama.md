# Ollama image and models

This optional setup runs the official Ollama image as a separate CPU-only server. It does not connect Claude or Codex to Ollama. It requires a working rootless Docker engine; see the [Linux setup](installation.md) or [Windows WSL2 setup](../windows.md). No host ports, project directories, agent authentication volumes, or Docker socket are mounted. The server can download models over the network. GPU access needs a separate configuration and security review.

From the repository root, build and start the image, then download a model and run it:

```bash
scripts/ollama-safe build
scripts/ollama-safe start
scripts/ollama-safe pull llama3.2
scripts/ollama-safe list
scripts/ollama-safe run llama3.2
```

If you installed the script as `claude-ollama` using the [Linux installation guide](installation.md), use `claude-ollama build docker/ollama` from the repository root, then use `claude-ollama` for the remaining commands.

The model name is an example; choose a model that fits your memory and disk space. Model downloads can be large. The container has an 8 GiB memory limit, so larger models may fail. The first pull can take time, and the server may need a moment after `start` before it accepts commands; retry if it is still starting. See the [Ollama model library](https://ollama.com/library) for models and licensing.

To stop the server, run `scripts/ollama-safe stop`. Docker removes the stopped container, but the `ollama-safe-models` named volume persists, including downloaded model data. The volume is shared by every use of this server. Nothing deletes it automatically. The image uses an upstream mutable `latest` tag, so rebuilds can change. This setup has not yet been built or tested against a live Docker engine.

The API is not published to the host or other containers; interact using the script. Providing agent access would require an explicit network design and security review. See [Ollama's Docker documentation](https://docs.ollama.com/docker).
