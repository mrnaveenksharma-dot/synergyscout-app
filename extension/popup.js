// SynergyScout popup: set the backend URL and trigger a foreground reply sync.

const apiInput = document.getElementById("api");
const statusEl = document.getElementById("status");

function setStatus(text, tone = "") {
  statusEl.textContent = text;
  statusEl.className = "status " + tone;
}

async function load() {
  const { apiBaseUrl } = await chrome.storage.local.get("apiBaseUrl");
  apiInput.value = apiBaseUrl || "http://localhost:8000/api/v1";
}

document.getElementById("save").addEventListener("click", async () => {
  const url = apiInput.value.trim().replace(/\/+$/, "");
  await chrome.storage.local.set({ apiBaseUrl: url });
  setStatus("Saved.", "ok");
});

// Manually fill the drafted message into the note box on the active LinkedIn
// tab. This is the reliable fallback when auto-detect misses LinkedIn's markup.
// It only inserts text — the user still presses Send.
document.getElementById("fill").addEventListener("click", async () => {
  setStatus("Filling the note box…");
  const [linkedinTab] = await chrome.tabs.query({
    active: true,
    url: "https://*.linkedin.com/*",
  });
  if (!linkedinTab) {
    setStatus("Open the candidate's LinkedIn page first (via SynergyScout), then click inside the note box.", "warn");
    return;
  }
  chrome.tabs.sendMessage(linkedinTab.id, { type: "FILL_NOW" }, (resp) => {
    if (chrome.runtime.lastError || !resp) {
      setStatus("Couldn't reach the page — reload the LinkedIn tab and retry.", "warn");
      return;
    }
    if (resp.ok) {
      setStatus("Filled. Review it on the page, then press LinkedIn's Send.", "ok");
    } else if (!resp.hasDraft) {
      setStatus("No draft loaded for this tab. Re-open the candidate from SynergyScout's \"Message on LinkedIn\" button.", "warn");
    } else {
      setStatus("Click inside LinkedIn's note box first, then press Fill again.", "warn");
    }
  });
});

// Reply sync: read the visible inbox on the active LinkedIn tab, then hand the
// threads to the web app tab so the user can review-and-match before anything
// is written to the backend.
document.getElementById("sync").addEventListener("click", async () => {
  setStatus("Reading visible messages…");
  const [linkedinTab] = await chrome.tabs.query({
    active: true,
    url: "https://*.linkedin.com/*",
  });
  if (!linkedinTab) {
    setStatus("Open your LinkedIn messages tab first, then click Sync.", "warn");
    return;
  }
  chrome.tabs.sendMessage(linkedinTab.id, { type: "READ_INBOX" }, async (resp) => {
    if (chrome.runtime.lastError || !resp || !resp.ok) {
      setStatus("Couldn't read the inbox — reload the LinkedIn tab and retry.", "warn");
      return;
    }
    const threads = resp.threads || [];
    if (threads.length === 0) {
      setStatus("No message threads visible on screen right now.", "warn");
      return;
    }
    // Stash for the web app to pick up on its next review screen.
    await chrome.storage.local.set({ lastInboxRead: { at: Date.now(), threads } });
    setStatus(`Read ${threads.length} visible thread(s). Open SynergyScout → Sync replies to review and match.`, "ok");
  });
});

load();
