"""Hermes Agent for Android — Python 3.14 glibc/Bionic parity preload (sitecustomize.py).

Automatically imported on every `python.elf` launch via PYTHONPATH=$APP_DIR/android-shims:
  1. Android SELinux hardlink fallback (`os.link` -> `shutil.copy2` on EACCES/EPERM/EXDEV/ENOSYS/ENOTSUP).
  2. Android POSIX shell remapping (`/bin/sh`, `/bin/bash`, `/usr/bin/bash`, `/usr/bin/env` -> `$SHELL` / `$PREFIX/bin/...`).
  3. glibc <-> Bionic `LD_PRELOAD` isolation (strips glibc `liblse_compat.so` when spawning Bionic child binaries).
  4. TLS CA bundle defaults (`SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`) & `UV_LINK_MODE=copy`.
"""
from __future__ import annotations

import errno
import os
import shutil
import subprocess
import sys

# 1. Enforce Android TLS CA bundle & uv copy link mode
_RT = os.environ.get("HERMES_RUNTIME_ROOT", "")
if _RT:
    _CA = os.path.join(_RT, "certs", "ca-certificates.crt")
    if os.path.isfile(_CA):
        os.environ.setdefault("SSL_CERT_FILE", _CA)
        os.environ.setdefault("REQUESTS_CA_BUNDLE", _CA)
        os.environ.setdefault("CURL_CA_BUNDLE", _CA)
os.environ.setdefault("UV_LINK_MODE", "copy")

# 2. Android SELinux app_data_file hardlink fallback
_ORIG_LINK = os.link
_LINK_FALLBACK_ERRNOS = frozenset({
    errno.EACCES,
    errno.EPERM,
    errno.EXDEV,
    errno.ENOSYS,
    getattr(errno, "ENOTSUP", errno.EOPNOTSUPP),
    getattr(errno, "EOPNOTSUPP", errno.EACCES),
})


def _android_safe_link(src, dst, *, src_dir_fd=None, dst_dir_fd=None, follow_symlinks=True):
    try:
        return _ORIG_LINK(src, dst, src_dir_fd=src_dir_fd, dst_dir_fd=dst_dir_fd, follow_symlinks=follow_symlinks)
    except OSError as exc:
        if exc.errno in _LINK_FALLBACK_ERRNOS and src_dir_fd is None and dst_dir_fd is None:
            shutil.copy2(src, dst, follow_symlinks=follow_symlinks)
            return None
        raise


os.link = _android_safe_link


# 3. Android shell resolution & glibc/Bionic LD_PRELOAD child isolation
def _android_shell() -> str:
    for cand in (
        os.environ.get("SHELL", ""),
        os.path.join(os.environ.get("PREFIX", ""), "bin", "bash") if os.environ.get("PREFIX") else "",
        os.path.join(_RT, "bin", "bash") if _RT else "",
        "/system/bin/sh",
    ):
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return "/system/bin/sh"


def _android_env_bin() -> str:
    for cand in (
        os.path.join(os.environ.get("PREFIX", ""), "bin", "env") if os.environ.get("PREFIX") else "",
        "/system/bin/env",
    ):
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return "/system/bin/env"


_MISSING_SHELL_PATHS = frozenset({"/bin/sh", "/bin/bash", "/usr/bin/bash", "/usr/bin/sh"})
_ORIG_POPEN_INIT = subprocess.Popen.__init__


def _remap_missing_path(prog: str) -> str:
    if not prog or os.path.exists(prog):
        return prog
    if prog in _MISSING_SHELL_PATHS:
        return _android_shell()
    if prog == "/usr/bin/env":
        return _android_env_bin()
    return prog


def _sanitize_child_env(env, target_prog: str):
    # Only glibc binaries inside $HERMES_RUNTIME_ROOT/bin may receive glibc liblse_compat.so
    is_glibc_child = bool(_RT and target_prog and os.path.abspath(target_prog).startswith(os.path.abspath(os.path.join(_RT, "bin")) + os.sep))
    if is_glibc_child:
        return env
    base = os.environ if env is None else env
    preload = base.get("LD_PRELOAD", "")
    if "liblse_compat.so" in preload:
        cleaned = dict(base)
        parts = [p for p in preload.split(":") if p and "liblse_compat.so" not in p]
        if parts:
            cleaned["LD_PRELOAD"] = ":".join(parts)
        else:
            cleaned.pop("LD_PRELOAD", None)
        return cleaned
    return env


def _android_popen_init(self, args, *pargs, **kwargs):
    shell = kwargs.get("shell", False)
    executable = kwargs.get("executable", None)

    if shell:
        if executable is None:
            if not os.path.exists("/bin/sh"):
                kwargs["executable"] = _android_shell()
        elif isinstance(executable, (str, bytes)):
            ex_s = executable.decode("utf-8", "surrogateescape") if isinstance(executable, bytes) else executable
            remapped = _remap_missing_path(ex_s)
            if remapped != ex_s:
                kwargs["executable"] = remapped
    else:
        if isinstance(args, (list, tuple)) and len(args) > 0 and isinstance(args[0], str):
            remapped = _remap_missing_path(args[0])
            if remapped != args[0]:
                args = [remapped, *args[1:]]
        elif isinstance(args, str):
            remapped = _remap_missing_path(args)
            if remapped != args:
                args = remapped

    target_prog = ""
    if isinstance(kwargs.get("executable"), str):
        target_prog = kwargs["executable"]
    elif isinstance(args, (list, tuple)) and args and isinstance(args[0], str):
        target_prog = args[0]
    elif isinstance(args, str):
        target_prog = args

    if "env" in kwargs or "liblse_compat.so" in os.environ.get("LD_PRELOAD", ""):
        kwargs["env"] = _sanitize_child_env(kwargs.get("env"), target_prog)

    return _ORIG_POPEN_INIT(self, args, *pargs, **kwargs)


subprocess.Popen.__init__ = _android_popen_init
