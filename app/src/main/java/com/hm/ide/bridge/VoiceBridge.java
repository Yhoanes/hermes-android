package com.hm.ide.bridge;

import android.Manifest;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.util.Log;
import android.webkit.WebView;

import com.hm.ide.ui.MainActivity;

import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Locale;

/**
 * Native Android SpeechRecognizer bridge for zero-config, multilingual STT
 * (dictation and continuous voice calls) when no backend STT provider is configured.
 *
 * All SpeechRecognizer calls run strictly on the Main Looper.
 */
public final class VoiceBridge {

    private static final String TAG = "VoiceBridge";
    private static final long RMS_THROTTLE_MS = 50L;
    private static final long STOP_GRACE_MS = 1600L;

    private final Context appContext;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

    private SpeechRecognizer recognizer;
    private String activeSessionId;
    private String lastPartial = "";
    private boolean settled = false;
    private boolean cancelled = false;
    private long lastRmsEmitMs = 0L;
    private Runnable pendingStopFallback;

    public VoiceBridge(Context context) {
        this.appContext = context.getApplicationContext();
    }

    public boolean isAvailable() {
        try {
            return SpeechRecognizer.isRecognitionAvailable(appContext);
        } catch (Throwable t) {
            Log.w(TAG, "isRecognitionAvailable check failed: " + t.getMessage());
            return false;
        }
    }

    public void startListening(final String sessionId, final String languageHint) {
        if (sessionId == null || sessionId.isEmpty()) {
            return;
        }
        mainHandler.post(() -> {
            if (!isAvailable()) {
                emitEvent(sessionId, "error", "", 0f, -1, "Android Speech Recognition service is not available on this device.");
                return;
            }
            MainActivity act = MainActivity.activeActivity;
            if (act != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.M
                    && act.checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                    != PackageManager.PERMISSION_GRANTED) {
                act.requestAudioPermissionForVoice(
                        () -> mainHandler.post(() -> beginSessionOnMain(sessionId, languageHint)),
                        () -> emitEvent(sessionId, "error", "", 0f,
                                SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS,
                                "Microphone permission denied."));
                return;
            }
            beginSessionOnMain(sessionId, languageHint);
        });
    }

    public void stopListening(final String sessionId) {
        mainHandler.post(() -> {
            if (sessionId == null || !sessionId.equals(activeSessionId) || settled) {
                return;
            }
            clearStopFallback();
            if (recognizer != null) {
                try {
                    recognizer.stopListening();
                } catch (Throwable t) {
                    Log.w(TAG, "stopListening warning: " + t.getMessage());
                }
            }
            final String capturedSession = sessionId;
            pendingStopFallback = () -> {
                if (capturedSession.equals(activeSessionId) && !settled) {
                    String fallbackText = lastPartial != null ? lastPartial.trim() : "";
                    settled = true;
                    teardownRecognizerOnMain();
                    emitEvent(capturedSession, "final", fallbackText, 0f, 0, "");
                }
            };
            mainHandler.postDelayed(pendingStopFallback, STOP_GRACE_MS);
        });
    }

    public void cancelListening(final String sessionId) {
        mainHandler.post(() -> {
            if (sessionId != null && !sessionId.isEmpty() && !sessionId.equals(activeSessionId)) {
                return;
            }
            cancelled = true;
            settled = true;
            clearStopFallback();
            teardownRecognizerOnMain();
        });
    }

    public void destroy() {
        mainHandler.post(() -> {
            cancelled = true;
            settled = true;
            clearStopFallback();
            teardownRecognizerOnMain();
        });
    }

    private void clearStopFallback() {
        if (pendingStopFallback != null) {
            mainHandler.removeCallbacks(pendingStopFallback);
            pendingStopFallback = null;
        }
    }

    private void teardownRecognizerOnMain() {
        SpeechRecognizer r = this.recognizer;
        this.recognizer = null;
        this.activeSessionId = null;
        this.lastPartial = "";
        if (r != null) {
            try {
                r.cancel();
            } catch (Throwable ignored) {
            }
            try {
                r.destroy();
            } catch (Throwable ignored) {
            }
        }
    }

    private void beginSessionOnMain(final String sessionId, final String languageHint) {
        clearStopFallback();
        teardownRecognizerOnMain();

        this.activeSessionId = sessionId;
        this.lastPartial = "";
        this.settled = false;
        this.cancelled = false;
        this.lastRmsEmitMs = 0L;

        MainActivity act = MainActivity.activeActivity;
        Context hostCtx = act != null ? act : appContext;

        SpeechRecognizer sr;
        try {
            sr = SpeechRecognizer.createSpeechRecognizer(hostCtx);
        } catch (Throwable t) {
            Log.e(TAG, "createSpeechRecognizer failed", t);
            emitEvent(sessionId, "error", "", 0f, -1, "Could not initialize Android SpeechRecognizer: " + t.getMessage());
            return;
        }
        this.recognizer = sr;

        sr.setRecognitionListener(new RecognitionListener() {
            @Override
            public void onReadyForSpeech(Bundle params) {
                if (!isCurrent(sessionId)) return;
                emitEvent(sessionId, "ready", "", 0f, 0, "");
            }

            @Override
            public void onBeginningOfSpeech() {
                if (!isCurrent(sessionId)) return;
                emitEvent(sessionId, "speech_start", "", 0.25f, 0, "");
            }

            @Override
            public void onRmsChanged(float rmsdB) {
                if (!isCurrent(sessionId)) return;
                long now = System.currentTimeMillis();
                if (now - lastRmsEmitMs < RMS_THROTTLE_MS) {
                    return;
                }
                lastRmsEmitMs = now;
                float norm = (rmsdB + 2.0f) / 12.0f;
                if (norm < 0f) norm = 0f;
                if (norm > 1f) norm = 1f;
                emitEvent(sessionId, "level", "", norm, 0, "");
            }

            @Override
            public void onBufferReceived(byte[] buffer) {
            }

            @Override
            public void onEndOfSpeech() {
                if (!isCurrent(sessionId)) return;
                emitEvent(sessionId, "speech_end", "", 0f, 0, "");
            }

            @Override
            public void onError(int error) {
                if (!isCurrent(sessionId)) return;
                clearStopFallback();
                String savedPartial = lastPartial != null ? lastPartial.trim() : "";
                boolean wasCancelled = cancelled;
                settled = true;
                teardownRecognizerOnMain();
                if (wasCancelled) {
                    return;
                }
                // Silence / no-match is a normal idle outcome in hands-free voice loops.
                if (error == SpeechRecognizer.ERROR_NO_MATCH
                        || error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) {
                    emitEvent(sessionId, "final", savedPartial, 0f, 0, "");
                    return;
                }
                if (error == SpeechRecognizer.ERROR_CLIENT && !savedPartial.isEmpty()) {
                    emitEvent(sessionId, "final", savedPartial, 0f, 0, "");
                    return;
                }
                emitEvent(sessionId, "error", "", 0f, error, describeError(error));
            }

            @Override
            public void onResults(Bundle results) {
                if (!isCurrent(sessionId)) return;
                clearStopFallback();
                String best = extractBestText(results);
                if (best.isEmpty() && lastPartial != null) {
                    best = lastPartial.trim();
                }
                settled = true;
                teardownRecognizerOnMain();
                emitEvent(sessionId, "final", best, 0f, 0, "");
            }

            @Override
            public void onPartialResults(Bundle partialResults) {
                if (!isCurrent(sessionId)) return;
                String partial = extractBestText(partialResults);
                if (!partial.isEmpty()) {
                    lastPartial = partial;
                    emitEvent(sessionId, "partial", partial, 0f, 0, "");
                }
            }

            @Override
            public void onEvent(int eventType, Bundle params) {
            }
        });

        String lang = resolveLanguageTag(languageHint);
        Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
        intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3);
        intent.putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, appContext.getPackageName());
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang);
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, lang);
        intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 1500L);
        intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 1200L);

        try {
            sr.startListening(intent);
        } catch (Throwable t) {
            Log.e(TAG, "startListening failed", t);
            settled = true;
            teardownRecognizerOnMain();
            emitEvent(sessionId, "error", "", 0f, -1, "Could not start microphone recognition: " + t.getMessage());
        }
    }

    private boolean isCurrent(String sessionId) {
        return !settled && sessionId != null && sessionId.equals(activeSessionId);
    }

    private static String extractBestText(Bundle bundle) {
        if (bundle == null) return "";
        ArrayList<String> list = bundle.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        if (list == null || list.isEmpty()) return "";
        for (String s : list) {
            if (s != null && !s.trim().isEmpty()) {
                return s.trim();
            }
        }
        return "";
    }

    private static String resolveLanguageTag(String hint) {
        if (hint != null) {
            String clean = hint.trim().replace('_', '-');
            if (!clean.isEmpty() && !clean.equalsIgnoreCase("auto")) {
                return clean;
            }
        }
        Locale def = Locale.getDefault();
        String tag = def != null ? def.toLanguageTag() : "en-US";
        return (tag != null && !tag.isEmpty()) ? tag : "en-US";
    }

    private static String describeError(int code) {
        switch (code) {
            case SpeechRecognizer.ERROR_AUDIO:
                return "Audio recording error on device microphone.";
            case SpeechRecognizer.ERROR_CLIENT:
                return "Speech recognition client interrupted.";
            case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS:
                return "Microphone permission denied.";
            case SpeechRecognizer.ERROR_NETWORK:
            case SpeechRecognizer.ERROR_NETWORK_TIMEOUT:
                return "Speech recognition network error (enable offline speech pack or check connection).";
            case SpeechRecognizer.ERROR_RECOGNIZER_BUSY:
                return "Speech recognizer is busy; please try again.";
            case SpeechRecognizer.ERROR_SERVER:
                return "Android speech recognition service error.";
            default:
                return "Android speech recognition failed (code " + code + ").";
        }
    }

    private void emitEvent(final String sessionId, final String type, final String text,
                           final float level, final int code, final String message) {
        try {
            JSONObject obj = new JSONObject();
            obj.put("sessionId", sessionId != null ? sessionId : "");
            obj.put("type", type);
            if (text != null && !text.isEmpty()) {
                obj.put("text", text);
            } else if ("final".equals(type) || "partial".equals(type)) {
                obj.put("text", "");
            }
            if ("level".equals(type) || "speech_start".equals(type)) {
                obj.put("level", level);
            }
            if ("error".equals(type)) {
                obj.put("code", code);
                obj.put("message", message != null ? message : "Speech error");
            }
            final String payloadJson = obj.toString();
            mainHandler.post(() -> {
                MainActivity act = MainActivity.activeActivity;
                WebView wv = act != null ? act.getWebView() : null;
                if (wv != null) {
                    try {
                        wv.evaluateJavascript(
                                "window.__hmOnNativeSpeechEvent&&window.__hmOnNativeSpeechEvent(" + payloadJson + ");",
                                null);
                    } catch (Throwable ignored) {
                    }
                }
            });
        } catch (Throwable t) {
            Log.w(TAG, "emitEvent failed: " + t.getMessage());
        }
    }
}
