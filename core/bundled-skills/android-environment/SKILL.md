---
name: android-environment
description: Native Android ARM64 package management (pkg), Shizuku elevated ADB shell (rish), shared storage paths, notifications (hm-notify), and background daemon (hm-daemon) inside Hermes Agent for Android.
---

# Android ARM64 Environment Guide (Hermes Agent for Android)

1. **Paths:** `$HOME` is `/data/user/0/com.hm.ide/files`, `$HERMES_HOME` is `$HOME/.hermes`, `$PREFIX` is `$HOME/usr`, and shared storage is `/storage/emulated/0` (`~/Storage`, `~/Documents`, `~/Projects`).
2. **Packages (`pkg`):** Run `pkg update` then `pkg install git python clang rust nodejs ffmpeg` (never pass `-y`), followed by `hm-fix-paths`.
3. **Python & `uv`:** Isolated CPython 3.14 (`python3`) and static ARM64 `uv` (`UV_LINK_MODE=copy`) are pre-installed in `$HOME/runtime/bin`.
4. **URLs & Notifications:** Open links in Chrome Custom Tabs via `xdg-open "<url>"` and send Android notifications via `hm-notify post -t "Title" -m "Message"`.
5. **Background Tasks:** Use `hm-daemon start --name <id> -- <cmd>` to supervise long-running local servers or workers, and `hm-daemon status` / `hm-daemon logs <id>` to inspect them.
6. **Elevated Shell (`rish`):** When Shizuku or Wireless ADB bridge is paired, invoke `rish -c "<cmd>"` for `uid=2000` shell access.
