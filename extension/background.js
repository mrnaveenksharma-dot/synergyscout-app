// SynergyScout LinkedIn Assistant — background service worker (MV3).
//
// This is the hub. It never scrapes and never sends anything on its own. It:
//   1. Receives a "draft" from the web app (candidate + AI message + profile URL).
//   2. Opens the candidate's LinkedIn profile in a new tab and remembers the draft.
//   3. The LinkedIn content script pre-fills the box; YOU press Send.
//   4. When the content script reports a send, this calls the SynergyScout
//      backend's existing /send endpoint to record it (channel = LINKEDIN).
//
// No background polling of the inbox ever happens here — reply syncing is a
// separate, user-initiated action.

const DEFAULTS = {
  // Where the SynergyScout backend API lives. Overridable from the popup.
  apiBaseUrl: "http://localhost:8000/api/v1",
};

// Pending drafts keyed by the LinkedIn tab id we opened for them. Held in
// memory; if the worker is torn down we also mirror to chrome.storage.session.
const pending = new Map();

async function getApiBaseUrl() {
  const { apiBaseUrl } = await chrome.storage.local.get("apiBaseUrl");
  return (apiBaseUrl || DEFAULTS.apiBaseUrl).replace(/\/+$/, "");
}

async function savePending(tabId, draft) {
  pending.set(tabId, draft);
  const all = Object.fromEntries(pending);
  await chrome.storage.session.set({ pending: all });
}

async function loadPending(tabId) {
  if (pending.has(tabId)) return pending.get(tabId);
  const { pending: stored } = await chrome.storage.session.get("pending");
  if (stored && stored[tabId]) {
    pending.set(tabId, stored[tabId]);
    return stored[tabId];
  }
  return null;
}

async function clearPending(tabId) {
  pending.delete(tabId);
  const all = Object.fromEntries(pending);
  await chrome.storage.session.set({ pending: all });
}

// Return the draft for the content script that just loaded. Normally the draft
// is keyed to the tab we opened, so an exact tab-id match wins. But two things
// can break that match, and both would leave the user staring at an empty box:
//   * A race — the LinkedIn page can finish loading and ask GET_DRAFT before
//     savePending() has run. So if the tab id isn't found yet, we wait briefly
//     and look again.
//   * A tab-id mismatch — if the draft ever got stored against a different tab,
//     we fall back to matching the tab's current profile URL instead.
async function getDraftForTab(tab) {
  if (!tab) return null;
  // Exact tab-id match, with a short retry to cover the load-vs-save race.
  for (let i = 0; i < 6; i++) {
    const hit = await loadPending(tab.id);
    if (hit) return hit;
    await new Promise((r) => setTimeout(r, 300));
  }
  // Fall back to matching by profile URL across all pending drafts.
  const { pending: stored } = await chrome.storage.session.get("pending");
  if (stored && tab.url) {
    const here = normalizeProfileUrl(tab.url);
    for (const [key, draft] of Object.entries(stored)) {
      if (draft && draft.profileUrl && normalizeProfileUrl(draft.profileUrl) === here) {
        // Re-key it to this tab so send-recording and cleanup work normally.
        pending.set(tab.id, draft);
        pending.delete(Number(key));
        await chrome.storage.session.set({ pending: Object.fromEntries(pending) });
        return draft;
      }
    }
  }
  return null;
}

// Turn a LinkedIn profile URL into a canonical "/in/<slug>/" form so we open a
// clean tab even if the web app passes a URL with query params or a trailing
// path segment.
function normalizeProfileUrl(url) {
  try {
    const u = new URL(url);
    const m = u.pathname.match(/\/in\/[^/]+/);
    if (m) return `https://www.linkedin.com${m[0]}/`;
    return u.origin + u.pathname;
  } catch {
    return url;
  }
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  handleMessage(msg, sender).then(sendResponse).catch((err) => {
    console.error("[SynergyScout] background error", err);
    sendResponse({ ok: false, error: String(err && err.message ? err.message : err) });
  });
  return true; // keep the channel open for the async response
});

async function handleMessage(msg, sender) {
  switch (msg && msg.type) {
    case "OPEN_AND_PREFILL":
      return openAndPrefill(msg.payload);
    case "GET_DRAFT":
      // The LinkedIn content script asks: do you have a draft for my tab?
      return { ok: true, draft: await getDraftForTab(sender.tab) };
    case "SEND_CONFIRMED":
      return recordSend(sender.tab.id, msg.payload);
    case "SYNC_REPLIES":
      return syncReplies(msg.payload);
    case "READ_INBOX":
      return readInbox();
    case "PING":
      return { ok: true, apiBaseUrl: await getApiBaseUrl() };
    default:
      return { ok: false, error: `unknown message type: ${msg && msg.type}` };
  }
}

async function openAndPrefill(payload) {
  const url = normalizeProfileUrl(payload.profileUrl);
  const tab = await chrome.tabs.create({ url, active: true });
  await savePending(tab.id, {
    jobId: payload.jobId,
    candidateId: payload.candidateId,
    candidateName: payload.candidateName || "",
    message: payload.message || "",
    profileUrl: url,
    apiBaseUrl: await getApiBaseUrl(),
  });
  return { ok: true, tabId: tab.id };
}

// The user pressed Send on LinkedIn. Record it against the backend so the
// candidate advances NOT_CONTACTED -> CONTACTED and the follow-up cadence
// starts, exactly as the in-app "Mark as sent (LinkedIn)" path already does.
async function recordSend(tabId, payload) {
  const draft = await loadPending(tabId);
  if (!draft) return { ok: false, error: "no pending draft for this tab" };
  const base = draft.apiBaseUrl || (await getApiBaseUrl());
  const res = await fetch(
    `${base}/jobs/${encodeURIComponent(draft.jobId)}/candidates/${encodeURIComponent(draft.candidateId)}/send`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({
        channel: "LINKEDIN",
        body: payload.body || draft.message,
      }),
    },
  );
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    return { ok: false, error: `backend ${res.status}: ${text.slice(0, 200)}` };
  }
  await clearPending(tabId);
  return { ok: true, event: await res.json().catch(() => null) };
}

// Reply sync: the LinkedIn content script has read the currently-rendered
// inbox threads (only what is already on screen). Forward each matched reply to
// the backend's /reply endpoint. Matching candidate ids is done in the web app
// review step, so here we just relay what was confirmed.
async function syncReplies(payload) {
  const base = await getApiBaseUrl();
  const results = [];
  for (const item of payload.replies || []) {
    try {
      const res = await fetch(
        `${base}/jobs/${encodeURIComponent(item.jobId)}/candidates/${encodeURIComponent(item.candidateId)}/reply`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ text: item.text, channel: "LINKEDIN" }),
        },
      );
      results.push({ candidateId: item.candidateId, ok: res.ok });
    } catch (err) {
      results.push({ candidateId: item.candidateId, ok: false, error: String(err) });
    }
  }
  return { ok: true, results };
}

// Reply sync, step 1: read whatever threads are currently rendered in the
// user's open LinkedIn messages tab. Triggered from the web app's "Sync
// replies" button. Foreground + user-initiated only — we ask the LinkedIn
// content script for the on-screen threads; it never scrolls or paginates.
async function readInbox() {
  const tabs = await chrome.tabs.query({ url: "https://*.linkedin.com/*" });
  if (!tabs.length) {
    return {
      ok: false,
      error: "Open your LinkedIn messages tab first, then try again.",
    };
  }
  // Prefer a tab that's actually on the messaging screen; fall back to the
  // first LinkedIn tab so the user still gets a clear "no threads" message.
  const target =
    tabs.find((t) => t.url && t.url.includes("/messaging")) || tabs[0];
  try {
    const resp = await chrome.tabs.sendMessage(target.id, { type: "READ_INBOX" });
    if (!resp || !resp.ok) {
      return {
        ok: false,
        error: "Couldn't read the inbox — reload the LinkedIn tab and retry.",
      };
    }
    return { ok: true, threads: resp.threads || [] };
  } catch {
    return {
      ok: false,
      error: "Couldn't reach the LinkedIn tab — reload it and retry.",
    };
  }
}

chrome.tabs.onRemoved.addListener((tabId) => {
  clearPending(tabId);
});