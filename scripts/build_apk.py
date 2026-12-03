#!/usr/bin/env python3
"""Zero-Gradle deterministic APK builder & production RSA-4096 signer for Hermes Agent for Android."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import zipfile

PROJECT = pathlib.Path(__file__).resolve().parent.parent
IDE_ROOT = PROJECT.parent


def load_env_file(path: pathlib.Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        k = k.strip()
        v = v.strip()
        if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
            v = v[1:-1]
        out[k] = v
    return out


def find_sdk_build_tools() -> pathlib.Path:
    local_app = os.environ.get("LOCALAPPDATA", "")
    bt_root = pathlib.Path(local_app) / "Android" / "Sdk" / "build-tools"
    for ver in sorted(bt_root.iterdir(), reverse=True):
        if (ver / "aapt.exe").is_file() and (ver / "zipalign.exe").is_file() and (ver / "apksigner.bat").is_file():
            return ver
    raise RuntimeError(f"Android SDK build-tools (aapt/zipalign/apksigner) not found under {bt_root}")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(cmd: list[str], *, cwd: pathlib.Path | None = None, env: dict[str, str] | None = None) -> None:
    print("  $", " ".join(cmd[:6]) + (" ..." if len(cmd) > 6 else ""))
    res = subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=env)
    if res.returncode != 0:
        raise SystemExit(f"Command failed (exit {res.returncode}): {cmd[0]}")


def inject_zip_entries(apk_path: pathlib.Path, entries: list[tuple[pathlib.Path, str, int]]) -> None:
    """Append entries into an APK zip archive with explicit compression (ZIP_STORED or ZIP_DEFLATED)."""
    with zipfile.ZipFile(apk_path, "a") as zf:
        for src, arcname, comp in entries:
            zf.write(src, arcname=arcname, compress_type=comp)


def main() -> int:
    dev_mode = "--dev" in sys.argv
    app_env = load_env_file(PROJECT / "config/app.env")
    pkg = app_env["PKG_DEV"] if dev_mode else app_env["PKG"]
    app_name = app_env["APP_NAME_DEV"] if dev_mode else app_env["APP_NAME"]
    port = app_env["PORT_DEV"] if dev_mode else app_env["PORT"]
    version_code = app_env["VERSION_CODE"]
    version_name = app_env["VERSION_NAME"]
    min_api = app_env["MIN_API"]
    target_sdk = app_env["TARGET_SDK"]

    bt = find_sdk_build_tools()
    aapt = str(bt / "aapt.exe")
    zipalign = str(bt / "zipalign.exe")
    apksigner = str(bt / "apksigner.bat")
    android_jar = PROJECT / "tools/android.jar"
    r8_jar = PROJECT / "tools/r8.jar"

    dist_dir = PROJECT / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    out_apk = dist_dir / (f"HermesAgent-Dev-v{version_name}.apk" if dev_mode else f"HermesAgent-v{version_name}.apk")

    build_dir = PROJECT / "build"
    for d in ("staging", "gen", "obj", "dex", "apk", "res"):
        p = build_dir / d
        if p.exists():
            shutil.rmtree(p)
        p.mkdir(parents=True, exist_ok=True)

    stage_apk = build_dir / "apk"
    stage_assets = stage_apk / "assets"
    rt_dir = stage_assets / "runtime"
    gen_dir = build_dir / "gen"
    obj_dir = build_dir / "obj"
    dex_dir = build_dir / "dex"
    res_copy = build_dir / "res"

    print(f"[0/11] Edition: {'DEV' if dev_mode else 'PRODUCTION RELEASE'} (pkg={pkg}, label='{app_name}', port={port}, v={version_name})")
    env_gen = os.environ.copy()
    env_gen["DEV_MODE"] = "1" if dev_mode else "0"
    run_cmd([sys.executable, str(build_dir / "tools/gen_android_config.py"), str(PROJECT / "config/app.env"), str(gen_dir)], env=env_gen)

    shutil.copytree(PROJECT / "app/src/main/res", res_copy, dirs_exist_ok=True)
    shutil.copy2(gen_dir / "res/values/gen.xml", res_copy / "values/gen.xml")

    manifest_dst = build_dir / "AndroidManifest.xml"
    manifest_txt = (PROJECT / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
    manifest_txt = re.sub(r'android:versionCode="[^"]*"', f'android:versionCode="{version_code}"', manifest_txt)
    manifest_txt = re.sub(r'android:versionName="[^"]*"', f'android:versionName="{version_name}"', manifest_txt)
    if dev_mode:
        gen_xml = (res_copy / "values/gen.xml").read_text(encoding="utf-8")
        gen_xml = re.sub(r'<string name="app_name">.*</string>', f'<string name="app_name">{app_name}</string>', gen_xml)
        gen_xml = re.sub(r'<integer name="https_server_port">.*</integer>', f'<integer name="https_server_port">{port}</integer>', gen_xml)
        (res_copy / "values/gen.xml").write_text(gen_xml, encoding="utf-8", newline="\n")
        manifest_txt = manifest_txt.replace(f'package="{app_env["PKG"]}"', f'package="{pkg}"')
        manifest_txt = manifest_txt.replace(f'android:authorities="{app_env["PKG"]}.updateprovider"', f'android:authorities="{pkg}.updateprovider"')
        manifest_txt = manifest_txt.replace(f'android:name="{app_env["PKG"]}.ACTION_TORCH"', f'android:name="{pkg}.ACTION_TORCH"')
        manifest_txt = manifest_txt.replace("<application", '<application android:debuggable="true"', 1)
    manifest_dst.write_text(manifest_txt, encoding="utf-8", newline="\n")

    print("[1/11] Verify core/hermes-core.tar.zst")
    core_src = PROJECT / "core/hermes-core.tar.zst"
    assert core_src.is_file(), f"Missing {core_src}"
    core_sha = sha256_file(core_src)
    print(f"       -> {core_src.name} ({core_src.stat().st_size / (1024*1024):.2f} MB, SHA-256: {core_sha[:16]}...)")

    print("[2/11] Stage native Rust ARM64 JNI libraries (libzstd.so + libhm_bootstrap.so)")
    pre_jni = PROJECT / "tools/rust-bootstrap/prebuilt/arm64-v8a"
    libzstd = pre_jni / "libzstd.so"
    libboot = pre_jni / "libhm_bootstrap.so"
    assert libzstd.is_file() and libboot.is_file(), "Prebuilt Rust JNI libs missing"

    print("[3/11] Assemble assets/runtime/{bin,certs,seed,bundled-skills} + manifest.json")
    for sub in ("bin", "certs", "seed", "bundled-skills"):
        (rt_dir / sub).mkdir(parents=True, exist_ok=True)
    for f in (PROJECT / "core/tools").iterdir():
        if f.is_file():
            shutil.copy2(f, rt_dir / "bin" / f.name)
    shutil.copytree(PROJECT / "core/bundled-skills", rt_dir / "bundled-skills", dirs_exist_ok=True)
    for f in (PROJECT / "core/certs").iterdir():
        if f.is_file():
            shutil.copy2(f, rt_dir / "certs" / f.name)
    for f in (PROJECT / "core/seed").iterdir():
        if f.is_file():
            shutil.copy2(f, rt_dir / "seed" / f.name)

    manifest_files: dict[str, str] = {}
    for root, _, fns in os.walk(rt_dir):
        for fn in sorted(fns):
            full = pathlib.Path(root) / fn
            rel = full.relative_to(rt_dir).as_posix()
            if rel == "manifest.json":
                continue
            manifest_files[rel] = sha256_file(full)
    manifest_doc = {
        "schema": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "core_archive_sha256": core_sha,
        "files": manifest_files,
    }
    (rt_dir / "manifest.json").write_text(json.dumps(manifest_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"       -> assets/runtime/manifest.json ({len(manifest_files)} files)")

    print("[4/11] Stage assets/web & assets/env (excluding ZIP_STORED .tar.zst held for -0 injection)")
    shutil.copytree(PROJECT / "web", stage_assets / "web", dirs_exist_ok=True)
    shutil.copytree(PROJECT / "env/pkg", stage_assets / "env/pkg", dirs_exist_ok=True)
    shutil.copytree(PROJECT / "env/overlay", stage_assets / "env/overlay", dirs_exist_ok=True)
    bootstrap_src = PROJECT / "env/bootstrap/bootstrap.tar.zst"
    assert bootstrap_src.is_file(), f"Missing {bootstrap_src}"

    print("[5/11] aapt: generate R.java")
    run_cmd([aapt, "package", "-f", "-m", "-J", str(gen_dir), "-M", str(manifest_dst), "-S", str(res_copy), "-I", str(android_jar)])

    print("[6/11] javac (--release 17, UTF-8)")
    java_sources = sorted(p.as_posix() for p in (PROJECT / "app/src/main/java").rglob("*.java"))
    gen_sources = sorted(p.as_posix() for p in gen_dir.rglob("*.java"))
    sources_argfile = build_dir / "javac_sources.txt"
    sources_argfile.write_text("\n".join(f'"{s}"' for s in (gen_sources + java_sources)) + "\n", encoding="utf-8")
    print(f"       -> compiling {len(java_sources)} app sources + {len(gen_sources)} generated sources")
    run_cmd([
        "javac", "--release", "17", "-encoding", "UTF-8",
        "-J-Dfile.encoding=UTF-8", "-J-Dsun.jnu.encoding=UTF-8",
        "-d", str(obj_dir), "-cp", str(android_jar), f"@{sources_argfile}",
    ])

    print(f"[7/11] d8 (min-api {min_api})")
    classes_jar = build_dir / "classes.jar"
    classes_jar.unlink(missing_ok=True)
    with zipfile.ZipFile(classes_jar, "w", compression=zipfile.ZIP_STORED) as jf:
        for cf in sorted(obj_dir.rglob("*.class")):
            jf.write(cf, arcname=cf.relative_to(obj_dir).as_posix())
    run_cmd([
        "java", "-cp", str(r8_jar), "com.android.tools.r8.D8",
        "--output", str(dex_dir), "--lib", str(android_jar), "--min-api", str(min_api),
        str(classes_jar),
    ])
    classes_jar.unlink(missing_ok=True)
    assert (dex_dir / "classes.dex").is_file(), "d8 produced no classes.dex"

    print("[8/11] aapt: package unaligned.apk + inject classes.dex + ZIP_STORED (-0) native .so & .tar.zst")
    unaligned = build_dir / "unaligned.apk"
    unaligned.unlink(missing_ok=True)
    run_cmd([
        aapt, "package", "-f",
        "--min-sdk-version", str(min_api),
        "--target-sdk-version", str(target_sdk),
        "-M", str(manifest_dst),
        "-S", str(res_copy),
        "-I", str(android_jar),
        "-A", str(stage_assets),
        "-F", str(unaligned),
    ])

    inject_list: list[tuple[pathlib.Path, str, int]] = []
    for dex in sorted(dex_dir.glob("classes*.dex")):
        inject_list.append((dex, dex.name, zipfile.ZIP_DEFLATED))
    inject_list.append((libzstd, "lib/arm64-v8a/libzstd.so", zipfile.ZIP_STORED))
    inject_list.append((libboot, "lib/arm64-v8a/libhm_bootstrap.so", zipfile.ZIP_STORED))
    inject_list.append((bootstrap_src, "assets/env/bootstrap/bootstrap.tar.zst", zipfile.ZIP_STORED))
    inject_list.append((core_src, "assets/core-archive/hermes-core.tar.zst", zipfile.ZIP_STORED))
    inject_zip_entries(unaligned, inject_list)

    print("[9/11] zipalign -f -p 4")
    aligned = build_dir / "aligned.apk"
    aligned.unlink(missing_ok=True)
    run_cmd([zipalign, "-f", "-p", "4", str(unaligned), str(aligned)])

    print("[10/11] apksigner sign (v1+v2+v3 PRODUCTION RSA-4096 KEYSTORE)")
    ks_env_path = IDE_ROOT / ".hermes-keystore/keystore.env"
    ks_file = IDE_ROOT / ".hermes-keystore/hermes-release.jks"
    assert ks_env_path.is_file() and ks_file.is_file(), f"Production RSA-4096 keystore missing at {ks_file}"
    ks_env = load_env_file(ks_env_path)
    ks_alias = ks_env.get("HM_RELEASE_KEY_ALIAS", "hermes_release")
    ks_store_pass = ks_env["HM_RELEASE_STORE_PASS"]
    ks_key_pass = ks_env.get("HM_RELEASE_KEY_PASS", ks_store_pass)

    out_apk.unlink(missing_ok=True)
    sign_env = os.environ.copy()
    sign_env["HM_RELEASE_STORE_PASS"] = ks_store_pass
    sign_env["HM_RELEASE_KEY_PASS"] = ks_key_pass
    run_cmd([
        apksigner, "sign",
        "--min-sdk-version", "21",
        "--v1-signing-enabled", "true",
        "--v2-signing-enabled", "true",
        "--v3-signing-enabled", "true",
        "--ks", str(ks_file),
        "--ks-key-alias", ks_alias,
        "--ks-pass", "env:HM_RELEASE_STORE_PASS",
        "--key-pass", "env:HM_RELEASE_KEY_PASS",
        "--out", str(out_apk),
        str(aligned),
    ], env=sign_env)

    print("[11/11] apksigner verify + ZIP_STORED + SHA-256 manifest audit")
    run_cmd([apksigner, "verify", "--verbose", "--print-certs", str(out_apk)])

    with zipfile.ZipFile(out_apk, "r") as z:
        for rel in ("lib/arm64-v8a/libzstd.so", "lib/arm64-v8a/libhm_bootstrap.so",
                    "assets/env/bootstrap/bootstrap.tar.zst", "assets/core-archive/hermes-core.tar.zst"):
            info = z.getinfo(rel)
            assert info.compress_type == zipfile.ZIP_STORED, f"{rel} must be ZIP_STORED!"
        with z.open("assets/core-archive/hermes-core.tar.zst") as cf:
            assert cf.read(4) == b"\x28\xb5\x2f\xfd", "hermes-core.tar.zst missing Zstandard magic"
        m_json = json.loads(z.read("assets/runtime/manifest.json").decode("utf-8"))
        assert m_json["core_archive_sha256"] == core_sha, "manifest core_archive_sha256 mismatch"
        for rel in ("bin/hermes-host", "bin/hermes", "bin/rish", "certs/ca-certificates.crt", "seed/AGENTS.md", "seed/config.yaml"):
            actual = hashlib.sha256(z.read("assets/runtime/" + rel)).hexdigest()
            assert actual == m_json["files"][rel], f"SHA-256 mismatch for runtime/{rel}"
        print(f"  [verify] ZIP_STORED + Zstd magic + runtime/manifest.json ({len(m_json['files'])} files) OK")

    # Clean intermediate scratch
    for d in ("staging", "gen", "obj", "dex", "apk", "res"):
        shutil.rmtree(build_dir / d, ignore_errors=True)
    for f in ("AndroidManifest.xml", "unaligned.apk", "aligned.apk", "javac_sources.txt", "d8_classes.txt"):
        (build_dir / f).unlink(missing_ok=True)

    size_mb = out_apk.stat().st_size / (1024 * 1024)
    print(f"\n[BUILD OK] {out_apk} ({size_mb:.2f} MB) — signed with production RSA-4096 ({ks_alias})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
