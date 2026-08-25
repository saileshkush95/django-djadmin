/*!
 * djadmin — date, datetime and date-range picker.
 *
 * Replaces Django's calendar.js + DateTimeShortcuts.js, which spend roughly
 * 250px of a form column on one datetime: a "Today" link, a "Now" link, two
 * icon buttons, a timezone note and a popup table, stacked over two rows.
 * Here each field is one input with one popover:
 *
 *   date      calendar only
 *   datetime  calendar + a column of times
 *   time      times only
 *   range     shortcuts + a calendar that paints the selected span
 *
 * Formatting goes through Django's own core.js helpers (`Date.strftime`,
 * `String.strptime`, `get_format`) when they are on the page, so whatever
 * DATE_INPUT_FORMATS the project uses keeps working. ISO is the fallback.
 */
(function () {
  "use strict";

  var doc = document;
  var ISO_DATE = "%Y-%m-%d";
  var ISO_TIME = "%H:%M:%S";
  var MS_DAY = 86400000;

  var script = doc.currentScript || doc.querySelector('script[src*="datepicker"]');
  var FIRST_DAY = parseInt((script && script.dataset.firstDay) || "0", 10) || 0;

  // -- formats ------------------------------------------------------------

  function djangoFormat(name, fallback) {
    try {
      var value = window.get_format ? window.get_format(name) : null;
      if (Array.isArray(value)) { return value.length ? value[0] : fallback; }
      return value || fallback;
    } catch (e) { return fallback; }
  }

  var DATE_FORMAT = djangoFormat("DATE_INPUT_FORMATS", ISO_DATE);
  var TIME_FORMAT = djangoFormat("TIME_INPUT_FORMATS", ISO_TIME);

  function formatDate(date) {
    if (date.strftime) { return date.strftime(DATE_FORMAT); }
    return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate());
  }

  function formatTime(date) {
    if (date.strftime) { return date.strftime(TIME_FORMAT); }
    return pad(date.getHours()) + ":" + pad(date.getMinutes()) + ":" + pad(date.getSeconds());
  }

  function parseDate(text) {
    text = (text || "").trim();
    if (!text) { return null; }
    var parsed = null;
    if (text.strptime) {
      // The field's own format first, then ISO: a value that came straight out
      // of a query string is ISO even when the locale is not.
      parsed = text.strptime(DATE_FORMAT) || text.strptime(ISO_DATE);
    }
    if (!parsed) {
      var iso = /^(\d{4})-(\d{2})-(\d{2})/.exec(text);
      if (iso) { parsed = new Date(+iso[1], +iso[2] - 1, +iso[3]); }
    }
    return parsed && !isNaN(parsed.getTime()) ? startOfDay(parsed) : null;
  }

  function parseTime(text) {
    text = (text || "").trim();
    if (!text) { return null; }
    var parsed = text.strptime ? (text.strptime(TIME_FORMAT) || text.strptime(ISO_TIME)) : null;
    if (!parsed) {
      var match = /^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([ap])?/i.exec(text);
      if (!match) { return null; }
      var hours = +match[1];
      if (match[4]) {
        hours = hours % 12 + (match[4].toLowerCase() === "p" ? 12 : 0);
      }
      parsed = new Date(2000, 0, 1, hours, +match[2], +(match[3] || 0));
    }
    return parsed && !isNaN(parsed.getTime()) ? parsed : null;
  }

  function pad(value) { return (value < 10 ? "0" : "") + value; }
  function startOfDay(date) { return new Date(date.getFullYear(), date.getMonth(), date.getDate()); }
  function isoDate(date) {
    return date.getFullYear() + "-" + pad(date.getMonth() + 1) + "-" + pad(date.getDate());
  }
  function addDays(date, days) { return new Date(date.getTime() + days * MS_DAY); }
  function sameDay(a, b) { return a && b && isoDate(a) === isoDate(b); }

  // -- locale strings -----------------------------------------------------

  var locale = doc.documentElement.lang || undefined;
  var MONTHS = [];
  var WEEKDAYS = [];
  (function () {
    var i;
    for (i = 0; i < 12; i++) {
      MONTHS.push(new Date(2020, i, 1).toLocaleDateString(locale, { month: "long" }));
    }
    // 2018-01-07 is a Sunday, so index 0 lines up with getDay() === 0.
    for (i = 0; i < 7; i++) {
      WEEKDAYS.push(new Date(2018, 0, 7 + i).toLocaleDateString(locale, { weekday: "short" }));
    }
  })();

  function gettext(text) { return window.gettext ? window.gettext(text) : text; }

  // -- server timezone ----------------------------------------------------

  function timezoneNote() {
    var offset = doc.body.dataset.adminUtcOffset;
    if (!offset) { return ""; }
    var diff = (new Date().getTimezoneOffset() * -60 - parseInt(offset, 10)) / 3600;
    if (!diff) { return ""; }
    var zone = doc.body.dataset.adminServerTimezone || gettext("server");
    var amount = Math.abs(diff);
    return zone + " · " + gettext(diff > 0 ? "you are ahead by" : "you are behind by") +
      " " + (Math.round(amount * 100) / 100) + "h";
  }

  // -- element helpers ----------------------------------------------------

  function el(tag, className, text) {
    var node = doc.createElement(tag);
    if (className) { node.className = className; }
    if (text != null) { node.textContent = text; }
    return node;
  }

  function chevron(direction) {
    var button = el("button", "dj-cal-nav dj-cal-nav--" + direction);
    button.type = "button";
    button.innerHTML =
      '<svg class="dj-icon dj-icon--xs" aria-hidden="true"><use href="#dji-chevron-right"></use></svg>';
    button.setAttribute("aria-label", direction === "prev" ? gettext("Previous month") : gettext("Next month"));
    return button;
  }

  // -- the popover --------------------------------------------------------

  var open = null;

  function closePopover() {
    if (!open) { return; }
    var previous = open;
    open = null;
    previous.node.remove();
    if (previous.anchor) { previous.anchor.classList.remove("is-open"); }
    doc.removeEventListener("mousedown", onOutside, true);
    doc.removeEventListener("keydown", onEscape, true);
    window.removeEventListener("resize", place);
    window.removeEventListener("scroll", place, true);
  }

  function onOutside(event) {
    if (!open) { return; }
    if (open.node.contains(event.target) || open.anchor.contains(event.target)) { return; }
    closePopover();
  }

  function onEscape(event) {
    if (event.key === "Escape" && open) {
      event.stopPropagation();
      closePopover();
      if (open) { return; }
    }
  }

  function place() {
    if (!open) { return; }
    var rect = open.anchor.getBoundingClientRect();
    var node = open.node;
    var height = node.offsetHeight;
    var width = node.offsetWidth;
    var top = rect.bottom + 6;
    // Flip above the field when the popover would run off the bottom, unless
    // there is even less room up there.
    if (top + height > window.innerHeight - 8 && rect.top - 6 - height > 8) {
      top = rect.top - 6 - height;
    }
    top = Math.max(8, Math.min(top, window.innerHeight - height - 8));
    var left = Math.min(rect.left, window.innerWidth - width - 8);
    node.style.top = top + "px";
    node.style.left = Math.max(8, left) + "px";
  }

  function openPopover(anchor, build) {
    if (open && open.anchor === anchor) { closePopover(); return; }
    closePopover();
    var node = el("div", "dj-cal-pop");
    node.setAttribute("role", "dialog");
    doc.body.appendChild(node);
    open = { node: node, anchor: anchor };
    anchor.classList.add("is-open");
    build(node);
    place();
    doc.addEventListener("mousedown", onOutside, true);
    doc.addEventListener("keydown", onEscape, true);
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
  }

  // -- calendar grid ------------------------------------------------------

  /**
   * Render a month into `host`.
   *
   * @param state  {cursor, selected, rangeStart, rangeEnd, onPick}
   */
  function renderCalendar(host, state) {
    host.textContent = "";

    var head = el("div", "dj-cal-head");
    var prev = chevron("prev");
    var next = chevron("next");
    prev.addEventListener("click", function () {
      state.cursor = new Date(state.cursor.getFullYear(), state.cursor.getMonth() - 1, 1);
      renderCalendar(host, state);
    });
    next.addEventListener("click", function () {
      state.cursor = new Date(state.cursor.getFullYear(), state.cursor.getMonth() + 1, 1);
      renderCalendar(host, state);
    });

    var months = el("select", "dj-cal-select");
    MONTHS.forEach(function (name, index) {
      var option = new Option(name, String(index), false, index === state.cursor.getMonth());
      months.appendChild(option);
    });
    months.addEventListener("change", function () {
      state.cursor = new Date(state.cursor.getFullYear(), +months.value, 1);
      renderCalendar(host, state);
    });

    var years = el("select", "dj-cal-select");
    var thisYear = new Date().getFullYear();
    var from = Math.min(thisYear - 12, state.cursor.getFullYear());
    var to = Math.max(thisYear + 12, state.cursor.getFullYear());
    for (var year = from; year <= to; year++) {
      years.appendChild(new Option(String(year), String(year), false, year === state.cursor.getFullYear()));
    }
    years.addEventListener("change", function () {
      state.cursor = new Date(+years.value, state.cursor.getMonth(), 1);
      renderCalendar(host, state);
    });

    head.appendChild(prev);
    head.appendChild(months);
    head.appendChild(years);
    head.appendChild(next);
    host.appendChild(head);

    var grid = el("div", "dj-cal-grid");
    var i;
    for (i = 0; i < 7; i++) {
      grid.appendChild(el("span", "dj-cal-dow", WEEKDAYS[(FIRST_DAY + i) % 7]));
    }

    var first = new Date(state.cursor.getFullYear(), state.cursor.getMonth(), 1);
    var lead = (first.getDay() - FIRST_DAY + 7) % 7;
    var day = addDays(first, -lead);
    var today = startOfDay(new Date());

    for (i = 0; i < 42; i++) {
      var cell = el("button", "dj-cal-day", String(day.getDate()));
      cell.type = "button";
      var current = new Date(day.getTime());
      if (current.getMonth() !== state.cursor.getMonth()) { cell.classList.add("is-muted"); }
      if (sameDay(current, today)) { cell.classList.add("is-today"); }
      if (sameDay(current, state.selected)) { cell.classList.add("is-selected"); }
      if (state.rangeStart && state.rangeEnd && current >= state.rangeStart && current <= state.rangeEnd) {
        cell.classList.add("is-in-range");
      }
      if (sameDay(current, state.rangeStart)) { cell.classList.add("is-selected", "is-range-start"); }
      if (sameDay(current, state.rangeEnd)) { cell.classList.add("is-selected", "is-range-end"); }
      cell.addEventListener("click", (function (picked) {
        return function () { state.onPick(picked); };
      })(current));
      grid.appendChild(cell);
      day = addDays(day, 1);
      // A 6th row that is entirely next month is dead space.
      if (i === 34 && day.getMonth() !== state.cursor.getMonth()) { break; }
    }
    host.appendChild(grid);
  }

  // -- time column --------------------------------------------------------

  function renderTimes(host, state) {
    host.textContent = "";
    var list = el("div", "dj-cal-times");
    var selected = state.value ? formatTime(state.value) : null;
    for (var minutes = 0; minutes < 24 * 60; minutes += state.step) {
      var moment = new Date(2000, 0, 1, Math.floor(minutes / 60), minutes % 60);
      var label = moment.toLocaleTimeString(locale, { hour: "numeric", minute: "2-digit" });
      var option = el("button", "dj-cal-time", label);
      option.type = "button";
      if (selected && formatTime(moment) === selected) { option.classList.add("is-selected"); }
      option.addEventListener("click", (function (picked) {
        return function () { state.onPick(picked); };
      })(moment));
      list.appendChild(option);
    }
    host.appendChild(list);
    // Scroll the current (or a sensible default) time into view.
    var mark = list.querySelector(".is-selected") || list.children[9 * 60 / state.step];
    if (mark) { list.scrollTop = mark.offsetTop - list.clientHeight / 2 + mark.offsetHeight / 2; }
  }

  function footer(buttons) {
    var bar = el("div", "dj-cal-foot");
    buttons.forEach(function (spec) {
      var button = el("button", "dj-cal-action" + (spec.primary ? " dj-cal-action--primary" : ""), spec.label);
      button.type = "button";
      button.addEventListener("click", spec.onClick);
      bar.appendChild(button);
    });
    return bar;
  }

  // -- field controllers --------------------------------------------------

  function openDatePicker(anchor, input) {
    openPopover(anchor, function (node) {
      var selected = parseDate(input.value);
      var body = el("div", "dj-cal-body");
      var month = el("div", "dj-cal-month");
      body.appendChild(month);
      node.appendChild(body);
      var state = {
        cursor: selected ? new Date(selected.getFullYear(), selected.getMonth(), 1) : new Date(),
        selected: selected,
        onPick: function (day) {
          setValue(input, formatDate(day));
          closePopover();
        },
      };
      renderCalendar(month, state);
      node.appendChild(footer([
        { label: gettext("Clear"), onClick: function () { setValue(input, ""); closePopover(); } },
        { label: gettext("Today"), primary: true, onClick: function () { state.onPick(startOfDay(new Date())); } },
      ]));
    });
  }

  function openTimePicker(anchor, input) {
    openPopover(anchor, function (node) {
      node.classList.add("dj-cal-pop--time");
      var body = el("div", "dj-cal-body");
      node.appendChild(body);
      renderTimes(body, {
        step: 30,
        value: parseTime(input.value),
        onPick: function (moment) { setValue(input, formatTime(moment)); closePopover(); },
      });
      node.appendChild(footer([
        { label: gettext("Clear"), onClick: function () { setValue(input, ""); closePopover(); } },
        { label: gettext("Now"), primary: true, onClick: function () { setValue(input, formatTime(new Date())); closePopover(); } },
      ]));
    });
  }

  function openDateTimePicker(anchor, dateInput, timeInput) {
    openPopover(anchor, function (node) {
      node.classList.add("dj-cal-pop--datetime");
      var body = el("div", "dj-cal-body");
      var calendar = el("div", "dj-cal-month");
      var times = el("div", "dj-cal-timecol");
      body.appendChild(calendar);
      body.appendChild(times);
      node.appendChild(body);

      var selected = parseDate(dateInput.value);
      var state = {
        cursor: selected ? new Date(selected.getFullYear(), selected.getMonth(), 1) : new Date(),
        selected: selected,
        onPick: function (day) {
          state.selected = day;
          setValue(dateInput, formatDate(day));
          // Picking a day with no time yet is almost always "start of day".
          if (!timeInput.value) { setValue(timeInput, formatTime(new Date(2000, 0, 1, 0, 0, 0))); }
          renderCalendar(calendar, state);
        },
      };
      renderCalendar(calendar, state);
      renderTimes(times, {
        step: 30,
        value: parseTime(timeInput.value),
        onPick: function (moment) {
          setValue(timeInput, formatTime(moment));
          if (!dateInput.value) { state.onPick(startOfDay(new Date())); }
          renderTimes(times, { step: 30, value: moment, onPick: arguments.callee });
        },
      });
      node.appendChild(footer([
        {
          label: gettext("Clear"),
          onClick: function () { setValue(dateInput, ""); setValue(timeInput, ""); closePopover(); },
        },
        {
          label: gettext("Now"),
          primary: true,
          onClick: function () {
            var now = new Date();
            setValue(dateInput, formatDate(now));
            setValue(timeInput, formatTime(now));
            closePopover();
          },
        },
      ]));
    });
  }

  function setValue(input, value) {
    input.value = value;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }

  // -- wiring -------------------------------------------------------------

  function placeholderFor(input, format) {
    if (!input.placeholder) {
      input.placeholder = format.replace(/%Y/g, "yyyy").replace(/%m/g, "mm").replace(/%d/g, "dd")
        .replace(/%H/g, "HH").replace(/%M/g, "MM").replace(/%S/g, "SS").replace(/%[a-zA-Z]/g, "");
    }
  }

  function initFields(scope) {
    var note = timezoneNote();

    (scope || doc).querySelectorAll("[data-dj-picker]").forEach(function (wrap) {
      if (wrap.dataset.djReady) { return; }
      wrap.dataset.djReady = "1";
      var kind = wrap.dataset.djPicker;
      var dateInput = wrap.querySelector(".vDateField");
      var timeInput = wrap.querySelector(".vTimeField");

      if (kind === "datetime" && dateInput && timeInput) {
        placeholderFor(dateInput, DATE_FORMAT);
        placeholderFor(timeInput, TIME_FORMAT);
        bind(wrap.querySelector(".dj-picker--date"), function (anchor) {
          openDateTimePicker(anchor, dateInput, timeInput);
        });
        bind(wrap.querySelector(".dj-picker--time"), function (anchor) {
          openDateTimePicker(anchor, dateInput, timeInput);
        });
        if (note) { addTimezoneHint(wrap, dateInput, note); }
      } else if (kind === "time" && timeInput) {
        placeholderFor(timeInput, TIME_FORMAT);
        bind(wrap, function (anchor) { openTimePicker(anchor, timeInput); });
        if (note) { addTimezoneHint(wrap, timeInput, note); }
      } else if (dateInput) {
        placeholderFor(dateInput, DATE_FORMAT);
        bind(wrap, function (anchor) { openDatePicker(anchor, dateInput); });
      }
    });
  }

  function bind(anchor, opener) {
    if (!anchor) { return; }
    var input = anchor.querySelector("input");
    if (!input) { return; }
    anchor.addEventListener("mousedown", function (event) {
      // mousedown, not click: the outside-click handler runs on mousedown too,
      // and would otherwise close the popover the click is about to open.
      if (event.target.closest("input") && open && open.anchor === anchor) { return; }
      event.preventDefault();
      input.focus();
      opener(anchor);
    });
    input.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown" && !open) { event.preventDefault(); opener(anchor); }
    });
  }

  /** Django's own timezone warning, on one line instead of a paragraph. */
  function addTimezoneHint(wrap, input, note) {
    var id = input.id ? input.id.replace(/_[01]$/, "") + "_timezone_warning_helptext" : "";
    if (id && doc.getElementById(id)) { return; }
    var hint = el("span", "dj-tz-note", note);
    if (id) { hint.id = id; }
    wrap.appendChild(hint);
  }

  // -- changelist date range ----------------------------------------------

  function initRanges(scope) {
    (scope || doc).querySelectorAll("[data-dj-daterange]").forEach(function (wrap) {
      if (wrap.dataset.djReady) { return; }
      wrap.dataset.djReady = "1";
      var form = wrap.querySelector("[data-dj-daterange-form]");
      var from = wrap.querySelector('[data-dj-range="from"]');
      var to = wrap.querySelector('[data-dj-range="to"]');
      var gte = wrap.querySelector('[data-dj-range-param="gte"]');
      var lt = wrap.querySelector('[data-dj-range-param="lt"]');
      if (!form || !from || !to) { return; }
      form.hidden = false;

      [from, to].forEach(function (input) {
        placeholderFor(input, DATE_FORMAT);
        bind(input.closest(".dj-picker"), function (anchor) {
          openRangePicker(anchor, from, to, input === from ? "from" : "to");
        });
      });

      var offset = wrap.dataset.tzOffset || "";
      var bound = function (day) { return day ? isoDate(day) + (offset ? "T00:00:00" + offset : "") : ""; };

      form.addEventListener("submit", function () {
        var start = parseDate(from.value);
        var end = parseDate(to.value);
        // Empty parameters would reach the queryset as `field__gte=""` and
        // bounce the changelist to ?e=1, so an unfilled bound is left unnamed
        // and therefore unsubmitted.
        setParam(gte, wrap.dataset.gte, bound(start));
        // The visible field is the last day the user wants; __lt is exclusive.
        setParam(lt, wrap.dataset.lt, end ? bound(addDays(end, 1)) : "");
      });
    });
  }

  function setParam(input, name, value) {
    if (!input) { return; }
    if (value) {
      input.name = name;
      input.value = value;
    } else {
      input.removeAttribute("name");
      input.value = "";
    }
  }

  function openRangePicker(anchor, from, to, which) {
    openPopover(anchor, function (node) {
      node.classList.add("dj-cal-pop--range");
      var body = el("div", "dj-cal-body");
      var month = el("div", "dj-cal-month");
      body.appendChild(month);
      node.appendChild(body);
      var editing = which;
      var state = {
        cursor: parseDate(from.value) || parseDate(to.value) || new Date(),
        rangeStart: parseDate(from.value),
        rangeEnd: parseDate(to.value),
        onPick: function (day) {
          if (editing === "from" || (state.rangeStart && day < state.rangeStart)) {
            state.rangeStart = day;
            if (state.rangeEnd && state.rangeEnd < day) { state.rangeEnd = null; }
            editing = "to";
          } else {
            state.rangeEnd = day;
            editing = "from";
          }
          setValue(from, state.rangeStart ? formatDate(state.rangeStart) : "");
          setValue(to, state.rangeEnd ? formatDate(state.rangeEnd) : "");
          renderCalendar(month, state);
        },
      };
      state.cursor = new Date(state.cursor.getFullYear(), state.cursor.getMonth(), 1);
      renderCalendar(month, state);
      node.appendChild(footer([
        {
          label: gettext("Clear"),
          onClick: function () { setValue(from, ""); setValue(to, ""); closePopover(); },
        },
        {
          label: gettext("Apply"),
          primary: true,
          onClick: function () {
            var form = from.closest("form");
            closePopover();
            if (form) { form.requestSubmit ? form.requestSubmit() : form.submit(); }
          },
        },
      ]));
    });
  }

  // -- boot ---------------------------------------------------------------

  function boot() {
    initFields(doc);
    initRanges(doc);
  }

  if (doc.readyState === "loading") {
    doc.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  // Inline formsets clone their empty row on demand; pick up the new fields.
  doc.addEventListener("formset:added", function (event) {
    initFields(event.target || doc);
  });

  window.djadminDatePicker = { init: initFields, initRanges: initRanges, close: closePopover };
})();
