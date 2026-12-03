#!/usr/bin/env python3
"""Build the official Hermes browser-hosted Desktop Webapp (apps/desktop/dist-webapp)."""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import zipfile

PROJECT = pathlib.Path(__file__).resolve().parent.parent
IDE_ROOT = PROJECT.parent
HERMES_SRC = pathlib.Path(os.environ.get("HERMES_UPSTREAM_SRC") or (IDE_ROOT / "_hermes-src"))
CACHE_DIR = pathlib.Path(os.environ.get("HERMES_BUILD_CACHE") or (IDE_ROOT / ".hermes-build-cache"))


def extract_node_and_pnpm() -> tuple[pathlib.Path, pathlib.Path]:
    tools_dir = CACHE_DIR / "build-node"
    node_dir = tools_dir / "node-v26.12.1-win-x64"
    node_exe = node_dir / "node.exe"
    if not node_exe.is_file():
        print("[extract] node-win64.zip ->", tools_dir)
        tools_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(CACHE_DIR / "node-win64.zip") as zf:
            zf.extractall(tools_dir)
    assert node_exe.is_file(), f"node.exe missing at {node_exe}"

    pnpm_dir = tools_dir / "pnpm-bin"
    pnpm_exe = pnpm_dir / "pnpm.exe"
    if not pnpm_exe.is_file():
        print("[extract] pnpm-exe-win64.tgz ->", pnpm_dir)
        pnpm_dir.mkdir(parents=True, exist_ok=True)
        with tarfile.open(CACHE_DIR / "pnpm-exe-win64.tgz", "r:gz") as tf:
            for m in tf.getmembers():
                if m.isfile() and m.name.endswith("pnpm.exe"):
                    with tf.extractfile(m) as src, pnpm_exe.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
                    break
    assert pnpm_exe.is_file(), f"pnpm.exe missing at {pnpm_exe}"
    return node_dir, pnpm_dir


def apply_android_webapp_patches() -> None:
    patch_src = PROJECT / "patches" / "webapp" / "src"
    target_src = HERMES_SRC / "apps" / "desktop" / "src"
    if not patch_src.is_dir():
        return
    copied = 0
    for src_file in sorted(patch_src.rglob("*")):
        if not src_file.is_file():
            continue
        rel = src_file.relative_to(patch_src)
        dst_file = target_src / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_file)
        copied += 1
    print(f"[patches] Synced {copied} Android Webapp source files into {target_src}")


def main() -> int:
    apply_android_webapp_patches()
    node_dir, pnpm_dir = extract_node_and_pnpm()
    env = os.environ.copy()
    env["PATH"] = f"{node_dir};{pnpm_dir};{env.get('PATH', '')}"
    env["HERMES_NODE"] = str(node_dir / "node.exe")
    env["HERMES_PNPM"] = str(pnpm_dir / "pnpm.exe")
    # Build official browser-hosted Desktop Webapp (no Electron binary download)
    cmd = [str(node_dir / "node.exe"), "apps/desktop/scripts/build-webapp.mjs"]
    print("[webapp]", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(HERMES_SRC), env=env, check=False)
    if res.returncode != 0:
        return res.returncode
    dist = HERMES_SRC / "apps" / "desktop" / "dist-webapp"
    index_html = dist / "index.html"
    assert index_html.is_file(), f"dist-webapp missing index.html at {dist}"
    files = list(dist.rglob("*"))
    total_mb = sum(f.stat().st_size for f in files if f.is_file()) / (1024 * 1024)
    print(f"[ok] Built official Hermes Webapp -> {dist} ({len(files)} entries, {total_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
