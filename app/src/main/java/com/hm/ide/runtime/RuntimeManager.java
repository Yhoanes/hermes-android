package com.hm.ide.runtime;

import android.content.Context;
import android.util.Base64;

import com.hm.ide.core.CoreEnvironment;
import com.hm.ide.core.CoreRuntimeState;

import java.io.File;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RuntimeManager {

    public static final String CORE_VERSION = RuntimeConfig.CORE_VERSION;

    private final Context appContext;
    private final String csrfToken;
    private final RuntimePaths paths;
    private final NetworkMonitorHolder network;
    private final AtomicBoolean envInstallStarted = new AtomicBoolean(false);

    public RuntimeManager(Context context) {
        this.appContext = context.getApplicationContext();
        this.csrfToken = generateHermesSessionToken();
        this.paths = new RuntimePaths(context);
        this.network = new NetworkMonitorHolder(context);
    }

    /** Generates an exact 43-char URL-safe Base64 token matching Hermes gateway/webapp_listener.py _TOKEN_FORMAT. */
    private static String generateHermesSessionToken() {
        byte[] raw = new byte[32];
        new SecureRandom().nextBytes(raw);
        return Base64.encodeToString(raw, Base64.URL_SAFE | Base64.NO_WRAP | Base64.NO_PADDING);
    }

    public Context appContext() { return appContext; }
    public int getHttpsPort() { return RuntimeConfig.httpsPort(appContext); }
    public String getCsrfToken() { return csrfToken; }
    public File getRuntimeDir() { return paths.getRuntimeDir(); }
    public File getWebDir() { return paths.getWebDir(); }
    public File getBinDir() { return paths.getBinDir(); }
    public File getLibDir() { return paths.getLibDir(); }
    public File getNodeLibDir() { return paths.getNodeLibDir(); }
    public File getCertFile() { return paths.getCertFile(); }
    public File getHermesDir() { return paths.getHermesDir(); }
    public File getGeminiDir() { return paths.getGeminiDir(); }
    public File getAppDataDir() { return paths.getAppDataDir(); }
    public File getProjectsDir() { return paths.getProjectsDir(); }
    public File getDefaultWorkspaceDir() { return paths.getDefaultWorkspaceDir(); }

    public synchronized void installCore() { CoreInstaller.installCore(this); }
    public void installEnvInBackground() { EnvInstallScheduler.schedule(this, envInstallStarted); }

    /** Command to boot the native ARM64 Hermes Agent Gateway + Webapp server on loopback. */
    public String[] coreCommand() {
        File core = new File(getBinDir(), RuntimePaths.CORE_NAME);
        if (!core.isFile()) {
            throw new IllegalStateException("Hermes host launcher missing: " + core);
        }
        File ws = getDefaultWorkspaceDir();
        List<String> cmd = new ArrayList<>();
        cmd.add(core.getAbsolutePath());
        cmd.add("--host");
        cmd.add("127.0.0.1");
        cmd.add("--port");
        cmd.add(String.valueOf(getHttpsPort()));
        cmd.add("--workspace");
        cmd.add(ws != null ? ws.getAbsolutePath() : appContext.getFilesDir().getAbsolutePath());
        cmd.add("--token");
        cmd.add(csrfToken);
        cmd.add("--no-open");
        return cmd.toArray(new String[0]);
    }

    public void applyEnvironment(ProcessBuilder pb) { CoreEnvironment.apply(this, pb); }
    public void startNetworkMonitor() { network.start(); }

    public synchronized void refreshNetwork() {
        writeNetworkConfig();
        if (CoreRuntimeState.serverUrl != null) {
            android.util.Log.d("RuntimeManager", "network changed; rewrote DNS config (host stays up)");
        } else {
            android.util.Log.d("RuntimeManager", "network changed; DNS config refreshed");
        }
    }

    public synchronized void writeNetworkConfig() { NetworkConfigWriter.write(appContext); }
}
