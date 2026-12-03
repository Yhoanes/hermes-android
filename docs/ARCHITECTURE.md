# Architecture Specification: Hermes Agent for Android (`com.hm.ide`)

1. **Layer 1 — Android Java 8 Host, Keystore Vault & Native Rust Bootstrap (`app/src/main/` + `tools/rust-bootstrap/`):**
   - `targetSdkVersion 28` (`minSdkVersion 28`) permits direct kernel `execve()` of `runtime/bin/python.elf`, `runtime/bin/uv.elf`, and Bionic userspace binaries (`usr/bin/*`) without Android 10+ `W^X` SELinux blocks.
   - `SecretStore` seals a persistent 32-byte master key inside hardware-backed **Android Keystore AES-256-GCM** and injects it exclusively in memory via `HERMES_VAULT_SECRET`, replacing desktop Linux D-Bus / `libsecret` natively with zero plaintext secrets on disk.
   - `libhm_bootstrap.so` (zero-dependency Rust JNI engine + `libzstd.so`) `mmap`s `ZIP_STORED` `.tar.zst` archives directly out of the installed APK, verifies SHA-256 in memory, extracts `hermes-core.tar.zst` and `bootstrap.tar.zst` in ~2–3s with symlink-safe `O_NOFOLLOW`/unlink guards, and rewrites 31-byte ELF prefixes in place.
   - `CoreServerService` + `CoreProcessSupervisor` supervise `hermes-host` (`GatewayRunner` + `GatewayDashboardMount`), verify `/api/android/health` using the per-boot 43-char URL-safe `X-Hermes-Session-Token`, pre-fetch root HTML, and wake `MainActivity`.

2. **Layer 2 — Capability-Hardened WebView & Browser-Hosted Hermes Desktop (`web/` + `com.hm.ide.ui.webview`):**
   - `LocalAssetServer` injects the per-boot Webapp session credential directly into our private WebView's `sessionStorage` (`hermes.webapp.session.v1:[origin,""]`) — never leaking it over HTTP — alongside a frozen `window.Android` facade, 256-bit `bridgeAuthToken`, `window.__HM_HOST_THEME__`, and `/__hm_android_boot.js`.
   - Serves Nous Research's official compiled **Browser-Hosted Hermes Desktop Webapp** (`apps/desktop/dist-webapp`, React 19 + Tailwind 4 + `@assistant-ui/react` + `@nous-research/ui` + Shiki + CodeMirror + Xterm 6) plus `/fonts/` and `/fonts-terminal/`, passing `/api/*`, `/api/ws`, and `/api/host-terminal` WebSockets directly to loopback (`127.0.0.1:45237`).
   - `__hm_android_boot.js` enhances `window.hermesDesktop` with native Chrome Custom Tabs (`openExternal` / PKCE OAuth `hermes://oauth-success`), native Android notifications, SAF folder picking, Pure Black OLED mode, visual viewport keyboard adaptation (`--hm-vvh`), live GitHub Releases OTA updates, and the 1-Tap Android ARM64 MCP Plugins Marketplace.

3. **Layer 3 — Direct-Execve CPython 3.14.9 + Isolated `glibc 2.44` (`core/hermes-core.tar.zst`):**
   - `bin/python.elf` (`cpython-3.14.9+20261021-aarch64-unknown-linux-gnu`) carries `PT_INTERP=/data/data/com.hm.ide/files/runtime/lib/ld-linux-aarch64.so.1` and `DT_RPATH=$ORIGIN/../lib` alongside isolated `glibc 2.44`, `libstdc++.so.6`, `libz.so.1`, `liblse_compat.so`, and static musl `uv 0.13.5` (`bin/uv.elf`).
   - Bundles 118 prebuilt `manylinux_*_aarch64` cp314 wheels (`fastapi`, `uvicorn`, `uvloop`, `httptools`, `watchfiles`, `pydantic-core`, `cryptography`, `openai`, `anthropic`, `mcp`, `httpx`, `Pillow`, `pillow-heif`, `lxml`, `ruamel.yaml.clib`, `psutil`, `ptyprocess`, `python-telegram-bot`, `slack-bolt`, `google-api-python-client`, `ddgs`, `exa-py`, `firecrawl-py`, `edge-tts`, `tzdata`, etc.) running natively with zero PRoot.
   - `android-shims/sitecustomize.py` provides Android SELinux `os.link` -> `shutil.copy2` fallback, `/bin/sh` & `/bin/bash` -> `$SHELL` remapping, glibc/Bionic `LD_PRELOAD` isolation, and CA bundle wiring.
   - `hermes-android-server.py` runs Hermes' full `GatewayRunner` (Webapp UI, `/api/ws` session authority, `/api/host-terminal` Bionic bash PTY, built-in Cron Scheduler, Messaging Platform Adapters, and `/api/android/{health,temp-attachment,mcp/sync}`).

4. **Layer 4 — 10-Byte Parity Bionic Userspace & Live GitHub Android ARM64 Marketplace (`env/` + `~/.hermes/`):**
   - `len("com.hm.ide") == len("com.termux") == 10` enables zero-PRoot native execution of `bash`, `git`, `rg`, `hm-box` (Rust multicall `pkg`, `hm-daemon`, `hm-fix-paths`, `hm-notify`), `clang`, `rust`, `nodejs`, `openjdk-21`, and `rish` (`agy-adb-bridge` / Shizuku).
   - 1-Tap Android ARM64 MCP Marketplace syncs compiled ARM64 Rust MCP servers into `~/.hermes/config.yaml` (`mcp_servers:`), `~/.agents/mcp.json`, and `~/.hermes/skills/`.
