# Troubleshooting

## Check launcher syntax

```bash
bash -n ~/.local/bin/chatgpt-safe
bash -n ~/.local/bin/claude-safe
```

## Check installed images

```bash
docker image ls
```

## Missing Codex home directory

If you see `CODEX_HOME points to ... but that path does not exist`, inspect the launcher's `HOME`, `CODEX_HOME` and named volume mount. The configuration directory must exist and be writable by the container user. Avoid deleting or recreating authentication volumes before understanding where credentials are stored.

## Project blocked

The launcher is designed to run only from a directory inside `~/Desktop/Projects/`. Linux filenames are case-sensitive; check with `ls ~/Desktop/Projects/`.

## Permission denied when running the launcher

```bash
ls -l ~/.local/bin/chatgpt-safe
chmod 700 ~/.local/bin/chatgpt-safe
```

## Storage review

```bash
docker system df -v
docker volume ls
```

Do not use broad volume cleanup commands without checking whether the volumes hold authentication or other persistent data.
