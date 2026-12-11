/*
 * DairyPro dates: one calendar and one set of date rules for every page.
 *
 *   PremiumDatePicker       every <input type="date"> becomes a DD-MM-YYYY
 *                           text field + calendar button + DairyPro calendar
 *                           (popover on desktop, bottom sheet on phones).
 *   PremiumDateRangePicker  from/to pairs are linked automatically
 *                           (from_date/to_date, start_date/end_date,
 *                           fromDate/toDate, date_from/date_to, or
 *                           data-range-end="#id" / data-range-start="#id").
 *   DateValidationUtility   no future dates (Asia/Kolkata "today"), min/max,
 *                           From <= To; forms with an invalid date are not
 *                           submitted.
 *   DateFormattingUtility   parsing/formatting on plain Y-M-D numbers, so a
 *                           date never shifts a day through UTC conversion.
 *
 * The ORIGINAL input stays in the form (same id, name and events) and still
 * holds ISO YYYY-MM-DD, so the server and page scripts are unaffected.
 *
 * Per-field options:
 *   data-native-date   leave this field completely alone
 *   data-allow-future  future dates allowed (e.g. a rate's effective date)
 *   min / max          honoured as extra limits (also when scripts change them)
 */
(function () {
  "use strict";
  if (window.DPDate && window.DPDate.__v2) { return; }

  var proto = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value");
  var TZ = "Asia/Kolkata";
  var SEP = "-";                      // on-screen format DD-MM-YYYY
  var fields = new WeakMap();         // native input -> field state

  function t(s) { return (typeof window.t === "function" ? window.t(s) : s); }

  /* ================================================== DateFormattingUtility */
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function toIso(y, m, d) { return y + "-" + pad(m) + "-" + pad(d); }
  function isLeap(y) { return (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0; }
  function daysInMonth(y, m) { return [31, isLeap(y) ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]; }
  function weekday(y, m, d) { return new Date(Date.UTC(y, m - 1, d)).getUTCDay(); }   // 0 = Sunday
  function parts(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
    if (!m) { return null; }
    var y = +m[1], mo = +m[2], d = +m[3];
    if (mo < 1 || mo > 12 || d < 1 || d > daysInMonth(y, mo)) { return null; }
    return { y: y, m: mo, d: d };
  }
  function addDays(iso, n) {
    var p = parts(iso), dt = new Date(Date.UTC(p.y, p.m - 1, p.d + n));
    return toIso(dt.getUTCFullYear(), dt.getUTCMonth() + 1, dt.getUTCDate());
  }
  function addMonths(iso, n) {
    var p = parts(iso), idx = p.y * 12 + (p.m - 1) + n, y = Math.floor(idx / 12), m = idx % 12 + 1;
    return toIso(y, m, Math.min(p.d, daysInMonth(y, m)));
  }
  /** Today's business date in India, whatever the device's own time zone is. */
  function todayIso() {
    try {
      var out = {};
      new Intl.DateTimeFormat("en-US", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" })
        .formatToParts(new Date()).forEach(function (p) { out[p.type] = p.value; });
      if (out.year && out.month && out.day) { return out.year + "-" + out.month + "-" + out.day; }
    } catch (e) { /* old browser: fixed +05:30 below */ }
    var d = new Date(Date.now() + 330 * 60000);
    return toIso(d.getUTCFullYear(), d.getUTCMonth() + 1, d.getUTCDate());
  }
  /** ISO -> DD-MM-YYYY (date fields). */
  function format(iso) {
    var p = parts(iso);
    return p ? pad(p.d) + SEP + pad(p.m) + SEP + p.y : "";
  }
  /** ISO -> DD/MM/YYYY (kept for tables/receipts that already use slashes). */
  function isoToDmy(iso) {
    var p = parts(iso);
    return p ? pad(p.d) + "/" + pad(p.m) + "/" + p.y : "";
  }
  /** What a person types: 5-11-2026, 05/11/26, 05.11.2026, 05112026, 2026-11-05
   *  -> ISO, "" for empty, null when it is not a real date. */
  function parseDisplay(text) {
    text = String(text || "").trim();
    if (!text) { return ""; }
    var iso = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(text);
    if (iso) { return parts(toIso(+iso[1], +iso[2], +iso[3])) ? toIso(+iso[1], +iso[2], +iso[3]) : null; }
    var m = /^(\d{1,2})[\/.\-\s](\d{1,2})[\/.\-\s](\d{2}|\d{4})$/.exec(text) ||
            /^(\d{2})(\d{2})(\d{4})$/.exec(text);
    if (!m) { return null; }
    var y = +m[3];
    if (m[3].length === 2) { y += 2000; }
    if (y < 1900 || y > 2200) { return null; }
    var out = toIso(y, +m[2], +m[1]);
    return parts(out) ? out : null;
  }

  var LOCALES = { mr: "mr-IN", hi: "hi-IN", en: "en-IN" };
  function locale() {
    var l = window.DP_LANG || document.documentElement.lang || "en";
    return LOCALES[String(l).slice(0, 2)] || "en-IN";
  }
  var EN_MONTHS = ["January", "February", "March", "April", "May", "June", "July",
                   "August", "September", "October", "November", "December"];
  var EN_DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var names = null;
  function localNames() {
    var loc = locale();
    if (names && names.loc === loc) { return names; }
    names = { loc: loc, months: EN_MONTHS.slice(), days: EN_DAYS.slice(), long: null };
    try {
      var mf = new Intl.DateTimeFormat(loc, { month: "long", timeZone: "UTC" });
      var df = new Intl.DateTimeFormat(loc, { weekday: "short", timeZone: "UTC" });
      for (var i = 0; i < 12; i++) { names.months[i] = mf.format(new Date(Date.UTC(2024, i, 1))); }
      for (var j = 0; j < 7; j++) { names.days[j] = df.format(new Date(Date.UTC(2023, 0, 1 + j))); }  // 1 Jan 2023 = Sunday
      names.long = new Intl.DateTimeFormat(loc, { weekday: "long", day: "numeric", month: "long",
                                                  year: "numeric", timeZone: "UTC" });
    } catch (e) { /* English fallback */ }
    return names;
  }
  function longLabel(iso) {
    var p = parts(iso), n = localNames();
    return n.long ? n.long.format(new Date(Date.UTC(p.y, p.m - 1, p.d))) : format(iso);
  }

  /* ================================================== DateValidationUtility */
  var MSG = {
    format: function () { return t("Enter the date as DD-MM-YYYY."); },
    future: function () { return t("Future dates are not allowed. Please select today or a previous date."); },
    fromFuture: function () { return t("From Date cannot be in the future."); },
    toFuture: function () { return t("To Date cannot be in the future."); },
    order: function () { return t("To Date must be greater than or equal to From Date."); },
    notAllowed: function () { return t("This date is not allowed."); },
    required: function () { return t("Please select a date."); }
  };
  function isFuture(iso) { return !!iso && iso > todayIso(); }
  /** Pure range check: "" when valid, otherwise the message to show. */
  function validateRange(fromIso, toIso, opts) {
    opts = opts || {};
    var today = todayIso();
    if (!opts.allowFuture && fromIso && fromIso > today) { return MSG.fromFuture(); }
    if (!opts.allowFuture && toIso && toIso > today) { return MSG.toFuture(); }
    if (fromIso && toIso && toIso < fromIso) { return MSG.order(); }
    return "";
  }

  function limits(F) {
    var min = F.authorMin || "", max = F.authorMax || "", today = F.allowFuture ? "" : todayIso();
    if (today && (!max || max > today)) { max = today; }
    if (F.role === "to" && F.partner) {
      var from = proto.get.call(F.partner.native);
      if (from && (!min || from > min)) { min = from; }
    }
    return { min: min, max: max, today: today };
  }
  function check(F, iso) {
    if (!iso) { return F.native.required ? MSG.required() : ""; }
    var L = limits(F);
    if (L.today && iso > L.today) {
      return F.role === "from" ? MSG.fromFuture() : F.role === "to" ? MSG.toFuture() : MSG.future();
    }
    if (L.max && iso > L.max) { return MSG.notAllowed(); }
    if (F.role === "to" && F.partner) {
      var from = proto.get.call(F.partner.native);
      if (from && iso < from) { return MSG.order(); }
    }
    if (L.min && iso < L.min) { return MSG.notAllowed(); }
    return "";
  }

  /* ================================================== field */
  function fire(el, type) { el.dispatchEvent(new Event(type, { bubbles: true })); }

  function applyLimits(F) {
    var L = limits(F);
    [["min", L.min], ["max", L.max]].forEach(function (pair) {
      var attr = pair[0], val = pair[1];
      F["applied_" + attr] = val;
      if ((F.native.getAttribute(attr) || "") === val) { return; }
      if (val) { F.native.setAttribute(attr, val); } else { F.native.removeAttribute(attr); }
    });
    return L;
  }

  var hideTimer = new WeakMap();
  function showMsg(F, msg, autoHide) {
    clearTimeout(hideTimer.get(F));
    F.msg.textContent = msg || "";
    F.msg.hidden = !msg;
    F.wrap.classList.toggle("dp-date--invalid", !!msg && !autoHide);
    F.text.classList.toggle("is-invalid", !!msg && !autoHide);
    F.text.setCustomValidity(msg && !autoHide ? msg : "");
    if (msg && !autoHide) { F.text.setAttribute("aria-invalid", "true"); }
    else { F.text.removeAttribute("aria-invalid"); }
    if (msg && autoHide) {
      hideTimer.set(F, setTimeout(function () { showMsg(F, ""); }, 5000));
    }
  }
  function syncText(F) {
    F.text.value = format(proto.get.call(F.native));
    F.text.disabled = F.native.disabled;
    F.text.readOnly = F.native.readOnly;
    if (F.native.required) { F.text.setAttribute("aria-required", "true"); }
    else { F.text.removeAttribute("aria-required"); }
    F.btn.disabled = F.native.disabled || F.native.readOnly;
  }
  /** Re-check a field (and its range partner) and show/clear its message. */
  function refresh(F, silentEmpty) {
    applyLimits(F);
    var iso = proto.get.call(F.native);
    var err = iso ? check(F, iso) : "";
    if (!iso && silentEmpty) { err = ""; }
    showMsg(F, err);
    return err;
  }
  function refreshPair(F) {
    if (!F.partner) { return; }
    var P = F.partner;
    applyLimits(P);
    refresh(P, true);
    if (Cal.F === P || Cal.F === F) { render(); }
  }
  function setValue(F, iso) {
    if (iso !== proto.get.call(F.native)) {
      proto.set.call(F.native, iso);
      syncText(F);
      fire(F.native, "input");
      fire(F.native, "change");
    } else {
      syncText(F);
    }
    showMsg(F, "");
    refreshPair(F);
  }
  /** Typed text -> value. final = blur/Enter: bad input is reverted to the
   *  last good date, so what is shown is always what will be saved. */
  function commitText(F, final) {
    if (F.text.value === format(proto.get.call(F.native))) { return true; }   // nothing typed
    var iso = parseDisplay(F.text.value);
    var err = iso === null ? MSG.format() : (iso ? check(F, iso) : "");
    if (iso === "" && F.native.required && !final) { return false; }
    if (err) {
      if (final) {
        var current = proto.get.call(F.native);
        F.text.value = format(current);
        // Keep it red if the value left in the field is itself not allowed.
        var still = current ? check(F, current) : "";
        showMsg(F, still || err, !still);
      } else if (iso) {
        showMsg(F, err);          // full date typed: warn right away
      }
      return false;
    }
    setValue(F, iso);
    if (Cal.F === F) { showView(iso || Cal.view); }
    return true;
  }

  /* ---- range pairing */
  var PAIRS = [["from_date", "to_date"], ["start_date", "end_date"], ["fromDate", "toDate"],
               ["startDate", "endDate"], ["date_from", "date_to"]];
  function keyIs(el, key) { return el.name === key || el.id === key; }
  function findPartner(native) {
    var sel = native.getAttribute("data-range-end"), role = "from";
    if (!sel) { sel = native.getAttribute("data-range-start"); role = "to"; }
    if (sel) {
      var el = document.querySelector(sel);
      return el ? { el: el, role: role } : null;
    }
    var scope = native.form || document;
    for (var i = 0; i < PAIRS.length; i++) {
      for (var side = 0; side < 2; side++) {
        if (!keyIs(native, PAIRS[i][side])) { continue; }
        var want = PAIRS[i][1 - side], best = null;
        scope.querySelectorAll('input[type="date"]').forEach(function (c) {
          if (c === native || !keyIs(c, want) || (native.form && c.form !== native.form)) { return; }
          var after = native.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING;
          if (!best || (side === 0 ? after : !after)) { best = c; }
        });
        return best ? { el: best, role: side === 0 ? "from" : "to" } : null;
      }
    }
    return null;
  }
  function link(F) {
    var found = findPartner(F.native);
    if (!found) { return; }
    var P = fields.get(found.el);
    if (!P || P.partner) { return; }
    F.role = found.role;
    P.role = found.role === "from" ? "to" : "from";
    F.partner = P;
    P.partner = F;
    applyLimits(F);
    applyLimits(P);
  }

  function labelOf(native) {
    if (native.getAttribute("aria-label")) { return native.getAttribute("aria-label"); }
    if (native.labels && native.labels[0]) { return native.labels[0].textContent.trim(); }
    var box = native.closest("div, td, label"), lab = box && box.querySelector("label");
    return lab ? lab.textContent.trim() : t("Date");
  }

  var uid = 0;
  function enhance(native) {
    if (fields.has(native) || native.dataset.dpDate || native.hasAttribute("data-native-date") ||
        native.type !== "date") {
      return;
    }
    native.dataset.dpDate = "1";
    var id = "dp-date-" + (++uid);
    var wrap = document.createElement("span");
    wrap.className = "dp-date";
    var text = document.createElement("input");
    text.type = "text";
    text.inputMode = "numeric";
    text.autocomplete = "off";
    text.placeholder = "DD-MM-YYYY";
    text.maxLength = 10;
    text.className = (native.className || "") + " dp-date__text";
    text.id = id + "-text";
    var label = labelOf(native);
    text.setAttribute("aria-label", label + " (DD-MM-YYYY)");
    text.setAttribute("aria-haspopup", "dialog");
    text.setAttribute("aria-expanded", "false");
    text.setAttribute("aria-describedby", id + "-msg");
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "dp-date__btn";
    btn.setAttribute("aria-label", t("Open calendar"));
    btn.setAttribute("aria-haspopup", "dialog");
    btn.setAttribute("aria-expanded", "false");
    btn.title = t("Open calendar");
    btn.appendChild(window.DPIcons ? window.DPIcons.icon("calendar-days") : document.createTextNode("📅"));
    var msg = document.createElement("span");
    msg.className = "dp-date__msg";
    msg.id = id + "-msg";
    msg.setAttribute("role", "alert");
    msg.hidden = true;

    // Keep the original sizing: a full-width date field stays full width.
    var parent = native.parentElement;
    if (parent) {
      var cs = getComputedStyle(parent);
      var inner = parent.clientWidth - parseFloat(cs.paddingLeft || 0) - parseFloat(cs.paddingRight || 0);
      var w = native.getBoundingClientRect().width;
      if (inner > 0 && w >= inner * 0.9) { wrap.className += " dp-date--block"; }
    }
    native.parentNode.insertBefore(wrap, native);
    wrap.appendChild(text);
    wrap.appendChild(btn);
    wrap.appendChild(native);
    wrap.appendChild(msg);
    native.classList.add("dp-date__native");
    native.tabIndex = -1;
    native.setAttribute("aria-hidden", "true");

    var F = {
      native: native, text: text, btn: btn, wrap: wrap, msg: msg, label: label,
      allowFuture: native.hasAttribute("data-allow-future"),
      authorMin: native.getAttribute("min") || "", authorMax: native.getAttribute("max") || "",
      role: null, partner: null
    };
    fields.set(native, F);

    // Scripts that set input.value = "2026-11-12" keep working.
    Object.defineProperty(native, "value", {
      configurable: true,
      get: function () { return proto.get.call(this); },
      set: function (v) {
        proto.set.call(this, v);
        syncText(F);
        refresh(F, true);
        refreshPair(F);
        if (Cal.F === F) { render(); }
      }
    });

    text.addEventListener("input", function (e) {
      showMsg(F, "");
      var v = text.value;
      // auto-insert separators while typing digits: 05 -> 05-, 05-11 -> 05-11-
      if (e.inputType === "insertText" && (/^\d{2}$/.test(v) || /^\d{2}[\/\-.]\d{2}$/.test(v))) {
        text.value = v + SEP;
      }
      if (/^\d{2}[\/\-.]\d{2}[\/\-.]\d{4}$/.test(text.value)) { commitText(F, false); }
    });
    text.addEventListener("blur", function () { commitText(F, true); });
    wrap.addEventListener("focusout", maybeCloseOnFocus);
    text.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        commitText(F, true);
        if (Cal.F === F) { e.preventDefault(); closeCal(false); }
      } else if (e.key === "Escape" && Cal.F === F) {
        e.preventDefault();
        e.stopPropagation();          // do not also close a surrounding dialog
        closeCal(true);
      } else if (e.key === "ArrowDown" && (e.altKey || Cal.F !== F)) {
        e.preventDefault();
        openCal(F, { focusGrid: true });
      } else if (e.key === "ArrowDown" && Cal.F === F) {
        e.preventDefault();
        focusDay(Cal.focus);
      }
    });
    text.addEventListener("click", function () {
      if (Cal.F !== F && !F.text.readOnly && finePointer()) { openCal(F, { focusGrid: false }); }
    });
    btn.addEventListener("click", function () {
      if (Cal.F === F) { closeCal(true); return; }
      openCal(F, { focusGrid: true });
    });
    native.addEventListener("change", function () { syncText(F); });
    native.addEventListener("focus", function () { text.focus(); });
    // The browser's own check (min/max/required) fails -> our message, no
    // bubble pointing at the hidden input.
    native.addEventListener("invalid", function (e) {
      e.preventDefault();
      showMsg(F, check(F, proto.get.call(native)) || native.validationMessage);
      focusFirstInvalid(F);
    });
    new MutationObserver(function (list) {
      list.forEach(function (m) {
        if (m.attributeName === "min" || m.attributeName === "max") {
          var now = native.getAttribute(m.attributeName) || "";
          if (now !== F["applied_" + m.attributeName]) {      // changed by a page script
            F[m.attributeName === "min" ? "authorMin" : "authorMax"] = now;
            applyLimits(F);
          }
        }
      });
      syncText(F);
    }).observe(native, { attributes: true, attributeFilter: ["disabled", "readonly", "required", "min", "max"] });

    syncText(F);
    link(F);
    applyLimits(F);
    var startIso = proto.get.call(native);
    if (startIso && check(F, startIso)) { showMsg(F, check(F, startIso)); }
  }

  var focusQueued = false;
  function focusFirstInvalid(F) {
    if (focusQueued) { return; }
    focusQueued = true;
    setTimeout(function () {
      focusQueued = false;
      F.text.focus();
      if (F.wrap.scrollIntoView) { F.wrap.scrollIntoView({ block: "center", behavior: "smooth" }); }
    }, 0);
  }

  /** Validate one field now (shows the message). Returns "" when valid. */
  function fieldOf(el) {
    if (!el) { return null; }
    if (fields.has(el)) { return fields.get(el); }
    var box = el.closest && el.closest(".dp-date"), n = box && box.querySelector(".dp-date__native");
    return n ? fields.get(n) || null : null;
  }
  function validate(el) {
    var F = fieldOf(el);
    if (!F) { return ""; }
    commitText(F, true);
    applyLimits(F);
    var err = check(F, proto.get.call(F.native));
    showMsg(F, err);
    return err;
  }

  // Forms with a wrong date are never submitted (also with novalidate and
  // when the value was set by a script).
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!form || !form.querySelectorAll) { return; }
    var first = null;
    form.querySelectorAll("input.dp-date__native").forEach(function (n) {
      if (n.disabled || !fields.has(n)) { return; }
      var err = validate(n);
      if (err && !first) { first = fields.get(n); }
    });
    if (first) {
      e.preventDefault();
      e.stopImmediatePropagation();
      first.text.focus();
    }
  }, true);

  /* ================================================== calendar (one shared instance) */
  var Cal = { el: null, backdrop: null, F: null, view: null, focus: null, sheet: false };

  function finePointer() {
    return !window.matchMedia || window.matchMedia("(pointer: fine)").matches;
  }
  function wantSheet() {
    return !!(window.matchMedia && window.matchMedia("(max-width: 575.98px)").matches);
  }
  function icon(name, fallback) {
    return window.DPIcons ? window.DPIcons.icon(name) : document.createTextNode(fallback);
  }
  function mk(tag, cls, attrs) {
    var el = document.createElement(tag);
    if (cls) { el.className = cls; }
    Object.keys(attrs || {}).forEach(function (k) { el.setAttribute(k, attrs[k]); });
    return el;
  }

  function build() {
    if (Cal.el) { return; }
    var el = mk("div", "dp-cal", { role: "dialog", "aria-modal": "false", id: "dp-cal", hidden: "" });
    var grab = mk("div", "dp-cal__grab", { "aria-hidden": "true" });
    var title = mk("div", "dp-cal__title");
    var titleText = mk("span", "dp-cal__title-text");
    var close = mk("button", "dp-cal__nav dp-cal__close", { type: "button", "data-act": "close" });
    close.appendChild(icon("x", "×"));
    title.appendChild(titleText);
    title.appendChild(close);

    var head = mk("div", "dp-cal__head");
    var prev = mk("button", "dp-cal__nav", { type: "button", "data-act": "prev" });
    prev.appendChild(icon("chevron-left", "‹"));
    var next = mk("button", "dp-cal__nav", { type: "button", "data-act": "next" });
    next.appendChild(icon("chevron-right", "›"));
    var selects = mk("div", "dp-cal__selects");
    var month = mk("select", "dp-cal__select dp-cal__month");
    var year = mk("select", "dp-cal__select dp-cal__year");
    selects.appendChild(month);
    selects.appendChild(year);
    head.appendChild(prev);
    head.appendChild(selects);
    head.appendChild(next);

    var dow = mk("div", "dp-cal__dow", { "aria-hidden": "true" });
    var grid = mk("div", "dp-cal__grid", { role: "grid" });
    var note = mk("div", "dp-cal__note", { role: "status", hidden: "" });
    var foot = mk("div", "dp-cal__foot");
    var clear = mk("button", "dp-cal__link dp-cal__link--muted", { type: "button", "data-act": "clear" });
    var today = mk("button", "dp-cal__link", { type: "button", "data-act": "today" });
    foot.appendChild(clear);
    foot.appendChild(today);

    [grab, title, head, dow, grid, note, foot].forEach(function (c) { el.appendChild(c); });
    var backdrop = mk("div", "dp-cal-backdrop", { hidden: "" });
    document.body.appendChild(backdrop);
    document.body.appendChild(el);

    Cal.el = el; Cal.backdrop = backdrop; Cal.grid = grid; Cal.dow = dow; Cal.month = month;
    Cal.year = year; Cal.prev = prev; Cal.next = next; Cal.today = today; Cal.clear = clear;
    Cal.note = note; Cal.titleText = titleText; Cal.close = close;

    el.addEventListener("click", function (e) {
      var b = e.target.closest("button");
      if (!b || !el.contains(b)) { return; }
      var act = b.getAttribute("data-act");
      if (act === "prev") { showView(addMonths(Cal.view, -1), true); }
      else if (act === "next") { showView(addMonths(Cal.view, 1), true); }
      else if (act === "close") { closeCal(true); }
      else if (act === "today") { pick(todayIso()); }
      else if (act === "clear") { setValue(Cal.F, ""); closeCal(true); }
      else if (b.classList.contains("dp-cal__day")) { pick(b.getAttribute("data-iso")); }
    });
    function onSelect() {
      var y = +year.value, m = +month.value, p = parts(Cal.focus) || parts(Cal.view);
      var target = clampToLimits(toIso(y, m, Math.min(p.d, daysInMonth(y, m))));
      Cal.focus = target;
      showView(target, false);
    }
    month.addEventListener("change", onSelect);
    year.addEventListener("change", onSelect);
    grid.addEventListener("keydown", onGridKey);
    el.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeCal(true); }
      else if (e.key === "Tab" && Cal.sheet) { trapTab(e); }
    });
    el.addEventListener("focusout", maybeCloseOnFocus);
    backdrop.addEventListener("click", function () { closeCal(false); });

    document.addEventListener("pointerdown", function (e) {
      if (!Cal.F) { return; }
      if (Cal.el.contains(e.target) || Cal.F.wrap.contains(e.target)) { return; }
      closeCal(false);
    }, true);
    window.addEventListener("resize", position);
    window.addEventListener("scroll", function () { if (Cal.F && !Cal.sheet) { position(); } }, true);
  }

  function trapTab(e) {
    var list = Array.prototype.filter.call(
      Cal.el.querySelectorAll("button, select, [tabindex='0']"),
      function (n) { return !n.disabled && !n.hidden && n.offsetParent !== null; });
    if (!list.length) { return; }
    var first = list[0], last = list[list.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
  function maybeCloseOnFocus() {
    setTimeout(function () {
      if (!Cal.F) { return; }
      var a = document.activeElement;
      if (a && a !== document.body && !Cal.el.contains(a) && !Cal.F.wrap.contains(a)) { closeCal(false); }
    }, 0);
  }

  function clampToLimits(iso) {
    var L = limits(Cal.F);
    if (L.min && iso < L.min) { return L.min; }
    if (L.max && iso > L.max) { return L.max; }
    return iso;
  }
  function showView(iso, keepFocusDay) {
    var p = parts(iso);
    if (!p) { return; }
    Cal.view = toIso(p.y, p.m, 1);
    if (keepFocusDay !== false) {
      var f = parts(Cal.focus) || p;
      Cal.focus = clampToLimits(toIso(p.y, p.m, Math.min(f.d, daysInMonth(p.y, p.m))));
    }
    render();
  }

  function openCal(F, opts) {
    if (F.native.disabled || F.native.readOnly) { return; }
    build();
    if (Cal.F && Cal.F !== F) { closeCal(false); }
    Cal.F = F;
    applyLimits(F);
    var value = proto.get.call(F.native);
    var anchor = value || clampToLimits(todayIso());
    if (!value && F.role === "to" && F.partner && proto.get.call(F.partner.native)) {
      anchor = proto.get.call(F.partner.native);
    }
    Cal.focus = clampToLimits(anchor);
    Cal.view = Cal.focus.slice(0, 8) + "01";
    Cal.sheet = wantSheet();
    Cal.el.classList.toggle("dp-cal--sheet", Cal.sheet);
    Cal.el.setAttribute("aria-label", F.label);
    Cal.titleText.textContent = F.label;
    Cal.note.hidden = true;
    render();
    Cal.el.hidden = false;
    Cal.backdrop.hidden = !Cal.sheet;
    position();
    requestAnimationFrame(function () {
      Cal.el.classList.add("is-open");
      if (Cal.sheet) { Cal.backdrop.classList.add("is-open"); }
    });
    F.text.setAttribute("aria-expanded", "true");
    F.btn.setAttribute("aria-expanded", "true");
    F.text.setAttribute("aria-controls", "dp-cal");
    F.btn.setAttribute("aria-controls", "dp-cal");
    F.wrap.classList.add("dp-date--open");
    if (opts && opts.focusGrid) { focusDay(Cal.focus); }
  }
  function closeCal(returnFocus) {
    var F = Cal.F;
    if (!F) { return; }
    Cal.F = null;
    Cal.el.classList.remove("is-open");
    Cal.backdrop.classList.remove("is-open");
    Cal.el.hidden = true;
    Cal.backdrop.hidden = true;
    F.text.setAttribute("aria-expanded", "false");
    F.btn.setAttribute("aria-expanded", "false");
    F.wrap.classList.remove("dp-date--open");
    if (returnFocus) { F.text.focus({ preventScroll: true }); }
  }
  function pick(iso) {
    var F = Cal.F;
    if (!F) { return; }
    var err = check(F, iso);
    if (err && iso) { note(err); return; }
    setValue(F, iso);
    closeCal(true);
  }
  var noteTimer;
  function note(msg) {
    clearTimeout(noteTimer);
    Cal.note.textContent = msg;
    Cal.note.hidden = false;
    noteTimer = setTimeout(function () { if (Cal.note) { Cal.note.hidden = true; } }, 4000);
  }

  function position() {
    if (!Cal.F || !Cal.el) { return; }
    var el = Cal.el;
    if (Cal.sheet) { el.style.top = el.style.left = ""; return; }
    var r = Cal.F.wrap.getBoundingClientRect();
    if (r.bottom < 0 || r.top > window.innerHeight) { closeCal(false); return; }
    var w = el.offsetWidth, h = el.offsetHeight, vw = window.innerWidth, vh = window.innerHeight, gap = 6;
    var below = vh - r.bottom, top;
    if (below >= h + gap + 8 || below >= r.top) { top = r.bottom + gap; }
    else { top = r.top - h - gap; }
    top = Math.max(8, Math.min(top, vh - h - 8));
    var left = Math.max(8, Math.min(r.left, vw - w - 8));
    el.style.top = Math.round(top) + "px";
    el.style.left = Math.round(left) + "px";
  }

  function render() {
    var F = Cal.F;
    if (!F || !Cal.el) { return; }
    var n = localNames(), L = limits(F), v = parts(Cal.view), today = todayIso();
    var value = proto.get.call(F.native);
    var lo = parts(L.min), hi = parts(L.max), tp = parts(today);

    // range highlight between From and To
    var rs = "", re = "";
    if (F.partner) {
      var other = proto.get.call(F.partner.native);
      if (F.role === "to") { rs = other; re = value; } else { rs = value; re = other; }
      if (!(rs && re && rs <= re)) { rs = re = ""; }
    }

    // header: month + year selectors
    Cal.month.setAttribute("aria-label", t("Month"));
    Cal.year.setAttribute("aria-label", t("Year"));
    Cal.prev.setAttribute("aria-label", t("Previous month"));
    Cal.prev.title = t("Previous month");
    Cal.next.setAttribute("aria-label", t("Next month"));
    Cal.next.title = t("Next month");
    Cal.close.setAttribute("aria-label", t("Close"));
    var yFrom = lo ? lo.y : Math.min(tp.y - 30, v.y);
    var yTo = hi ? hi.y : Math.max(tp.y + 10, v.y);
    Cal.year.textContent = "";
    for (var y = yTo; y >= yFrom; y--) {
      var oy = new Option(String(y), String(y));
      Cal.year.appendChild(oy);
    }
    Cal.year.value = String(v.y);
    Cal.month.textContent = "";
    for (var m = 1; m <= 12; m++) {
      var om = new Option(n.months[m - 1], String(m));
      om.disabled = (lo && (v.y < lo.y || (v.y === lo.y && m < lo.m))) ||
                    (hi && (v.y > hi.y || (v.y === hi.y && m > hi.m)));
      Cal.month.appendChild(om);
    }
    Cal.month.value = String(v.m);
    Cal.prev.disabled = !!(lo && (v.y * 12 + v.m) <= (lo.y * 12 + lo.m));
    Cal.next.disabled = !!(hi && (v.y * 12 + v.m) >= (hi.y * 12 + hi.m));

    // weekdays
    if (Cal.dow.getAttribute("data-loc") !== n.loc) {
      Cal.dow.textContent = "";
      n.days.forEach(function (d) { var s = mk("span"); s.textContent = d; Cal.dow.appendChild(s); });
      Cal.dow.setAttribute("data-loc", n.loc);
    }

    // days
    var frag = document.createDocumentFragment();
    var first = weekday(v.y, v.m, 1), count = daysInMonth(v.y, v.m);
    var focus = Cal.focus && Cal.focus.slice(0, 7) === Cal.view.slice(0, 7) ? Cal.focus : null;
    if (!focus) {
      focus = clampToLimits(value && value.slice(0, 7) === Cal.view.slice(0, 7) ? value : Cal.view);
      if (focus.slice(0, 7) !== Cal.view.slice(0, 7)) { focus = Cal.view; }
      Cal.focus = focus;
    }
    var row = mk("div", "dp-cal__row", { role: "row" });
    for (var i = 0; i < 42; i++) {
      if (i && i % 7 === 0) { frag.appendChild(row); row = mk("div", "dp-cal__row", { role: "row" }); }
      var d = i - first + 1;
      if (d < 1 || d > count) {
        row.appendChild(mk("span", "dp-cal__blank", { role: "gridcell", "aria-hidden": "true" }));
        continue;
      }
      var iso = toIso(v.y, v.m, d);
      var b = mk("button", "dp-cal__day", { type: "button", role: "gridcell", "data-iso": iso, tabindex: "-1" });
      b.textContent = d;
      var err = check(F, iso);
      if (err) {
        b.setAttribute("aria-disabled", "true");
        b.title = err;
      }
      if (iso === today) { b.classList.add("is-today"); b.setAttribute("aria-current", "date"); }
      if (iso === value) { b.classList.add("is-selected"); b.setAttribute("aria-selected", "true"); }
      else { b.setAttribute("aria-selected", "false"); }
      if (rs && iso >= rs && iso <= re) {
        b.classList.add("in-range");
        if (iso === rs) { b.classList.add("range-start"); }
        if (iso === re) { b.classList.add("range-end"); }
      }
      if (iso === focus) { b.tabIndex = 0; }
      b.setAttribute("aria-label", longLabel(iso));
      row.appendChild(b);
    }
    frag.appendChild(row);
    var hadFocus = Cal.grid.contains(document.activeElement);
    Cal.grid.textContent = "";
    Cal.grid.appendChild(frag);
    if (hadFocus) { focusDay(Cal.focus); }

    // footer
    Cal.today.textContent = t("Today");
    Cal.today.hidden = !!check(F, today);
    Cal.clear.textContent = t("Clear");
    Cal.clear.hidden = F.native.required || !value;
    Cal.el.querySelector(".dp-cal__foot").hidden = Cal.today.hidden && Cal.clear.hidden;
    if (!Cal.sheet) { position(); }
  }

  function focusDay(iso) {
    if (!iso || !Cal.F) { return; }
    if (iso.slice(0, 7) !== Cal.view.slice(0, 7)) {
      Cal.focus = iso;
      Cal.view = iso.slice(0, 8) + "01";
      render();
    }
    Cal.focus = iso;
    var b = Cal.grid.querySelector('[data-iso="' + iso + '"]');
    if (!b) { return; }
    Cal.grid.querySelectorAll('.dp-cal__day[tabindex="0"]').forEach(function (x) { x.tabIndex = -1; });
    b.tabIndex = 0;
    b.focus({ preventScroll: true });
  }
  function onGridKey(e) {
    var cur = Cal.focus, to = null, p = parts(cur);
    switch (e.key) {
      case "ArrowLeft": to = addDays(cur, -1); break;
      case "ArrowRight": to = addDays(cur, 1); break;
      case "ArrowUp": to = addDays(cur, -7); break;
      case "ArrowDown": to = addDays(cur, 7); break;
      case "Home": to = addDays(cur, -weekday(p.y, p.m, p.d)); break;
      case "End": to = addDays(cur, 6 - weekday(p.y, p.m, p.d)); break;
      case "PageUp": to = addMonths(cur, e.shiftKey ? -12 : -1); break;
      case "PageDown": to = addMonths(cur, e.shiftKey ? 12 : 1); break;
      case "Enter":
      case " ":
        e.preventDefault();
        pick(cur);
        return;
      default: return;
    }
    e.preventDefault();
    var L = limits(Cal.F);
    // Do not wander into months that are entirely out of bounds.
    if (L.min && to < L.min && to.slice(0, 7) < L.min.slice(0, 7)) { to = L.min; }
    if (L.max && to > L.max && to.slice(0, 7) > L.max.slice(0, 7)) { to = L.max; }
    focusDay(to);
  }

  /* ================================================== start */
  function scan(root) {
    var list = (root || document).querySelectorAll('input[type="date"]');
    list.forEach(enhance);
    list.forEach(function (n) { var F = fields.get(n); if (F && !F.partner) { link(F); } });
  }

  window.DPDate = {
    __v2: true,
    // DateFormattingUtility
    format: format, parse: parseDisplay, isoToDmy: isoToDmy, dmyToIso: parseDisplay,
    today: todayIso, daysInMonth: daysInMonth, isLeapYear: isLeap,
    // DateValidationUtility
    isFuture: isFuture, validateRange: validateRange, validate: validate,
    // PremiumDatePicker
    scan: scan,
    open: function (el) { var F = fieldOf(el); if (F) { openCal(F, { focusGrid: true }); } },
    close: function () { closeCal(false); }
  };

  function start() {
    scan(document);
    new MutationObserver(function (mutations) {
      mutations.forEach(function (m) {
        m.addedNodes.forEach(function (n) {
          if (n.nodeType !== 1 || (Cal.el && (n === Cal.el || n === Cal.backdrop))) { return; }
          if (n.matches && n.matches('input[type="date"]')) { scan(n.parentNode || document); }
          else if (n.querySelectorAll) { scan(n); }
        });
      });
    }).observe(document.documentElement, { childList: true, subtree: true });
    // A page left open past midnight (IST) gets the new "today".
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState !== "visible") { return; }
      document.querySelectorAll("input.dp-date__native").forEach(function (n) {
        var F = fields.get(n);
        if (F) { applyLimits(F); }
      });
    });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
