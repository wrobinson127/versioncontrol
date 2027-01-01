"""Generate site/story.html: the story of the record, in the site's shell.

What is built here, from data/ at build time:
  - every sentence on the page that carries a number: the five step
    headings (each states its view's point, worked out from the record),
    the step texts, the disclosure finding, the text version and the source
    line. They must be rebuilt whenever the record changes (CI runs --check);
  - the disclosure figure, as static SVG, so the finding reads without
    script;
  - the text version: every view in words and tables, visually hidden
    (screen readers read it; a page without script shows it);
  - the page itself, in the shared shell (pipeline/site_shell.py).

What is drawn in the browser (site/js/story.js): the one canvas of release
marks that morphs through the hero and the five views as the reader
scrolls. It reads the same published files at load and adds no sentence of
its own beyond chart labels. Without script, or before it runs, the page is
the hero, the five step texts, the text version and the finding.

    python -m pipeline.build_story            # write site/story.html
    python -m pipeline.build_story --check    # fail if it has drifted
"""
import gzip
import json
import pathlib
import re
import statistics
import sys
from collections import defaultdict
from datetime import date

from pipeline import site_shell

ROOT = pathlib.Path(".")
OUT = ROOT / "site" / "story.html"

V = json.loads(gzip.decompress((ROOT / "data/derived/views.json.gz").read_bytes()))
tiles = V["tiles"]
# Rendered dates come from the data, never from a literal in this file: a
# constant here rebuilds identically every time and stays self-consistent
# while wrong, which --check cannot catch.
AS_OF = tiles["as_of"]
REG = ["openai", "anthropic", "google-deepmind", "meta", "xai", "mistral",
       "deepseek", "alibaba-qwen", "moonshot", "zai", "cohere", "amazon"]
NM = {"openai": "OpenAI", "anthropic": "Anthropic", "google-deepmind": "Google DeepMind",
      "meta": "Meta", "xai": "xAI", "mistral": "Mistral", "deepseek": "DeepSeek",
      "alibaba-qwen": "Alibaba (Qwen)", "moonshot": "Moonshot AI", "zai": "Z.ai (Zhipu)",
      "cohere": "Cohere", "amazon": "Amazon"}
ro = {o: i for i, o in enumerate(REG)}
# releases only: the disclosure matrix holds one row per release
rel = sorted(V["disclosure_matrix"]["rows"], key=lambda r: r["date"])
series = {f'{s["benchmark"]}|{s["source_class"]}': s for s in V["trajectory"]["series"]}
gpqa_pts = sorted(series["gpqa-diamond|INDEPENDENT"]["points"], key=lambda p: p["date"])
score_by_entry = {p["entry_id"]: p["value"] for p in gpqa_pts}
swe_pts = sorted(series["swe-bench-verified|INDEPENDENT"]["points"], key=lambda p: p["date"])
swe_by_entry = {p["entry_id"]: p["value"] for p in swe_pts}
# Three paper states, straight from the derived matrix: "disclosed",
# "not_disclosed" (a researched absence) and "not_researched" (our own gap,
# never in a denominator).
paper_state = {r["entry_id"]: r["cells"]["paper"] for r in V["disclosure_matrix"]["rows"]}
paper_by_entry = {k: v == "disclosed" for k, v in paper_state.items()}
paper_researched = {k: v != "not_researched" for k, v in paper_state.items()}
yearly = {y["year"]: y["releases"] for y in V["cadence"]["yearly"]}
BENCH_LABEL = {"gpqa-diamond": "GPQA Diamond", "swe-bench-verified": "SWE-bench Verified"}

# ---- the entries: parameter counts, availability, provenance dates, pairs ----
param_by_entry = {}
avail_by_entry = {}
_epoch_models_rd = []   # sources of kind epoch_csv ("Data on AI models")
_epoch_bench_rd = []    # INDEPENDENT scores (Epoch's benchmarking data)
_pairs = {}
for yr in sorted(json.loads((ROOT / "data/manifest.json").read_text(encoding="utf-8"))["files"]):
    for e in json.loads(gzip.decompress((ROOT / yr).read_bytes())):
        # a count reported by others (a rumour, a leak, a post on X) is kept
        # in the entry but left out of every parameter finding
        param_by_entry[e["id"]] = e.get("parameters_basis") == "lab"
        avail_by_entry[e["id"]] = e.get("availability_class")
        for s in e.get("sources", []):
            if s.get("kind") == "epoch_csv" and s.get("retrieval_date"):
                _epoch_models_rd.append(s["retrieval_date"])
        bb = defaultdict(dict)
        for b in e.get("benchmarks", []):
            pv = b.get("provenance", {})
            if pv.get("source_class") == "INDEPENDENT" and pv.get("retrieval_date"):
                _epoch_bench_rd.append(pv["retrieval_date"])
            bb[b["benchmark"]][pv["source_class"]] = b
        for bench, d in bb.items():
            if "LAB_REPORTED" in d and "INDEPENDENT" in d:
                _pairs[(e["id"], bench)] = {
                    "model": e["model_name"], "date": e["date"], "bench": bench,
                    "lab": d["LAB_REPORTED"]["value"], "ind": d["INDEPENDENT"]["value"],
                    "labcfg": d["LAB_REPORTED"].get("configuration", ""),
                    "indcfg": d["INDEPENDENT"].get("configuration", "")}
PAIRS = sorted(_pairs.values(), key=lambda p: p["date"])

# The reasoning setting each side ran at: see pipeline/settings.py.
from pipeline.settings import lab_setting as _lab_setting  # noqa: E402
from pipeline.settings import ind_setting as _ind_setting  # noqa: E402


def _join_and(names):
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


# some releases are measured both ways on more than one benchmark, so the
# pair count can exceed the distinct-release count
n_pair_models = len(set(p["model"] for p in PAIRS))
for p in PAIRS:
    p["benchlabel"] = BENCH_LABEL.get(p["bench"], p["bench"])
    p["lab_lvl"], p["lab_set"] = _lab_setting(p["labcfg"])
    p["ind_lvl"], p["ind_set"] = _ind_setting(p["indcfg"])
SET_DIFF = [p for p in PAIRS if p["lab_lvl"] and p["ind_lvl"] and p["lab_lvl"] != p["ind_lvl"]]
SET_SAME = [p for p in PAIRS if p["lab_lvl"] and p["lab_lvl"] == p["ind_lvl"]]
SET_UNSTATED = sorted({p["model"] for p in PAIRS if not p["lab_lvl"]})

# The source line names the date each Epoch dataset was retrieved. It comes
# from the entries' own retrieval dates, never from AS_OF: the derive date
# says when we computed, not when Epoch's rows were read.
RD_MODELS = max(_epoch_models_rd) if _epoch_models_rd else None
RD_BENCH = max(_epoch_bench_rd) if _epoch_bench_rd else None
# Each date says what it is: when Epoch's rows were read, and when the
# record was last updated.
# Epoch's file gave the record its first import. Everything since, and a few
# older releases Epoch lacked, was read from the labs' own pages.
SOURCE_LINE = (f"Most releases through August 2026 from Epoch AI, retrieved <span class=\"nw\">{RD_MODELS}</span>; "
               f"later ones from each lab's own pages; "
               f"independent scores from Epoch AI, retrieved <span class=\"nw\">{RD_BENCH}</span>; "
               f"updated <span class=\"nw\">{AS_OF}</span>")

NUMWORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven",
            8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen",
            14: "fourteen", 15: "fifteen", 16: "sixteen"}


def nword(n):
    return NUMWORDS.get(n, str(n))


N_LABS = len(REG)
SCOPE_T = f"Every release from {nword(N_LABS)} tracked labs since ChatGPT"

# The hero states a finding: the first and the last complete calendar years
# on record, read from the cadence view. The record starts on 2022-11-30, so
# its first year is partial; the year of AS_OF is still running.
_full_years = sorted(int(y) for y in yearly if min(map(int, yearly)) < int(y) < int(AS_OF[:4]))
HERO_HEAD = (f"The {nword(N_LABS)} labs we track went from {yearly[str(_full_years[0])]} releases "
             f"in {_full_years[0]} to {yearly[str(_full_years[-1])]} in {_full_years[-1]}.")


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


slots = ["2023", "2024", "2025", "2026"]
# The last year shown is "so far" only while AS_OF is still inside it.
_RUNNING = AS_OF[:4] == slots[-1]
_SO_FAR = " so far" if _RUNNING else ""
_rel_t = [r for r in rel if r["org"] in ro]

# hero line: the first and last complete years on record, read from the data
_hero_years = sorted(y for y in yearly if y != "2022" and y < AS_OF[:4])
_hero_first_y, _hero_last_y = _hero_years[0], _hero_years[-1]
_hero_first_n, _hero_last_n = yearly[_hero_first_y], yearly[_hero_last_y]

# ---- per-year share counts (paper researched-only; parameters of all) ----
byyr_n = defaultdict(int); byyr_pap = defaultdict(int); byyr_par = defaultdict(int); byyr_pap_res = defaultdict(int)
for r in _rel_t:
    y = r["date"][:4]; byyr_n[y] += 1
    if paper_researched.get(r["entry_id"]): byyr_pap_res[y] += 1
    if paper_by_entry.get(r["entry_id"]): byyr_pap[y] += 1
    if param_by_entry.get(r["entry_id"]): byyr_par[y] += 1

# highest independent GPQA Diamond score reached by the end of each year
_cap_run = 0.0; _cap_vals = []; _cap_by_y = {}
for y in slots:
    ys = [score_by_entry[r["entry_id"]] for r in _rel_t if r["date"][:4] <= y and r["entry_id"] in score_by_entry]
    if ys: _cap_run = max(ys)
    _cap_vals.append(round(_cap_run)); _cap_by_y[y] = _cap_run

swe_lo, swe_hi = round(swe_pts[0]["value"]), round(max(p["value"] for p in swe_pts))
swe_lo_yr = swe_pts[0]["date"][:4]
swe_hi_yr = max(swe_pts, key=lambda p: p["value"])["date"][:4]
n_swe = len(swe_pts)
n_scored = sum(1 for r in _rel_t if r["entry_id"] in score_by_entry)
_n_total = len(_rel_t)
gaps = [round(p["lab"] - p["ind"], 1) for p in PAIRS]
near = sum(1 for g in gaps if abs(g) <= 1)

# ---- the four labs with long records: waits and climbs ----
CASE_ORDER = ["openai", "anthropic", "google-deepmind", "alibaba-qwen"]
# the story names labs as every other page does
NMSHORT = {o: NM[o] for o in CASE_ORDER}
_byorg = defaultdict(list)
for r in _rel_t:
    _byorg[r["org"]].append(r["date"])


def _waits(o):
    """Days between a lab's distinct release dates (same-day releases once)."""
    ds = sorted(set(_byorg.get(o, [])))
    return [(date.fromisoformat(ds[i]) - date.fromisoformat(ds[i - 1])).days for i in range(1, len(ds))]


def _med(v):
    m = statistics.median(v)
    return int(m) if float(m).is_integer() else round(m, 1)


def _accel_sentence(o):
    vals = _waits(o); n = len(vals)
    early = vals[:max(1, n // 3)]; late = vals[-max(1, n // 3):]
    return f"About {_med(early)} days between releases at first, about {_med(late)} lately."


ACCEL_COPY = {o: (NMSHORT[o], _accel_sentence(o)) for o in CASE_ORDER}


def _traj_sentence(o):
    rows = sorted((r["date"], score_by_entry[r["entry_id"]], r["model_name"], r["entry_id"])
                  for r in _rel_t if r["org"] == o and r["entry_id"] in score_by_entry)
    (d0, v0, m0, _), (d1, v1, m1, _) = rows[0], rows[-1]
    s = (f"First independent GPQA Diamond score on record: {v0} ({esc(m0)}, {d0[:4]}). "
         f"Latest: {v1} ({esc(m1)}, {d1[:4]}).")
    vmax, mmax = max((v, m) for _, v, m, _ in rows)
    if vmax != v1:
        s += f" Highest: {vmax} ({esc(mmax)})."
    n_open = sum(1 for *_, eid in rows if avail_by_entry.get(eid) == "open_weights")
    if n_open:
        s += f" {n_open} of these {len(rows)} scored releases {'has' if n_open == 1 else 'have'} open weights."
    return s


TRAJ_COPY = {o: (NMSHORT[o], _traj_sentence(o)) for o in CASE_ORDER}

swe_org_vals = defaultdict(list)
for r in _rel_t:
    if r["entry_id"] in swe_by_entry:
        swe_org_vals[r["org"]].append((r["date"], swe_by_entry[r["entry_id"]]))
for o in swe_org_vals:
    swe_org_vals[o].sort()
# n >= 3 reads as a trajectory; n == 2 is stated as two scores, not a trend
SWE_CASE_ORDER = [o for o in ["openai", "anthropic", "google-deepmind"] if len(swe_org_vals[o]) >= 2]


def _swe_copy(o):
    vals = swe_org_vals[o]; first = round(vals[0][1]); last = round(vals[-1][1]); n = len(vals)
    if n >= 3:
        return f"On SWE-bench Verified, {NMSHORT[o]}'s independent score moves from {first} to {last} across {n} releases on record."
    return f"On SWE-bench Verified, {NMSHORT[o]} has two independent scores on record, months apart: {first}, then {last}."


SWE_CLIMB_COPY = {o: (NMSHORT[o], _swe_copy(o)) for o in SWE_CASE_ORDER}

# ---- per-year notes: labs active, first appearances, average gap, busiest week ----
traj_yr_vals = defaultdict(list)
for r in _rel_t:
    if r["entry_id"] in score_by_entry:
        traj_yr_vals[r["date"][:4]].append(score_by_entry[r["entry_id"]])


def _tmax(y): return round(max(traj_yr_vals[y])) if traj_yr_vals.get(y) else 0
def _tn(y): return len(traj_yr_vals.get(y, []))


_labs_by_y = defaultdict(set); _first_y = {}
for r in _rel_t:
    _labs_by_y[r["date"][:4]].add(r["org"])
    _first_y.setdefault(r["org"], r["date"][:4])
_dates_all = sorted(r["date"] for r in _rel_t)
# A pooled gap counts only between two releases in the same calendar year
# (the overview's rule): the gap across a year boundary is dropped.
_gaps_by_y = defaultdict(list)
for _a, _b in zip(_dates_all, _dates_all[1:]):
    if _a[:4] == _b[:4]:
        _gaps_by_y[_b[:4]].append((date.fromisoformat(_b) - date.fromisoformat(_a)).days)


def _average(v):
    m = round(sum(v) / len(v), 1)
    return int(m) if m.is_integer() else m


AVGGAP = {y: _average(v) for y, v in _gaps_by_y.items()}


def _busiest_week(y):
    wk = defaultdict(int)
    for d in _dates_all:
        if d[:4] == y:
            iso = date.fromisoformat(d).isocalendar(); wk[(iso[0], iso[1])] += 1
    return max(wk.values()) if wk else 0


def _list_names(orgs):
    names = [NM[o] for o in REG if o in orgs]
    if len(names) <= 1: return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def _pulse_note(y):
    n_labs = len(_labs_by_y.get(y, ()))
    s = (f"All {nword(N_LABS)} tracked labs released at least one model." if n_labs == N_LABS
         else f"{n_labs} of the {nword(N_LABS)} tracked labs released at least one model.")
    new = [o for o, fy in _first_y.items() if fy == y]
    if new and y > slots[0]:
        s += f" First on record this year: {_list_names(new)}."
    if AVGGAP.get(y) is not None:
        s += f" Average time between one release and the next: {AVGGAP[y]} {'day' if AVGGAP[y] == 1 else 'days'}."
    bw = _busiest_week(y)
    if bw > 1:
        s += f" The busiest week brought {bw} releases."
    return s


# the partial current year is set against the same span of the year before
_cur_y = AS_OF[:4]; _prev_y = str(int(_cur_y) - 1)
_cur_n = sum(1 for d in _dates_all if d[:4] == _cur_y and d <= AS_OF)
_prev_cut = f"{_prev_y}{AS_OF[4:]}" if AS_OF[5:] != "02-29" else f"{_prev_y}-02-28"
_prev_n = sum(1 for d in _dates_all if d[:4] == _prev_y and d <= _prev_cut)
_PARTIAL_NOTE = (f"A partial year: {_cur_n} releases by {AS_OF}. By the same date in {_prev_y} "
                 f"there were {_prev_n}.")
PULSE_NOTES = [
    ("2023", f'2023: {yearly["2023"]} releases', "The first full year after ChatGPT. " + _pulse_note("2023")),
    ("2024", f'2024: {yearly["2024"]} releases', _pulse_note("2024")),
    ("2025", f'2025: {yearly["2025"]} releases', _pulse_note("2025")),
    ("2026", f'2026: {yearly["2026"]} {"so far" if _RUNNING else "releases"}',
     (_PARTIAL_NOTE + " " if _RUNNING else "") + _pulse_note("2026")),
]
TRAJ_NOTES = [
    ("2023", "2023", f"The first {_tn('2023')} independent scores on record; the highest is {_tmax('2023')} on GPQA Diamond."),
    ("2024", "2024", f"{_tn('2024')} scored this year; the highest is {_tmax('2024')}."),
    ("2025", "2025", f"{_tn('2025')} scored this year; the highest is {_tmax('2025')}."),
    ("2026", "2026", f"{_tn('2026')} scored{_SO_FAR or ' this year'}; the highest is {_tmax('2026')}."),
]

# ---- disclosure shares: every share states its denominator ----
def _paperpct(y): return round(100 * byyr_pap[y] / byyr_pap_res[y]) if byyr_pap_res[y] else 0
def _parampct(y): return round(100 * byyr_par[y] / byyr_n[y]) if byyr_n[y] else 0


_D0, _D1 = slots[0], slots[-1]
_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"]


def _skew(art):
    """When a material part of the latest year is still unchecked and the
    checked rows lean toward its newest months, the share leans on them, and
    the copy says so. With (almost) every release checked there is no lean
    to report, so the sentence drops out on its own."""
    ys = sorted(r["date"] for r in V["disclosure_matrix"]["rows"] if r["org"] in ro and r["date"][:4] == _D1)
    if not ys: return None
    lm = int(ys[-1][5:7]); cm = max(1, lm - 1)
    cut = f"{_D1}-{cm:02d}-01"
    res = [r["date"] for r in V["disclosure_matrix"]["rows"]
           if r["org"] in ro and r["date"][:4] == _D1 and r["cells"].get(art, "not_researched") != "not_researched"]
    if not res: return None
    k = sum(1 for d in res if d >= cut); m = sum(1 for d in ys if d >= cut)
    material = len(res) < 0.9 * len(ys) and k / len(res) - m / len(ys) >= 0.1
    return (k, len(res), m, len(ys), _MONTHS[cm - 1]) if material else None


_SKEW_PAPER = _skew("paper"); _SKEW_SC = _skew("system_card")


def _skew_sentence(sk, what):
    k, n, m, N, mon = sk
    return (f" In {_D1}, {k} of the {n} checked releases are from {mon} or later, a period holding "
            f"{m} of the year's {N} releases, so {what} may move as earlier releases are checked.")


DPAPER_NOTE = (f"In {_D0}, {byyr_pap[_D0]} of {byyr_pap_res[_D0]} checked releases had a paper on record "
               f"({_paperpct(_D0)}%). In {_D1}{_SO_FAR}, {byyr_pap[_D1]} of {byyr_pap_res[_D1]} "
               f"({_paperpct(_D1)}%). Papers can come out weeks after a release, so recent years may rise."
               + (_skew_sentence(_SKEW_PAPER, "the share") if _SKEW_PAPER else ""))
DPARAM_NOTE = (f"In {_D0}, {byyr_par[_D0]} of {byyr_n[_D0]} releases had a parameter count on record "
               f"({_parampct(_D0)}%). In {_D1}{_SO_FAR}, {byyr_par[_D1]} of {byyr_n[_D1]} ({_parampct(_D1)}%). "
               f"Counts reported by others are left out. "
               f"Epoch often adds counts for recent models late, and we have not checked the blanks against the labs' own pages.")
_sc_dis = defaultdict(int); _sc_res = defaultdict(int)
for r in V["disclosure_matrix"]["rows"]:
    if r["org"] not in ro: continue
    st = r["cells"].get("system_card", "not_researched")
    if st == "not_researched": continue
    _sc_res[r["date"][:4]] += 1
    if st == "disclosed": _sc_dis[r["date"][:4]] += 1


def _scpct(y): return round(100 * _sc_dis[y] / _sc_res[y]) if _sc_res[y] else 0
def _moved(a, b): return "rose" if b > a else ("fell" if b < a else "held")


_PAPER_DIR = _moved(_paperpct(_D0), _paperpct(_D1))
_PARAM_DIR = _moved(_parampct(_D0), _parampct(_D1))
_SC_DIR = _moved(_scpct(_D0), _scpct(_D1))
_DPAPER_T = {"fell": "Fewer arrive with a paper", "rose": "More arrive with a paper"}.get(_PAPER_DIR, "Releases with a paper")
_DPARAM_T = {"fell": "And fewer have a parameter count on record", "rose": "And more have a parameter count on record"}.get(_PARAM_DIR, "And a parameter count on record")
CLOSE_NOTE = (f"From {_D0} to {_D1}, the highest independent GPQA Diamond score {_moved(_cap_vals[0], _cap_vals[-1])} "
              f"from {_cap_vals[0]} to {_cap_vals[-1]}. The share of checked releases with a paper {_PAPER_DIR} "
              f"from {_paperpct(_D0)}% to {_paperpct(_D1)}%, and the share with a parameter count on record "
              f"{_PARAM_DIR} from {_parampct(_D0)}% to {_parampct(_D1)}%. The share with a system card "
              f"{_SC_DIR} from {_scpct(_D0)}% to {_scpct(_D1)}% ({_sc_dis[_D0]} of {_sc_res[_D0]}, then "
              f"{_sc_dis[_D1]} of {_sc_res[_D1]})."
              + (_skew_sentence(_SKEW_PAPER or _SKEW_SC, f"these {_D1} shares") if (_SKEW_PAPER or _SKEW_SC) else ""))
_cap_dir = _moved(_cap_vals[0], _cap_vals[-1])
_LEVEL = {"low": 0, "medium": 1, "high": 2, "xhigh": 3, "max": 4}
_lab_hi = [p for p in PAIRS if p["lab"] > p["ind"]]
_set_higher = bool(SET_DIFF) and all(_LEVEL[p["lab_lvl"]] > _LEVEL[p["ind_lvl"]] for p in SET_DIFF)
_GAPS = "so that gap includes" if len(SET_DIFF) == 1 else "so those gaps include"
_SET_WORDS = "the lab ran a higher reasoning setting than Epoch" if _set_higher else "the lab and Epoch ran different reasoning settings"
# With no settings difference left, say so, so the step still names settings.
_SAME_SENT = ("" if SET_DIFF or not SET_SAME else
              f"The lab and Epoch ran the same reasoning settings in {nword(len(SET_SAME))} of the {nword(len(PAIRS))} pairs"
              + (f"; the lab did not state its setting for {_join_and([esc(m) for m in SET_UNSTATED])}" if SET_UNSTATED else "")
              + ". ")
DIV_NOTE = (f"{near} of the {len(PAIRS)} pairs sit within a single point. "
            + (f"In {nword(len(SET_DIFF))} ({_join_and([esc(p['model']) for p in SET_DIFF])}) {_SET_WORDS}, "
               f"{_GAPS} a settings difference. " if SET_DIFF else _SAME_SENT)
            + f"With so few pairs this is not a test of whether labs overstate. Both numbers are kept; neither is averaged.")
PAIRS_LEAD = (f"{n_pair_models} releases were graded twice on the same benchmark: once by the releasing lab, "
              f"once by Epoch. ")
SWE_NOTE = (f"On a second benchmark, SWE-bench Verified (fixing real GitHub issues), Epoch's top score rose from "
            f"{swe_lo} in {swe_lo_yr} to {swe_hi} in {swe_hi_yr}.")

# ---------------------------------------------------------------------------
# Headings and step text. A heading states the view's point, worked out from
# the record; the text under it carries only what the chart cannot: a
# finding, a caveat that changes the reading, or a number not on the chart.
# ---------------------------------------------------------------------------


def _cap(s):
    return s[:1].upper() + s[1:]


def _growth(a, b):
    """How a count changed, in words a reader can check against the chart."""
    r = b / a if a else 0
    if r >= 3.05: return "more than tripled"
    if r >= 3: return "tripled"
    if r >= 2.5: return "nearly tripled"
    if r >= 2.05: return "more than doubled"
    if r >= 1.95: return "doubled"
    if r >= 1.75: return "nearly doubled"
    if r > 1: return f"rose by {round((r - 1) * 100)}%"
    if r == 1: return "held level"
    return f"fell by {round((1 - r) * 100)}%"


_yearly_rows = [[y["year"], str(y["releases"]), str(y["revisions"])] for y in V["cadence"]["yearly"]]
CHOICE = (f"The {nword(N_LABS)} labs were chosen in July 2026 and the same list is applied back to {_yearly_rows[0][0]}, "
          "so part of the rise reflects that choice.")
_n_rev = sum(y["revisions"] for y in V["cadence"]["yearly"])
_g0, _g1 = AVGGAP[_hero_first_y], AVGGAP[_hero_last_y]
H1 = f"Releases {_growth(_hero_first_n, _hero_last_n)} from {_hero_first_y} to {_hero_last_y}"
STEP1 = (f"<p>Pooled across the {nword(N_LABS)} labs, the average wait between one release and the next "
         f"{'fell' if _g1 < _g0 else 'rose' if _g1 > _g0 else 'held'} from {_g0} days in {_hero_first_y} to {_g1} in {_hero_last_y}.</p>"
         f"<p>{CHOICE}</p>"
         f"<p>Revisions, updates to a model already on record, are left out of these counts: {_n_rev} so far.</p>")

_sc_labs_none = [o for o in REG
                 if not any(r["org"] == o and r["cells"]["system_card"] == "disclosed" for r in rel)
                 and any(r["org"] == o and r["cells"]["system_card"] == "not_disclosed" for r in rel)]


def _doc_share(art, y):
    """Releases of year y with the document on record, of those checked."""
    rows = [r for r in rel if r["org"] in ro and r["date"][:4] == y and r["cells"].get(art, "not_researched") != "not_researched"]
    k = sum(1 for r in rows if r["cells"][art] == "disclosed")
    return k, len(rows), (round(100 * k / len(rows)) if rows else 0)


def _either_share():
    """Releases with a system card or a model card, of those checked for both."""
    rows = [c for c in (r["cells"] for r in rel if r["org"] in ro)
            if "not_researched" not in (c.get("system_card", "not_researched"), c.get("model_card", "not_researched"))]
    k = sum(1 for c in rows if "disclosed" in (c["system_card"], c["model_card"]))
    return k, len(rows), (round(100 * k / len(rows)) if rows else 0)


_sc_k, _sc_n = sum(_sc_dis.values()), sum(_sc_res.values())
_ei_k, _ei_n, _ei_pct = _either_share()
# The chart beside the step already gives the system card share.
EITHER = (f"Of {_ei_n} releases checked for both documents, {_ei_pct}% came with a system card or a model card. "
          "For this record, nobody graded what these documents say.")
_mc0, _mc1 = _doc_share("model_card", _D0), _doc_share("model_card", _D1)
_up0, _up1 = _doc_share("usage_policy", _D0), _doc_share("usage_policy", _D1)
H2 = (f"{_cap(nword(len(_sc_labs_none)))} of the {nword(N_LABS)} labs have no system card on any checked release"
      if _sc_labs_none else "Every lab has a system card on record for at least one checked release")
STEP2 = (f"<p>{EITHER}</p>"
         f"<p>Model cards: {_mc0[0]} of {_mc0[1]} checked releases in {_D0} ({_mc0[2]}%), {_mc1[0]} of {_mc1[1]} in {_D1}{_SO_FAR} ({_mc1[2]}%). "
         f"Usage policies: {_up0[0]} of {_up0[1]} ({_up0[2]}%), then {_up1[0]} of {_up1[1]} ({_up1[2]}%).</p>")

_open_best = max(((score_by_entry[r["entry_id"]], r["date"], r["model_name"]) for r in _rel_t
                  if r["entry_id"] in score_by_entry and avail_by_entry.get(r["entry_id"]) == "open_weights"), default=None)
H3 = (f"The highest independent score on GPQA Diamond (graduate-level science questions) {_cap_dir} from {_cap_vals[0]} in {slots[0]} "
      f"to {_cap_vals[-1]} in {slots[-1]}")
STEP3 = (f"<p>{SWE_NOTE}</p>"
         + (f"<p>The highest open-weights GPQA Diamond score on record is {_open_best[0]} "
            f"({esc(_open_best[2])}, {_open_best[1][:4]}).</p>" if _open_best else ""))

H4 = (f"The lab's score is above Epoch's in all {nword(len(PAIRS))} pairs" if len(_lab_hi) == len(PAIRS)
      else f"The lab's score is above Epoch's in {nword(len(_lab_hi))} of {nword(len(PAIRS))} pairs")
STEP4 = ((f"<p>In {nword(len(SET_DIFF))} ({_join_and([esc(p['model']) for p in SET_DIFF])}) {_SET_WORDS}, "
          f"{_GAPS} a settings difference.</p>" if SET_DIFF
          else (f"<p>{_SAME_SENT.strip()}</p>" if _SAME_SENT else ""))
         + f"<p>{_cap(nword(len(PAIRS)))} pairs from recent releases cannot test whether labs overstate.</p>")

_wait_all = {o: (lambda v: (_med(v[:max(1, len(v) // 3)]), _med(v[-max(1, len(v) // 3):]))
                 if v else (None, None))(_waits(o)) for o in REG}
_shorter_all = [o for o in REG if _wait_all[o][0] is not None and _wait_all[o][1] is not None
                and _wait_all[o][1] < _wait_all[o][0]]
# Only labs whose wait shortened: an example must not contradict the heading.
_wait = {o: _wait_all[o] for o in CASE_ORDER if o in _shorter_all}
# One added or removed release can move a lab across the line, so the heading
# says "most" while two thirds of the labs shortened, and gives a count below that.
H5 = (f"Most of the {nword(N_LABS)} labs now release models more often than they used to"
      if 3 * len(_shorter_all) >= 2 * N_LABS else
      f"The wait between releases shortened at {nword(len(_shorter_all))} of the {nword(N_LABS)} labs")
_w5 = [f"{NMSHORT[o]} went from {_wait[o][0]} days between releases to {_wait[o][1]}" if i == 0
       else f"{NMSHORT[o]} from {_wait[o][0]} to {_wait[o][1]}" for i, o in enumerate(_wait)]
STEP5 = ((f"<p>{_join_and(_w5)}. " if _w5 else "<p>")
         + "These are medians: we compare the first third of the gaps between a lab's releases with the last third.</p>"
         "<p>ByteDance, Tencent and Baidu are not tracked, so the record cannot support a comparison between countries.</p>")

STEPS = [(H1, STEP1), (H2, STEP2), (H3, STEP3), (H4, STEP4), (H5, STEP5)]

# ---------------------------------------------------------------------------
# The finding after the scroll: disclosure over time, which no view above
# draws. Its figure labels its own values; the text carries the caveats.
# ---------------------------------------------------------------------------


def _fig_disclosure():
    w, rowh, l, r, t = 340, 38, 112, 40, 10
    items = [("Paper", _paperpct(_D0), _paperpct(_D1)),
             ("Parameter count", _parampct(_D0), _parampct(_D1)),
             ("System card", _scpct(_D0), _scpct(_D1))]
    h = t + rowh * len(items) + 34
    sx = lambda v: l + (w - l - r) * v / 100
    s = ""
    for v in (0, 50, 100):
        s += (f'<line x1="{sx(v):.1f}" x2="{sx(v):.1f}" y1="{t}" y2="{t + rowh * len(items)}" class="f-grid"/>'
              f'<text x="{sx(v):.1f}" y="{t + rowh * len(items) + 14}" text-anchor="middle" class="f-ax">{v}%</text>')
    for i, (name, a, b) in enumerate(items):
        y = t + rowh * i + rowh / 2 + 6
        lo, hi = (a, b) if a <= b else (b, a)
        s += (f'<text x="0" y="{y + 4:.1f}" class="f-name">{name}</text>'
              f'<line x1="{sx(lo):.1f}" x2="{sx(hi):.1f}" y1="{y:.1f}" y2="{y:.1f}" class="f-link"/>'
              f'<rect x="{sx(a) - 4:.1f}" y="{y - 4:.1f}" width="8" height="8" class="f-dot-0"/>'
              f'<rect x="{sx(b) - 4:.1f}" y="{y - 4:.1f}" width="8" height="8" class="f-dot-1"/>'
              f'<text x="{sx(lo) - 8:.1f}" y="{y + 4:.1f}" text-anchor="end" class="f-v">{lo}%</text>'
              f'<text x="{sx(hi) + 8:.1f}" y="{y + 4:.1f}" class="f-v">{hi}%</text>')
    s += (f'<rect x="{l + 4 - 4:.1f}" y="{h - 6 - 4:.1f}" width="8" height="8" class="f-dot-0"/><text x="{l + 12}" y="{h - 2}" class="f-ax">{_D0}</text>'
          f'<rect x="{l + 64 - 4:.1f}" y="{h - 6 - 4:.1f}" width="8" height="8" class="f-dot-1"/><text x="{l + 72}" y="{h - 2}" class="f-ax">{_D1}{_SO_FAR}</text>')
    label = (f"Shares in {_D0} and {_D1}: paper {_paperpct(_D0)}% then {_paperpct(_D1)}% of checked releases; "
             f"parameter count {_parampct(_D0)}% then {_parampct(_D1)}% of all releases; "
             f"system card {_scpct(_D0)}% then {_scpct(_D1)}% of checked releases.")
    return _svg(w, h, label, s)


_more = {"rose": "more", "fell": "fewer"}
FIND_H = (f"From {_D0} to {_D1}, {_more.get(_PAPER_DIR, 'as many')} releases came with a paper "
          f"and {_more.get(_SC_DIR, 'as many')} with a system card")
FIND_P = ("Papers can come out weeks after a release, so recent years may rise."
          + (_skew_sentence(_SKEW_PAPER or _SKEW_SC, f"the {_D1} shares") if (_SKEW_PAPER or _SKEW_SC) else "")
          + " Parameter counts are Epoch AI's and divide by all releases, leaving out counts reported by others; Epoch often adds counts for recent "
            "models late, and we have not checked the blanks against the labs' own pages.")

# ---------------------------------------------------------------------------
# The text version: every view in words and tables. It is not a visible
# section: screen readers read it, and a page without script shows it.
# ---------------------------------------------------------------------------


def _nfb(h, b):
    return f'<div class="nfb"><h3>{h}</h3><p>{b}</p></div>'


NUMC = ' class="n"'


def _table(caption, head, rows, num_cols=None):
    """A plain table; num_cols are the right-aligned figure columns (default: all but the first)."""
    num = set(range(1, len(head))) if num_cols is None else set(num_cols)
    th = "".join(f'<th scope="col"{NUMC if i in num else ""}>{h}</th>' for i, h in enumerate(head))
    body = ""
    for r in rows:
        body += "<tr>" + "".join((f'<th scope="row">{c}</th>' if i == 0 else f'<td{NUMC if i in num else ""}>{c}</td>')
                                 for i, c in enumerate(r)) + "</tr>"
    return f'<table class="dt"><caption>{caption}</caption><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def _svg(w, h, label, inner, cls="fig-svg"):
    return (f'<svg class="{cls}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">'
            f"{inner}</svg>")


_DISC_SLOTS = [("system_card", "System card"), ("model_card", "Model card"), ("usage_policy", "Usage policy"), ("paper", "Paper")]
_lab_disc_rows = []
for o in REG:
    row = [esc(NM[o])]
    for k, _ in _DISC_SLOTS:
        d = nd = nr = 0
        for r in rel:
            if r["org"] != o: continue
            st = r["cells"].get(k, "not_researched")
            if st == "disclosed": d += 1
            elif st == "not_disclosed": nd += 1
            else: nr += 1
        row += [str(d), str(nd), str(nr)]
    _lab_disc_rows.append(row)
_pair_rows = [[esc(p["model"]), p["benchlabel"], str(p["lab"]), str(p["ind"]), esc(p["lab_set"]), esc(p["ind_set"])] for p in PAIRS]

FALLBACK = ("".join(_nfb(h, b) for (_, h, b) in PULSE_NOTES)
            + _table("Releases and revisions per year. Revisions are counted apart.", ["Year", "Releases", "Revisions"], _yearly_rows)
            + _nfb("How the labs were chosen", CHOICE)
            + "".join(_nfb(f"{ACCEL_COPY[o][0]}: the wait between releases", ACCEL_COPY[o][1]) for o in CASE_ORDER)
            + "".join(_table(f"Releases per lab, by document: {name.lower()}.", ["Lab", "On record", "Not disclosed", "Not yet checked"],
                             [[row[0]] + row[1 + 3 * i:4 + 3 * i] for row in _lab_disc_rows])
                      for i, (_, name) in enumerate(_DISC_SLOTS))
            + _nfb("System cards and model cards", f"Across all years, {round(100 * _sc_k / _sc_n)}% of {_sc_n} checked releases "
                   f"came with a document called a system card. {EITHER}")
            + "".join(_nfb(h, b) for (_, h, b) in TRAJ_NOTES)
            + "".join(_nfb(f"{TRAJ_COPY[o][0]}: independent GPQA Diamond scores", TRAJ_COPY[o][1]) for o in CASE_ORDER)
            + _nfb("A second benchmark", SWE_NOTE)
            + "".join(_nfb(f"{SWE_CLIMB_COPY[o][0]}: on SWE-bench Verified", SWE_CLIMB_COPY[o][1]) for o in SWE_CASE_ORDER)
            + _nfb("What the lab said, beside what Epoch measured", PAIRS_LEAD + DIV_NOTE)
            + _table("Lab-reported and independent scores on the same release and benchmark, with settings as written.",
                     ["Release", "Benchmark", "Lab score", "Epoch score", "Lab setting", "Epoch setting"], _pair_rows, num_cols=(2, 3))
            + _nfb(_DPAPER_T, DPAPER_NOTE) + _nfb(_DPARAM_T, DPARAM_NOTE)
            + _nfb(f"What changed, {_D0} to {_D1}", CLOSE_NOTE))

# ---------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------

_steps_html = "".join(
    f'<article class="step" data-step="{i}" aria-labelledby="s{i}h"><h2 id="s{i}h">{t}</h2><div class="sb">{b}</div></article>\n'
    for i, (t, b) in enumerate(STEPS, 1))

# The chart takes its room before the first paint, and gives it back if a script does not load.
ROOM = ('<script>(function(){var c=document.documentElement.classList;c.add("story-js");'
        'addEventListener("error",function(e){if(e.target.src&&/js\\/(app|story)\\.js/.test(e.target.src)){c.remove("story-js");}},true);})();</script>\n')

MAIN = ROOM + f"""<main id="main" class="story" tabindex="-1">
<section class="scrolly" aria-labelledby="hed">
<div class="graphic" id="graphic" data-ui>
<svg class="ov ovb" id="ovb" aria-hidden="true" focusable="false"></svg>
<canvas id="cv" aria-hidden="true"></canvas>
<svg class="ov" id="ov" aria-hidden="true" focusable="false"></svg>
<div class="hit" id="hit" tabindex="0" role="application" aria-roledescription="chart" aria-label="The chart of every release on record. The arrow keys move between marks and read each record; Enter opens it in the explorer." aria-describedby="live" hidden></div>
<div class="stip" id="tip" aria-hidden="true"></div>
<p class="g-src" id="gsrc">{SOURCE_LINE}</p>
</div>
<div class="steps">
<header class="hero-step" data-step="0">
<div class="hero-text" id="hero-text">
<h1 class="hero-head" id="hed">{HERO_HEAD}</h1>
<p class="hero-count">From ChatGPT to now: {_n_total} releases from {nword(N_LABS)} tracked labs, one mark each.</p>
<p class="hero-act"><a href="#findings">Skip the charts</a></p>
</div>
</header>
{_steps_html}</div>
<div class="live sr" id="live" aria-live="polite"></div>
</section>

<section class="nfallback visually-hidden" id="text-version" aria-label="The record in words"><p>Every view on this page, in words and tables. Every entry, with its sources, is in <a href="explorer.html" tabindex="-1">the explorer</a>.</p>{FALLBACK}</section>

<section class="sfind" id="findings" aria-labelledby="fh">
<div class="sfind-in panel">
<div class="sfind-t"><h2 id="fh">{FIND_H}</h2>
<p class="sfind-note">{FIND_P}</p></div>
<figure class="fig">{_fig_disclosure()}</figure>
</div>
</section>

<section class="sclose" aria-labelledby="ch">
<h2 class="readmore-h" id="ch">The full record, its rules and who keeps it</h2>
<div class="enddoors">
<a class="enddoor" href="explorer.html"><b>Explorer</b></a>
<a class="enddoor" href="methodology.html"><b>Methodology</b></a>
<a class="enddoor" href="about.html"><b>About</b></a>
<a class="enddoor" href="data.html"><b>Data</b></a>
</div>
<p class="protonote">Record updated {AS_OF}.</p>
</section>
</main>
"""

GSAP = ('<script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js" integrity="sha512-7eHRwcbYkK4d9g/6tD/mhkf++eoTHwpNM9woBxtPUBWm67zeAfFC+HrdoE2GanKeocly/VxeLvIqwvCdk7qScg==" crossorigin="anonymous" referrerpolicy="no-referrer" defer></script>\n'
        '<script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/ScrollTrigger.min.js" integrity="sha512-onMTRKJBKz8M1TnqqDuGBlowlH0ohFzMXYRNebz+yOcc5TQr/zAKsthzhuv0hiyUKEiQEQXEynnXCvNTOk50dg==" crossorigin="anonymous" referrerpolicy="no-referrer" defer></script>\n')

HTML = site_shell.page(
    "story.html", "Version Control: the story of the record",
    f"{SCOPE_T}: the pace of releases, what each lab published, independent scores, and the lab's number beside Epoch's.",
    "pg-story", MAIN, ("app.js", "story.js"), extra_head=GSAP, skip="Skip the charts")
HTML = HTML.replace('<a class="skip" href="#main">Skip the charts</a>', '<a class="skip" href="#findings">Skip the charts</a>', 1)
_STATS = f"marks={_n_total} scored={n_scored} pairs={len(PAIRS)}"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    # --check regenerates into memory and compares, so CI fails on a story
    # page that has drifted from the record it describes: every figure here
    # is read from data/ at build time, and a page of stale numbers is the
    # exact failure this project exists to point at.
    if "--check" in argv:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != HTML:
            print(f"STORY DRIFT: {OUT} does not match a rebuild from the current "
                  f"data ({_STATS}). Run: python -m pipeline.build_story")
            return 1
        print(f"story.html is current ({_STATS})")
        return 0
    OUT.write_text(HTML, encoding="utf-8", newline="\n")
    print("wrote", OUT, f"({len(HTML)} bytes) | {_STATS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
