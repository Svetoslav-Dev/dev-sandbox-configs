# Running agents from another PC over SSH

Another computer (the **client**) can ask this machine (the **agent host**) to run `ollama-safe`, `claude-safe` or `chatgpt-safe` in one of its projects. The recommended setup gives the client a **restricted SSH key**: that key can only start agent launchers and manage the model server. It gets no shell, no file access outside the agents, and no port, agent or X11 forwarding, so it cannot tunnel into your LAN.

```
 client PC                               agent host (this machine)
 ─────────                               ─────────────────────────────────────────────────
 remote-agent host ollama-safe myapp ──► sshd ── restricted key ──► agent-ssh-gate
   (key: ~/.ssh/agent-host)                │      restrict,pty,         │ checks: agent name,
                                           │      command=...           │ project name, options
                                           │                            ▼
                                           │               cd ~/Desktop/Projects/myapp
                                           │               ollama-safe … (sandboxed as usual)
                                           ✗ shell, scp/sftp, -L/-R/-D forwarding, ssh-agent
```

Changing `sshd`, `authorized_keys`, or installing packages on the host changes OS or account configuration. Review the commands and run them yourself.

## 1. On the client: create a dedicated key

```bash
ssh-keygen -t ed25519 -f ~/.ssh/agent-host -C "agent client"
cat ~/.ssh/agent-host.pub        # copy this line to the host
```

Add a host entry to `~/.ssh/config` on the client:

```
Host agent-host
    HostName 192.168.1.50          # the agent host's LAN address or DNS name
    User youruser
    IdentityFile ~/.ssh/agent-host
    IdentitiesOnly yes
```

Install the client script: `install -m 755 scripts/remote-agent ~/.local/bin/remote-agent`.

## 2. On the agent host: install the gate and authorize the key

```bash
install -m 700 scripts/agent-ssh-gate "$HOME/.local/bin/agent-ssh-gate"
```

Add **one line** to `~/.ssh/authorized_keys`, using the full path and the public key from step 1:

```
restrict,pty,command="/home/youruser/.local/bin/agent-ssh-gate" ssh-ed25519 AAAA…  agent client
```

`restrict` turns off every kind of forwarding. `pty` allows an interactive terminal. `command=` means this key always runs the gate, whatever command the client asks for.

The gate needs `python3` (to split arguments safely) and, for `--tmux`, `tmux` on the host. It reads `PROJECTS_ROOT` and `AGENT_SAFE_BIN` from its own defaults (`~/Desktop/Projects`, `~/.local/bin`); edit them at the top of the installed copy if yours differ.

**Rootless Docker without a desktop login:** the rootless `dockerd` runs as a systemd user service. It stops when your last session ends unless lingering is enabled, which you set once with `loginctl enable-linger youruser`. The model server keeps running only while `dockerd` does.

**Recommended `sshd` hardening** in `/etc/ssh/sshd_config`: `PasswordAuthentication no`, `PermitRootLogin no`. If the client is always on your LAN, also limit SSH to it with a firewall rule. Do not expose SSH to the internet for this without further review.

## 3. Use it from the client

```bash
remote-agent agent-host projects                                     # list project folders
remote-agent agent-host ollama-safe server start                     # start the GPU model server
remote-agent agent-host ollama-safe server status
remote-agent agent-host ollama-safe myapp                            # interactive session
remote-agent agent-host --tmux ollama-safe myapp                     # keeps running if you disconnect;
                                                                     # the same command reattaches
remote-agent agent-host ollama-safe myapp exec "fix the failing tests"   # one-shot task
remote-agent agent-host --model=qwen3-coder:30b ollama-safe myapp
remote-agent agent-host --vm claude-safe myos                        # VM mode
remote-agent agent-host claude-safe myapp -p "summarise the TODOs"   # Claude, non-interactive
```

Allowed options are `--tmux`, `--vm` and `--model=NAME`. `ollama-safe` stays offline over SSH too. The gate refuses anything else: other commands, project names with `/` or `..`, unknown agents, `AGENT_SAFE_SHOW`, and `AGENT_SAFE_KVM`. Settings that weaken protections, such as showing hidden files or passing `/dev/kvm`, must be set by you on the host itself. `claude-safe` and `chatgpt-safe` use the logins already stored on the host. Sign in to them locally first, because `chatgpt-safe login` is not allowed through the gate.

The gate logs each request to `~/.local/state/agent-safe/ssh.log` on the host: time, client address, agent, project and number of arguments. Prompts are not logged.

## What a stolen client key could do

Anyone holding the client's private key could start agents in your projects on the host and let them change those projects, and could start or stop the model server. They could not get a shell, read other files, reach your LAN through SSH, or change launcher protections. Protect the key with a passphrase. To revoke it, delete its line from `authorized_keys`.

## Without the gate (full SSH access)

If the client already has normal SSH access, use a login shell so `~/.local/bin` and Docker's settings are loaded:

```bash
ssh -t agent-host 'bash -lc "cd ~/Desktop/Projects/myapp && ollama-safe"'
```

This works, but that key can then do anything your user can.

## Not tested yet

The gate and client were checked against simulated `ssh` and launchers only. A real SSH session, `tmux` reattach, GPU access without a desktop login, and lingering have not been tested.
