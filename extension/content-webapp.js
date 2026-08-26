// SynergyScout — content script that runs on the SynergyScout web app.
//
// The web app can't talk to the extension directly, so it posts a window
// message; this script (which shares the page but runs in the extension world)
// relays it to the background worker. This is the "postMessage bridge".
//
// The web app calls:
//   window.postMessage({ source: "synergyscout-app", type: "OPEN_LINKEDIN_DRAFT",
//                        payload: { jobId, candidateId, candidateName,
//                                   profileUrl, message } }, "*")
//
// We also announce our presence so the app can show the "Message on LinkedIn"
// button only when the extension is installed.

(() => {
  const APP_SOURCE = "synergyscout-app";
  const EXT_SOURCE = "synergyscout-extension";

  // ---------------------------------------------------------------------------
  // Why this file is defensive:
  //
  // When the extension is reloaded (the "reload" button on chrome://extensions,
  // or a Chrome auto-update) WITHOUT refreshing this tab, the copy of this
  // script already on the page becomes "orphaned": Chrome tears down its link to
  // the extension and `chrome.runtime` becomes undefined. Any
  // `chrome.runtime.sendMessage` then throws "Cannot read properties of
  // undefined (reading 'sendMessage')", no reply is posted back, and the app
  // hangs forever on "extension did not respond — is it installed?".
  //
  // So: before every call we check the link is still alive, we wrap the call in
  // try/catch, we check chrome.runtime.lastError inside the callback, and we
  // ALWAYS post a result back to the app — success or failure — so it never
  // hangs and can tell the user exactly what to do (refresh the page).
  // ---------------------------------------------------------------------------

  // True only while this script can still reach the extension. Reading
  // chrome.runtime.id is the reliable liveness check: it's a truthy string
  // while the link is alive and undefined once the context is invalidated.
  const isExtensionAlive = () => {
    try {
      return Boolean(chrome && chrome.runtime && chrome.runtime.id);
    } catch {
      return false;
    }
  };

  const RELOAD_HINT =
    "The SynergyScout extension was updated or reloaded. Please refresh this page to reconnect.";

  // Send a message to the background worker and hand the reply (or a clear
  // error) to `onResult`. This NEVER throws and ALWAYS calls onResult exactly
  // once, so the caller can always answer the web app.
  const sendToBackground = (message, onResult) => {
    if (!isExtensionAlive()) {
      onResult({ ok: false, error: RELOAD_HINT, needsRefresh: true });
      return;
    }
    try {
      chrome.runtime.sendMessage(message, (resp) => {
        // lastError must be read inside the callback or Chrome logs it as
        // "unchecked". It fires when the worker went away mid-flight.
        const lastError = chrome.runtime.lastError;
        if (lastError) {
          onResult({
            ok: false,
            error: RELOAD_HINT,
            needsRefresh: true,
            detail: lastError.message,
          });
          return;
        }
        onResult(resp);
      });
    } catch (err) {
      // The link died between the liveness check and the call.
      onResult({
        ok: false,
        error: RELOAD_HINT,
        needsRefresh: true,
        detail: String(err && err.message ? err.message : err),
      });
    }
  };

  // Post a reply back to the web app, echoing the requestId it sent.
  const reply = (type, requestId, result) =>
    window.postMessage({ source: EXT_SOURCE, type, requestId, result }, "*");

  window.addEventListener("message", (event) => {
    if (event.source !== window) return;
    const data = event.data;
    if (!data || data.source !== APP_SOURCE) return;

    if (data.type === "OPEN_LINKEDIN_DRAFT") {
      sendToBackground({ type: "OPEN_AND_PREFILL", payload: data.payload }, (resp) =>
        reply("OPEN_LINKEDIN_DRAFT_RESULT", data.requestId, resp),
      );
    }

    if (data.type === "SYNC_REPLIES") {
      sendToBackground({ type: "SYNC_REPLIES", payload: data.payload }, (resp) =>
        reply("SYNC_REPLIES_RESULT", data.requestId, resp),
      );
    }

    if (data.type === "READ_INBOX") {
      sendToBackground({ type: "READ_INBOX" }, (resp) =>
        reply("READ_INBOX_RESULT", data.requestId, resp),
      );
    }

    // The app may load this bridge AFTER our load-time announcements are gone
    // (e.g. navigating to a candidate page seconds later). It pings APP_READY;
    // we answer immediately so it learns the extension is installed.
    if (data.type === "APP_READY") {
      announce();
    }
  });

  // Announce presence (repeat a few times in case the app mounts late). We only
  // announce while the link is alive: an orphaned script must NOT claim the
  // extension is ready, or the app would show the button and then hang.
  const announce = () => {
    if (!isExtensionAlive()) return;
    window.postMessage(
      { source: EXT_SOURCE, type: "EXTENSION_READY", version: "0.1.0" },
      "*",
    );
  };
  announce();
  setTimeout(announce, 1000);
  setTimeout(announce, 3000);
})();
