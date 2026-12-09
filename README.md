<div align="center">

  <br/>

  <img src="docs/assets/logo.png" alt="Hermes Agent for Android Logo" width="96" height="96" style="border-radius: 22px; margin-bottom: 12px;" />

  <h1 align="center">Hermes Agent for Android</h1>

  <p><font color="#7d8590">Standalone <b>Nous Research Hermes Agent (<code>v1.0.0</code> — The Olympus Release)</b> autonomous AI agent, Gateway &amp; native <b>ARM64 Android</b> APK — created and engineered by <a href="https://github.com/Yhoanes"><b>Yhoanes</b></a> (zero PRoot, zero Termux, zero Electron, zero root, zero Gradle).</font></p>

  <p>
    <code>v1.0.0-r1</code> &nbsp;&bull;&nbsp;
    <code>Android 9.0+ (API 28+)</code> &nbsp;&bull;&nbsp;
    <code>Direct Kernel execve() ARM64</code> &nbsp;&bull;&nbsp;
    <code>Isolated glibc 2.44 + CPython 3.14.9</code> &nbsp;&bull;&nbsp;
    <code>118 ARM64 Wheels + uv 0.13.5</code> &nbsp;&bull;&nbsp;
    <code>Native Rust Zstd Bootstrap (~3.3s)</code> &nbsp;&bull;&nbsp;
    <code>ARM64 MCP Hub + Live OTA</code>
  </p>

  <!-- arm64-suite-badges -->
  <p align="center">
    <a href="https://yhoanes.github.io/hermes-android/"><img src="https://img.shields.io/badge/Website-yhoanes.github.io-5e9eff?style=flat-square&amp;labelColor=0d1117" alt="Official Website" /></a>
    <a href="https://github.com/Yhoanes/hermes-android/releases/latest"><img src="https://img.shields.io/github/v/release/Yhoanes/hermes-android?label=APK%20Release&amp;color=34d399&amp;labelColor=0d1117&amp;style=flat-square" alt="Latest APK Release" /></a>
    <a href="https://discord.gg/BuMGkGCtBv"><img src="https://img.shields.io/badge/Discord-ARM64%20%26%20AI%20Lab-5865F2?style=flat-square&amp;logo=discord&amp;logoColor=white&amp;labelColor=0d1117" alt="Discord Community" /></a>
    <a href="https://yhoanes.github.io/#support"><img src="https://img.shields.io/badge/Sponsor-USDT%20%C2%B7%20Binance-4c8dff?style=flat-square&amp;logo=tether&amp;logoColor=white&amp;labelColor=0d1117" alt="Sponsor Project" /></a>
  </p>

  <br/>

  <img src="docs/assets/home_workspace.jpg" alt="Hermes Agent for Android — Full-Width Autonomous Agent Workspace on Android" width="60%" />

</div>

<br/>

---

## Architectural Overview

**Hermes Agent for Android (`v1.0.0-r1`)** brings the complete open-source [**Nous Research Hermes Agent `v1.0.0` (The Olympus Release)**](https://github.com/NousResearch/hermes-agent) — including its redesigned **Portal** &amp; switchable Classic **Browser-Hosted Desktop Webapp** (`React 19` + `Vite 8` + `Tailwind 4` + `Shiki` + `CodeMirror` + `Xterm 6`), remote/cloud agent access, persistent subagents, and full **`GatewayRunner`** backend (`/api/ws` session authority, `/api/host-terminal` PTY, built-in Cron scheduler &amp; Cron Inbox, Multi-Bot orchestration, and 20+ Messaging Platform Adapters) — directly to Android phones and tablets as a self-contained **ARM64** native APK (`com.hm.ide`).

Instead of slow `proot-distro` containers, virtualized Linux VMs, or remote cloud relays, **Hermes Agent for Android** runs natively on mobile ARM64 silicon via direct Linux kernel `execve()`: combining a zero-dependency **Native Rust + Zstandard JNI bootstrap engine (`libhm_bootstrap.so`)**, an isolated **`glibc 2.44` + `CPython 3.14.9`** runtime (`PT_INTERP` patched via LIEF + `$ORIGIN/../lib` RPATH + `uvloop` + **118 prebuilt `aarch64` cp314 binary wheels** + static ARM64 **`uv 0.13.5`**), hardware-backed **Android Keystore AES-256-GCM** vault protection, and a full **10-byte parity Android Bionic Linux userspace** (`/data/user/0/com.hm.ide/files/usr`) powered by **`hm-box`**.

> [!IMPORTANT]
> **10-Byte Native Prefix Parity (`com.hm.ide` == `com.termux`):** By engineering an exact 10-ASCII-byte Android package identifier (`com.hm.ide` for production releases, `com.hm.dev` for side-by-side dev builds) and targeting `API 28` (`untrusted_app_27` W^X policy), the embedded Bionic userspace preserves binary path-length parity with standard Bionic packages — enabling native execution of `bash`, `git`, `openssh`, `ripgrep`, `curl`, `sqlite3`, `clang`, `rust`, `nodejs`, `ffmpeg`, and `ghidra` directly from app storage at physical UFS speeds with **zero `PRoot` overhead**, while keeping **`python.elf`** strictly isolated on its own `glibc 2.44` loader.

```mermaid
flowchart LR
    UI["Android WebView<br/>Official Hermes Desktop Webapp (React 19)"]
    HOST["Java 17 Host (com.hm.ide)<br/>Keystore Vault + SAF + OAuth + OTA"]
    RUST["Rust JNI Engine (libhm_bootstrap.so)<br/>mmap ZIP_STORED + Zstd + ELF Fixup"]
    CORE["Isolated glibc 2.44 + Python 3.14.9 (127.0.0.1:45237)<br/>GatewayRunner + 118 ARM64 Wheels + uv 0.13.5"]
    USR["Bionic Linux Userspace (usr/)<br/>hm-box, pkg, bash, rg, git, rish"]
    MCP["Live GitHub ARM64 Hub<br/>Craft Anything + Ghidra, Video, Game, ADB, GitHub"]

    RUST -->|"~3.3s Cold Extract"| CORE
    RUST -->|"31-Byte Prefix Rewrite (~0.4s)"| USR
    UI <-->|"43-Char Session Token + /api/ws + PTY"| CORE
    UI <-->|"256-Bit Token @JavascriptInterface"| HOST
    HOST -->|"Keystore HERMES_VAULT_SECRET"| CORE
    CORE -->|"Direct Kernel execve() + PTY"| USR
    CORE <-->|"stdio / HTTP MCP + ~/.hermes/config.yaml"| MCP
    HOST -->|"Live catalog.json Sync + SHA-256"| MCP
```

---

## Core Engineering Pillars

| Subsystem | Technical Implementation |
| :--- | :--- |
| **Full Official Hermes Desktop Webapp + `GatewayRunner`** | Runs the authentic Nous Research browser-hosted Desktop Webapp (`apps/desktop/dist-webapp`) backed by Hermes' real `GatewayRunner` on `127.0.0.1:45237` (~79 MB steady-state RSS after `malloc_trim`) — complete with `/api/ws` streaming, interactive PTY host terminal, **Bots**, **Layouts** (`Simple` / `Advanced`, `Default` / `Basic` / `Focus` / `Terminal deck` / `Quad`), **Scheduled jobs (Cron)**, **Messaging** (Telegram, Discord, Slack, WhatsApp, Matrix, Signal, Webhooks, A2A, Email, SMS), **Skills**, **Artifacts**, and **Nous Portal** 1-click OAuth. |
| **Dual Runtime Isolation (`glibc 2.44` + `Bionic`)** | `python.elf` (CPython `3.14.9`) and **118 compiled ARM64 wheels** (`uvloop`, `cryptography`, `pydantic-core`, `Pillow` + `libz.so.1`, `lxml`, `tiktoken`, `fastapi`, `uvicorn`, `mcp`, `ddgs`, `edge-tts`, `tzdata`) run cleanly under an isolated `glibc 2.44` dynamic linker (`runtime/lib/ld-linux-aarch64.so.1`), while `patches/sitecustomize.py` automatically strips glibc `LD_PRELOAD`, remaps `/bin/sh` &amp; `/bin/bash` to Bionic `$SHELL`, and provides SELinux-safe `os.link` fallback and bundled CA roots. |
| **Native Rust + Zstandard Bootstrap (`libhm_bootstrap.so`)** | Memory-maps (`mmap` + `MADV_SEQUENTIAL`) `ZIP_STORED` `.tar.zst` archives directly from the APK, verifies SHA-256 in memory, streams Zstandard decompression, and performs in-place 31-byte ELF &amp; shebang prefix fixups in **~3.3 seconds** (`hermes-core.tar.zst`) + **~0.4 seconds** (`bootstrap.tar.zst`) on first launch (`< 1 ms` fast-path on subsequent boots). |
| **First-Party Native Android UI Integrations** | Compiled directly into the official React UI with Hermes' own design tokens (zero floating overlays): **ARM64 Hub** lives natively inside **Capabilities &rarr; ARM64 Hub**, **Android OTA Updates** live inside **Settings &rarr; About &rarr; Updates**, and **Pure Black Mode (OLED)** lives inside **Settings &rarr; Appearance**. |
| **Zero-Exposure Loopback Security &amp; Keystore Vault** | Each launch mints a cryptographic 43-character URL-safe Base64 session token (`0600` in `~/.hermes/webapp/session-token`). `GatewayDashboardMount` withholds the token from arbitrary HTTP clients; only our in-process `LocalAssetServer` injects it into the private Android WebView's `sessionStorage`. Persistent master secrets are hardware-sealed via Android Keystore **AES-256-GCM** (`SecretStore.java`). |
| **Live GitHub-Synced ARM64 Hub &amp; Bionic `hm-box`** | Syncs directly against [`Yhoanes/antigravity-android-plugins/main/catalog.json`](https://github.com/Yhoanes/antigravity-android-plugins) (with offline bundled fallback and SHA-256 verification), automatically pushing installed MCP servers into `~/.hermes/config.yaml` via `/api/android/mcp/sync` and hot-reloading `reload.mcp`. Includes pure-Bionic Rust **`hm-box`** (`pkg`, `hm-daemon`, `hm-fix-paths`, `hm-notify`), `rg`, `bash`, `git`, `rish` (ADB Bridge / Shizuku), SAF folder picker, Chrome Custom Tabs OAuth (`hermes://oauth-success`), and zero-config native Android **`SpeechRecognizer` STT + `edge-tts`** hands-free voice calls. |

---

## Visual Walkthrough

### 1. One-Click Nous Portal Onboarding &amp; On-Device Autonomous Execution
Authenticate in one click via Chrome Custom Tabs with **Nous Portal** (or BYOK providers: OpenRouter, Anthropic, OpenAI, local models) and execute real on-device shell, Python 3.14, and native ARM64 MCP reverse-engineering workflows:

<p align="center">
  <img src="docs/assets/onboarding_nous_portal.jpg" alt="Hermes Agent for Android — One-Click Nous Portal Onboarding" width="32%" />
  <img src="docs/assets/agent_android_self_check.jpg" alt="Hermes Agent for Android — Live On-Device ARM64 Sandbox Self-Check" width="32%" />
  <img src="docs/assets/agent_craft_anything_audit.jpg" alt="Hermes Agent for Android — Craft Anything + Ghidra Native ARM64 Audit" width="32%" />
</p>

---

### 2. Multi-Bot Orchestration, Custom Avatars &amp; Pro Desktop Layouts
Create named autonomous **Bots** with isolated memory, skills, and inter-agent messaging, and switch effortlessly between **Simple** and **Advanced** grid layouts (`Default`, `Basic`, `Focus`, `Terminal deck`, `Quad`):

<p align="center">
  <img src="docs/assets/bots_mode.jpg" alt="Hermes Agent for Android — Autonomous Bots Mode" width="32%" />
  <img src="docs/assets/new_bot_modal.jpg" alt="Hermes Agent for Android — New Bot Creation &amp; Avatar Builder" width="32%" />
  <img src="docs/assets/layouts_switcher.jpg" alt="Hermes Agent for Android — Advanced Multi-Pane Layout Switcher" width="32%" />
</p>

---

### 3. Built-In Messaging Gateway (20+ Platforms) &amp; Native ARM64 Hub
Connect **Telegram** (with QR Quick Setup), **Discord**, **Slack**, **WhatsApp**, **Signal**, **Matrix**, **Email**, **SMS (Twilio)**, **Webhooks**, and **A2A** directly from your Android device, and install **1-Tap Native ARM64 MCP Plugins** inside **Capabilities &rarr; ARM64 Hub**:

<p align="center">
  <img src="docs/assets/messaging_gateway.jpg" alt="Hermes Agent for Android — 20+ Messaging Platform Adapters" width="58%" />
</p>

| Native ARM64 Plugin (`Capabilities -> ARM64 Hub`) | Version | Capabilities on Android |
| :--- | :---: | :--- |
| **AGY Video Studio 3D (Rust)** | `v3.0.2` | 18 native Rust MCP tools + **Blender 5.0.0 Headless** (`Cycles` + `OpenImageDenoise`), `blender-3d-director` skill, 48 kHz Rust music/SFX DSP, `h264_mediacodec` 60 FPS GPU encode, CapCut &amp; Shizuku. |
| **PeakCut Pro: Live &amp; AI Clipper** | `v1.0.0` | 12 native Rust MCP tools for hot live-stream clipping (YouTube, Twitch &amp; Kick while live) &amp; `9:16` Shorts with `auto_face` speaker tracking, Split-Screen, karaoke captions &amp; offline `sherpa-onnx`. |
| **Remotion Studio Android** | `v1.0.1` | 10 native Rust MCP tools + ported **Remotion `4.0.544`** engine (`musl` Rust compositor + Headless Chromium + `h264_mediacodec` GPU) to program and render 60 FPS React/TypeScript videos. |
| **Craft Anything + Ghidra** | `v0.5.0` | **335 native Rust MCP tools** (`<50 MB` RAM) for ELF/PE/Mach-O, APK/DEX, `.NET`/NativeAOT, WASM, ESP32/UF2, Godot `.pck`, Unity IL2CPP &amp; GameCube/Wii `.dol` + on-demand ARM64 **Ghidra 12.1.4**. |
| **CLI-Anything Studio &amp; Hub** | `v1.0.0` | 10 native Rust MCP tools + `cli-hub v0.4.1` to browse/install **103+ agent-native CLIs** in `<3s`, run Capability Matrices, and scaffold/validate PEP 420 harnesses (`52/52` checks). |
| **ARTEX Security Suite (3 Plugins)** | `v1.0.0` | **`artex-audit`** (Dual-Graph SQLite WAL + `127.0.0.1:8787` console), **`artex-recon`** (JS bundle/SPA RBAC/Shadow API recon), and **`artex-defense`** (Sigma, Suricata, MITRE ATT&amp;CK v16 &amp; host triage). |
| **Game Studio 2D/3D** | `v2.0.0` | 16 native Rust MCP tools + ARM64 `GDExtension` (`C++`/`Rust`) compiler + 100% local offline signed `.apk` builder and 120–144 FPS Vulkan profiler for **Godot 4.7**. |
| **Unity Studio Android** | `v1.0.0` | 13 native Rust MCP tools + ported **Unity CLI `v1.0.0`** for Unity 6.3 LTS URP 2D/3D scaffolding, deterministic `.meta`/YAML auditing, `$0` GameCI builds, and live `rish` debugging. |
| **AGY ADB Bridge** | `v1.0.1` | Standalone native Rust wireless ADB 6-digit pairing (`127.0.0.1:5555` offline TCP mode — **no external Shizuku app required**), zero-polling mDNS discovery, and 2s Shizuku fallback. |
| **GitHub MCP** | `v2.1.1` | 91 native ARM64 GitHub tools (repositories, PRs, code reviews, Issues, Actions CI/CD logs, security alerts) + native Bionic OAuth setup. |
| **Chrome DevTools MCP** | `v1.10.4` | Headless native ARM64 Chromium automation via Chrome DevTools Protocol (DOM snapshots, network inspection, screenshots, and performance auditing). |

---

## System Requirements

| Component | Minimum | Recommended |
| :--- | :--- | :--- |
| **OS Version** | Android 9.0 Pie (`API 28`) | Android 12 – 16+ |
| **CPU Architecture** | `arm64-v8a` (`aarch64`) | Snapdragon 870 / 8 Gen 1+ / Tensor G2+ / Dimensity 9000+ |
| **Memory (RAM)** | `4 GB` | `6 GB – 16 GB` (recommended when running Ghidra 12.1.4, Blender, or Chromium MCP) |
| **Free Storage** | `1.2 GB` (`170 MB` APK + extracted Python 3.14 &amp; Bionic runtime) | `4 GB+` (for extra `pkg` toolchains, `uv` virtualenvs, and ARM64 plugins) |
| **Root Access** | **Not Required** | Optional **AGY ADB Bridge** plugin (or **Shizuku**) for `uid=2000(shell)` |

---

## Installation &amp; Building From Source

### Option A — Install Official Signed Production Release APK (OTA-Enabled)
1. Download `HermesAgent-v1.0.0-r1.apk` from [**GitHub Releases**](https://github.com/Yhoanes/hermes-android/releases/latest).
2. Install on your Android phone or tablet (future releases update seamlessly in-place via **Settings &rarr; About &rarr; Updates**):
   ```bash
   # Via ADB from PC:
   adb install -r HermesAgent-v1.0.0-r1.apk

   # Or on-device via AGY ADB Bridge / Shizuku:
   rish -c "pm install -r /sdcard/Download/HermesAgent-v1.0.0-r1.apk"
   ```

> [!NOTE]
> **Production Signing Certificate Fingerprint (RSA-4096, APK Signature Schemes v1 + v2 + v3):**
> - **Package ID:** `com.hm.ide`
> - **Subject DN:** `CN=Hermes Agent for Android, OU=ARM64 Production Release, O=Yhoanes, C=US`
> - **SHA-256:** `6B:CB:57:29:A2:A9:BD:13:92:39:34:5A:75:F9:30:61:B3:FF:3D:75:3D:31:F7:EE:C7:4E:84:20:B1:FC:26:80`

### Option B — Gradle-Free Deterministic Build Pipeline
**Hermes Agent for Android** builds end-to-end **without Gradle or Android Studio** — on Windows, Linux (`aarch64`/`x86_64`), or directly on Android using JDK 21 (`javac`), `aapt`, `d8` (`r8.jar`), `zipalign`, `apksigner`, Rust + Android NDK, Python (`lief`, `zstandard`, `pillow`), and `uv`:

```powershell
# 1. Fetch verified CPython 3.14.9 ARM64, static uv 0.13.5, and 118 ARM64 cp314 wheels
python scripts/fetch_assets.py

# 2. Apply native Android UI components (patches/webapp/) & compile Hermes Desktop Webapp
python scripts/build_webapp.py

# 3. Cross-compile Rust JNI extractor (libhm_bootstrap.so) & hm-box multicall toolkit
python scripts/build_rust.py

# 4. Patch python.elf PT_INTERP via LIEF, bundle libz.so.1, and pack core/hermes-core.tar.zst
python scripts/build_hermes_core.py

# 5. Compile Java 17 -> DEX, package ZIP_STORED archives, zipalign & sign with RSA-4096 keystore
python scripts/build_apk.py

# Optional side-by-side dev build (com.hm.dev, port 45238):
python scripts/build_apk.py --dev
```

Linux / Android hosts can also invoke `bash build.sh` (or `bash build.sh --dev`) using the modular `build/phases/` pipeline.

---

## Frequently Asked Questions

**Does Hermes Agent for Android require Root, Termux, or PRoot?**  
No. It executes **100% natively in Android userspace** inside its own standalone sandbox (`com.hm.ide`) with zero Termux dependency and zero `PRoot` syscall overhead.

**How do OTA updates work?**  
Official releases published on [GitHub Releases](https://github.com/Yhoanes/hermes-android/releases) are signed with the dedicated Hermes Agent Android production **RSA-4096** certificate. Hermes checks for updates automatically in the background (or manually via **Settings &rarr; About &rarr; Updates**), verifies SHA-256 and certificate continuity, and installs in-place without losing your accounts, sessions, installed ARM64 plugins, or workspaces.

**How do I install Native ARM64 MCP Plugins?**  
Open **Capabilities &rarr; ARM64 Hub** in the left sidebar. The catalog syncs live with [`Yhoanes/antigravity-android-plugins/main/catalog.json`](https://github.com/Yhoanes/antigravity-android-plugins). Tap **Install** on any plugin — Hermes verifies the archive's SHA-256, extracts native ARM64 binaries, writes its MCP entry into `~/.hermes/config.yaml`, and hot-reloads MCP tools automatically.

**Where is Pure Black Mode (OLED)?**  
Open **Settings &rarr; Appearance** and toggle **Pure Black (OLED)** right below the theme selector to switch all dark surfaces and Android system bars to true `#000000`.

---

## Repository Structure

```text
hermes-android/
├── app/src/main/           # Hardened Java 17 Android Host (com.hm.ide), Keystore Vault, SAF, OAuth & OTA
├── build.sh                # Deterministic Gradle-free Linux/Android APK build orchestrator
├── build/                  # Modular build phases (00-dev .. 09b-verify) & BuildConfig generator
├── config/                 # Centralized app identity (app.env), paths & tool declarations
├── core/                   # Native wrappers (hermes-host, hermes, python3, uv, rish), certs, skills & seeds
├── dist/                   # Output directory for aligned & v1/v2/v3-signed APKs (gitignored)
├── docs/                   # Architecture specification (ARCHITECTURE.md) & audited UI screenshots (docs/assets/)
├── env/                    # Bionic Linux bootstrap.tar.zst, Rust hm-box source/binary, overlay & pkg
├── patches/                # Android Python shims (sitecustomize.py), Gateway server & React UI components
├── scripts/                # Cross-platform asset fetcher, Webapp builder, LIEF packer & RSA-4096 APK signer
├── tools/                  # android.jar, r8.jar, and Rust JNI engine (tools/rust-bootstrap)
└── web/                    # Native platform bridge (__hm_android_boot.js) & offline ARM64 fallback catalog
```

---

## License, Copyright &amp; Attribution Terms

**Copyright &copy; 2026 [Yhoanes](https://github.com/Yhoanes)** — Created and engineered by **Yhoanes**. All rights reserved over the standalone Android host architecture, hardware Android Keystore vault integration, native Rust `libhm_bootstrap.so` Zstandard bootstrap engine, `hm-box` multicall runtime, isolated `glibc 2.44` + `CPython 3.14` Android integration, capability-hardened WebView &amp; OAuth bridge, native React ARM64 Hub / OTA / OLED UI integrations, build pipeline, documentation, visual assets, and compiled APK distributions.

Built upon upstream open-source **Hermes Agent** ([`NousResearch/hermes-agent`](https://github.com/NousResearch/hermes-agent), MIT License). Pursuant to **Section 4 of the Apache License, Version 2.0**, **Hermes Agent for Android** is licensed under the **Non-Commercial &amp; Mandatory Attribution License (`BY-NC`)** (see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE)):

* **Mandatory Attribution (`BY`):** Any copy, fork, redistribution, modified version, derivative work, or binary/APK distribution **must** retain the [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE) files intact, prominently credit **Yhoanes** as the original creator and author of **Hermes Agent for Android**, and include a visible link to [https://github.com/Yhoanes/hermes-android](https://github.com/Yhoanes/hermes-android).
* **Strict Non-Commercial Use Only (`NC`):** Selling, monetizing, charging any fee/subscription/paywall, commercial hardware/software bundling, or commercial distribution of this software, modified versions, or its compiled APK binaries is **strictly prohibited** without prior written authorization from **Yhoanes**.

<div align="center">
  <p><font color="#7d8590">Copyright &copy; 2026 <a href="https://github.com/Yhoanes">Yhoanes</a> &nbsp;&bull;&nbsp; <a href="LICENSE">Non-Commercial &amp; Mandatory Attribution License (BY-NC)</a></font></p>
</div>
