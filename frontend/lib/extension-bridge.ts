"use client";

// Bridge between the SynergyScout web app and the browser extension.
//
// The extension injects a content script into this page that listens for
// window.postMessage calls from us and relays them to its background worker.
// If the extension isn't installed, `isExtensionReady()` stays false and the
// UI falls back to the manual "I sent it on LinkedIn" flow.

const APP_SOURCE = "synergyscout-app";
const EXT_SOURCE = "synergyscout-extension";

let extensionReady = false;

if (typeof window !== "undefined") {
  window.addEventListener("message", (event) => {
    if (event.source !== window) return;
    const data = event.data;
    if (data && data.source === EXT_SOURCE && data.type === "EXTENSION_READY") {
      extensionReady = true;
    }
  });

  // Two-way handshake. The extension announces itself only at page load (0/1/3s).
  // If this module loads later — which it does whenever you navigate to a
  // candidate page a few seconds after the app opened — those announcements are
  // already gone and we'd never learn the extension is installed. So we also
  // *ask*: post a ping now (and a couple more shortly after, in case the
  // extension's content script is still spinning up), and the extension replies
  // with EXTENSION_READY. Without this, `isExtensionReady()` can stay false and
  // the UI falls back to a plain "Open LinkedIn profile" link that skips the
  // draft entirely.
  const ping = () =>
    window.postMessage({ source: APP_SOURCE, type: "APP_READY" }, "*");
  ping();
  setTimeout(ping, 500);
  setTimeout(ping, 1500);
}

export function isExtensionReady(): boolean {
  return extensionReady;
}

interface OpenDraftPayload {
  jobId: string;
  candidateId: string;
  candidateName: string;
  profileUrl: string;
  message: string;
}

// Ask the extension to open the candidate's LinkedIn profile and pre-fill the
// AI-drafted message. Resolves with the extension's result, or rejects if the
// extension doesn't answer within the timeout (treat as "not installed").
export function openLinkedInDraft(payload: OpenDraftPayload): Promise<{ ok: boolean; error?: string }> {
  return roundtrip("OPEN_LINKEDIN_DRAFT", "OPEN_LINKEDIN_DRAFT_RESULT", payload);
}

export interface SyncReplyItem {
  jobId: string;
  candidateId: string;
  text: string;
}

export function syncReplies(replies: SyncReplyItem[]): Promise<{ ok: boolean; results?: unknown[] }> {
  return roundtrip("SYNC_REPLIES", "SYNC_REPLIES_RESULT", { replies });
}

export interface InboxThread {
  name: string;
  snippet: string;
}

// Ask the extension to read whatever message threads are currently on screen in
// the user's open LinkedIn messages tab. Foreground + user-initiated only — the
// extension never scrolls, paginates, or polls. Rejects (treated as "not
// installed" or "no LinkedIn tab open") if the extension doesn't answer.
export function readLinkedInInbox(): Promise<{
  ok: boolean;
  threads?: InboxThread[];
  error?: string;
}> {
  return roundtrip("READ_INBOX", "READ_INBOX_RESULT", {});
}

function roundtrip(
  requestType: string,
  responseType: string,
  payload: unknown,
  timeoutMs = 8000,
): Promise<{ ok: boolean; error?: string; results?: unknown[]; threads?: InboxThread[] }> {
  return new Promise((resolve, reject) => {
    if (typeof window === "undefined") {
      reject(new Error("not in a browser"));
      return;
    }
    const requestId = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    const timer = setTimeout(() => {
      window.removeEventListener("message", onMessage);
      reject(new Error("extension did not respond — is it installed?"));
    }, timeoutMs);

    function onMessage(event: MessageEvent) {
      if (event.source !== window) return;
      const data = event.data;
      if (
        data &&
        data.source === EXT_SOURCE &&
        data.type === responseType &&
        data.requestId === requestId
      ) {
        clearTimeout(timer);
        window.removeEventListener("message", onMessage);
        resolve(data.result || { ok: false, error: "empty result" });
      }
    }

    window.addEventListener("message", onMessage);
    window.postMessage({ source: APP_SOURCE, type: requestType, requestId, payload }, "*");
  });
}
