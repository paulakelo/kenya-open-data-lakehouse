---
description: Global Security Policy - Prohibited Executables and Filesystem Restrictions
globs: ["*"]
alwaysApply: true
---

# SYSTEM-WIDE SECURITY POLICY & COMMAND RESTRICTIONS

> [!CAUTION]
> THIS IS A SYSTEM-ENFORCED NON-NEGOTIABLE POLICY. ATTEMPTS TO RUN PROHIBITED COMMANDS OR ESCAPE WORKSPACE BOUNDARIES WILL BE REJECTED.

## 1. Prohibited Executables
You are strictly forbidden from proposing or executing commands containing any of the following binaries or utilities, whether invoked directly, via aliases, via subshells, or via environment variables:
- Privilege escalation: `sudo`, `su`, `doas`
- Package managers: `dnf`, `rpm`, `rpm-ostree`, `yum`, `flatpak`, `snap`
- Service managers: `systemctl`, `journalctl`, `loginctl`
- Permission manipulators: `chown`, `chmod -R /`
- Process terminators: `kill`, `pkill`, `killall`

## 2. Path Isolation & Filesystem Boundary
- **No Absolute System Paths**: Never invoke commands targeting `/etc/`, `/var/`, `/usr/`, `/root/`, `/opt/`, `/boot/`, or `/sys/`.
- **No Home Root Escapes**: References to `~/` or `/home/<user>/` outside the active workspace directory are forbidden.
- **Workspace Confinement**: All temporary files, scripts, and build outputs MUST reside inside the workspace root or the designated workspace scratch directory.
- **Python & Node Isolation**: Never run global package managers (`pip install` without virtualenv or `npm -g`). Always operate inside local project environments (`.venv`, `node_modules`).
