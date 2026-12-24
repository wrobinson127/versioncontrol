"""Browser checks for every page, against the site as it deploys.

The site is built exactly as pages.yml builds it (tools/site_dist.py), so
the CSV files, the sitemap and llms.txt are checked too: each returns 200.

At 1440, 768 and 390, on every page: no sideways scroll; no uncaught error,
console error, failed request or 4xx/5xx response; and, at 768, no text
crushed sideways (a visible text block narrower than 120px holding more
than three words).

On the home page, at every width: the release count, one line per release
and the findings load from the record, and a release reads from the
keyboard. No block overlaps another or runs off the page at twenty sizes,
with and without a visible scrollbar, at rest, while it is read and when the
data fails. A record dated early January reads right. One dropped or slow
request for a script or data file does not leave the page without its record.

On the story:
  - at 390 and 768, no chart label renders below 11px;
  - at 1440, 768 and 390, each view finishes forming when its step text is
    in the middle of the screen (on a phone or tablet, the middle of the
    band under the pinned chart; a note taller than that band settles with
    its top just below the chart), and at 1440 a view is still forming
    while its text is low: the chart stands between the previous view and
    this one (a chart that reports no position fails);
  - at 390 and 768, each settled note rests below the sticky chart card
    instead of sliding under it;
  - every settled view reads a mark's record from the keyboard;
  - on a touch phone, the first tap on a mark shows its record without
    leaving the page, a tap elsewhere closes it, and a second tap on the
    same mark opens the entry in the explorer.

The theme: with no saved choice a page follows the system light or dark
setting; a saved choice wins over it.

usage: python tools/check_pages.py .   (needs playwright + chromium)
"""
import os
import sys
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_dist  # noqa: E402

repo = sys.argv[1]
dist = site_dist.build(repo, "dist_pages")

# What the front door must show, read straight from the record, so a page
# that stops following the data (a frozen count, a stale "newest") fails.
sys.path.insert(0, repo)
import datetime  # noqa: E402
from pipeline import store  # noqa: E402
_rel = [e for e in store.read_entries(root=repo) if e.get("entry_type") == "release"]
_newest = max(e["date"] for e in _rel)
EXPECT_COUNT = len(_rel)
EXPECT_NEWEST_DATE = datetime.date.fromisoformat(_newest).strftime("%-d %b %Y" if os.name != "nt" else "%#d %b %Y")
EXPECT_NEWEST_NAMES = {e["model_name"] for e in _rel if e["date"] == _newest}
# the home title's pace: a full year, so it reads the same way in January
import gzip, json  # noqa: E402,E401
_as_of = json.loads(gzip.decompress(open(os.path.join(repo, "data/derived/views.json.gz"), "rb").read()))["tiles"]["as_of"]
_WORD = ["", "", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def pace(as_of):
    """The last 365 days on record over their releases, in the title's words."""
    since = (datetime.date.fromisoformat(as_of) - datetime.timedelta(days=365)).isoformat()
    n = int(365 / max(1, sum(1 for e in _rel if e["date"] > since)) + 0.5)
    return "every day" if n <= 1 else "every " + (_WORD[n] if n < len(_WORD) else str(n)) + " days"


EXPECT_EVERY = pace(_as_of)
srv, url = site_dist.serve(dist)

# The home page's blocks as drawn: any two that touch, any text off the edge or
# on the record itself, a sideways scroll, or a name tag outside the chart.
# a line of text is measured at its own line height, which a tight title sets
# smaller than its font's box
HOME_FAULTS = """()=>{const vis=e=>e&&getComputedStyle(e).display!='none'&&!e.hidden&&e.getClientRects().length;
const tx=e=>{const o=[],w=document.createTreeWalker(e,4);let n;while(n=w.nextNode()){const q=n.parentElement;if(!n.textContent.trim()||q.closest('[hidden],.sr')||(q.closest('.hm-cue')&&getComputedStyle(q.closest('.hm-cue')).opacity==='0'))continue;const r=document.createRange();r.selectNodeContents(n);const h=parseFloat(getComputedStyle(q).lineHeight);for(const c of r.getClientRects())if(c.width>1){const s=h?Math.max(0,(c.height-h)/2):0;o.push({left:c.left,right:c.right,top:c.top+s,bottom:c.bottom-s})}}return o};
const B={h1:'.hm-intro h1',what:'.hm-what',paths:'.hm-paths',err:'#hm-fail',total:'.hm-total',first:'#hm-first',years:'#hm-years',when:'#hm-when',labs:'#hm-labs',src:'#hm-src',tip:'.reading .hm-read'},R={};
for(const k in B){const e=document.querySelector(B[k]);if(vis(e)&&getComputedStyle(e).visibility!=='hidden')R[k]=k==='tip'?[e.getBoundingClientRect()]:k==='paths'?[...e.children].map(c=>c.getBoundingClientRect()):tx(e)}
const bad=[],K=Object.keys(R),hit=(a,b)=>a.left<b.right-.5&&b.left<a.right-.5&&a.top<b.bottom-.5&&b.top<a.bottom-.5;
for(let i=0;i<K.length;i++)for(let j=i+1;j<K.length;j++){if(R[K[i]].some(a=>R[K[j]].some(b=>hit(a,b))))bad.push(K[i]+'x'+K[j])}
const D=document.documentElement;if(D.scrollWidth>D.clientWidth)bad.push('sideways '+D.scrollWidth+'>'+D.clientWidth);
for(const k of K)if(k!='labs')for(const r of R[k])if(r.left<8||r.right>D.clientWidth-(k=='years'?0:6))bad.push(k+' edge '+Math.round(r.left)+'-'+Math.round(r.right));
const p=document.querySelector('#hm-plot').getBoundingClientRect();if(R.tip&&(R.tip[0].top<p.top-1||R.tip[0].bottom>p.bottom+1))bad.push('tip outside chart');
const L=[...document.querySelectorAll('.hm-l')].map(l=>l.getBoundingClientRect());if(p.width)for(const k of ['h1','what','paths','total'])if((R[k]||[]).some(r=>L.some(l=>hit({left:r.left-2,right:r.right+2,top:r.top-2,bottom:r.bottom+2},l))))bad.push(k+' on the record');
return bad}"""
HOME_SIZES = [(1440, 900), (1280, 720), (1280, 640), (1180, 820), (1024, 768), (960, 600), (915, 800), (905, 800), (900, 740),
              (896, 414), (853, 480), (844, 390), (768, 1024), (721, 740), (721, 560), (390, 844), (390, 664), (340, 800), (320, 800), (320, 600)]


def home_layout(p, b):
    """Nothing on the home page prints over anything else: at every size, with and
    without a visible scrollbar, at rest, while it is read, and when data fails."""
    real = p.chromium.launch(ignore_default_args=["--hide-scrollbars"])
    for br, bar in ((b, "no scrollbar"), (real, "scrollbar")):
        pg = br.new_page(reduced_motion="reduce")
        pg.goto(url + "index.html")
        pg.wait_for_selector(".hm-l", state="attached")
        for w, h in HOME_SIZES:
            pg.set_viewport_size({"width": w, "height": h})
            pg.wait_for_timeout(150)
            faults = set(pg.evaluate(HOME_FAULTS))
            box = pg.locator("#hm-plot").bounding_box()
            top = pg.evaluate("scrollY")
            pg.evaluate("y => scrollTo(0, y)", max(0, box["y"] + top + box["height"] - h + 4))
            box = pg.locator("#hm-plot").bounding_box()
            for i in range(1, 12):
                for f in (0.5, 0.85):
                    y = box["y"] + box["height"] * f
                    if 60 < y < h:
                        pg.mouse.move(box["x"] + box["width"] * i / 12, y)
                        faults |= {x + " while reading" for x in pg.evaluate(HOME_FAULTS)}
            pg.mouse.move(1, 1)
            pg.evaluate("scrollTo(0, 0)")
            check(f"home: nothing overlaps or runs off @{w}x{h}, {bar}", not faults, sorted(faults)[:4])
            names = pg.evaluate("[...document.querySelectorAll('.hm-lab')].filter(b => b.offsetWidth && b.textContent.match(/\\d$/)).length")
            check(f"home: every lab's name and count are there @{w}x{h}, {bar}", names == len({e["org"] for e in _rel}), names)
        pg.close()
    real.close()

    # every release, one by one from the keyboard: its name tag shows, on open ground
    for w, h in ((1440, 900), (1280, 640), (960, 600), (853, 480), (390, 844), (375, 667), (360, 740), (320, 600)):
        pg = b.new_page(viewport={"width": w, "height": h}, reduced_motion="reduce")
        pg.goto(url + "index.html")
        pg.wait_for_selector(".hm-l", state="attached")
        pg.evaluate("document.fonts.ready.then(() => 1)")
        pg.wait_for_timeout(300)
        got = pg.evaluate("""() => { const p = document.querySelector('#hm-plot'), t = document.querySelector('#hm-read'), faults = %s;
          const key = k => p.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true })), bad = new Set();
          p.focus(); key('Home'); const n = +p.getAttribute('aria-valuemax'); let hidden = 0;
          for (let i = 0; i < n; i++) { if (i) key('ArrowRight'); if (getComputedStyle(t).visibility === 'hidden') hidden++; faults().forEach(f => bad.add(f)); }
          return [n, hidden, [...bad]]; }""" % HOME_FAULTS)
        check(f"home: every release has its name tag, clear of everything @{w}x{h}", got[0] == EXPECT_COUNT and not got[1] and not got[2], got)
        pg.close()

    # a stylesheet that fails once is asked for again, and the page ends as usual;
    # while it is missing, the home page's chart stays out of sight
    shape = "[...document.querySelectorAll('main svg, main canvas')].map(e => Math.round(e.getBoundingClientRect().width)).filter(Boolean).join()"
    for name in ("index", "overview", "story", "explorer", "methodology", "data", "about", "changes"):
        ends = []
        for fails in (0, 1):
            pg, asked = b.new_page(viewport={"width": 1280, "height": 800}, reduced_motion="reduce"), []
            pg.route("**/css/site.css*", lambda r: (asked.append(r.request.url), r.fulfill(status=503) if len(asked) <= fails else r.continue_()))
            pg.goto(url + name + ".html")
            pg.wait_for_function("getComputedStyle(document.querySelector('.topbar')).position !== 'static'", timeout=15000)
            pg.wait_for_timeout(1800)
            ends.append((pg.evaluate(shape), pg.evaluate("document.documentElement.scrollHeight"), pg.evaluate(HOME_FAULTS) if name == "index" else []))
            pg.close()
        check(f"{name}: a stylesheet that fails once is asked for again and the page ends the same",
              ends[0][0] == ends[1][0] and abs(ends[0][1] - ends[1][1]) < 3 and not ends[1][2], [(a[:80], h, f) for a, h, f in ends])
    pg, asked = b.new_page(), []
    pg.route("**/css/site.css*", lambda r: (asked.append(1), r.fulfill(status=503)))
    pg.goto(url + "index.html")
    pg.wait_for_timeout(2500)
    check("home: without its styles the chart stays hidden and the words stand, after two tries",
          len(asked) == 2 and not pg.is_visible("#hm-pulse") and pg.is_visible("#hm-h"), asked)
    pg.close()

    # a lab let go gives the count back at once, with the pointer still on it
    pg = b.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    pg.goto(url + "index.html")
    pg.wait_for_selector(".hm-l", state="attached")
    lab = pg.locator(".hm-lab").first
    lab.click()
    one = pg.inner_text("#hm-n")
    lab.click()
    check("home: letting go of a lab gives the full count back at once",
          one != pg.inner_text("#hm-n") and pg.inner_text("#hm-n").replace(",", "") == str(EXPECT_COUNT), [one, pg.inner_text("#hm-n")])
    pg.close()

    # when the data fails the message stands in the title block, clear of the words
    for w, h in ((1440, 900), (1280, 800), (853, 480), (390, 844), (320, 800)):
        pg = b.new_page(viewport={"width": w, "height": h})
        pg.route("**/views.json.gz", lambda r: r.fulfill(status=500))
        pg.goto(url + "index.html")
        pg.wait_for_selector("#hm-fail:not([hidden])")
        faults = pg.evaluate(HOME_FAULTS)
        check(f"home: the error is readable and alone @{w}x{h}", not faults and not pg.is_visible(".hm-total"), faults)
        pg.close()

    # a slow first request still counts when the second one fails
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    asked = []

    def slow(route):
        asked.append(route)
        if len(asked) == 2:
            route.abort("connectionrefused")
    pg.route("**/entries/2025*", slow)
    pg.goto(url + "index.html")
    for _ in range(100):
        pg.wait_for_timeout(100)
        if len(asked) > 1:
            break
    pg.wait_for_timeout(500)
    waiting = pg.is_hidden("#hm-fail")
    asked[0].continue_()
    pg.wait_for_timeout(2500)
    check("home: the first answer counts though the second request failed",
          len(asked) == 2 and waiting and pg.locator(".hm-l").count() == EXPECT_COUNT, [len(asked), waiting])
    pg.close()

    # early January, before the year's first release: the title still counts a full year
    jan = f"{int(_as_of[:4]) + 1}-01-04"
    views = json.loads(gzip.decompress(open(os.path.join(dist, "data/derived/views.json.gz"), "rb").read()))
    views["tiles"]["as_of"] = jan
    for w, h in ((1440, 900), (390, 844)):
        pg = b.new_page(viewport={"width": w, "height": h}, reduced_motion="reduce")
        errs = site_dist.watch(pg)
        pg.route("**/views.json.gz", lambda r: r.fulfill(status=200, body=json.dumps(views)))
        pg.goto(url + "index.html")
        pg.wait_for_selector(".hm-l", state="attached")
        pg.wait_for_timeout(200)
        got = [pg.inner_text("#hm-every"), pg.inner_text("#hm-src"), pg.evaluate(HOME_FAULTS), errs]
        check(f"home: a record dated {jan} reads right @{w}", got[0] == pace(jan) and jan in got[1] and not got[2] and not errs, got)
        pg.close()

    # a held lab lets go on a second press, by touch and by key, and has its own link
    ctx = b.new_context(viewport={"width": 1180, "height": 820}, has_touch=True, reduced_motion="reduce")
    pg = ctx.new_page()
    pg.goto(url + "index.html")
    pg.wait_for_selector(".hm-l", state="attached")
    lab = pg.locator(".hm-lab").nth(3)
    for how, press in (("touch", lab.tap), ("keyboard", lambda: lab.press("Enter"))):
        press()
        on = [lab.get_attribute("aria-pressed"), pg.get_attribute("#hm-open", "href") or "", pg.is_visible("#hm-open")]
        press()
        off = [lab.get_attribute("aria-pressed"), pg.is_visible("#hm-open"), pg.url.endswith("index.html")]
        check(f"home: a second press lets a lab go by {how}", on[0] == "true" and "lab=" in on[1] and on[2] and off == ["false", False, True], [on, off])

    # releases one lab made on one day: the arrows name each in turn, and Enter opens the one named
    days = {}
    for e in _rel:
        days.setdefault((e["org"], e["date"]), []).append(e)
    group = max(days.values(), key=lambda g: (len(g), g[0]["date"]))
    by_name = {e["id"]: e["model_name"] for e in group}
    pg.focus("#hm-plot")
    said = []
    for _ in range(EXPECT_COUNT):
        pg.keyboard.press("ArrowLeft")
        t = pg.get_attribute("#hm-plot", "aria-valuetext")
        if f"of {len(group)} that day" in t and any(t.startswith(n + ", ") for n in by_name.values()):
            said.append(pg.inner_text("#hm-read b"))
            if len(said) == 2:
                break
    pg.keyboard.press("Enter")
    pg.wait_for_url("**/explorer.html?id=*")
    opened = urllib.parse.unquote(pg.url.split("id=")[1])
    check("home: the arrows tell same-day releases apart and Enter opens the one named",
          len(set(said)) == 2 and by_name.get(opened) == said[-1], [said, opened])
    ctx.close()


PAGES = sorted(f for f in os.listdir(dist) if f.endswith(".html"))
ok = True


def check(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (f" | {detail}" if detail else ""))


for path in ("data/releases.csv", "data/scores.csv", "sitemap.xml", "llms.txt", "DATA_LICENSE.md"):
    try:
        status = urllib.request.urlopen(url + path).status
    except Exception as err:  # noqa: BLE001
        status = str(err)
    check(f"{path} returns 200", status == 200, status)

CRUSH = """() => {
  const out = [];
  document.querySelectorAll('body *').forEach(el => {
    if (el.closest('svg, [hidden], .visually-hidden, .sr, dialog:not([open])')) return;
    const own = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim();
    if (!own) return;
    const words = own.split(/\\s+/).length;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || !el.getBoundingClientRect().width) return;
    // inline text wraps inside the nearest block that holds it: measure that block
    let box = el;
    while (box.parentElement && getComputedStyle(box).display === 'inline') box = box.parentElement;
    const r = box.getBoundingClientRect();
    // a short name on one line is narrow, not crushed
    if (el.getClientRects().length === 1 && el.getBoundingClientRect().height < 1.6 * (parseFloat(cs.lineHeight) || 1.3 * parseFloat(cs.fontSize))) return;
    if (r.width < 120 && words > 3 && cs.whiteSpace !== 'nowrap') out.push(el.tagName.toLowerCase() + '.' + el.className + ' ' + Math.round(r.width) + 'px: ' + own.slice(0, 40));
  });
  return out; }"""

SHOWN = "(() => { const g = document.querySelector('#ov .ovg.on'); return g ? +g.getAttribute('data-v') : -1; })()"
TO_MID = """(k) => {
    const el = document.querySelector('.step[data-step="' + k + '"]'), b = el.getBoundingClientRect();
    const g = document.getElementById('graphic'), narrow = g.getBoundingClientRect().width < 900;
    const bar = document.querySelector('.topbar').offsetHeight, tb = document.querySelector('.tabbar');
    const tab = getComputedStyle(tb).display !== 'none' ? tb.offsetHeight : 0;
    const card = bar + Math.round(g.getBoundingClientRect().height * 0.56);
    const mid = narrow ? (card + innerHeight - tab) / 2 : innerHeight / 2;
    if (narrow && b.height > innerHeight - tab - card - 24) { window.scrollTo(0, window.scrollY + b.top - (card + 12) + 2); return; }
    window.scrollTo(0, window.scrollY + (b.top + b.bottom) / 2 - mid); }"""
PROGRESS = "(() => { const v = document.getElementById('graphic').getAttribute('data-progress'); return v === null ? -1 : +v; })()"
# the chart card on a phone or tablet: the top bar plus the pinned band
BELOW_CARD = """(k) => {
    const g = document.getElementById('graphic'), card = document.querySelector('.topbar').offsetHeight + Math.round(g.getBoundingClientRect().height * 0.56);
    const s = document.querySelector('.step[data-step="' + k + '"]').getBoundingClientRect();
    return [Math.round(s.top), card]; }"""
FIND_MARK = """() => {
    const hit = document.getElementById('hit'), tip = document.getElementById('tip'), r = hit.getBoundingClientRect();
    for (let y = r.top + 4; y < r.bottom - 4; y += 4) for (let x = r.left + 4; x < r.right - 4; x += 4) {
      hit.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: x, clientY: y, pointerType: 'mouse' }));
      if (tip.classList.contains('on')) { hit.dispatchEvent(new PointerEvent('pointerleave', { pointerType: 'mouse' })); return [x, y]; }
    }
    return null; }"""
TIP_ON = "document.getElementById('tip').classList.contains('on')"

with sync_playwright() as p:
    b = p.chromium.launch()
    for page in PAGES:
        for w in (1440, 768, 390):
            pg = b.new_page(viewport={"width": w, "height": 844})
            errs = site_dist.watch(pg)
            pg.goto(url + page, wait_until="networkidle")
            pg.wait_for_timeout(500)
            sw = pg.evaluate("document.documentElement.scrollWidth")
            check(f"{page} no sideways scroll @{w}", sw <= w, f"{sw}px")
            if w in (390, 768):
                crushed = pg.evaluate(CRUSH)
                check(f"{page} no text crushed sideways @{w}", not crushed, crushed[:3])
            if page == "story.html" and w in (390, 768):
                smallest = pg.evaluate("""() => {
                    let m = 99;
                    document.querySelectorAll('svg text').forEach(t => {
                      const r = t.getBoundingClientRect();
                      if (!r.width || !t.textContent.trim()) { return; }
                      const fs = parseFloat(getComputedStyle(t).fontSize);
                      const svg = t.ownerSVGElement, vb = svg && svg.viewBox && svg.viewBox.baseVal;
                      const scale = vb && vb.width ? svg.getBoundingClientRect().width / vb.width : 1;
                      m = Math.min(m, fs * scale);
                    });
                    return m; }""")
                check(f"story labels >= 11px @{w}", smallest >= 11, f"{smallest:.1f}px")
            if page == "story.html":
                for k in range(1, 6):
                    if w == 1440:
                        pg.evaluate("""(k) => { const b = document.querySelector('.step[data-step="' + k + '"]').getBoundingClientRect();
                            window.scrollTo(0, window.scrollY + (b.top + b.bottom) / 2 - innerHeight * 0.8); }""", k)
                        pg.wait_for_timeout(1600)
                        at = pg.evaluate(PROGRESS)
                        check(f"story view {k} still forming with its text low on the screen @{w}", k - 1 < at < k, f"chart at {at}")
                    pg.evaluate(TO_MID, k)
                    pg.wait_for_timeout(1600)
                    shown = pg.evaluate(SHOWN)
                    check(f"story view {k} settled with its text mid-screen @{w}", shown == k, f"view shown: {shown}")
                    if w in (390, 768):
                        top, card = pg.evaluate(BELOW_CARD, k)
                        check(f"story note {k} rests below the chart card @{w}", top >= card - 1, f"note top {top}, card bottom {card}")
                    over = pg.evaluate("""(() => { const h = document.getElementById('hit').getBoundingClientRect();
                        const el = document.elementFromPoint(h.left + h.width * 0.75, h.top + h.height * 0.5); return el ? el.id || el.className : ''; })()""")
                    if w in (1440, 390):
                        check(f"story view {k} takes the pointer @{w}", over == "hit", over)
                    pg.focus("#hit")
                    pg.keyboard.press("ArrowRight")
                    pg.wait_for_timeout(150)
                    tip = pg.evaluate("(() => { const t = document.getElementById('tip'); return t.classList.contains('on') ? t.textContent : ''; })()")
                    check(f"story view {k} reads a mark's record from the keyboard @{w}", "Open in explorer" in tip, tip[:60])
                    pg.keyboard.press("Escape")
            if page == "index.html":
                # the record draws itself on arrival; read it once that has finished
                pg.wait_for_function("document.querySelector('.hm-l') && !document.querySelector('.opening')", timeout=15000)
                got = pg.evaluate("""() => [document.getElementById('hm-n').textContent, document.querySelectorAll('.hm-l').length,
                    [...document.querySelectorAll('.hm-t:not(.gone)')].map(t => t.innerText), document.querySelectorAll('.hm-t').length]""")
                check(f"home count, one line per release and findings load from the record @{w}",
                      got[0].replace(",", "").isdigit() and str(got[1]) == got[0].replace(",", "") and got[3] >= 2 and len(got[2]) == got[3] and any(c.isdigit() for c in got[2][0]) and " pairs are too few" in got[2][1], got)
                every = pg.evaluate("document.getElementById('hm-every').textContent")
                check(f"home title's pace matches the record @{w}", every == EXPECT_EVERY, [every, EXPECT_EVERY])
                pg.focus("#hm-plot")
                pg.keyboard.press("ArrowLeft")
                pg.wait_for_timeout(100)
                read = pg.evaluate("document.getElementById('hm-plot').getAttribute('aria-valuetext')")
                check(f"home reads a release and the count from the keyboard @{w}", "release" in read, read)
                check(f"home count and newest release match the record @{w}",
                      got[0].replace(",", "") == str(EXPECT_COUNT) and EXPECT_NEWEST_DATE in read
                      and any(n in read for n in EXPECT_NEWEST_NAMES),
                      [got[0], read, EXPECT_COUNT, EXPECT_NEWEST_DATE])
                pg.keyboard.press("Escape")
                pg.wait_for_timeout(500)
                now = pg.inner_text("#hm-day")
                pg.locator("#hm-when").scroll_into_view_if_needed()
                h = pg.locator("#hm-when").bounding_box()
                pg.mouse.move(h["x"] + h["width"] / 2, h["y"] + h["height"] / 2)
                pg.mouse.down()
                pg.mouse.move(h["x"] - w * 0.3, h["y"] + 10, steps=6)
                pg.mouse.up()
                pg.wait_for_timeout(300)
                then = [pg.inner_text("#hm-day"), pg.inner_text("#hm-n")]
                check(f"home: dragging the date handle takes the chart back and stays @{w}",
                      then[0] != now and int(then[1].replace(",", "")) < EXPECT_COUNT, [now, then])
            check(f"{page} no errors or failed requests @{w}", not errs, errs[:2])
            pg.close()

    home_layout(p, b)

    # one dropped request must not leave the home page without its record
    for part in ("js/app.js", "js/home.js", "views.json.gz", "entries/2025"):
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        dropped = []

        def drop(route):
            if part in route.request.url and not dropped:
                dropped.append(route.request.url)
                route.abort("connectionrefused")
            else:
                route.continue_()
        pg.route("**/*", drop)
        pg.goto(url + "index.html")
        try:
            pg.wait_for_selector(".hm-lab", state="attached", timeout=10000)
        except Exception:
            pass
        check(f"home draws the record after one dropped request for {part}",
              bool(dropped) and pg.locator(".hm-l").count() == EXPECT_COUNT, dropped)
        pg.close()

    # touch: the first tap shows the record, a tap elsewhere closes it, a second tap opens it
    ctx = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    errs = site_dist.watch(pg)
    pg.goto(url + "story.html", wait_until="networkidle")
    pg.wait_for_timeout(800)
    pg.evaluate(TO_MID, 3)
    pg.wait_for_timeout(1800)
    xy = pg.evaluate(FIND_MARK)
    check("story touch: a mark is under the finger in view 3", xy is not None, xy)
    if xy:
        pg.wait_for_timeout(200)
        pg.touchscreen.tap(*xy)
        pg.wait_for_timeout(400)
        first = [pg.evaluate(TIP_ON), pg.url.endswith("story.html")]
        check("story touch: the first tap shows the record and stays on the page", first == [True, True], first)
        link = pg.evaluate("(() => { const a = document.querySelector('#tip .t-open a'); return a ? a.getAttribute('href') : null; })()")
        check("story touch: the record carries an Open in explorer link", bool(link) and link.startswith("explorer.html?id="), link)
        away = pg.evaluate("(() => { const r = document.querySelector('.step.is-active p').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        pg.touchscreen.tap(*away)
        pg.wait_for_timeout(300)
        check("story touch: a tap elsewhere closes the record", not pg.evaluate(TIP_ON))
        pg.touchscreen.tap(*xy)
        pg.wait_for_timeout(300)
        with pg.expect_navigation(timeout=5000):
            pg.touchscreen.tap(*xy)
        check("story touch: a second tap on the same mark opens it in the explorer", "explorer.html?id=" in pg.url, pg.url)
    check("story touch: no errors or failed requests", not errs, errs[:2])
    ctx.close()

    # theme: the system setting with no saved choice; a saved choice wins
    for scheme in ("light", "dark"):
        ctx = b.new_context(color_scheme=scheme)
        pg = ctx.new_page()
        pg.goto(url + "about.html", wait_until="networkidle")
        got = pg.evaluate("[document.documentElement.getAttribute('data-theme'), localStorage.getItem('vc-theme')]")
        check(f"theme follows a {scheme} system with no saved choice, and saves nothing", got == [scheme, None], got)
        ctx.close()
    ctx = b.new_context(color_scheme="light")
    ctx.add_init_script("try { localStorage.setItem('vc-theme', 'dark'); } catch (e) {}")
    pg = ctx.new_page()
    pg.goto(url + "about.html", wait_until="networkidle")
    got = pg.evaluate("document.documentElement.getAttribute('data-theme')")
    check("a saved dark choice wins over a light system", got == "dark", got)
    ctx.close()
    b.close()
srv.shutdown()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
