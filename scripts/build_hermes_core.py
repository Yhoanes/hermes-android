#!/usr/bin/env python3
"""Build core/hermes-core.tar.zst — self-contained ARM64 Python 3.14 + glibc 2.44 + Hermes Gateway + Official Webapp."""
from __future__ import annotations

import gzip
import hashlib
import io
import lzma
import os
import pathlib
import re
import shutil
import struct
import sys
import tarfile
import urllib.request

import lief
import zstandard

HERMES_ROOT = pathlib.Path(__file__).resolve().parent.parent
IDE_ROOT = HERMES_ROOT.parent
GLIBC_SOURCE_TAR = pathlib.Path(
    os.environ.get("HERMES_GLIBC_TARBALL")
    or (
        pathlib.Path(os.environ["HERMES_GLIBC_SOURCE_ROOT"]) / "core" / "glibc-arm64.tar.zst"
        if os.environ.get("HERMES_GLIBC_SOURCE_ROOT")
        else (IDE_ROOT / ".hermes-build-cache" / "glibc-arm64.tar.zst")
    )
)
HERMES_SRC = pathlib.Path(os.environ.get("HERMES_UPSTREAM_SRC") or (IDE_ROOT / "_hermes-src"))
CACHE_DIR = pathlib.Path(os.environ.get("HERMES_BUILD_CACHE") or (IDE_ROOT / ".hermes-build-cache"))

NEW_INTERP = "/data/data/com.hm.ide/files/runtime/lib/ld-linux-aarch64.so.1"

INERT_SRC_DIRS = {
    ".git", ".github", ".build", ".pytest_cache", "__pycache__", "node_modules",
    "tests", "tests-js", "website", "evals", "nix", "docker",
    "apps", "ui-tui", "web", "scripts", "contributors",
    "optional-mcps", "optional-skills",
}
STDLIB_STRIP_DIRS = {
    "test", "tests", "tkinter", "idlelib", "turtledemo", "ensurepip", "__pycache__",
}


def fetch_arm64_libz() -> bytes:
    cached = CACHE_DIR / "libz.so.1"
    if cached.is_file() and cached.read_bytes()[:4] == b"\x7fELF":
        print(f"[libz] cached {cached} ({cached.stat().st_size} B)")
        return cached.read_bytes()

    for idx_url in (
        "https://deb.debian.org/debian/pool/main/z/zlib/",
        "https://ports.ubuntu.com/ubuntu-ports/pool/main/z/zlib/",
    ):
        print(f"[libz] fetching index {idx_url}")
        try:
            req = urllib.request.Request(idx_url, headers={"User-Agent": "curl/8.5.0"})
            html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
            debs = sorted(set(re.findall(r'zlib1g_[^"<>]+_arm64\.deb', html)))
            if not debs:
                continue
            deb_url = idx_url + debs[-1]
            print(f"[libz] downloading {deb_url}")
            deb_req = urllib.request.Request(deb_url, headers={"User-Agent": "curl/8.5.0"})
            deb_bytes = urllib.request.urlopen(deb_req, timeout=60).read()
            break
        except Exception as exc:
            print(f"[libz] fallback after {idx_url} error: {exc}")
            deb_bytes = b""
    if not deb_bytes:
        raise RuntimeError("Could not download zlib1g arm64 .deb from Debian or Ubuntu")

    pos = 8
    while pos < len(deb_bytes):
        hdr = deb_bytes[pos : pos + 60]
        if len(hdr) < 60:
            break
        name = hdr[:16].decode("ascii", "replace").strip().rstrip("/")
        size = int(hdr[48:58].decode("ascii").strip())
        body = deb_bytes[pos + 60 : pos + 60 + size]
        pos += 60 + size + (size % 2)
        if name.startswith("data.tar"):
            if name.endswith(".zst"):
                raw_tar = zstandard.ZstdDecompressor().decompress(body)
            elif name.endswith(".xz"):
                raw_tar = lzma.decompress(body)
            else:
                raw_tar = gzip.decompress(body)
            with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as tf:
                for m in tf.getmembers():
                    if m.isfile() and "libz.so.1." in m.name:
                        raw = tf.extractfile(m).read()
                        assert raw[:4] == b"\x7fELF" and struct.unpack_from("<H", raw, 18)[0] == 0xB7
                        cached.write_bytes(raw)
                        print(f"[libz] extracted {m.name} -> {cached} ({len(raw)} B)")
                        return raw
    raise RuntimeError("libz.so.1 not found inside zlib1g deb")


def patch_python_elf(raw_python: bytes) -> bytes:
    tmp_in = CACHE_DIR / "python3.14.orig"
    tmp_out = CACHE_DIR / "python3.14.patched"
    if tmp_out.is_file():
        patched = tmp_out.read_bytes()
        verify = lief.ELF.parse(str(tmp_out))
        if verify is not None and verify.interpreter == NEW_INTERP and patched[:4] == b"\x7fELF":
            print(f"[elf] Reusing verified cached python.elf: PT_INTERP={verify.interpreter} ({len(patched) // 1024} KB)")
            return patched
    tmp_in.write_bytes(raw_python)

    elf = lief.ELF.parse(str(tmp_in))
    assert elf is not None, "LIEF failed to parse python3.14"
    print(f"[elf] Original PT_INTERP: {elf.interpreter}")
    elf.interpreter = NEW_INTERP
    # Ensure DT_RPATH = $ORIGIN/../lib is present
    has_rpath = any(
        e.tag in (lief.ELF.DynamicEntry.TAG.RPATH, lief.ELF.DynamicEntry.TAG.RUNPATH)
        for e in elf.dynamic_entries
    )
    if not has_rpath:
        elf.add(lief.ELF.DynamicEntryRpath("$ORIGIN/../lib"))

    cfg = lief.ELF.Builder.config_t()
    cfg.interpreter = True
    elf.write(str(tmp_out), cfg)

    patched = tmp_out.read_bytes()
    # Re-parse & verify ELF64 AArch64 + PT_INTERP
    verify = lief.ELF.parse(str(tmp_out))
    assert verify is not None
    assert verify.interpreter == NEW_INTERP, f"PT_INTERP mismatch: {verify.interpreter}"
    assert patched[:4] == b"\x7fELF" and patched[4] == 2 and struct.unpack_from("<H", patched, 18)[0] == 0xB7
    print(f"[elf] Patched python.elf verified: PT_INTERP={verify.interpreter} ({len(patched) // 1024} KB)")
    return patched


def add_bytes(tout: tarfile.TarFile, arcname: str, data: bytes, mode: int = 0o644) -> None:
    ti = tarfile.TarInfo(name=arcname)
    ti.size = len(data)
    ti.mode = mode
    ti.mtime = 1767225600
    tout.addfile(ti, io.BytesIO(data))


def add_symlink(tout: tarfile.TarFile, arcname: str, target: str) -> None:
    ti = tarfile.TarInfo(name=arcname)
    ti.type = tarfile.SYMTYPE
    ti.linkname = target
    ti.mode = 0o777
    ti.mtime = 1767225600
    tout.addfile(ti)


def add_dir_tree(
    tout: tarfile.TarFile,
    src_root: pathlib.Path,
    arc_prefix: str,
    *,
    skip_dirs: set[str] | None = None,
    skip_exts: tuple[str, ...] = (),
) -> int:
    count = 0
    for root, dirs, files in os.walk(src_root):
        dirs[:] = sorted(
            d for d in dirs
            if not (skip_dirs and d in skip_dirs)
        )
        root_p = pathlib.Path(root)
        for fn in sorted(files):
            if skip_exts and fn.endswith(skip_exts):
                continue
            full = root_p / fn
            if full.is_symlink():
                continue
            rel = full.relative_to(src_root).as_posix()
            arc = f"{arc_prefix}/{rel}" if arc_prefix else rel
            raw = full.read_bytes()
            is_exec = fn.endswith((".so", ".sh", ".elf")) or ".so." in fn or raw[:4] == b"\x7fELF" or raw[:2] == b"#!"
            add_bytes(tout, arc, raw, mode=0o755 if is_exec else 0o644)
            count += 1
    return count


def main() -> int:
    dist_webapp = HERMES_SRC / "apps/desktop/dist-webapp"
    if not (dist_webapp / "index.html").is_file():
        raise SystemExit(f"dist-webapp not ready yet at {dist_webapp}")

    libz_bytes = fetch_arm64_libz()

    out_tzst = HERMES_ROOT / "core/hermes-core.tar.zst"
    out_tzst.parent.mkdir(parents=True, exist_ok=True)
    tmp_tzst = out_tzst.with_suffix(".zst.tmp")

    print(f"[pack] Building {out_tzst} ...")
    cctx = zstandard.ZstdCompressor(level=9, threads=-1)

    with tmp_tzst.open("wb") as fout, cctx.stream_writer(fout) as zout, \
         tarfile.open(fileobj=zout, mode="w|", format=tarfile.PAX_FORMAT) as tout:

        # 1. Isolated glibc 2.44 ARM64 runtime libraries (rewriting foreign package prefixes -> com.hm.ide)
        print("  [1/7] Adding isolated glibc 2.44 ARM64 runtime + libz.so.1")
        if not GLIBC_SOURCE_TAR.is_file():
            raise SystemExit(
                f"Missing isolated glibc ARM64 archive at {GLIBC_SOURCE_TAR}. "
                "Set HERMES_GLIBC_TARBALL=/path/to/glibc-arm64.tar.zst."
            )
        glibc_count = 0
        dctx = zstandard.ZstdDecompressor()
        with GLIBC_SOURCE_TAR.open("rb") as fin, \
             dctx.stream_reader(fin) as rin, \
             tarfile.open(fileobj=rin, mode="r|") as tin:
            for m in tin:
                if m.name.startswith("lib/") and m.isfile():
                    raw = tin.extractfile(m).read()
                    raw = re.sub(rb"com\.[a-z]{2}\.ide", b"com.hm.ide", raw)
                    mode = 0o755 if (m.name.endswith(".so") or ".so." in m.name) else 0o644
                    add_bytes(tout, m.name, raw, mode=mode)
                    glibc_count += 1
        add_bytes(tout, "lib/libz.so.1", libz_bytes, mode=0o755)
        glibc_count += 1
        print(f"        -> {glibc_count} glibc/runtime libs")

        # 2. Patched CPython 3.14.9 ARM64 (python.elf + stdlib, stripped of tcl/tk/test/libpython.so)
        print("  [2/7] Patching & adding CPython 3.14.9 ARM64 (python.elf + stdlib)")
        py_count = 0
        with tarfile.open(CACHE_DIR / "python-3.14.9-arm64.tar.gz", "r:gz") as ptf:
            for m in ptf.getmembers():
                if not m.name.startswith("python/"):
                    continue
                rel = m.name[len("python/"):]
                if rel == "bin/python3.14":
                    patched_py = patch_python_elf(ptf.extractfile(m).read())
                    add_bytes(tout, "bin/python.elf", patched_py, mode=0o755)
                    py_count += 1
                    continue
                if rel.startswith("lib/python3.14/"):
                    sub_parts = rel.split("/")[2:]
                    if any(part in STDLIB_STRIP_DIRS for part in sub_parts):
                        continue
                    if rel.endswith((".pyc", ".pyo", ".a")):
                        continue
                    if m.isfile():
                        raw = ptf.extractfile(m).read()
                        mode = 0o755 if (rel.endswith(".so") or ".so." in rel) else 0o644
                        add_bytes(tout, rel, raw, mode=mode)
                        py_count += 1
        print(f"        -> {py_count} CPython 3.14 files")

        # 3. Static ARM64 musl uv 0.13.5 -> bin/uv.elf
        print("  [3/7] Adding static ARM64 musl uv 0.13.5 -> bin/uv.elf")
        uv_added = False
        with tarfile.open(CACHE_DIR / "uv-arm64-musl.tar.gz", "r:gz") as utf:
            for m in utf.getmembers():
                if m.isfile() and m.name.endswith("/uv"):
                    raw = utf.extractfile(m).read()
                    assert raw[:4] == b"\x7fELF" and struct.unpack_from("<H", raw, 18)[0] == 0xB7
                    add_bytes(tout, "bin/uv.elf", raw, mode=0o755)
                    uv_added = True
                    print(f"        -> bin/uv.elf ({len(raw) // 1024} KB)")
                    break
        assert uv_added, "uv binary not found in uv-arm64-musl.tar.gz"

        # 4. Prebuilt 118 ARM64 cp314 wheels -> hermes-app/site-packages
        print("  [4/7] Adding 118 ARM64 Linux cp314 wheels -> hermes-app/site-packages/")
        sp_count = add_dir_tree(
            tout,
            CACHE_DIR / "arm64-site-packages",
            "hermes-app/site-packages",
            skip_dirs={"__pycache__", "bin"},
            skip_exts=(".pyc", ".pyo"),
        )
        print(f"        -> {sp_count} wheel files")

        # 5. Hermes Agent source runtime snapshot -> hermes-app/src
        print("  [5/7] Adding Hermes Agent runtime source -> hermes-app/src/")
        src_count = 0
        for entry in sorted(HERMES_SRC.iterdir()):
            if entry.name in INERT_SRC_DIRS or entry.name.startswith("."):
                continue
            if entry.is_dir():
                src_count += add_dir_tree(
                    tout,
                    entry,
                    f"hermes-app/src/{entry.name}",
                    skip_dirs={"__pycache__", ".pytest_cache", "node_modules", "tests"},
                    skip_exts=(".pyc", ".pyo"),
                )
            elif entry.is_file() and entry.suffix in (".py", ".yaml", ".yml", ".json", ".toml", ".md", ".txt", ".example") or entry.name in ("LICENSE", "hermes"):
                add_bytes(tout, f"hermes-app/src/{entry.name}", entry.read_bytes(), mode=0o644)
                src_count += 1
        # Preserve scripts/whatsapp-bridge (runtime tree per scripts/bundles/payload.py)
        wa_bridge = HERMES_SRC / "scripts/whatsapp-bridge"
        if wa_bridge.is_dir():
            src_count += add_dir_tree(tout, wa_bridge, "hermes-app/src/scripts/whatsapp-bridge", skip_dirs={"node_modules"})
        print(f"        -> {src_count} Hermes runtime source files")

        # 6. Official compiled Browser-Hosted Desktop Webapp -> hermes-app/dist-webapp + fonts -> hermes-app/web-dist
        print("  [6/7] Adding official compiled Hermes Desktop Webapp + fonts")
        web_count = add_dir_tree(tout, dist_webapp, "hermes-app/dist-webapp")
        for font_dir in ("fonts", "fonts-terminal"):
            fsrc = HERMES_SRC / "web/public" / font_dir
            if fsrc.is_dir():
                web_count += add_dir_tree(tout, fsrc, f"hermes-app/web-dist/{font_dir}")
        print(f"        -> {web_count} Webapp + font assets")

        # 7. Android shims & production server entrypoint
        print("  [7/7] Adding Android shims (sitecustomize.py) & hermes-android-server.py")
        add_bytes(
            tout,
            "hermes-app/android-shims/sitecustomize.py",
            (HERMES_ROOT / "patches/sitecustomize.py").read_bytes(),
            mode=0o644,
        )
        add_bytes(
            tout,
            "hermes-app/hermes-android-server.py",
            (HERMES_ROOT / "patches/hermes-android-server.py").read_bytes(),
            mode=0o755,
        )

    tmp_tzst.replace(out_tzst)

    # Compute SHA-256 checksum
    h = hashlib.sha256()
    with out_tzst.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    digest = h.hexdigest()
    (HERMES_ROOT / "core/hermes-core.tar.zst.sha256").write_text(f"{digest}  hermes-core.tar.zst\n", encoding="utf-8", newline="\n")
    size_mb = out_tzst.stat().st_size / (1024 * 1024)
    print(f"[DONE] Built {out_tzst} ({size_mb:.2f} MB, SHA-256: {digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
