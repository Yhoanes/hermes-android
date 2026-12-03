package com.hm.ide.core;

import android.util.Base64;
import android.util.Log;

import com.hm.ide.util.IoUtil;
import com.hm.ide.util.ProcessUtils;

import java.io.File;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Probes Hermes Agent's loopback Gateway + Webapp server (`/api/android/health` + `/api/status`)
 * authenticated with the per-boot 43-char `X-Hermes-Session-Token` and pre-fetches root `/` HTML.
 */
public final class CoreReadyProbe {

    private static final String TAG = "CoreReadyProbe";
    public static final long READY_TIMEOUT_MS = 120_000L;
    private static volatile long lastNon200LogMs = 0L;

    private CoreReadyProbe() {
    }

    public static String basicAuthHeader(String password) {
        String raw = "hermes:" + (password != null ? password : "");
        return "Basic " + Base64.encodeToString(raw.getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
    }

    public static boolean probeOnce(int port, String csrf) {
        HttpURLConnection apiConn = null;
        boolean healthy = false;
        try {
            apiConn = (HttpURLConnection) new URL("http://127.0.0.1:" + port + "/api/android/health").openConnection();
            apiConn.setInstanceFollowRedirects(false);
            apiConn.setRequestMethod("GET");
            apiConn.setConnectTimeout(1500);
            apiConn.setReadTimeout(5000);
            if (csrf != null && !csrf.isEmpty()) {
                apiConn.setRequestProperty("X-Hermes-Session-Token", csrf);
                apiConn.setRequestProperty("Authorization", "Bearer " + csrf);
            }
            apiConn.setRequestProperty("Accept", "application/json");
            int code = apiConn.getResponseCode();
            if (code == 200) {
                healthy = true;
            } else {
                long now = System.currentTimeMillis();
                if (now - lastNon200LogMs >= 2000L) {
                    lastNon200LogMs = now;
                    String snippet = "";
                    try (InputStream err = apiConn.getErrorStream()) {
                        if (err != null) {
                            snippet = IoUtil.readAll(err, "UTF-8");
                            if (snippet.length() > 160) snippet = snippet.substring(0, 160);
                        }
                    } catch (Exception ignored) {
                    }
                    Log.w(TAG, "health probe HTTP " + code + (snippet.isEmpty() ? "" : " body=" + snippet));
                }
            }
        } catch (Exception e) {
            long now = System.currentTimeMillis();
            if (now - lastNon200LogMs >= 1500L) {
                lastNon200LogMs = now;
                Log.d(TAG, "health probe retry: " + e.getMessage());
            }
        } finally {
            if (apiConn != null) {
                apiConn.disconnect();
            }
        }

        if (!healthy) {
            ProcessUtils.sleep(150);
            return false;
        }

        // Pre-fetch root HTML once healthy so WebView paints with 0ms server round-trip
        HttpURLConnection htmlConn = null;
        try {
            htmlConn = (HttpURLConnection) new URL("http://127.0.0.1:" + port + "/").openConnection();
            htmlConn.setInstanceFollowRedirects(false);
            htmlConn.setRequestMethod("GET");
            htmlConn.setConnectTimeout(1500);
            htmlConn.setReadTimeout(5000);
            htmlConn.setRequestProperty("Accept", "text/html,application/xhtml+xml");
            if (htmlConn.getResponseCode() == 200) {
                String ct = htmlConn.getContentType();
                if (ct != null && ct.toLowerCase().contains("text/html")) {
                    try (InputStream in = htmlConn.getInputStream()) {
                        String html = IoUtil.readAll(in, "UTF-8");
                        if (html != null && !html.isEmpty()) {
                            CoreRuntimeState.setCachedInitialHtml(html);
                        }
                    }
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (htmlConn != null) {
                htmlConn.disconnect();
            }
        }
        return true;
    }

    public static void warmDefaultWorkspace(int port, String password, File workspaceDir) {
        if (workspaceDir != null && !workspaceDir.isDirectory()) {
            workspaceDir.mkdirs();
        }
    }

    public static String mintSessionToken(int port, String password) {
        return password;
    }
}
