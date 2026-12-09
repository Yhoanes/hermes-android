/* Hermes Agent for Android — WebView Compatibility Polyfills & Native Platform Bridge
 *
 * Bridges Hermes' official browser-hosted Desktop Webapp (`window.hermesDesktop`) with
 * Android native capabilities (`window.Android` / `window.AndroidBridge`):
 *  - Chrome Custom Tabs external links & OAuth (`openExternal`)
 *  - Native Android notifications (`notify`)
 *  - Android SAF directory picker (`pickDirectory`)
 *  - Hardware-safe visual viewport keyboard sizing (`--hm-vvh`) & touch optimization
 *  - Pure Black (OLED) mode & bi-directional status/navigation bar theme sync
 *  - Live GitHub Releases OTA updater (`Yhoanes/hermes-android`)
 *  - 1-Tap Native Android ARM64 MCP Plugins Marketplace (`Yhoanes/antigravity-android-plugins`)
 *  - Native splash dismissal on React mount & WebSocket background-resume recovery
 */
(function () {
  "use strict";

  // 0. Idempotent WebView Compatibility Polyfills (HarmonyOS / Chromium < 120)
  if (typeof AbortSignal !== "undefined" && typeof AbortSignal.any !== "function") {
    AbortSignal.any = function (signals) {
      var controller = new AbortController();
      var list = Array.prototype.slice.call(signals || []);
      for (var i = 0; i < list.length; i++) {
        var sig = list[i];
        if (sig && sig.aborted) {
          controller.abort(sig.reason);
          return controller.signal;
        }
      }
      for (var j = 0; j < list.length; j++) {
        (function (s) {
          if (!s || typeof s.addEventListener !== "function") return;
          s.addEventListener("abort", function () {
            if (!controller.signal.aborted) controller.abort(s.reason);
          }, { once: true });
        })(list[j]);
      }
      return controller.signal;
    };
  }
  if (typeof AbortSignal !== "undefined" && typeof AbortSignal.timeout !== "function") {
    AbortSignal.timeout = function (ms) {
      var controller = new AbortController();
      setTimeout(function () {
        try { controller.abort(new DOMException("The operation timed out.", "TimeoutError")); }
        catch (_) { controller.abort(); }
      }, ms);
      return controller.signal;
    };
  }
  if (typeof Promise !== "undefined" && typeof Promise.withResolvers !== "function") {
    Promise.withResolvers = function () {
      var resolve, reject;
      var promise = new Promise(function (res, rej) { resolve = res; reject = rej; });
      return { promise: promise, resolve: resolve, reject: reject };
    };
  }
  if (typeof Object.hasOwn !== "function") {
    Object.hasOwn = function (obj, prop) { return Object.prototype.hasOwnProperty.call(obj, prop); };
  }
  if (!Array.prototype.toSorted) {
    Object.defineProperty(Array.prototype, "toSorted", {
      value: function (fn) { var c = Array.prototype.slice.call(this); return fn !== undefined ? c.sort(fn) : c.sort(); },
      writable: true, configurable: true
    });
  }
  if (!Array.prototype.toReversed) {
    Object.defineProperty(Array.prototype, "toReversed", {
      value: function () { return Array.prototype.slice.call(this).reverse(); },
      writable: true, configurable: true
    });
  }
  if (typeof window.crypto !== "undefined" && typeof window.crypto.randomUUID !== "function"
      && typeof window.crypto.getRandomValues === "function") {
    window.crypto.randomUUID = function () {
      var buf = new Uint8Array(16);
      window.crypto.getRandomValues(buf);
      buf[6] = (buf[6] & 0x0f) | 0x40;
      buf[8] = (buf[8] & 0x3f) | 0x80;
      var hex = [];
      for (var i = 0; i < 16; i++) hex.push((buf[i] + 0x100).toString(16).slice(1));
      return hex.slice(0, 4).join("") + "-" + hex.slice(4, 6).join("") + "-"
        + hex.slice(6, 8).join("") + "-" + hex.slice(8, 10).join("") + "-" + hex.slice(10, 16).join("");
    };
  }
})();

(function () {
  "use strict";

  function getHost() {
    var h = window.Android || window.AndroidBridge || null;
    if (h && !window.AndroidBridge) {
      try { window.AndroidBridge = h; } catch (_) {}
    }
    return h;
  }

  if (window.__HM_ANDROID_BOOTED__ && getHost()) return;

  var BRIDGE_TOKEN = typeof window.__HM_BRIDGE_TOKEN__ === "string" ? window.__HM_BRIDGE_TOKEN__ : "";
  try { delete window.__HM_BRIDGE_TOKEN__; } catch (e) { window.__HM_BRIDGE_TOKEN__ = undefined; }

  if (getHost()) {
    window.__HM_ANDROID_BOOTED__ = true;
  }

  // Unregister any stale ServiceWorker
  try {
    if (navigator.serviceWorker && typeof navigator.serviceWorker.getRegistrations === "function") {
      navigator.serviceWorker.getRegistrations().then(function (regs) {
        regs.forEach(function (r) { r.unregister(); });
      }).catch(function () {});
    }
  } catch (_) {}

  // 1. Pure Black (OLED) mode
  var OLED_STORAGE_KEY = "hm_android_oled_mode";
  var oledListeners = [];
  function isOledEnabled() {
    try { return localStorage.getItem(OLED_STORAGE_KEY) === "1"; } catch (_) { return false; }
  }
  function applyOledStyle() {
    var existing = document.getElementById("hm-android-oled-css");
    if (!isOledEnabled()) {
      if (existing && existing.parentNode) existing.parentNode.removeChild(existing);
      return;
    }
    if (existing) return;
    var st = document.createElement("style");
    st.id = "hm-android-oled-css";
    st.textContent = [
      ":root.dark, [data-theme='dark'], [data-color-scheme='dark'], html.dark, :root[data-shell='portal'].dark {",
      "  --background: #000000 !important;",
      "  --color-background: #000000 !important;",
      "  --ui-bg-primary: #000000 !important;",
      "  --ui-bg-canvas: #000000 !important;",
      "  --ui-bg-chrome: #000000 !important;",
      "  --ui-chat-surface-background: #000000 !important;",
      "  --ui-bg-secondary: #08080a !important;",
      "  --ui-bg-elevated: #101014 !important;",
      "  --sidebar: #000000 !important;",
      "  --sidebar-background: #000000 !important;",
      "  --portal-skin-window: #000000 !important;",
      "  --portal-surface-canvas: #000000 !important;",
      "  --portal-surface-tint: #000000 !important;",
      "  --card: #0a0a0d !important;",
      "  --popover: #101014 !important;",
      "}",
      "html.dark, html.dark body, html.dark #root, [data-theme='dark'] body, [data-theme='dark'] #root { background-color: #000000 !important; }"
    ].join("\n");
    (document.head || document.documentElement).appendChild(st);
  }
  applyOledStyle();

  function setOledEnabled(enabled) {
    var next = Boolean(enabled);
    try {
      if (next) localStorage.setItem(OLED_STORAGE_KEY, "1");
      else localStorage.removeItem(OLED_STORAGE_KEY);
    } catch (_) {}
    applyOledStyle();
    lastVisual = "";
    syncTheme();
    oledListeners.forEach(function (fn) { try { fn(next); } catch (_) {} });
  }

  // 2. Async callback registry for native AndroidBridge workers
  var pendingCallbacks = Object.create(null);
  var pendingTimers = Object.create(null);
  var cbSeq = 0;

  function registerCb(prefix, timeoutMs, fn) {
    var id = (prefix || "hm_cb_") + (++cbSeq) + "_" + Date.now();
    pendingCallbacks[id] = fn;
    pendingTimers[id] = setTimeout(function () {
      var expired = pendingCallbacks[id];
      delete pendingCallbacks[id];
      delete pendingTimers[id];
      if (expired) { try { expired({ ok: false, error: "timeout" }); } catch (_) {} }
    }, timeoutMs || 90000);
    return id;
  }

  function settleCb(cbId, payload) {
    var fn = pendingCallbacks[cbId];
    if (pendingTimers[cbId]) { clearTimeout(pendingTimers[cbId]); delete pendingTimers[cbId]; }
    if (fn) { delete pendingCallbacks[cbId]; fn(payload); }
  }

  window.__hmOnPluginOpDone = function (cbId, resJson) {
    var parsed = {};
    try { parsed = typeof resJson === "string" ? JSON.parse(resJson) : (resJson || {}); } catch (_) {}
    settleCb(cbId, parsed);
  };
  window.__hmOnDirectoryPicked = function (cbId, pickedPath) {
    settleCb(cbId, typeof pickedPath === "string" ? pickedPath : "");
  };
  window.__hmResolveMicAccess = function (cbId, status) {
    settleCb(cbId, status === "granted");
  };

  // 2b. Native Android SpeechRecognizer event dispatcher
  var activeSpeechSessions = Object.create(null);
  var speechSeq = 0;
  window.__hmOnNativeSpeechEvent = function (ev) {
    if (!ev || typeof ev !== "object") return;
    var sid = ev.sessionId;
    var handlers = sid ? activeSpeechSessions[sid] : null;
    if (!handlers) return;
    try {
      if (ev.type === "ready") {
        if (handlers.onReady) handlers.onReady();
      } else if (ev.type === "level" || ev.type === "speech_start") {
        if (handlers.onLevel) handlers.onLevel(typeof ev.level === "number" ? ev.level : 0);
      } else if (ev.type === "partial") {
        if (handlers.onPartial) handlers.onPartial(typeof ev.text === "string" ? ev.text : "");
      } else if (ev.type === "final") {
        delete activeSpeechSessions[sid];
        if (handlers.onFinal) handlers.onFinal(typeof ev.text === "string" ? ev.text : "");
      } else if (ev.type === "error") {
        delete activeSpeechSessions[sid];
        if (handlers.onError) handlers.onError(new Error(ev.message || "Android speech recognition failed"));
      }
    } catch (_) {}
  };

  function isNativeSttAvailable() {
    var host = getHost();
    try {
      return Boolean(host && BRIDGE_TOKEN && typeof host.isNativeSpeechAvailable === "function" && host.isNativeSpeechAvailable());
    } catch (_) {
      return false;
    }
  }

  function startNativeSpeech(opts) {
    var host = getHost();
    var o = opts || {};
    if (!host || !BRIDGE_TOKEN || typeof host.startNativeSpeechAuth !== "function") {
      setTimeout(function () {
        if (o.onError) o.onError(new Error("Native Android speech bridge unavailable"));
      }, 0);
      return { stop: function () {}, cancel: function () {} };
    }
    var sid = "hm_stt_" + (++speechSeq) + "_" + Date.now();
    activeSpeechSessions[sid] = {
      onReady: typeof o.onReady === "function" ? o.onReady : null,
      onLevel: typeof o.onLevel === "function" ? o.onLevel : null,
      onPartial: typeof o.onPartial === "function" ? o.onPartial : null,
      onFinal: typeof o.onFinal === "function" ? o.onFinal : null,
      onError: typeof o.onError === "function" ? o.onError : null
    };
    try {
      host.startNativeSpeechAuth(BRIDGE_TOKEN, sid, typeof o.language === "string" ? o.language : "");
    } catch (err) {
      delete activeSpeechSessions[sid];
      setTimeout(function () {
        if (o.onError) o.onError(err instanceof Error ? err : new Error(String(err)));
      }, 0);
    }
    return {
      stop: function () {
        try {
          if (typeof host.stopNativeSpeechAuth === "function") host.stopNativeSpeechAuth(BRIDGE_TOKEN, sid);
        } catch (_) {}
      },
      cancel: function () {
        delete activeSpeechSessions[sid];
        try {
          if (typeof host.cancelNativeSpeechAuth === "function") host.cancelNativeSpeechAuth(BRIDGE_TOKEN, sid);
        } catch (_) {}
      }
    };
  }

  function requestMicrophoneAccessNative() {
    var host = getHost();
    if (!host || typeof host.requestMicAccess !== "function") {
      return Promise.resolve(true);
    }
    try {
      if (typeof host.getMicAccessStatus === "function" && host.getMicAccessStatus() === "granted") {
        return Promise.resolve(true);
      }
    } catch (_) {}
    return new Promise(function (resolve) {
      var cbId = registerCb("hm_mic_", 60000, function (granted) {
        resolve(Boolean(granted));
      });
      try { host.requestMicAccess(cbId); }
      catch (_) { settleCb(cbId, false); }
    });
  }

  // 3. OTA Updater bridge
  var latestRawUpdateState = null;
  var rawUpdaterListeners = [];
  function ensureRawUpdateStateHydrated() {
    if (latestRawUpdateState) return latestRawUpdateState;
    var host = getHost();
    try {
      if (host && typeof host.getUpdateStateJson === "function") {
        latestRawUpdateState = JSON.parse(host.getUpdateStateJson() || '{"type":"idle"}');
      }
    } catch (_) {}
    if (!latestRawUpdateState) latestRawUpdateState = { type: "idle" };
    return latestRawUpdateState;
  }
  window.__hmOnUpdaterStateChanged = function (st) {
    latestRawUpdateState = st || { type: "idle" };
    rawUpdaterListeners.forEach(function (fn) { try { fn(latestRawUpdateState); } catch (_) {} });
  };

  // 4. Native Android ARM64 Plugins catalog
  var cachedCatalogData = null;
  function loadBundledCatalogFallback() {
    var host = getHost();
    try {
      if (host && typeof host.getPluginsCatalogJson === "function") {
        var parsed = JSON.parse(host.getPluginsCatalogJson() || "{}");
        if (Array.isArray(parsed.plugins)) {
          return { plugins: parsed.plugins, source: "bundled", repo: "Yhoanes/antigravity-android-plugins" };
        }
      }
    } catch (_) {}
    return { plugins: [], source: "bundled", repo: "Yhoanes/antigravity-android-plugins" };
  }
  function fetchPluginsCatalog(forceRefresh) {
    if (!forceRefresh && cachedCatalogData && Array.isArray(cachedCatalogData.plugins) && cachedCatalogData.plugins.length > 0) {
      return Promise.resolve(cachedCatalogData);
    }
    var host = getHost();
    if (host && BRIDGE_TOKEN && typeof host.fetchPluginsCatalogAsync === "function") {
      return new Promise(function (resolve) {
        var cbId = registerCb("hm_cat_", 15000, function (res) {
          if (res && Array.isArray(res.plugins) && res.plugins.length > 0) {
            cachedCatalogData = res;
            resolve(res);
          } else {
            var fb = loadBundledCatalogFallback();
            if (!cachedCatalogData) cachedCatalogData = fb;
            resolve(cachedCatalogData);
          }
        });
        try { host.fetchPluginsCatalogAsync(BRIDGE_TOKEN, cbId, Boolean(forceRefresh)); }
        catch (_) { settleCb(cbId, loadBundledCatalogFallback()); }
      });
    }
    var fb = loadBundledCatalogFallback();
    cachedCatalogData = fb;
    return Promise.resolve(fb);
  }
  function listInstalledPlugins() {
    var host = getHost();
    try {
      if (host && BRIDGE_TOKEN && typeof host.listAndroidPluginsAuth === "function") {
        return JSON.parse(host.listAndroidPluginsAuth(BRIDGE_TOKEN) || "{}") || {};
      }
    } catch (_) {}
    return {};
  }

  function openExternalNative(url) {
    var host = getHost();
    if (host && BRIDGE_TOKEN && typeof host.openUrlAuth === "function") {
      try { host.openUrlAuth(BRIDGE_TOKEN, String(url || "")); return; } catch (_) {}
    }
    window.open(url, "_blank", "noopener,noreferrer");
  }

  function postNotificationNative(title, body) {
    var host = getHost();
    if (host && BRIDGE_TOKEN && typeof host.postNotificationAuth === "function") {
      try { host.postNotificationAuth(BRIDGE_TOKEN, String(title || "Hermes Agent"), String(body || ""), "hermes_task"); } catch (_) {}
    }
  }

  function pickDirectoryNative() {
    var host = getHost();
    if (!host || !BRIDGE_TOKEN || typeof host.pickProjectDirectoryAuth !== "function") {
      return Promise.resolve(null);
    }
    return new Promise(function (resolve) {
      var cbId = registerCb("hm_dir_", 120000, function (pickedPath) {
        resolve(typeof pickedPath === "string" && pickedPath.length > 0 ? pickedPath : null);
      });
      try { host.pickProjectDirectoryAuth(BRIDGE_TOKEN, cbId); }
      catch (_) { settleCb(cbId, ""); }
    });
  }

  // 5. Public capability-backed Android platform facade
  window.__HM_ANDROID_PLATFORM__ = {
    getAppVersion: function () {
      var host = getHost();
      try { if (host && typeof host.getAppVersion === "function") return host.getAppVersion() || "1.0.0-r1"; } catch (_) {}
      return "1.0.0-r1";
    },
    pickDirectory: pickDirectoryNative,
    openExternal: openExternalNative,
    onUiReady: function () { signalReady(); },
    postNotification: postNotificationNative,
    isNativeSttAvailable: isNativeSttAvailable,
    startNativeSpeech: startNativeSpeech,
    requestMicrophoneAccess: requestMicrophoneAccessNative,
    isOledEnabled: isOledEnabled,
    setOledEnabled: setOledEnabled,
    onOledChanged: function (cb) {
      if (typeof cb !== "function") return function () {};
      oledListeners.push(cb);
      return function () { var i = oledListeners.indexOf(cb); if (i >= 0) oledListeners.splice(i, 1); };
    },
    getRawUpdateState: ensureRawUpdateStateHydrated,
    onRawUpdateStateChanged: function (cb) {
      if (typeof cb !== "function") return function () {};
      rawUpdaterListeners.push(cb);
      return function () { var i = rawUpdaterListeners.indexOf(cb); if (i >= 0) rawUpdaterListeners.splice(i, 1); };
    },
    checkUpdates: function (manual) {
      var host = getHost();
      if (host && typeof host.checkForAppUpdates === "function") { try { host.checkForAppUpdates(manual !== false); } catch (_) {} }
      return Promise.resolve();
    },
    applyUpdate: function () {
      var host = getHost();
      if (host && BRIDGE_TOKEN && typeof host.applyAppUpdateAuth === "function") { try { host.applyAppUpdateAuth(BRIDGE_TOKEN); } catch (_) {} }
      return Promise.resolve();
    },
    getPluginsCatalog: fetchPluginsCatalog,
    listInstalledPlugins: listInstalledPlugins,
    installPlugin: function (item) {
      var host = getHost();
      if (!host || !BRIDGE_TOKEN || typeof host.installMarketplacePluginAsync !== "function") {
        return Promise.resolve({ ok: false, error: "Bridge unavailable" });
      }
      return new Promise(function (resolve) {
        var cbId = registerCb("hm_plg_", 180000, resolve);
        try {
          host.installMarketplacePluginAsync(
            BRIDGE_TOKEN, cbId,
            String((item && item.name) || ""),
            String((item && item.archiveUrl) || ""),
            String((item && (item.id || item.name)) || ""),
            "android-arm64",
            String((item && item.version) || "1.0.0")
          );
        } catch (err) { settleCb(cbId, { ok: false, error: String(err) }); }
      });
    },
    togglePlugin: function (name, enabled) {
      var host = getHost();
      if (!host || !BRIDGE_TOKEN || typeof host.toggleAndroidPluginAsync !== "function") {
        return Promise.resolve({ ok: false, error: "Bridge unavailable" });
      }
      return new Promise(function (resolve) {
        var cbId = registerCb("hm_tog_", 45000, resolve);
        try { host.toggleAndroidPluginAsync(BRIDGE_TOKEN, cbId, String(name || ""), Boolean(enabled)); }
        catch (err) { settleCb(cbId, { ok: false, error: String(err) }); }
      });
    },
    uninstallPlugin: function (name) {
      var host = getHost();
      if (!host || !BRIDGE_TOKEN || typeof host.uninstallMarketplacePluginAsync !== "function") {
        return Promise.resolve({ ok: false, error: "Bridge unavailable" });
      }
      return new Promise(function (resolve) {
        var cbId = registerCb("hm_del_", 60000, resolve);
        try { host.uninstallMarketplacePluginAsync(BRIDGE_TOKEN, cbId, String(name || "")); }
        catch (err) { settleCb(cbId, { ok: false, error: String(err) }); }
      });
    }
  };

  // 6. Seamlessly enhance Hermes' browserDesktopBridge once React installs window.hermesDesktop
  var bridgeEnhanced = false;
  function enhanceHermesDesktopBridge() {
    if (bridgeEnhanced || !window.hermesDesktop) return;
    bridgeEnhanced = true;
    try {
      var d = window.hermesDesktop;
      d.openExternal = async function (url) { openExternalNative(url); };
      d.requestMicrophoneAccess = async function () { return requestMicrophoneAccessNative(); };
      d.notify = async function (payload) {
        var title = (payload && payload.title) ? payload.title : "Hermes Agent";
        var body = (payload && payload.body) ? payload.body : "";
        postNotificationNative(title, body);
      };
      if (typeof d.pickDirectory === "function" || typeof d.selectFolder === "function") {
        var origPick = d.pickDirectory;
        d.pickDirectory = async function () {
          var picked = await pickDirectoryNative();
          if (picked) return picked;
          return origPick ? origPick.apply(d, arguments) : null;
        };
      }
    } catch (_) {}
  }

  // 7. Mobile CSS & Virtual Viewport Keyboard Adaptation
  function injectMobileCss() {
    if (document.getElementById("hm-android-mobile-css")) return;
    var st = document.createElement("style");
    st.id = "hm-android-mobile-css";
    st.textContent = [
      "button, a, [role='button'], [role='tab'], input, select, textarea { touch-action: manipulation; -webkit-tap-highlight-color: transparent; }",
      "html, body, #root { height: var(--hm-vvh, 100dvh) !important; max-height: var(--hm-vvh, 100dvh) !important; overscroll-behavior: none; }"
    ].join("\n");
    (document.head || document.documentElement).appendChild(st);
  }

  function updateVisualViewport() {
    if (!window.visualViewport) return;
    var h = Math.round(window.visualViewport.height);
    if (h > 120) {
      document.documentElement.style.setProperty("--hm-vvh", h + "px");
    }
  }
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", updateVisualViewport);
    updateVisualViewport();
  }

  // 8. Dismiss native splash once Hermes React mounts
  var uiSignaled = false;
  function signalReady() {
    if (uiSignaled) return;
    var host = getHost();
    if (!host) return;
    uiSignaled = true;
    window.__HM_ANDROID_BOOTED__ = true;
    try { if (typeof host.onUiReady === "function") host.onUiReady(); } catch (_) {}
  }

  function checkRootMounted() {
    enhanceHermesDesktopBridge();
    var root = document.getElementById("root");
    if (!root || !root.childNodes || root.childNodes.length === 0) return false;
    requestAnimationFrame(function () {
      requestAnimationFrame(signalReady);
    });
    return true;
  }

  // 9. Bi-directional theme sync (Hermes Dark / Light + OLED Pure Black)
  var lastVisual = "";
  function syncTheme() {
    var host = getHost();
    if (!host || !document.documentElement) return;
    try {
      applyOledStyle();
      var html = document.documentElement;
      var dataTheme = (html.getAttribute("data-theme") || html.getAttribute("data-color-scheme") || "").toLowerCase();
      var isDark = dataTheme === "dark"
        || html.classList.contains("dark")
        || (dataTheme !== "light" && window.__HM_HOST_THEME__ === "dark");
      var visual = isDark ? (isOledEnabled() ? "oled" : "dark") : "light";
      if (visual !== lastVisual && typeof host.onVisualThemeChanged === "function") {
        lastVisual = visual;
        host.onVisualThemeChanged(visual);
      }
    } catch (_) {}
  }

  // 10. Lifecycle observers
  var domSyncTimer = null;
  var bootMountObs = null;
  function scheduleDomSync() {
    if (domSyncTimer || document.visibilityState === "hidden") return;
    domSyncTimer = setTimeout(function () {
      domSyncTimer = null;
      enhanceHermesDesktopBridge();
      if (!uiSignaled && checkRootMounted() && bootMountObs) {
        try { bootMountObs.disconnect(); } catch (_) {}
        bootMountObs = null;
      }
      syncTheme();
    }, 160);
  }

  function startObservers() {
    injectMobileCss();
    updateVisualViewport();
    syncTheme();
    var alreadyMounted = checkRootMounted();
    if (!alreadyMounted && typeof MutationObserver === "function") {
      var rootEl = document.getElementById("root") || document.documentElement;
      bootMountObs = new MutationObserver(scheduleDomSync);
      bootMountObs.observe(rootEl, { childList: true, subtree: true });
    }
    if (typeof MutationObserver === "function" && document.documentElement) {
      var themeObs = new MutationObserver(syncTheme);
      themeObs.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ["class", "data-theme", "data-color-scheme", "style"]
      });
    }
    var pollCount = 0;
    var bridgePoll = setInterval(function () {
      enhanceHermesDesktopBridge();
      if (bridgeEnhanced || ++pollCount > 40) clearInterval(bridgePoll);
    }, 150);
    setTimeout(signalReady, 7000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", startObservers, { once: true });
  } else {
    startObservers();
  }
})();
