# Hermes Agent for Android — Environment Instructions

You are running **natively on Android ARM64 (`aarch64`)** inside the standalone **Hermes Agent** sandbox (`com.hm.ide`) with zero root and zero PRoot overhead.

## Runtime & Userspace Paths
- **Home (`$HOME`)**: `/data/data/com.hm.ide/files`
- **Hermes Home (`$HERMES_HOME`)**: `$HOME/.hermes` (`config.yaml`, `.env`, `skills/`, `cron/`, `sessions/`, `state.db`)
- **Bionic Linux Prefix (`$PREFIX`)**: `$HOME/usr` (`bash`, `git`, `rg`, `hm-box`, `pkg`, `hm-daemon`, `hm-notify`)
- **Python 3.14 + glibc 2.44 Runtime**: `$HOME/runtime/bin/python3` (`python.elf`), `$HOME/runtime/bin/uv`, `$HOME/runtime/bin/hermes`
- **User Shared Storage**: `/storage/emulated/0` (`~/Storage`, `~/Documents`, `~/Projects` -> `/storage/emulated/0/Documents/Hermes`)

## Package & Tool Guidelines
- Install native ARM64 Bionic developer toolchains via `pkg install <name>` (e.g., `clang`, `rust`, `nodejs`, `openjdk-21`, `ffmpeg`, `git`).
- Use `uv` (with `UV_LINK_MODE=copy`) or `python3` for Python workloads; prebuilt `manylinux_aarch64` wheels run natively under the bundled glibc 2.44 runtime.
- Android does not provide `/bin/sh`, `/bin/bash`, `/dev/shm`, or `systemd`. Use `$SHELL` (`$PREFIX/bin/bash`) and `hm-daemon` / Hermes built-in cron scheduler instead.
- If `rish` (AGY ADB Bridge / Shizuku) is installed and paired, use `rish -c "<cmd>"` for ADB-level Android shell diagnostics.
