# Local model server for ollama-safe. Models are downloaded into a persistent
# Docker volume, not into the image.
#   AMD GPU (ROCm, default):  docker build -t ollama-safe-server docker/ollama
#   No AMD GPU (CPU only):    docker build --build-arg OLLAMA_TAG=latest -t ollama-safe-server docker/ollama
# Pin a release for repeatable builds, e.g. --build-arg OLLAMA_TAG=<version>-rocm.
ARG OLLAMA_TAG=rocm
FROM ollama/ollama:${OLLAMA_TAG}
