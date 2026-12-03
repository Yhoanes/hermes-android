#!/usr/bin/env python3
"""Fetch SHA-256-verified upstream artifacts & resolve ARM64 Linux cp314 wheels for Hermes Android."""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import tomllib
import urllib.request

PROJECT = pathlib.Path(__file__).resolve().parent.parent
IDE_ROOT = PROJECT.parent
HERMES_SRC = pathlib.Path(os.environ.get("HERMES_UPSTREAM_SRC") or (IDE_ROOT / "_hermes-src"))
CACHE_DIR = pathlib.Path(os.environ.get("HERMES_BUILD_CACHE") or (IDE_ROOT / ".hermes-build-cache"))


def fetch_verified(fname: str, art: dict) -> pathlib.Path:
    dst = CACHE_DIR / fname
    expected = art["sha256"]
    if dst.is_file():
        h = hashlib.sha256()
        with dst.open("rb") as f:
            while chunk := f.read(1 << 20):
                h.update(chunk)
        if h.hexdigest() == expected:
            print(f"[cached] {fname} ({dst.stat().st_size // 1024} KB) sha256 ok")
            return dst
        print(f"[re-fetch] {fname} checksum changed")
    print(f"[fetch] {fname} <- {art['url']}")
    req = urllib.request.Request(art["url"], headers={"User-Agent": "HermesAndroidBuilder/1.0"})
    tmp = dst.with_suffix(dst.suffix + ".part")
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=300) as resp, tmp.open("wb") as out:
        while chunk := resp.read(1 << 20):
            out.write(chunk)
            h.update(chunk)
    actual = h.hexdigest()
    if actual != expected:
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"SHA-256 mismatch for {fname}: {actual} != {expected}")
    tmp.replace(dst)
    print(f"[ok] {fname} ({dst.stat().st_size // 1024} KB) sha256 verified")
    return dst


def main() -> int:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    lock = json.loads((HERMES_SRC / "pm" / "lock.json").read_text(encoding="utf-8"))

    downloads = [
        ("python-3.14.9-arm64.tar.gz", lock["packages"]["python"]["artifacts"]["linux-arm64"]),
        ("uv-arm64-musl.tar.gz", lock["packages"]["uv"]["artifacts"]["linux-arm64-musl"]),
        ("node-win64.zip", lock["packages"]["node"]["artifacts"]["win32-x64"]),
        ("pnpm-exe-win64.tgz", lock["packages"]["pnpm"]["artifacts"]["win32-x64"][0]),
        ("pnpm-pkg.tgz", lock["packages"]["pnpm"]["artifacts"]["win32-x64"][1]),
    ]
    for fname, art in downloads:
        fetch_verified(fname, art)

    # Generate ARM64 Linux cp314 requirements from Hermes pyproject.toml
    pp = tomllib.loads((HERMES_SRC / "pyproject.toml").read_text(encoding="utf-8"))
    deps = list(pp["project"]["dependencies"])
    extras_wanted = [
        "web", "mcp", "acp", "google", "youtube", "anthropic",
        "telegram", "slack", "ddgs", "exa", "firecrawl", "edge-tts", "uvloop",
    ]
    opt = pp["project"]["optional-dependencies"]
    for ex in extras_wanted:
        for d in opt.get(ex, []):
            if not d.startswith("hermes-agent["):
                deps.append(d)
    deps.append("tzdata==2025.3")

    cleaned: list[str] = []
    for d in deps:
        if "sys_platform == 'android'" in d and "git+" in d:
            continue
        if "sys_platform == 'win32'" in d and "or" not in d:
            continue
        cleaned.append(d)

    req_file = CACHE_DIR / "hermes-arm64-reqs.txt"
    req_file.write_text("\n".join(cleaned) + "\n", encoding="utf-8")
    print(f"[reqs] Wrote {len(cleaned)} requirements -> {req_file}")

    overrides = pp.get("tool", {}).get("uv", {}).get("override-dependencies", [])
    override_file = CACHE_DIR / "hermes-arm64-overrides.txt"
    override_file.write_text("\n".join(overrides) + "\n", encoding="utf-8")

    site_dir = CACHE_DIR / "arm64-site-packages"
    cmd = [
        "uv", "pip", "install",
        "--python-platform", "aarch64-unknown-linux-gnu",
        "--python-version", "3.14",
        "--only-binary", ":all:",
        "--overrides", str(override_file),
        "--target", str(site_dir),
        "-r", str(req_file),
    ]
    if "--dry-run" in sys.argv:
        cmd.insert(3, "--dry-run")
    print("[uv]", " ".join(cmd))
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        print("[warn] --only-binary :all: failed, retrying allowing pure-python sdists...")
        cmd2 = [c for c in cmd if c not in ("--only-binary", ":all:")]
        res = subprocess.run(cmd2, check=False)
    return res.returncode


if __name__ == "__main__":
    raise SystemExit(main())
