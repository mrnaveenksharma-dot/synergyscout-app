// SynergyScout — content script that runs on linkedin.com.
//
// Responsibilities (all foreground, all user-driven):
//   1. On load, ask the background worker whether this tab has a pending draft.
//   2. If so, wait for the message/connect UI, then PRE-FILL the AI draft into
//      the compose box. It never clicks Send — the user does that.
//   3. Watch for the user pressing Send (the compose box empties / closes) and
//      tell the background worker so it can record the send in SynergyScout.
//   4. On demand (from the popup), read the currently-rendered inbox threads so
//      the user can sync replies. No background scraping, no auto-scroll.
//
// LinkedIn's DOM changes often, so every selector is defensive and we degrade
// to a floating helper card ("Copy message") rather than failing silently.

(() => {
  const TAG = "[SynergyScout]";
  let draft = null;
  let prefilled = false;
  let sendWatcher = null;
  let prefillObserver = null;
  let filledBox = null;
  // The last editable box the user clicked into. The "Fill note now" button in
  // our banner uses this, because clicking the button itself moves focus off
  // the note box — so we have to remember where the cursor just was.
  let lastFocusedBox = null;

  // LinkedIn caps a connection-invite note at 200 characters. A normal message
  // has no such limit, so we only truncate when the box actually enforces one.
  const INVITE_NOTE_LIMIT = 200;

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  function log(...args) {
    console.debug(TAG, ...args);
  }

  // --- Element discovery -------------------------------------------------

  // The editable box for a connection note or a direct message. LinkedIn uses a
  // few different widgets; try the most specific first. The connection-invite
  // "Add a note to your invitation" modal is the common case for free accounts.
  //
  // We scan ALL matches for every selector (not just the first), because
  // LinkedIn often leaves a hidden/off-screen messaging composer textarea in the
  // page. querySelector() would return that stale one, fail the visibility test,
  // and skip the selector — missing the visible note box sitting right next to
  // it. querySelectorAll + "first visible wins" avoids that trap.
  function findComposeBox() {
    const candidates = [
      // Connect-with-note modal ("Add a note to your invitation")
      "textarea#custom-message",
      'textarea[name="message"]',
      'textarea[id*="custom-message"]',
      ".send-invite textarea",
      ".artdeco-modal textarea",
      'div[role="dialog"] textarea',
      // Messaging thread composer (contenteditable)
      'div.msg-form__contenteditable[contenteditable="true"]',
      'div[role="textbox"][contenteditable="true"]',
      "textarea",
    ];
    for (const sel of candidates) {
      const matches = queryAllDeep(sel);
      for (const el of matches) {
        if (el && isVisible(el)) return el;
      }
    }
    return null;
  }

  // querySelectorAll that also descends into open shadow roots, so a note box
  // rendered inside a web component still gets found. Returns a flat array.
  function queryAllDeep(selector, root = document) {
    const found = [];
    try {
      root.querySelectorAll(selector).forEach((el) => found.push(el));
    } catch (_) {
      /* invalid selector for this root — ignore */
    }
    // Walk into any shadow roots and repeat.
    const hosts = root.querySelectorAll ? root.querySelectorAll("*") : [];
    hosts.forEach((node) => {
      if (node.shadowRoot) {
        queryAllDeep(selector, node.shadowRoot).forEach((el) => found.push(el));
      }
    });
    return found;
  }

  function isVisible(el) {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== "hidden";
  }

  // Set the value in a way React/LinkedIn will actually notice. If the box
  // enforces a maxlength (the invite note is capped at 200), respect it.
  function setComposeValue(el, text) {
    if (el.tagName === "TEXTAREA" || el.tagName === "INPUT") {
      let value = text;
      const max = parseInt(el.getAttribute("maxlength"), 10);
      const limit = Number.isFinite(max) && max > 0 ? max : INVITE_NOTE_LIMIT;
      // Only truncate for the short invite note; long message boxes have no
      // maxlength attribute, so we leave those untouched.
      if (Number.isFinite(max) && max > 0 && value.length > limit) {
        value = value.slice(0, limit);
      }
      const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      const setter = Object.getOwnPropertyDescriptor(proto, "value").set;
      setter.call(el, value);
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    } else {
      // contenteditable
      el.focus();
      el.textContent = text;
      el.dispatchEvent(new InputEvent("input", { bubbles: true }));
    }
  }

  function readComposeValue(el) {
    if (!el) return "";
    return (el.tagName === "TEXTAREA" || el.tagName === "INPUT")
      ? el.value
      : el.textContent || "";
  }

  // --- Prefill flow ------------------------------------------------------

  async function tryPrefill() {
    if (prefilled || !draft || !draft.message) return;
    const box = findComposeBox();
    if (!box) return;
    setComposeValue(box, draft.message);
    prefilled = true;
    filledBox = box;
    log("pre-filled draft for", draft.candidateName);
    showReadyBanner();
    watchForSend(box);
  }

  // The compose box often appears only after the user clicks Connect → "Add a
  // note," which can be long after page load. Keep watching the DOM (foreground,
  // user-triggered) until the box shows up, then pre-fill it once.
  function watchForComposeBox() {
    if (prefillObserver) prefillObserver.disconnect();
    prefillObserver = new MutationObserver(() => {
      if (prefilled) {
        prefillObserver.disconnect();
        prefillObserver = null;
        return;
      }
      tryPrefill();
    });
    prefillObserver.observe(document.body, { childList: true, subtree: true });
  }

  // Belt-and-braces: the moment the user clicks INTO a note/message box, fill
  // that exact element. This sidesteps any selector-matching guesswork — we
  // don't have to correctly identify the box in advance; whatever the user
  // focuses, if it's an editable compose/note field and still empty, we fill it.
  function watchForFocus() {
    document.addEventListener(
      "focusin",
      (e) => {
        const el = e.target;
        if (!el || !isComposeLike(el)) return;
        // Always remember the last editable box the user touched, so the
        // manual "Fill note now" button has a target even after focus moves.
        lastFocusedBox = el;
        if (prefilled || !draft || !draft.message) return;
        if (readComposeValue(el).trim().length > 0) return; // don't clobber
        setComposeValue(el, draft.message);
        prefilled = true;
        filledBox = el;
        log("pre-filled draft on focus for", draft.candidateName);
        showReadyBanner();
        watchForSend(el);
      },
      true,
    );
  }

  // Manually fill the drafted message into the box the user last clicked, or
  // the best compose box we can find. Triggered by the banner button and by a
  // FILL_NOW message from the popup. Human-in-the-loop is preserved: we only
  // put text in the box, we never press Send.
  function fillNow() {
    if (!draft || !draft.message) {
      showBanner("No drafted message is loaded for this tab. Re-open this candidate from SynergyScout’s “Message on LinkedIn” button.", "warn");
      return false;
    }
    const box =
      (lastFocusedBox && isVisible(lastFocusedBox) && lastFocusedBox) ||
      (filledBox && isVisible(filledBox) && filledBox) ||
      findComposeBox() ||
      // Last resort: any visible textarea on the page (the invite-note box is a
      // textarea). This fires when focus tracking missed it — e.g. LinkedIn
      // rendered the box inside a web component and the focus event was
      // retargeted to the host, so we never recorded the textarea itself.
      queryAllDeep("textarea").find(isVisible) ||
      null;
    if (!box) {
      showBanner("Couldn’t find LinkedIn’s note box. Make sure the “Add a note” box is open on screen, then press “Fill note now.”", "warn");
      return false;
    }
    setComposeValue(box, draft.message);
    prefilled = true;
    filledBox = box;
    log("manually filled draft for", draft.candidateName);
    showReadyBanner();
    watchForSend(box);
    return true;
  }

  // Is this element an editable box we'd want to fill? A textarea (the invite
  // note or older composers) or a contenteditable message field. We exclude
  // plain <input> elements so we never touch the search bar.
  function isComposeLike(el) {
    if (el.tagName === "TEXTAREA") return true;
    if (
      el.getAttribute &&
      el.getAttribute("contenteditable") === "true" &&
      (el.matches(".msg-form__contenteditable") ||
        el.getAttribute("role") === "textbox")
    ) {
      return true;
    }
    return false;
  }

  // Detect the send: once the box had our text and then becomes empty or is
  // removed from the DOM, treat it as sent. This is heuristic but safe — a
  // false positive only records an extra "sent" the user can undo in the app.
  function watchForSend(box) {
    if (sendWatcher) sendWatcher.disconnect();
    const sentBody = readComposeValue(box);
    let hadText = sentBody.trim().length > 0;

    const check = () => {
      const stillThere = document.body.contains(box);
      const now = readComposeValue(box).trim();
      if (hadText && (!stillThere || now.length === 0)) {
        report(sentBody);
        if (sendWatcher) sendWatcher.disconnect();
        sendWatcher = null;
      }
      if (now.length > 0) hadText = true;
    };

    sendWatcher = new MutationObserver(check);
    sendWatcher.observe(document.body, { childList: true, subtree: true, characterData: true });
    // Also catch the click on any button that looks like Send/Connect.
    document.addEventListener("click", (e) => {
      const btn = e.target.closest && e.target.closest("button");
      if (!btn) return;
      const label = (btn.textContent || btn.getAttribute("aria-label") || "").toLowerCase();
      if (/\bsend\b|\bconnect\b/.test(label)) setTimeout(check, 400);
    }, true);
  }

  function report(body) {
    log("send detected — reporting to SynergyScout");
    chrome.runtime.sendMessage(
      { type: "SEND_CONFIRMED", payload: { body } },
      (resp) => {
        if (resp && resp.ok) {
          showBanner("✓ Recorded in SynergyScout — candidate marked as contacted.", "ok");
        } else {
          showBanner(
            `Couldn't record the send automatically${resp && resp.error ? ` (${resp.error})` : ""}. You can mark it manually in the app.`,
            "warn",
          );
        }
      },
    );
  }

  // --- Inbox reading (user-initiated only) -------------------------------

  // Read whatever message threads are currently rendered in the inbox. We do
  // NOT scroll or paginate — only what the user already has on screen.
  function readVisibleInbox() {
    const threads = [];
    const items = document.querySelectorAll(
      ".msg-conversation-listitem, li.msg-conversations-container__convo-item",
    );
    items.forEach((li) => {
      const nameEl = li.querySelector(
        ".msg-conversation-listitem__participant-names, .msg-conversation-card__participant-names",
      );
      const snippetEl = li.querySelector(
        ".msg-conversation-card__message-snippet, .msg-conversation-listitem__message-snippet-body",
      );
      const name = nameEl ? nameEl.textContent.trim() : "";
      const snippet = snippetEl ? snippetEl.textContent.trim() : "";
      if (name) threads.push({ name, snippet });
    });
    return threads;
  }

  // --- UI banner ---------------------------------------------------------

  function showBanner(text, tone = "info") {
    let el = document.getElementById("synergyscout-banner");
    if (!el) {
      el = document.createElement("div");
      el.id = "synergyscout-banner";
      el.style.cssText = [
        "position:fixed", "z-index:99999", "bottom:20px", "right:20px",
        "max-width:340px", "padding:14px 16px", "border-radius:12px",
        "font:13px/1.5 -apple-system,Segoe UI,Roboto,sans-serif",
        "box-shadow:0 8px 30px rgba(0,0,0,.18)", "color:#1a1a1a",
      ].join(";");
      document.body.appendChild(el);
    }
    const bg = tone === "ok" ? "#e7f4ec" : tone === "warn" ? "#fdf1e3" : "#f4f1ea";
    const border = tone === "ok" ? "#2a5a4b" : tone === "warn" ? "#c9852b" : "#2a5a4b";
    el.style.background = bg;
    el.style.border = `1px solid ${border}`;
    el.innerHTML = `<strong style="color:${border}">SynergyScout</strong><br>${text}`;
    clearTimeout(el._timer);
    if (tone === "ok") el._timer = setTimeout(() => el.remove(), 6000);
  }

  // The banner shown once a draft is loaded: instructions plus a manual
  // "Fill note now" button. The button never sends — it only inserts text.
  function showReadyBanner() {
    const name = draft && draft.candidateName ? escapeHtml(draft.candidateName) : "this candidate";
    showBanner(
      `Message ready for ${name}.<br>` +
        `Click inside LinkedIn’s note box, then press <b>Fill note now</b> if it doesn’t fill on its own. ` +
        `Review it and press LinkedIn’s <b>Send</b> — SynergyScout records it automatically.` +
        `<br><br><button id="synergyscout-fill" style="cursor:pointer;background:#2a5a4b;color:#fff;border:0;border-radius:8px;padding:7px 12px;font:600 12px/1 -apple-system,Segoe UI,Roboto,sans-serif">Fill note now</button>`,
    );
    const btn = document.getElementById("synergyscout-fill");
    if (btn) btn.addEventListener("click", () => fillNow());
  }

  // --- Message routing ---------------------------------------------------

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg && msg.type === "READ_INBOX") {
      sendResponse({ ok: true, threads: readVisibleInbox() });
      return true;
    }
    if (msg && msg.type === "FILL_NOW") {
      sendResponse({ ok: fillNow(), hasDraft: !!(draft && draft.message) });
      return true;
    }
    return false;
  });

  async function init() {
    const resp = await chrome.runtime.sendMessage({ type: "GET_DRAFT" }).catch(() => null);
    if (!resp || !resp.ok || !resp.draft) {
      log("no pending draft for this tab");
      return;
    }
    draft = resp.draft;
    log("draft received; waiting for compose box…");
    // Show the helper banner (with the manual "Fill note now" button) right
    // away, so the user always has a reliable way to insert the message even if
    // auto-detect misses LinkedIn's latest markup.
    showReadyBanner();
    // Fill whatever editable box the user clicks into (works even if our
    // selectors don't recognise LinkedIn's latest markup).
    watchForFocus();
    // Also keep watching the DOM so a box that appears already-focused, or one
    // the user doesn't click, still gets filled.
    watchForComposeBox();
    // Poll for the compose box for up to ~30s (opening a chat is a click away).
    for (let i = 0; i < 60 && !prefilled; i++) {
      await tryPrefill();
      if (prefilled) break;
      await sleep(500);
    }
    // If auto-detect never fired, the banner (already shown) still offers the
    // manual "Fill note now" button, so there's nothing more to do here.
  }

  function escapeHtml(s) {
    return (s || "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
