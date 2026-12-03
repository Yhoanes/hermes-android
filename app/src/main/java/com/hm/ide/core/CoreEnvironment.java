package com.hm.ide.core;

import com.hm.ide.install.EnvInstaller;
import com.hm.ide.runtime.RuntimeManager;
import com.hm.ide.security.SecretStore;

import java.io.File;
import java.util.Map;

/** Builds the clean Android ARM64 ProcessBuilder environment for Hermes Agent Host. */
public final class CoreEnvironment {

    private CoreEnvironment() {
    }

    public static void apply(RuntimeManager runtime, ProcessBuilder pb) {
        Map<String, String> env = pb.environment();
        File filesDir = runtime.appContext().getFilesDir();
        File runtimeDir = runtime.getRuntimeDir();
        File bin = runtime.getBinDir();
        File cert = runtime.getCertFile();
        File hermesDir = runtime.getHermesDir();
        File appData = runtime.getAppDataDir();
        File prefix = EnvInstaller.prefix(runtime.appContext());
        File prefixBin = new File(prefix, "bin");
        File tmpDir = new File(prefix, "tmp");
        if (!tmpDir.isDirectory()) {
            tmpDir.mkdirs();
        }
        File localBin = new File(filesDir, ".local/bin");
        if (!localBin.isDirectory()) {
            localBin.mkdirs();
        }
        File cacheRoot = new File(filesDir, ".cache");
        File pycacheDir = new File(cacheRoot, "pycache");
        if (!pycacheDir.isDirectory()) {
            pycacheDir.mkdirs();
        }

        env.put("HOME", filesDir.getAbsolutePath());
        env.put("PREFIX", prefix.getAbsolutePath());
        env.put("TMPDIR", tmpDir.getAbsolutePath());
        env.put("HERMES_HOME", hermesDir.getAbsolutePath());
        env.put("HERMES_APP_VERSION", com.hm.ide.BuildConfig.CORE_VERSION);
        env.put("HERMES_ANDROID_LAUNCH_SIGNAL", "1");
        env.put("HERMES_ANDROID_PKG", runtime.appContext().getPackageName());
        env.put("HERMES_OAUTH_SCHEME", com.hm.ide.BuildConfig.OAUTH_SCHEME);
        env.put("HERMES_DASHBOARD_SESSION_TOKEN", runtime.getCsrfToken());
        env.put("HERMES_RUNTIME_ROOT", runtimeDir.getAbsolutePath());
        env.put("HERMES_WEBAPP_DIST", new File(runtimeDir, "hermes-app/dist-webapp").getAbsolutePath());
        env.put("HERMES_WEB_DIST", new File(runtimeDir, "hermes-app/web-dist").getAbsolutePath());
        env.put("HERMES_NO_UPDATE_CHECK", "1");

        // Hardware-backed Android Keystore AES-256-GCM master secret for Hermes vault encryption
        String vaultSecret = SecretStore.getOrCreateCredentialSecret(runtime.appContext());
        if (vaultSecret != null && vaultSecret.length() >= 32) {
            env.put("HERMES_VAULT_SECRET", vaultSecret);
        }

        File defaultWs = runtime.getDefaultWorkspaceDir();
        if (defaultWs != null && defaultWs.isDirectory()) {
            env.put("HERMES_SERVER_WORKSPACE", defaultWs.getAbsolutePath());
        }

        env.put("XDG_CONFIG_HOME", new File(filesDir, ".config").getAbsolutePath());
        env.put("XDG_DATA_HOME", new File(filesDir, ".local/share").getAbsolutePath());
        env.put("XDG_STATE_HOME", new File(filesDir, ".local/state").getAbsolutePath());
        env.put("XDG_CACHE_HOME", cacheRoot.getAbsolutePath());
        env.put("HERMES_APP_DATA_DIR", appData.getAbsolutePath());
        env.put("GHIDRA_HEADLESS_MAXMEM", "768M");

        env.put("PYTHONUTF8", "1");
        env.put("PYTHONUNBUFFERED", "1");
        env.put("PYTHONPYCACHEPREFIX", pycacheDir.getAbsolutePath());
        env.put("UV_LINK_MODE", "copy");

        env.put("SSL_CERT_FILE", cert.getAbsolutePath());
        env.put("SSL_CERT_DIR", cert.getParentFile().getAbsolutePath());
        env.put("CURL_CA_BUNDLE", cert.getAbsolutePath());
        env.put("REQUESTS_CA_BUNDLE", cert.getAbsolutePath());
        env.put("GIT_SSL_CAINFO", cert.getAbsolutePath());
        env.put("NODE_EXTRA_CA_CERTS", cert.getAbsolutePath());
        env.put("GIT_CONFIG_NOSYSTEM", "1");
        File gitCore = new File(prefix, "libexec/git-core");
        if (gitCore.isDirectory()) {
            env.put("GIT_EXEC_PATH", gitCore.getAbsolutePath());
        }

        File opensslCnf = new File(prefix, "etc/tls/openssl.cnf");
        if (opensslCnf.isFile()) {
            env.put("OPENSSL_CONF", opensslCnf.getAbsolutePath());
        }

        String sysPath = env.get("PATH");
        // runtime/bin precedes usr/bin so Bionic tools spawned from glibc python.elf
        // resolve through hm-box / runtime/bin bridges that restore LD_LIBRARY_PATH=$PREFIX/lib.
        String basePath = bin.getAbsolutePath()
                + File.pathSeparator + prefixBin.getAbsolutePath()
                + File.pathSeparator + localBin.getAbsolutePath();
        env.put("PATH", (sysPath == null || sysPath.isEmpty())
                ? basePath + ":/system/bin"
                : basePath + File.pathSeparator + sysPath);

        env.put("SHELL", new File(bin, "bash").getAbsolutePath());
        env.put("BROWSER", new File(bin, "xdg-open").getAbsolutePath());
        String chromeShim = new File(bin, "chrome").getAbsolutePath();
        env.put("CHROME_PATH", chromeShim);
        env.put("PUPPETEER_EXECUTABLE_PATH", chromeShim);
        env.put("TERM", "xterm-256color");
        env.put("COLORTERM", "truecolor");
        env.put("LANG", "C.UTF-8");

        // Keep glibc python.elf isolated from Bionic LD_LIBRARY_PATH / LD_PRELOAD
        env.remove("LD_PRELOAD");
        env.remove("LD_LIBRARY_PATH");
    }
}
