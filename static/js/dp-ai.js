/* DairyPro AI assistant chat window.
 *
 * - Messages are rendered with textContent / DOM nodes only (never innerHTML
 *   with server text), so an answer can never inject markup.
 * - The conversation is kept in sessionStorage for this tab, keyed by dairy
 *   and user, so it survives page navigation but never another login.
 * - The server decides the dairy from the session; the client sends only
 *   the message (and a customer choice after "which customer?").
 */
(function () {
  "use strict";

  var aiButton = document.getElementById("dairyAiButton");
  var aiChat = document.getElementById("dairyAiChat");
  var aiClose = document.getElementById("dairyAiClose");
  var aiClear = document.getElementById("dairyAiClear");
  var input = document.getElementById("dairyAiInput");
  var sendButton = document.getElementById("dairyAiSend");
  var messages = document.getElementById("dairyAiMessages");
  var typing = document.getElementById("dairyAiTyping");
  var chips = document.getElementById("dairyAiSuggestions");

  if (!aiButton || !aiChat || !aiClose || !input || !sendButton || !messages || !typing) {
    return;
  }

  var tr = typeof window.t === "function" ? window.t : function (s) { return s; };
  var STORE_KEY = "dpAi:v2:" + (aiChat.getAttribute("data-tenant") || "") + ":" +
                  (aiChat.getAttribute("data-actor") || "");
  var MAX_STORED = 40;
  var busy = false;
  var history = [];

  /* ---------------------------------------------------------- storage */
  function load() {
    try {
      // drop conversations of any other login in this tab
      for (var i = sessionStorage.length - 1; i >= 0; i--) {
        var k = sessionStorage.key(i);
        if (k && k.indexOf("dpAi:") === 0 && k !== STORE_KEY) { sessionStorage.removeItem(k); }
      }
      var raw = sessionStorage.getItem(STORE_KEY);
      history = raw ? (JSON.parse(raw) || []) : [];
    } catch (e) { history = []; }
  }

  function save() {
    try { sessionStorage.setItem(STORE_KEY, JSON.stringify(history.slice(-MAX_STORED))); } catch (e) {}
  }

  function clearStore() {
    history = [];
    try { sessionStorage.removeItem(STORE_KEY); } catch (e) {}
  }

  /* ---------------------------------------------------------- helpers */
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) { n.className = cls; }
    if (text !== undefined && text !== null) { n.textContent = String(text); }
    return n;
  }

  function scrollMessages() { messages.scrollTop = messages.scrollHeight; }

  function setBusy(on) {
    busy = on;
    sendButton.disabled = on;
    input.disabled = on;
    typing.style.display = on ? "block" : "none";
    if (on) { scrollMessages(); }
  }

  /* ---------------------------------------------------------- rendering */
  function renderTable(table) {
    if (!table || !table.columns || !table.rows || !table.rows.length) { return null; }
    var wrap = el("div", "dairy-ai-table-wrap");
    var t = el("table", "dairy-ai-table");
    var thead = el("thead");
    var hr = el("tr");
    table.columns.forEach(function (c) { hr.appendChild(el("th", null, c)); });
    thead.appendChild(hr);
    t.appendChild(thead);
    var tb = el("tbody");
    table.rows.forEach(function (row) {
      var r = el("tr");
      row.forEach(function (cell) { r.appendChild(el("td", null, cell)); });
      tb.appendChild(r);
    });
    t.appendChild(tb);
    wrap.appendChild(t);
    return wrap;
  }

  function addBubble(item, live) {
    var row = el("div", "dairy-ai-message " + (item.role === "user" ? "user-message" : "ai-message"));
    var bubble = el("div", "dairy-ai-bubble" + (item.error ? " is-error" : ""));
    bubble.appendChild(el("div", "dairy-ai-text", item.text));
    var table = renderTable(item.table);
    if (table) { bubble.appendChild(table); }

    if (item.role === "ai" && item.options && item.options.length && live) {
      var opts = el("div", "dairy-ai-options");
      item.options.forEach(function (o) {
        var b = el("button", "dairy-ai-option", o.label);
        b.type = "button";
        b.addEventListener("click", function () {
          if (busy) { return; }
          opts.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
          send(o.label, o.option ? { option: o.option } : { vendor_id: o.vendor_id });
        });
        opts.appendChild(b);
      });
      bubble.appendChild(opts);
    }
    if (item.role === "ai" && item.retry && live) {
      var retry = el("button", "dairy-ai-retry", tr("Retry"));
      retry.type = "button";
      retry.insertBefore(DPIconsSafe("rotate-ccw"), retry.firstChild);
      retry.addEventListener("click", function () {
        if (busy) { return; }
        row.remove();
        send(item.retry.message, item.retry.choice, true);
      });
      bubble.appendChild(retry);
    }
    if (item.role === "ai" && item.logId && live) {
      var fb = el("div", "dairy-ai-feedback");
      [["👍", 1, tr("Helpful")], ["👎", -1, tr("Not helpful")]].forEach(function (f) {
        var b = el("button", "dairy-ai-fb", f[0]);
        b.type = "button";
        b.setAttribute("aria-label", f[2]);
        b.title = f[2];
        b.addEventListener("click", function () {
          fb.querySelectorAll("button").forEach(function (x) { x.disabled = true; });
          b.classList.add("is-on");
          fetch("/api/chat/feedback", {
            method: "POST", credentials: "same-origin",
            headers: { "Content-Type": "application/json", "Accept": "application/json" },
            body: JSON.stringify({ log_id: item.logId, rating: f[1] })
          }).catch(function () {});
        });
        fb.appendChild(b);
      });
      bubble.appendChild(fb);
    }
    row.appendChild(bubble);
    messages.appendChild(row);
    scrollMessages();
  }

  function DPIconsSafe(name) {
    try { if (window.DPIcons && DPIcons.icon) { return DPIcons.icon(name); } } catch (e) {}
    return document.createTextNode("");
  }

  function showChips(list) {
    if (!chips) { return; }
    if (list && list.length) {
      while (chips.firstChild) { chips.removeChild(chips.firstChild); }
      list.forEach(function (q) {
        var b = el("button", "dairy-ai-chip", q);
        b.type = "button";
        chips.appendChild(b);
      });
    }
    chips.style.display = chips.children.length ? "flex" : "none";
  }

  function push(item) {
    history.push({ role: item.role, text: item.text, table: item.table || null, error: !!item.error });
    save();
  }

  function restore() {
    load();
    if (!history.length) { return; }
    history.forEach(function (h) { addBubble(h, false); });
  }

  /* ---------------------------------------------------------- send */
  function send(text, choice, isRetry) {
    text = (text || "").trim();
    if (busy || (!text && !choice)) { return; }
    if (navigator.onLine === false) {
      addBubble({ role: "ai", text: "⚠️ " + tr("This action requires internet."), error: true }, true);
      return;
    }
    if (!isRetry) {
      var u = { role: "user", text: text };
      addBubble(u, true);
      push(u);
    }
    input.value = "";
    setBusy(true);

    var body = { message: choice ? "" : text };
    if (choice) { body.choice = choice; }

    fetch("/api/chat", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify(body)
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        return { ok: response.ok, status: response.status, data: data };
      });
    }).then(function (res) {
      setBusy(false);
      var d = res.data || {};
      if (!res.ok || d.success === false) {
        var msg = d.error || d.message || tr("Something went wrong. Please try again.");
        if (res.status === 401) { msg = tr("Your session has expired. Please log in again."); }
        var retryable = res.status === 429 || res.status >= 500 || !res.status;
        addBubble({ role: "ai", text: "⚠️ " + msg, error: true,
                    retry: retryable ? { message: text, choice: choice } : null }, true);
        return;
      }
      var item = { role: "ai", text: d.answer || d.reply || d.response || tr("Sorry, no answer was received from AI."),
                   table: d.table, options: d.options, logId: d.log_id };
      addBubble(item, true);
      push(item);
      showChips(d.suggestions);
    }).catch(function () {
      setBusy(false);
      addBubble({ role: "ai", text: "⚠️ " + tr("Network problem. Please try again."), error: true,
                  retry: { message: text, choice: choice } }, true);
    }).then(function () {
      if (aiChat.classList.contains("active")) { input.focus(); }
    });
  }

  function clearChat() {
    clearStore();
    Array.prototype.slice.call(messages.children).forEach(function (n) {
      if (!n.hasAttribute("data-welcome")) { n.remove(); }
    });
    fetch("/api/chat/reset", { method: "POST", credentials: "same-origin",
                               headers: { "Accept": "application/json" } }).catch(function () {});
    input.focus();
  }

  /* ---------------------------------------------------------- open / close */
  function openDairyAI() {
    aiChat.classList.add("active");
    aiButton.setAttribute("aria-expanded", "true");
    setTimeout(function () { input.focus(); scrollMessages(); }, 100);
  }

  function closeDairyAI() {
    aiChat.classList.remove("active");
    aiButton.setAttribute("aria-expanded", "false");
    aiButton.focus();
  }

  aiButton.addEventListener("click", function () {
    if (aiChat.classList.contains("active")) { closeDairyAI(); } else { openDairyAI(); }
  });
  aiClose.addEventListener("click", closeDairyAI);
  if (aiClear) { aiClear.addEventListener("click", clearChat); }
  sendButton.addEventListener("click", function () { send(input.value); });
  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      send(input.value);
    }
  });
  if (chips) {
    chips.addEventListener("click", function (event) {
      var b = event.target.closest(".dairy-ai-chip");
      if (b) { send(b.textContent); }
    });
  }
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && aiChat.classList.contains("active")) { closeDairyAI(); }
  });
  // logging out ends the conversation on this device
  document.addEventListener("click", function (event) {
    if (event.target.closest && event.target.closest("[data-dp-logout]")) { clearStore(); }
  }, true);

  restore();
  showChips(null);

  // compatibility with the original inline handlers
  window.openDairyAI = openDairyAI;
  window.closeDairyAI = closeDairyAI;
  window.sendDairyAIMessage = function () { send(input.value); };
})();
