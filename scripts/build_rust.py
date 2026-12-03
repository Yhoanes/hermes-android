#!/usr/bin/env python3
"""Cross-compile Rust ARM64 native components for Hermes Agent for Android:
  1. tools/rust-bootstrap/prebuilt/arm64-v8a/libhm_bootstrap.so (JNI mmap + Zstd extractor)
  2. env/overlay/bin/hm-box (pure-Bionic multicall CLI toolkit)
"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import sys

PROJECT = pathlib.Path(__file__).resolve().parent.parent
CACHE_DIR = pathlib.Path(os.environ.get("HERMES_BUILD_CACHE") or (PROJECT.parent / ".hermes-build-cache"))


def find_ndk() -> pathlib.Path:
    for env_key in ("ANDROID_NDK_HOME", "ANDROID_NDK_ROOT", "NDK_HOME"):
        val = os.environ.get(env_key)
        if val and pathlib.Path(val).is_dir():
            return pathlib.Path(val)
    local_app = os.environ.get("LOCALAPPDATA")
    candidates = []
    if local_app:
        candidates.append(pathlib.Path(local_app) / "Android/Sdk/ndk")
    android_home = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if android_home:
        candidates.append(pathlib.Path(android_home) / "ndk")
    candidates.append(pathlib.Path.home() / "Android/Sdk/ndk")
    for ndk_root in candidates:
        if not ndk_root.is_dir():
            continue
        for d in sorted(ndk_root.iterdir(), reverse=True):
            if (d / "toolchains/llvm/prebuilt").is_dir():
                return d
    raise RuntimeError("Android NDK not found. Set ANDROID_NDK_HOME or install NDK via Android SDK.")


def find_ndk_bin(ndk: pathlib.Path) -> pathlib.Path:
    prebuilt = ndk / "toolchains/llvm/prebuilt"
    host_tag = "windows-x86_64" if os.name == "nt" else "linux-x86_64"
    cand = prebuilt / host_tag / "bin"
    if cand.is_dir():
        return cand
    for d in prebuilt.iterdir():
        if (d / "bin").is_dir():
            return d / "bin"
    raise RuntimeError(f"NDK LLVM prebuilt bin not found under {prebuilt}")


def find_llvm_mingw_bin() -> pathlib.Path | None:
    if os.name != "nt":
        return None
    local_app = os.environ.get("LOCALAPPDATA", "")
    pkgs = pathlib.Path(local_app) / "Microsoft/WinGet/Packages"
    if not pkgs.is_dir():
        return None
    for p in pkgs.glob("MartinStorsjo.LLVM-MinGW*/llvm-mingw*/bin"):
        if p.is_dir():
            return p
    return None


def main() -> int:
    ndk = find_ndk()
    ndk_bin = find_ndk_bin(ndk)
    ext = ".cmd" if os.name == "nt" else ""
    exe_ext = ".exe" if os.name == "nt" else ""
    clang_cmd = ndk_bin / f"aarch64-linux-android28-clang{ext}"
    llvm_ar = ndk_bin / f"llvm-ar{exe_ext}"
    llvm_strip = ndk_bin / f"llvm-strip{exe_ext}"
    cargo_bin = pathlib.Path.home() / ".cargo/bin"
    rustc = cargo_bin / f"rustc{exe_ext}"
    cargo = cargo_bin / f"cargo{exe_ext}"

    env = os.environ.copy()
    extra_paths = [str(cargo_bin), str(ndk_bin)]
    mingw = find_llvm_mingw_bin()
    if mingw:
        extra_paths.append(str(mingw))
    env["PATH"] = os.pathsep.join(extra_paths) + os.pathsep + env.get("PATH", "")

    # 1. Build libhm_bootstrap.so
    print("[1/2] Compiling Rust JNI libhm_bootstrap.so (aarch64-linux-android, -lse)")
    boot_dir = PROJECT / "tools/rust-bootstrap"
    work = CACHE_DIR / "rust-bootstrap-work"
    work.mkdir(parents=True, exist_ok=True)
    libzstd = boot_dir / "prebuilt/arm64-v8a/libzstd.so"
    out_so = boot_dir / "prebuilt/arm64-v8a/libhm_bootstrap.so"
    rlib_obj = work / "libhm_bootstrap.a"
    jni_obj = work / "jni_shim.o"

    subprocess.run([
        str(rustc), "--edition=2021", "--crate-type=staticlib", "--crate-name=hm_bootstrap",
        "--target=aarch64-linux-android", "-C", "opt-level=3", "-C", "lto=fat",
        "-C", "codegen-units=1", "-C", "panic=abort", "-C", "target-feature=-lse",
        "-o", str(rlib_obj), str(boot_dir / "src/lib.rs"),
    ], check=True, env=env)
    subprocess.run([
        str(clang_cmd), "-O3", "-fPIC", "-Wall", "-Wextra", "-c",
        str(boot_dir / "src/jni_shim.c"), "-o", str(jni_obj),
    ], check=True, env=env)
    subprocess.run([
        str(clang_cmd), "-shared", "-Wl,--gc-sections", "-Wl,-z,max-page-size=16384",
        "-Wl,-soname,libhm_bootstrap.so",
        str(jni_obj), "-Wl,--whole-archive", str(rlib_obj), "-Wl,--no-whole-archive",
        str(libzstd), "-Wl,-rpath,$ORIGIN", "-llog", "-ldl", "-lm", "-lc",
        "-o", str(out_so),
    ], check=True, env=env)
    if llvm_strip.is_file():
        subprocess.run([str(llvm_strip), "--strip-unneeded", str(out_so)], check=True, env=env)
    print(f"      -> {out_so} ({out_so.stat().st_size // 1024} KB)")

    # 2. Build hm-box
    print("[2/2] Compiling pure-Bionic Rust hm-box (aarch64-linux-android)")
    box_dir = PROJECT / "env/rust/hm-box"
    env["CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER"] = str(clang_cmd)
    env["CARGO_TARGET_AARCH64_LINUX_ANDROID_AR"] = str(llvm_ar)
    env["CC_aarch64_linux_android"] = str(clang_cmd)
    env["AR_aarch64_linux_android"] = str(llvm_ar)
    env["RUSTFLAGS"] = "-C target-feature=-lse -C link-arg=-Wl,-z,max-page-size=16384"

    subprocess.run(
        [str(cargo), "build", "--release", "--target", "aarch64-linux-android"],
        cwd=str(box_dir),
        env=env,
        check=True,
    )
    built_bin = box_dir / "target/aarch64-linux-android/release/hm-box"
    dst_bin = PROJECT / "env/overlay/bin/hm-box"
    shutil.copy2(built_bin, dst_bin)
    if llvm_strip.is_file():
        subprocess.run([str(llvm_strip), "--strip-unneeded", str(dst_bin)], check=True, env=env)
    print(f"      -> {dst_bin} ({dst_bin.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
