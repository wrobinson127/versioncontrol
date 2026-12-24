/* The home page: every release on record drawn as one line, a time line that
   sweeps the count back to any day, and the findings. Every figure is counted from the published
   record when the page loads; nothing is typed in. */

(function () {
  "use strict";
  var CR = window.CR, $ = CR.$, esc = CR.esc;
  window.hmRan = true;   // index.html asks for this file once more if it never ran
  CR.initShell();

  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function monthName(k) { return MON[+k.slice(5, 7) - 1] + " " + k.slice(0, 4); }
  function dayName(d) { return +d.slice(8, 10) + " " + monthName(d.slice(0, 7)); }
  function nextMonth(k) {
    var y = +k.slice(0, 4), m = +k.slice(5, 7) + 1;
    if (m > 12) { m = 1; y++; }
    return y + "-" + (m < 10 ? "0" : "") + m;
  }
  /* a month, or the days of the current month on record so far */
  function monthLabel(k, partialTo) { return partialTo ? "1 to " + dayName(partialTo) : monthName(k); }
  function lastDayOf(k) { return new Date(Date.UTC(+k.slice(0, 4), +k.slice(5, 7), 0)).getUTCDate(); }

  function setTake(id, value, words) {
    var li = $("#" + id);
    if (value === null) { li.classList.add("gone"); return; }
    li.querySelector(".hm-tn").textContent = value;
    li.querySelector(".hm-tw").textContent = words;
  }

  CR.load().then(function (D) {
    CR.addRecordToPalette(D);                          // home search finds labs and models, as on every other page
    var rel = D.releases;
    console.assert(rel.length === D.views.tiles.releases_recorded, "release count matches the derived tile");

    /* the title's pace: the last 365 days on record divided by their releases,
       rounded to whole days (tools/check_pages.py recomputes it). A full year,
       so it reads the same way in January as in December. */
    var from = new Date(Date.parse(D.asOf) - 365 * 864e5).toISOString().slice(0, 10);
    var nYr = rel.filter(function (e) { return e.date > from; }).length;
    var every = Math.round(365 / Math.max(1, nYr));
    var WORD = ["", "", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
    $("#hm-every").textContent = every <= 1 ? "every day" : "every " + (WORD[every] || every) + " days";

    /* ---------- months ---------- */
    var count = {};
    rel.forEach(function (e) { var k = e.date.slice(0, 7); count[k] = (count[k] || 0) + 1; });
    var nowK = D.asOf.slice(0, 7), months = [];
    for (var k = D.meta.first_date.slice(0, 7); k <= nowK; k = nextMonth(k)) { months.push({ k: k, n: count[k] || 0 }); }
    var partial = +D.asOf.slice(8, 10) < lastDayOf(nowK);

    var oldest = rel[rel.length - 1];
    $("#hm-first").innerHTML = "<b>" + esc(oldest.model_name) + "</b>, <i>" + dayName(oldest.date) + "</i>";
    $("#hm-src").textContent = "One line per release. The height of a band is that lab's releases so far. Updated " + D.asOf + ".";

    /* ---------- the picture: the running total split into one band per lab ---------- */
    var DAY = 864e5, t0 = Date.parse(months[0].k + "-01"), tNow = Date.parse(D.asOf) + DAY;
    /* oldest first; every release is one line */
    var marks = rel.slice().reverse().map(function (e) { return { e: e, t: Date.parse(e.date) + DAY / 2 }; });
    var labs = CR.ORG_ORDER.filter(function (o) { return marks.some(function (m) { return m.e.org === o; }); });
    var fig = $("#hm-pulse"), plot = $("#hm-plot"), pic = $("#hm-pic"), read = $("#hm-read"), names = $("#hm-labs");
    var nEl = $("#hm-n"), nl = $("#hm-nl"), when = $("#hm-when"), intro = document.querySelector(".hm-intro"), open = $("#hm-open");

    /* a button per lab, beside its band or in a row under the chart: pointing at
       one lifts it, a press holds it and a second press lets it go. While a lab
       is held, a link under the count opens its releases in the explorer. */
    names.innerHTML = labs.map(function (o) {
      return '<button type="button" class="hm-lab" data-o="' + o + '" aria-pressed="false">' + esc(CR.ORG_NAMES[o]) + ' <span class="hm-ln"></span></button>';
    }).join("");
    var btn = {};
    Array.prototype.forEach.call(names.children, function (b) { btn[b.dataset.o] = b; });

    var W, H, edge, unit, wide, words = [], firstAt = [];
    /* boxes measured from the chart's own corner */
    function box(r) { var p = plot.getBoundingClientRect(); return { l: r.left - p.left, t: r.top - p.top, r: r.right - p.left, b: r.bottom - p.top }; }
    /* the lines of text inside some elements, as boxes */
    function textBoxes(els) {
      var range = document.createRange(), out = [];
      els.forEach(function (e) {
        range.selectNodeContents(e);
        Array.prototype.forEach.call(range.getClientRects(), function (r) { if (r.width) { out.push(box(r)); } });
      });
      return out;
    }
    function X(t) { return edge * (t - t0) / (tNow - t0); }
    function rect(x, y, w, h, cls) {
      return '<rect x="' + x.toFixed(2) + '" y="' + y.toFixed(2) + '" width="' + w.toFixed(2) + '" height="' + Math.max(0, h).toFixed(2) + '" class="' + cls + '"/>';
    }
    function draw() {
      W = plot.clientWidth; H = plot.clientHeight;
      if (!W || !H) { return false; }
      /* the stylesheet alone decides the layout: names beside the chart, or under it */
      wide = getComputedStyle(fig).getPropertyValue("--wide").trim() === "1";
      var lw = wide ? 1.5 : 0.8, n = {}, over = "", out = "";
      var steps = labs.map(function () { return []; }), lines = labs.map(function () { return ""; });
      edge = wide ? box(names.getBoundingClientRect()).l : W - 10; unit = H / marks.length;
      pic.setAttribute("viewBox", "0 0 " + W + " " + H);
      labs.forEach(function (o) { n[o] = 0; });
      marks.forEach(function (m) {
        n[m.e.org]++;
        var base = 0, x = X(m.t);
        for (var k = labs.length - 1; k >= 0; k--) {
          base += n[labs[k]];
          if (labs[k] === m.e.org) { m.x = x; m.y = H - base * unit; m.h = n[labs[k]] * unit; lines[k] += rect(x - lw / 2, m.y, lw, m.h, "hm-l"); }
          steps[k].push([x, H - base * unit, n[labs[k]]]);
        }
      });
      labs.forEach(function (o, k) {
        var p = "", back = "", s0 = steps[k].filter(function (s) { return s[2]; });
        s0.forEach(function (s) { p += p ? "H" + s[0].toFixed(1) + "V" + s[1].toFixed(1) : "M" + s[0].toFixed(1) + " " + s[1].toFixed(1); });
        /* the band: along its own top edge, back along its base */
        for (var q = s0.length - 1; q >= 0; q--) { back += "V" + (s0[q][1] + s0[q][2] * unit).toFixed(1) + "H" + s0[q][0].toFixed(1); }
        out += '<g class="hm-b' + (k % 2 ? " alt" : "") + '" data-o="' + o + '"><path class="hm-f" d="' + p + "H" + edge + back + 'Z"/>' + lines[k] + "</g>";
        over += '<path class="hm-c" data-o="' + o + '" d="' + p + "H" + edge + '"/>';
      });
      /* names stay 20px apart: settled from the baseline up, where the bands are thin */
      var low = H + 10, at = {};
      for (var k = labs.length - 1; k >= 0 && wide; k--) {
        var end = steps[k][steps[k].length - 1], mid = end[1] + end[2] * unit / 2, y = Math.min(low - 20, mid);
        low = y; btn[labs[k]].style.top = y.toFixed(1) + "px";
        over += '<path class="hm-tie" data-o="' + labs[k] + '" d="M' + (edge + 3) + " " + mid.toFixed(1) + "L" + (edge + 14) + " " + y.toFixed(1) + '"/>';
      }
      pic.innerHTML = '<defs><linearGradient id="hm-g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" class="hm-g0"/><stop offset="1" class="hm-g1"/></linearGradient></defs>' +
        out + over + '<rect class="hm-veil" id="hm-veil" y="-12" height="' + (H + 12) + '"/><g id="hm-on"></g>' +
        '<line class="hm-time" id="hm-time"/><rect class="hm-dot" id="hm-dot" width="11" height="11"/>';
      $("#hm-years").innerHTML = months.filter(function (m) { return m.k.slice(5) === "01" && X(Date.parse(m.k + "-01")) < W - 44; }).map(function (m) {
        return '<span style="left:' + X(Date.parse(m.k + "-01")).toFixed(1) + 'px">' + m.k.slice(0, 4) + "</span>";
      }).join("");
      /* the lines of the title block, for the name tag to keep clear of */
      words = textBoxes([intro]).filter(function (r) { return r.r - r.l < intro.clientWidth; });
      /* and those of the first release's name, at the foot of the wide chart */
      firstAt = textBoxes([$("#hm-first")]);
      return true;
    }

    /* ---------- reading it: a moment (at), a lab (over or held), a release (cur) ---------- */
    var at = tNow, cur = null, over = null, held = null, raf = 0, resting = false, lifted = null;
    /* on record by the end of that day, so a count and its date always agree */
    function until(t) { var end = (Math.floor(t / DAY) + 1) * DAY; return function (m) { return m.t < end; }; }
    function inLab(o) { return function (m) { return !o || m.e.org === o; }; }
    function day(t) { return new Date(Math.min(t, tNow - 1)).toISOString().slice(0, 10); }
    /* everything on screen for one moment. Each number is a count of releases
       on record by that day; at rest the moment is today. */
    function show() {
      var sofar = marks.filter(until(at)), today = at >= tNow, by = {};
      /* the lab the count speaks for: one held, or pointed at by name */
      var lab = held || (cur ? null : over), mine = sofar.filter(inLab(lab)), up = over || held;
      labs.forEach(function (o) { by[o] = 0; });
      sofar.forEach(function (m) { by[m.e.org]++; });
      nEl.textContent = mine.length.toLocaleString("en-GB");
      nl.textContent = (lab ? CR.ORG_NAMES[lab] + " " : "") + (mine.length === 1 ? "release" : "releases") + (today ? " on record" : " by " + dayName(day(at)));
      labs.forEach(function (o) {
        btn[o].lastElementChild.textContent = by[o];
        btn[o].classList.toggle("up", o === up);
        btn[o].setAttribute("aria-pressed", o === held);
      });
      open.hidden = !held;
      if (held) { open.href = "explorer.html?lab=" + held + "&type=release"; open.textContent = "Open in the explorer"; open.setAttribute("aria-label", "Open " + CR.ORG_NAMES[held] + " in the explorer"); }
      /* in the row under the chart, the lifted lab comes into view */
      if (up !== lifted) { lifted = up; if (up && !wide) { names.scrollLeft = btn[up].offsetLeft - (names.clientWidth - btn[up].offsetWidth) / 2; } }
      fig.classList.toggle("lifting", !!up);
      fig.classList.toggle("holding", !!lab);
      Array.prototype.forEach.call(pic.querySelectorAll("[data-o]"), function (g) { g.classList.toggle("up", g.getAttribute("data-o") === up); });
      if (!W) { return; }
      var x = X(at), top = H - sofar.length * unit, veil = $("#hm-veil"), tl = $("#hm-time"), dot = $("#hm-dot");
      veil.setAttribute("x", x.toFixed(1)); veil.setAttribute("width", Math.max(0, edge - x + 1).toFixed(1));
      tl.setAttribute("x1", x); tl.setAttribute("x2", x); tl.setAttribute("y1", top); tl.setAttribute("y2", H + 8);
      dot.setAttribute("x", x - 5.5); dot.setAttribute("y", top - 5.5);
      /* the handle at the foot of the line: the day being read. A year it
         covers gives way, as the day names the year. */
      $("#hm-day").textContent = dayName(day(at));
      var ww = when.offsetWidth, wl = Math.max(4, Math.min(W - ww - 4, x - ww / 2));
      when.style.left = wl.toFixed(1) + "px";
      Array.prototype.forEach.call($("#hm-years").children, function (s) { var l = s.offsetLeft; s.style.visibility = l < wl + ww + 6 && l + s.offsetWidth > wl - 6 ? "hidden" : ""; });
      $("#hm-on").innerHTML = cur ? rect(cur.x - 1.5, cur.y, 3, cur.h, "hm-hot") : "";
      fig.classList.toggle("reading", !!cur);
      var l = marks.filter(inLab(held)), said = nEl.textContent + " " + nl.textContent;
      plot.setAttribute("aria-valuemin", 1); plot.setAttribute("aria-valuemax", l.length);
      plot.setAttribute("aria-valuenow", cur ? l.indexOf(cur) + 1 : l.length);
      read.style.left = read.style.top = "0px";
      if (!cur) { read.textContent = ""; plot.setAttribute("aria-valuetext", said); return; }
      /* releases by one lab on one day share a line: the one that opens is
         named first, the others after it */
      var same = marks.filter(function (k) { return k.e.org === cur.e.org && k.e.date === cur.e.date; }), who = cur.e._orgName + ", " + dayName(cur.e.date);
      var also = same.filter(function (k) { return k !== cur; }).map(function (k) { return k.e.model_name; }).join(", ");
      read.innerHTML = "<b>" + esc(cur.e.model_name) + "</b> <span>" + esc(who) + "</span>" + (also ? ' <span class="hm-also-day">Same day: ' + esc(also) + "</span>" : "");
      plot.setAttribute("aria-valuetext", cur.e.model_name + ", " + who + (also ? ", " + (same.indexOf(cur) + 1) + " of " + same.length + " that day" : "") + ". " + said);
      place(x, top);
    }
    /* the name tag stands inside the chart, clear of the title, the count, the
       first release's name, the lab names and the dot: of the open spots, the one
       nearest the line's top, left side first. Where none of those beside the
       line is open it looks across the whole chart, then tries a narrower tag. */
    function place(x, top) {
      read.style.maxWidth = "";
      var best = spot(x, top, false) || spot(x, top, true);
      for (var mw = 220; !best && mw >= 130; mw -= 30) { read.style.maxWidth = mw + "px"; best = spot(x, top, true); }
      read.style.visibility = best ? "" : "hidden";
      if (best) { read.style.left = best[0] + "px"; read.style.top = best[1] + "px"; }
    }
    function spot(x, top, across) {
      var w = read.offsetWidth, h = read.offsetHeight, best = null, cost = 1e9, max = (wide ? edge : W) - w - 12;
      var tries = [[x - w - 14, 0], [x + 14, 30], [x - w / 2, 60]];
      for (var s = 12; across && s <= max; s += 8) { tries.push([s, 90 + Math.abs(s + w / 2 - x)]); }
      var off = words.concat(firstAt, [{ l: x - 8, t: top - 8, r: x + 8, b: top + 8 }], wide ? [] : textBoxes([nEl, nl].concat(held ? [open] : [])));
      tries.forEach(function (c) {
        var l = Math.max(12, Math.min(max, c[0]));
        for (var y = 4; y <= H - h - 4; y += 6) {
          var d = Math.abs(y - (top - h - 8)) + c[1] + Math.abs(l - c[0]);
          if (d < cost && !off.some(function (o) { return l < o.r + 6 && l + w > o.l - 6 && y < o.b + 6 && y + h > o.t - 6; })) { cost = d; best = [l, y]; }
        }
      });
      return best;
    }
    /* a band lifts once the pointer has stayed on it a moment, so crossing the
       record quickly does not flash lab after lab */
    var want = null, wait = 0;
    function settle(o) {
      if (o && o === over) { return o; }
      if (o !== want) {
        unsettle();
        want = o;
        if (o) { wait = setTimeout(function () { if (cur) { over = want; show(); } }, 140); }
      }
      return null;
    }
    function unsettle() { clearTimeout(wait); want = null; }
    function set(t, m, o) { cancelAnimationFrame(raf); resting = false; fig.classList.remove("opening"); at = t; cur = m; over = o; show(); }
    /* the moment glides to t and the counts with it */
    function glide(t, ms, done) {
      cancelAnimationFrame(raf);
      if (CR.reducedMotion() || document.hidden) { at = t; show(); if (done) { done(); } return; }
      var from = at, start = performance.now();
      raf = requestAnimationFrame(function step(now) {
        var k = Math.max(0, Math.min(1, (now - start) / ms));
        at = k === 1 ? t : from + (t - from) * (1 - Math.pow(1 - k, 3));
        show();
        if (k < 1) { raf = requestAnimationFrame(step); } else if (done) { done(); }
      });
    }
    function rest() {
      if (resting) { return; }
      unsettle();
      fig.classList.remove("opening"); cur = null; over = null; resting = true; parked = false;
      glide(tNow, 350, function () { resting = false; });
    }
    /* back to today where a moment or a lab is being read */
    function reading() { return cur || over || at < tNow; }

    /* the moment under the pointer, the lab whose band is there, and the nearest release */
    function look(ev, reach) {
      var r = plot.getBoundingClientRect(), x = ev.clientX - r.left, y = ev.clientY - r.top, best = null, bd = 1e9, o = held, i;
      if (x > edge + 10) { return null; }
      var t = Math.max(marks[0].t, Math.min(tNow, t0 + (tNow - t0) * x / edge)), base = H;
      for (i = labs.length - 1; i >= 0 && !held; i--) {
        var n = marks.filter(until(t)).filter(inLab(labs[i])).length * unit;
        if (y <= base && y > base - n) { o = labs[i]; }
        base -= n;
      }
      /* over a band, only that lab's releases are named, so the name and the
         lifted band always agree */
      marks.filter(inLab(o)).forEach(function (m) {
        var dx = Math.abs(m.x - x), d = dx * 3 + (o ? 0 : y < m.y ? m.y - y : 0);
        if (dx <= reach && (o || m.y - y <= 30) && d < bd) { bd = d; best = m; }
      });
      /* a release under the pointer can be opened; elsewhere the last one before the line is named */
      var hit = best && Math.abs(best.x - x) <= Math.max(7, reach - 7) ? best : null;
      if (!best) { marks.filter(inLab(o)).forEach(function (m) { if (m.t <= t) { best = m; } }); }
      return { t: best ? Math.max(t, best.t) : t, m: best, o: o || (hit ? hit.e.org : null), hit: hit, band: o };
    }
    function go(m) { location.href = "explorer.html?id=" + encodeURIComponent(m.e.id); }
    /* the words and links over the picture keep the pointer to themselves */
    function overIntro(ev) {
      var p = plot.getBoundingClientRect(), x = ev.clientX - p.left, y = ev.clientY - p.top;
      return words.some(function (r) { return x < r.r + 16 && y > r.t - 16 && y < r.b + 16; });
    }

    /* pointer: moving sweeps, a click opens the release under it */
    plot.addEventListener("pointermove", function (ev) {
      if (ev.pointerType !== "mouse") { return; }
      var v = overIntro(ev) ? null : look(ev, 14);
      if (!v) { if (reading()) { rest(); } plot.classList.remove("hit"); return; }
      plot.classList.toggle("hit", !!v.hit);
      set(v.t, v.m, settle(v.o));
    });
    plot.addEventListener("pointerleave", function (ev) { if (ev.pointerType === "mouse" && reading()) { rest(); } });

    /* touch: a sideways drag sweeps and an up or down one still scrolls; a tap
       reads a release, and a second tap on it opens it */
    var down = null;
    plot.addEventListener("pointerdown", function (ev) { down = ev.pointerType === "mouse" ? null : { x: ev.clientX, moved: false }; });
    plot.addEventListener("pointermove", function (ev) {
      if (!down || ev.pointerType === "mouse") { return; }
      if (Math.abs(ev.clientX - down.x) > 6) { down.moved = true; }
      if (down.moved) { var v = look(ev, 24); if (v) { set(v.t, v.m, settle(v.o)); } }
    });
    plot.addEventListener("pointercancel", function () { if (down && !down.moved && reading()) { rest(); } down = null; });
    plot.addEventListener("click", function (ev) {
      var touch = down, v = look(ev, touch ? 24 : 14);
      down = null;
      if (!v || (touch && touch.moved)) { return; }
      if (touch) { if (v.hit && v.hit === cur) { go(v.hit); } else { set(v.t, v.m, v.o); } return; }
      if (v.hit) { go(v.hit); } else { hold(v.band === held ? null : v.band); }
    });
    document.addEventListener("pointerdown", function (ev) { if ((parked || ev.pointerType !== "mouse") && !plot.contains(ev.target) && !when.contains(ev.target) && reading()) { rest(); } });

    /* the handle: a drag moves the line and leaves it where it is let go,
       until something else on the page is pressed or the pointer enters the chart */
    var grip = null, parked = false;
    when.addEventListener("pointerdown", function (ev) {
      if (ev.button) { return; }
      grip = ev.clientX - plot.getBoundingClientRect().left - X(at);
      when.setPointerCapture(ev.pointerId); ev.preventDefault();
    });
    when.addEventListener("pointermove", function (ev) {
      if (grip === null) { return; }
      var x = ev.clientX - plot.getBoundingClientRect().left - grip, m = null;
      var t = Math.max(marks[0].t, Math.min(tNow, t0 + (tNow - t0) * x / edge));
      marks.filter(inLab(held)).forEach(function (k) { if (k.t <= t) { m = k; } });
      parked = t < tNow;
      set(t, parked ? m : null, null);
    });
    ["pointerup", "pointercancel"].forEach(function (n) { when.addEventListener(n, function () { grip = null; }); });

    /* labs */
    /* letting go of a lab lets go of its count too, though the pointer is still there */
    function hold(o) { held = o; if (!o) { unsettle(); over = null; } show(); }
    names.addEventListener("pointerover", function (ev) { var b = ev.target.closest(".hm-lab"); if (b && ev.pointerType === "mouse") { unsettle(); cur = null; over = b.dataset.o; resting = false; glide(tNow, 250); } });
    names.addEventListener("pointerleave", function () { if (reading()) { rest(); } });
    names.addEventListener("focusin", function (ev) { if (ev.target.matches(":focus-visible")) { set(tNow, null, ev.target.dataset.o); } });
    names.addEventListener("focusout", function () { over = null; show(); });
    names.addEventListener("click", function (ev) {
      var b = ev.target.closest(".hm-lab");
      if (!b) { return; }
      hold(b.dataset.o === held ? null : b.dataset.o);
    });

    /* keyboard: arrows step release by release, through the held lab where there is one */
    plot.addEventListener("keydown", function (ev) {
      var l = marks.filter(inLab(held)), i = l.indexOf(cur), n = l.length - 1, k = ev.key;
      if (k === "Enter" && cur) { go(cur); return; }
      if (k === "ArrowLeft" || k === "ArrowDown") { i = i < 0 ? n : Math.max(0, i - 1); }
      else if (k === "ArrowRight" || k === "ArrowUp") { i = i < 0 ? n : Math.min(n, i + 1); }
      else if (k === "Home") { i = 0; }
      else if (k === "End") { i = n; }
      else { return; }
      ev.preventDefault();
      unsettle();
      set(l[i].t, l[i], l[i].e.org);
    });
    fig.addEventListener("keydown", function (ev) { if (ev.key === "Escape") { held = null; rest(); } });
    plot.addEventListener("blur", function () { if (reading()) { rest(); } });

    function redraw() { if (draw()) { show(); } }
    redraw();
    /* drawn again at every size, so a page that opens with no size still fills in */
    if (window.ResizeObserver) { new ResizeObserver(redraw).observe(plot); } else { window.addEventListener("resize", redraw); }
    if (document.fonts && document.fonts.ready) { document.fonts.ready.then(redraw); }
    /* once, on arrival: the record draws itself from its first release to today */
    if (!CR.reducedMotion() && !document.hidden) {
      fig.classList.add("opening");
      at = marks[0].t;
      glide(tNow, 1500, function () { fig.classList.remove("opening"); });
      document.addEventListener("visibilitychange", function () { if (document.hidden && fig.classList.contains("opening")) { set(tNow, null, null); } });
    }

    /* a table for screen readers: every month and its count */
    $("#hm-cap").innerHTML = "Releases per month, " + monthName(months[0].k) + " to " + monthName(nowK) + "." +
      '<table><thead><tr><th scope="col">Month</th><th scope="col">Releases</th></tr></thead><tbody>' +
      months.map(function (m) { return "<tr><td>" + monthLabel(m.k, partial && m.k === nowK ? D.asOf : null) + "</td><td>" + m.n + "</td></tr>"; }).join("") +
      "</tbody></table>";

    /* ---------- findings ---------- */
    /* shares divide by checked releases only */
    var sc = CR.discCounts(rel, "system_card");
    console.assert(Math.abs(sc.share - D.views.tiles.share_with_system_card) < 0.005, "system card share matches the derived tile");
    if (sc.researched) {
      setTake("t-card", Math.round(100 * sc.share) + "%",
        "of " + sc.researched + " checked releases came with a document called a system card");
    } else { setTake("t-card", null); }
    /* either document, among releases checked for both */
    var both = rel.filter(function (e) { return e._disc.system_card !== "not_researched" && e._disc.model_card !== "not_researched"; });
    var either = both.filter(function (e) { return e._disc.system_card === "disclosed" || e._disc.model_card === "disclosed"; });
    if (both.length) {
      setTake("t-either", Math.round(100 * either.length / both.length) + "%",
        "of " + both.length + " releases checked for both came with a system card or a model card. For this record, nobody graded what these documents say.");
    } else { setTake("t-either", null); }

    /* how often the lab's own number was the higher one is on the
       overview; here, only that so few pairs cannot test the claim */
    var nP = CR.pairs(D).length, N = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"][nP];
    if (N) {
      $("#t-pair .hm-tw").textContent = "A lab's own score can be compared with an independent score only " +
        (nP === 1 ? "once. One pair is" : N + " times. " + N.charAt(0).toUpperCase() + N.slice(1) + " pairs are") + " too few to say whether labs overstate.";
    } else { $("#t-pair").classList.add("gone"); }
  }).catch(function (err) {
    $("#hm-fail").textContent = "The record could not be loaded in this session (" + (err && err.message ? err.message : "unknown error") + "). Reloading the page retries.";
    $("#hm-fail").hidden = false;
    $("#hm-stage").classList.add("failed");
  });
})();
