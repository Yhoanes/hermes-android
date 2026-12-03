#!/usr/bin/env python3
"""Hermes Agent for Android — Production Gateway + Browser-Hosted Desktop Webapp Server.

Boots Hermes Agent's real `GatewayRunner` on Android ARM64 (`127.0.0.1:<port>`) serving:
  - The official browser-hosted Hermes Desktop Webapp (`apps/desktop/dist-webapp`)
  - Full `/api/ws` JSON-RPC session authority (Chat, streaming, approvals, subagents, multi-profile)
  - Full `/api/host-terminal` PTY shell (Bionic bash)
  - Built-in Cron Scheduler + Messaging Gateway Adapters (Telegram, Discord, Slack, WhatsApp, SMS, Webhooks)
  - Android parity endpoints (`/api/android/health`, `/api/android/temp-attachment`, `/api/android/mcp/sync`)
"""
import argparse
import asyncio
import hmac
import logging
import os
import re
import secrets
import signal
import sys
import tempfile
import time
import uuid
from pathlib import Path

# Ensure bundled src & site-packages are at the front of sys.path
_APP_DIR = Path(__file__).resolve().parent
for _p in (str(_APP_DIR / "android-shims"), str(_APP_DIR / "src"), str(_APP_DIR / "site-packages")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Activate Android TLS trust store early
try:
    from agent.ssl_verify import install_truststore
    install_truststore()
except Exception:
    pass

_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")
logger = logging.getLogger("hermes_android_server")


def _ensure_hermes_config_and_token(hermes_home: Path, host: str, port: int, token: str) -> str:
    """Guarantee ~/.hermes/config.yaml enables Webapp on host:port and sync webapp/session-token."""
    hermes_home.mkdir(parents=True, exist_ok=True)
    webapp_dir = hermes_home / "webapp"
    webapp_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        os.chmod(webapp_dir, 0o700)
    except OSError:
        pass

    # Write per-boot 43-char session token with 0600 so GatewayDashboardMount reads Java's exact token
    if not _TOKEN_RE.match(token or ""):
        token = secrets.token_urlsafe(32)
    token_path = webapp_dir / "session-token"
    tmp_tok = webapp_dir / f".session-token.{os.getpid()}.tmp"
    fd = os.open(tmp_tok, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(token + "\n")
    os.replace(tmp_tok, token_path)
    try:
        os.chmod(token_path, 0o600)
    except OSError:
        pass

    # Ensure config.yaml has webapp enabled on exact loopback port & local terminal backend
    cfg_path = hermes_home / "config.yaml"
    try:
        from ruamel.yaml import YAML
        yaml = YAML()
        yaml.preserve_quotes = True
        doc = yaml.load(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() and cfg_path.stat().st_size > 0 else {}
        if not isinstance(doc, dict):
            doc = {}
        webapp = doc.get("webapp")
        if not isinstance(webapp, dict):
            webapp = {}
            doc["webapp"] = webapp
        changed = False
        if webapp.get("enabled") is not True:
            webapp["enabled"] = True
            changed = True
        if webapp.get("host") != host:
            webapp["host"] = host
            changed = True
        if webapp.get("port") != port:
            webapp["port"] = port
            changed = True
        term = doc.get("terminal")
        if not isinstance(term, dict):
            term = {}
            doc["terminal"] = term
            changed = True
        if not term.get("backend"):
            term["backend"] = "local"
            changed = True
        if changed or not cfg_path.is_file():
            tmp_cfg = hermes_home / f".config.yaml.{os.getpid()}.tmp"
            with tmp_cfg.open("w", encoding="utf-8") as out:
                yaml.dump(doc, out)
            os.replace(tmp_cfg, cfg_path)
            try:
                os.chmod(cfg_path, 0o600)
            except OSError:
                pass
    except Exception as exc:
        logger.warning("config.yaml sync warning: %s", exc)
        if not cfg_path.is_file():
            cfg_path.write_text(
                f"terminal:\n  backend: local\nwebapp:\n  enabled: true\n  host: {host}\n  port: {port}\n",
                encoding="utf-8",
            )
    return token


def _install_android_routes(web_mod) -> None:
    """Register capability-protected /api/android/* routes BEFORE the SPA catch-all route."""
    from fastapi import APIRouter, HTTPException, Request
    from fastapi.responses import JSONResponse

    app = web_mod.app
    if getattr(app.state, "_hm_android_routes_installed", False):
        return
    app.state._hm_android_routes_installed = True

    def _verify_token(request: Request) -> None:
        expected = getattr(web_mod, "_SESSION_TOKEN", "") or os.environ.get("HERMES_DASHBOARD_SESSION_TOKEN", "")
        if not expected:
            return
        presented = (
            request.headers.get("x-hermes-session-token")
            or request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        )
        if not presented or not hmac.compare_digest(presented.encode("utf-8"), expected.encode("utf-8")):
            logger.warning(
                "android route auth mismatch on %s: presented_len=%d expected_len=%d",
                request.url.path,
                len(presented or ""),
                len(expected),
            )
            raise HTTPException(status_code=401, detail="Unauthorized")

    android_router = APIRouter()

    @android_router.get("/api/android/health")
    async def android_health(request: Request):
        _verify_token(request)
        return JSONResponse(
            {
                "ok": True,
                "android": True,
                "surface": getattr(app.state, "ui_surface", "webapp"),
                "version": os.environ.get("HERMES_APP_VERSION", "2026.9.24"),
            },
            headers={"Cache-Control": "no-store"},
        )

    @android_router.get("/api/android/voice-status")
    async def android_voice_status(request: Request):
        _verify_token(request)
        provider = "none"
        language = None
        try:
            from speech.transcription import transcriber as tt
            stt_cfg = tt._load_stt_config()
            provider = tt._get_provider(stt_cfg)
            if isinstance(stt_cfg, dict):
                raw_lang = stt_cfg.get("language")
                if not raw_lang and isinstance(stt_cfg.get("local"), dict):
                    raw_lang = stt_cfg["local"].get("language")
                if isinstance(raw_lang, str) and raw_lang.strip():
                    language = raw_lang.strip()
        except Exception as exc:
            logger.debug("android_voice_status probe fallback: %s", exc)
        return JSONResponse(
            {
                "ok": True,
                "stt_provider": provider,
                "has_backend_stt": bool(provider and provider != "none"),
                "language": language,
            },
            headers={"Cache-Control": "no-store"},
        )

    @android_router.post("/api/android/temp-attachment")
    async def android_temp_attachment(request: Request):
        _verify_token(request)
        try:
            body = await request.json()
        except Exception:
            body = {}
        text = body.get("text") if isinstance(body, dict) and isinstance(body.get("text"), str) else ""
        raw_name = body.get("filename") if isinstance(body, dict) and isinstance(body.get("filename"), str) else ""
        base_name = os.path.basename(raw_name.strip()) if raw_name.strip() else f"pasted-{uuid.uuid4().hex[:8]}.txt"
        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", base_name) or "attachment.txt"
        hermes_home = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))
        attach_dir = hermes_home / "tmp-attachments"
        attach_dir.mkdir(parents=True, exist_ok=True)
        local_path = attach_dir / f"{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}-{safe_name}"
        raw_bytes = text.encode("utf-8")
        fd = os.open(local_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(raw_bytes)
        return JSONResponse({
            "filename": safe_name,
            "localPath": str(local_path),
            "mimeType": "text/plain",
            "sizeBytes": len(raw_bytes),
        })

    @android_router.post("/api/android/mcp/sync")
    async def android_mcp_sync(request: Request):
        _verify_token(request)
        try:
            body = await request.json()
        except Exception:
            body = {}
        servers = body.get("mcpServers") if isinstance(body, dict) else {}
        if not isinstance(servers, dict):
            servers = {}
        hermes_home = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))
        cfg_path = hermes_home / "config.yaml"
        try:
            from ruamel.yaml import YAML
            yaml = YAML()
            yaml.preserve_quotes = True
            doc = yaml.load(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() and cfg_path.stat().st_size > 0 else {}
            if not isinstance(doc, dict):
                doc = {}
            existing = doc.get("mcp_servers")
            if not isinstance(existing, dict):
                existing = {}
                doc["mcp_servers"] = existing
            # Remove previously android-marketplace managed entries, preserve user custom ones
            for k in list(existing.keys()):
                v = existing.get(k)
                if isinstance(v, dict) and v.get("_android_marketplace") is True:
                    del existing[k]
            for raw_name, spec in servers.items():
                if not isinstance(spec, dict):
                    continue
                entry = {"_android_marketplace": True}
                if spec.get("command"):
                    entry["command"] = str(spec["command"])
                    if isinstance(spec.get("args"), list):
                        entry["args"] = [str(a) for a in spec["args"]]
                    if isinstance(spec.get("env"), dict) and spec["env"]:
                        entry["env"] = {str(ek): str(ev) for ek, ev in spec["env"].items()}
                elif spec.get("url"):
                    entry["url"] = str(spec["url"])
                else:
                    continue
                existing[str(raw_name)] = entry
            tmp_cfg = hermes_home / f".config.yaml.{os.getpid()}.tmp"
            with tmp_cfg.open("w", encoding="utf-8") as out:
                yaml.dump(doc, out)
            os.replace(tmp_cfg, cfg_path)
            return JSONResponse({"ok": True, "synced": len(servers)})
        except Exception as exc:
            logger.exception("android_mcp_sync failed")
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=500)

    # Insert Android routes at the very front of app.router.routes so no catch-all can ever shadow them
    before = len(app.router.routes)
    app.include_router(android_router)
    added = app.router.routes[before:]
    del app.router.routes[before:]
    for offset, route in enumerate(added):
        app.router.routes.insert(offset, route)


async def _run_android_gateway(host: str, port: int, token: str) -> int:
    os.environ["HERMES_DASHBOARD_SESSION_TOKEN"] = token
    os.environ.setdefault("AI_AGENT", "hermes-agent")
    os.environ.setdefault("HERMES_AGENT", "true")

    # Pre-import web_server & install /api/android/* routes before GatewayDashboardMount serves requests
    import hermes_cli.web_server as web_mod
    web_mod._SESSION_TOKEN = token
    _install_android_routes(web_mod)

    # Hook start_gateway_api to sync Android's exact per-boot session token and emit readiness signal
    import gateway.run_api as run_api
    orig_start_api = run_api.start_gateway_api

    async def _wrapped_start_gateway_api(*args, **kwargs):
        handle = await orig_start_api(*args, **kwargs)
        _install_android_routes(web_mod)
        pre_tok = getattr(web_mod, "_SESSION_TOKEN", "")
        matched = bool(pre_tok and hmac.compare_digest(pre_tok.encode("utf-8"), token.encode("utf-8")))
        if not matched:
            logger.warning(
                "Syncing web_mod._SESSION_TOKEN to Android per-boot token (pre_len=%d -> len=%d)",
                len(pre_tok or ""),
                len(token),
            )
            web_mod._SESSION_TOKEN = token
        logger.info(
            "Android gateway mounted: surface=%s web_dist=%s bound=%s:%s token_len=%d token_matched=%s",
            getattr(web_mod.app.state, "ui_surface", None),
            getattr(web_mod.app.state, "web_dist", None),
            getattr(web_mod.app.state, "bound_host", None),
            getattr(web_mod.app.state, "bound_port", None),
            len(token),
            matched,
        )
        if os.environ.get("HERMES_ANDROID_LAUNCH_SIGNAL") == "1":
            print(f"hermes web: http://{host}:{port}/", flush=True)
        return handle

    run_api.start_gateway_api = _wrapped_start_gateway_api

    from gateway.run import start_gateway
    ok = await start_gateway(replace=True, verbosity=0, force=True, idle_exit=False)
    return 0 if ok else 1


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stdout,
    )
    parser = argparse.ArgumentParser(description="Hermes Agent for Android Gateway + Webapp Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=45237)
    args, _unknown = parser.parse_known_args()

    hermes_home = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))
    token = os.environ.get("HERMES_DASHBOARD_SESSION_TOKEN", "").strip()
    token = _ensure_hermes_config_and_token(hermes_home, args.host, args.port, token)

    # Prefer uvloop if loadable on ARM64 glibc 2.44, cleanly fall back to stdlib asyncio
    loop_factory = None
    try:
        import uvloop
        loop_factory = uvloop.new_event_loop
        logger.info("Using uvloop event loop on Android ARM64 glibc 2.44")
    except Exception:
        logger.info("Using stdlib asyncio event loop")

    try:
        if loop_factory is not None:
            return asyncio.run(_run_android_gateway(args.host, args.port, token), loop_factory=loop_factory)
        return asyncio.run(_run_android_gateway(args.host, args.port, token))
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    rc = main()
    os._exit(rc)
