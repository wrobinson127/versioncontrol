"""Backfill: Epoch-derived entries, 2022-11-30 forward, registry orgs only.

Deterministic and idempotent: same inputs produce byte-identical aggregates
(store.py guarantees the byte level; this module sorts everything it emits).
No LLM is used; summaries are registrar-voice templates that pass lint_voice.

The D3 inclusion test, applied in order:
  1. primary organization is a registry org
  2. publication date inside the window (D7)
  3. publicly usable (accessibility maps to an availability class)
  4. language or multimodal domain
  5. sibling variants (size ladders, same-day same-link releases) cluster
     into one entry; quantizations and reposts never appear because only
     registry-org rows enter
Rows refused at each step are counted and reported for backfill_strategy.md.

Benchmark numbers: INDEPENDENT only, joined from Epoch's Benchmarking Hub
for the pinned pair, conservative exact-slug matching, org-checked. Scores
are stored on a 0-100 scale. LAB_REPORTED numbers arrive via the nightly
extraction path, never from backfill (no announcement parsing happens here,
so no lab-reported provenance is completable here).
"""
import argparse
import csv
import io
import json
import os
import re
import zipfile
from collections import Counter

from . import (apply_corrections, archive, config, lint_voice, settings, store,
               validate)

HUB_URL = "https://epoch.ai/benchmarks"
HUB_FILES = {
    "gpqa-diamond": "gpqa_diamond.csv",
    "swe-bench-verified": "swe_bench_verified.csv",
}

_EPOCH_NAME_TO_ORG = {}
for _key, _org in config.REGISTRY.items():
    for _name in _org["epoch_names"]:
        _EPOCH_NAME_TO_ORG[_name] = _key

_REVISION_RE = re.compile(r"\((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\)\s*$")
_SIZE_SUFFIX_RE = re.compile(
    r"[- ]\(?(\d+(?:\.\d+)?[BbMm])\)?$|[- ](7B|13B|34B|70B|8B|405B|72B|32B|14B|3B|1B)$")

ACCESSIBILITY_MAP = {
    "API access": "public_api",
    "Open weights (unrestricted)": "open_weights",
    "Open weights (restricted use)": "open_weights",
    "Open weights (non-commercial)": "open_weights",
    "Hosted access (no API)": "public_service",
}

# Documented corrections of upstream dataset errors (never silent; each
# correction names its evidence and surfaces in the entry summary and in
# docs/backfill_strategy.md). Keyed by (org key, Epoch Model spelling).
UPSTREAM_CORRECTIONS = {
    ("openai", "Operator"): {
        "field": "Publication date",
        "wrong": "2023-01-23",
        "corrected": "2025-01-23",
        "evidence": "OpenAI announced Operator on 2025-01-23; Epoch's own "
                    "Computer-Using Agent (CUA) row carries that date.",
    },
    # Epoch dates these two by their arXiv papers, which came weeks after
    # the open weights. The record dates a release to when the public could
    # use it, so both move to the weights date (audit 2026-10-19, 1.6).
    ("deepseek", "DeepSeek LLM 67B"): {
        "field": "Publication date",
        "wrong": "2024-01-05",
        "corrected": "2023-11-29",
        "evidence": "Weights published 2023-11-29: Hugging Face "
                    "deepseek-ai/deepseek-llm-67b-base createdAt "
                    "2023-11-29 and GitHub deepseek-ai/DeepSeek-LLM created "
                    "2023-11-29. Epoch's date is the arXiv paper "
                    "(2401.02954).",
    },
    ("deepseek", "DeepSeek Coder 33B"): {
        "field": "Publication date",
        "wrong": "2024-01-25",
        "corrected": "2023-11-02",
        "evidence": "Weights published 2023-11-02: first commit of GitHub "
                    "deepseek-ai/DeepSeek-Coder 2023-11-02, Hugging Face "
                    "deepseek-coder-33b-instruct createdAt 2023-11-01. "
                    "Epoch's date is the arXiv paper (2401.14196).",
    },
}
# The smaller sizes shipped with their flagship and cluster with it by date,
# so they take the same correction (otherwise a corrected flagship splits
# from its own size ladder).
for _flagship, _siblings in (
        (("deepseek", "DeepSeek LLM 67B"), ("DeepSeek LLM 7B",)),
        (("deepseek", "DeepSeek Coder 33B"),
         ("DeepSeek Coder 6.7B", "DeepSeek Coder 1.3B"))):
    for _name in _siblings:
        UPSTREAM_CORRECTIONS[("deepseek", _name)] = UPSTREAM_CORRECTIONS[_flagship]
UPSTREAM_CORRECTIONS.update({
    # Three Epoch dates found wrong during the 2026-10-19 disclosure
    # research, each checked against the lab's own page or an archived copy.
    ("mistral", "Devstral Medium"): {
        "field": "Publication date",
        "wrong": "2025-06-10",
        "corrected": "2025-07-10",
        "evidence": "Mistral's announcement (mistral.ai/news/devstral-2507) "
                    "is dated July 10, 2025 (datePublished 2025-07-10).",
    },
    ("xai", "Grok 4.5"): {
        "field": "Publication date",
        "wrong": "2026-07-08",
        "corrected": "2026-07-16",
        "evidence": "xAI's announcement (x.ai/news/grok-4-5) is dated "
                    "Jul 16, 2026 (datePublished 2026-07-16).",
    },
    ("moonshot", "Kimi Explorer"): {
        "field": "Publication date",
        "wrong": "2024-01-01",
        "corrected": "2024-10-11",
        "evidence": "Epoch's date is a year-only placeholder. The launch "
                    "report Epoch cites (53ai.com, 2024-10-11, now offline; "
                    "archived at web.archive.org/web/20260612022040) "
                    "reports Kimi's Explorer edition going live that day.",
    },
})
UPSTREAM_CORRECTIONS.update({
    # Epoch carries the same model twice on 2026-03-03, once as "Gemini 3.1
    # Flash-Lite" and once misnamed "Gemini 3.0 Flash-lite"; the misnamed
    # row became the flagship. Google never released a 3.0 Flash-Lite.
    ("google-deepmind", "Gemini 3.0 Flash-lite"): {
        "field": "Model",
        "wrong": "Gemini 3.0 Flash-lite",
        "corrected": "Gemini 3.1 Flash-Lite",
        "evidence": "Google announced Gemini 3.1 Flash-Lite on 2026-03-03 "
                    "(blog.google gemini-3-1-flash-lite); Epoch's own "
                    "duplicate row carries the correct name.",
    },
})


def _clean_license_note(access_raw: str, notes: str) -> str:
    """Access class plus upstream accessibility notes, cleaned for display:
    URLs stripped (they belong in sources), whitespace collapsed."""
    notes = re.sub(r"https?://\S+", "", notes or "")
    notes = re.sub(r"\s+", " ", notes).strip(" .:;,")
    text = access_raw.rstrip(".")
    if notes:
        text += ". " + notes
    return text + "."


def primary_org_key(org_field: str):
    return _EPOCH_NAME_TO_ORG.get(org_field.split(",")[0].strip())


def split_links(link_field: str) -> list:
    parts = re.split(r"[\n,;]\s*|\s{2,}", (link_field or "").strip())
    return [p.strip() for p in parts if p.strip().startswith("http")]


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9.]+", "-", name.lower().replace("+", " plus")).strip("-")


def family_key(model_name: str) -> str:
    """Coarse family for predecessor chaining: name minus trailing size and
    snapshot markers, digits kept (GPT-4 and GPT-5 are the same family only
    up to the shared prefix, so keep the letters, drop the version digits)."""
    name = _REVISION_RE.sub("", model_name).strip()
    name = _SIZE_SUFFIX_RE.sub("", name).strip()
    return re.sub(r"[\d.]+", "", name).replace("-", " ").split("(")[0].strip().lower()


def load_epoch_rows(csv_text: str) -> list:
    header_check = csv.reader(io.StringIO(csv_text))
    header = next(header_check)
    missing = [c for c in config.EPOCH_CONSUMED_COLUMNS if c not in header]
    if missing:
        raise ValueError(f"Epoch schema drift, consumed columns missing: {missing}")
    return list(csv.DictReader(io.StringIO(csv_text)))


SCOPE_EXCLUSIONS_PATH = os.path.join("content", "scope_exclusions.json")


def load_scope_exclusions(root: str = ".") -> dict:
    path = os.path.join(root, SCOPE_EXCLUSIONS_PATH)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return {r["id"]: r for r in json.load(f)}


def apply_scope_exclusions(entries: list, root: str = ".") -> list:
    """Drop entries ruled out of scope by hand, with the reason on record.

    The D3 filter reads Epoch's own fields, and those fields are occasionally
    wrong about access: Epoch lists Amazon's Nova 2.0 Pro Preview as "API
    access" when AWS's own announcement states it is gated behind Nova Forge
    enrollment, which makes it the no-access preview the methodology excludes.
    A rule that cannot see that needs a documented override rather than a
    silent hand-edit, so every exclusion carries a reason and a source URL in
    content/scope_exclusions.json and is applied here where it is visible.

    Returns the entries dropped, so the caller can report them.
    """
    ruled = load_scope_exclusions(root)
    if not ruled:
        return []
    dropped = [e for e in entries if e["id"] in ruled]
    if dropped:
        entries[:] = [e for e in entries if e["id"] not in ruled]
        for e in entries:
            if e.get("predecessor") in ruled:
                e["predecessor"] = None
    return dropped


# Origins the Epoch capture cannot reproduce, so a rebuild must carry them
# forward rather than let store.write_entries drop them.
#
# "manual" was the original member: openai--chatgpt, the 2022-11-30 origin
# entry the whole record is dated from, exists precisely because Epoch does
# not carry it.
#
# "nightly-pipeline" belongs here for the same reason and was missing.
# Detection exists to record releases before Epoch does, so a nightly entry
# is by definition absent from the capture until Epoch catches up, which can
# take weeks: DiffusionGemma 26B-A4B shipped 2026-06-10 and reached Epoch on
# 2026-08-31. Carrying only "manual" meant the next backfill would delete
# every nightly entry Epoch had not yet caught up on, silently and wholesale.
# Eleven entries were in that state on 2026-08-31.
CARRIED_ORIGINS = ("manual", "nightly-pipeline")


# Predecessor links the family heuristic cannot derive, each with its source.
# Applied after carrying, so a link to a hand-recorded entry survives every
# rebuild (Phase 3 review: the rebuild re-chained Codestral 25.08 to the 2024
# Codestral, skipping 25.01).
PREDECESSOR_OVERRIDES = {
    "mistral--codestral-25.08": (
        "mistral--codestral-25.01",
        "Mistral's model page for Codestral 25.01 names 25.08 as its "
        "replacement (docs.mistral.ai, retrieved 2026-10-19)."),
    "cohere--rerank-5": (
        "cohere--rerank-3.5",
        "Rerank 3.5 is the previous Rerank on record; Cohere's Rerank 3.5 post "
        "now opens with \"Rerank 5 is here\" (cohere.com/blog/rerank-3pt5, "
        "retrieved 2026-10-30)."),
    "cohere--north-small-translate": (
        "cohere--command-a-translate",
        "Cohere says North Small Translate \"builds on our multilingual and "
        "translation lineage\", ending with Command A Translate "
        "(cohere.com/blog/north-small-translate, retrieved 2026-12-23)."),
}


def apply_predecessor_overrides(entries: list) -> list:
    """Set overridden predecessors; return the ids changed. An override whose
    target is not on the record is skipped, never invented."""
    ids = {e["id"] for e in entries}
    changed = []
    for e in entries:
        target = PREDECESSOR_OVERRIDES.get(e["id"])
        if target and target[0] in ids and e["predecessor"] != target[0]:
            e["predecessor"] = target[0]
            changed.append(e["id"])
    return changed


def _spelling(e: dict) -> tuple:
    name = e.get("model_name")
    return (e.get("org"), slugify(name).replace("-", "") if name else e["id"])


def carry_manual_entries(entries: list, root: str = ".") -> list:
    """Keep entries the capture cannot produce.

    store.write_entries replaces the record wholesale, so without this a
    rebuild deletes them without a word.

    An Epoch-derived entry of the same id always wins; this only fills gaps.
    Returns the entries carried, so the caller can report them.
    """
    try:
        existing = store.read_entries(root=root)
    except Exception:
        return []
    have = {e["id"] for e in entries}
    carried = [e for e in existing
               if e.get("origin") in CARRIED_ORIGINS and e["id"] not in have]
    # Epoch may spell a carried model differently ("Qwen 3.6 35B-A3B" for
    # Qwen3.6-35B-A3B). The entry read from the lab's page stays; without
    # this the rebuild would record the model twice.
    spelled = {_spelling(e) for e in carried}
    entries[:] = [e for e in entries if _spelling(e) not in spelled]
    # A carried entry's NOT_DISCLOSED predates the third state and was never
    # a researched claim; it reverts to not-researched here and is restored
    # to NOT_DISCLOSED by apply_disclosures wherever an APPROVED row says so.
    for e in carried:
        for a, v in list(e.get("disclosure_links", {}).items()):
            if v == validate.NOT_DISCLOSED:
                e["disclosure_links"][a] = validate.NOT_RESEARCHED
        # Carried entries were drafted from the lab's own pages, so a count
        # they hold is the lab's.
        e.setdefault("parameters_basis",
                     "lab" if isinstance(e.get("parameters"), (int, float))
                     else validate.NOT_DISCLOSED)
    if carried:
        entries.extend(carried)
        entries.sort(key=lambda e: (e["date"], e["id"]))
    return carried


def check_org_names(rows: list) -> list:
    """Pinned Epoch organization spellings that match no row in the capture.

    The schema tripwire covers column drift loudly, but organization-name
    drift was silent and it deletes entries: Epoch renamed "Cohere for AI" to
    "Cohere Labs (formerly Cohere for AI)" between the 2026-07-16 and
    2026-08-24 captures, and the three Aya entries simply stopped matching and
    vanished from the rebuild. Losing a published entry is exactly what this
    project exists not to do, so an unmatched spelling is reported rather than
    absorbed.

    Returns a list of (org_key, pinned_name) pairs that matched nothing.
    """
    seen = set()
    for r in rows:
        primary = (r.get("Organization") or "").split(",")[0].strip()
        if primary:
            seen.add(primary)
    unmatched = []
    for key, org in config.REGISTRY.items():
        for name in org["epoch_names"]:
            if name in config.EPOCH_NAMES_HISTORICAL:
                continue
            if name not in seen:
                unmatched.append((key, name))
    return unmatched


def d3_filter(rows: list):
    """Apply the D3 inclusion test. Returns (kept_rows, refusal_counter)."""
    refusals = Counter()
    kept = []
    for r in rows:
        org = primary_org_key(r["Organization"])
        if org is None:
            refusals["non_registry_org"] += 1
            continue
        date = (r["Publication date"] or "").strip()
        if not date or date < config.BACKFILL_START:
            refusals["outside_window"] += 1
            continue
        access = (r["Model accessibility"] or "").strip()
        if access not in ACCESSIBILITY_MAP:
            refusals["not_publicly_usable"] += 1
            continue
        dom = (r.get("Domain") or "").lower()
        if not ("language" in dom or "multimodal" in dom):
            refusals["non_language_domain"] += 1
            continue
        kept.append({**r, "_org": org, "_availability": ACCESSIBILITY_MAP[access]})
    return kept, refusals


_DUPLICATE_LISTING_WINDOW_DAYS = 30


def _date_ordinal(date_str: str) -> int:
    y, m, d = (int(x) for x in date_str.split("-"))
    return y * 372 + m * 31 + d  # close enough to calendar days for a 30-day window


def cluster_variants(rows: list) -> list:
    """Group sibling rows (size ladders, same announcement) into release
    events. Cluster key: org + date + first link, falling back to
    org + date + size-stripped name when no link exists.

    A second pass merges duplicate listings: Epoch sometimes carries the
    same release twice (an announcement-dated row, then a paper-dated row
    days later; observed with GLM-5). Clusters with the same org and the
    identical model-name set within a 30-day window merge into one event;
    the earliest date wins and every row's links survive as sources."""
    clusters = {}
    for r in rows:
        links = split_links(r["Link"])
        anchor = links[0] if links else _SIZE_SUFFIX_RE.sub("", r["Model"]).strip().lower()
        key = (r["_org"], r["Publication date"].strip(), anchor)
        clusters.setdefault(key, []).append(r)

    merged = []
    ordered = sorted(clusters.items(), key=lambda kv: (kv[0][1], kv[0][0], kv[0][2]))
    for (org, date, _anchor), cluster in ordered:
        names = frozenset(r["Model"].strip() for r in cluster)
        target = None
        for m in merged:
            if m["org"] == org and m["names"] == names and \
                    _date_ordinal(date) - _date_ordinal(m["date"]) \
                    <= _DUPLICATE_LISTING_WINDOW_DAYS:
                target = m
                break
        if target:
            target["rows"].extend(cluster)
        else:
            merged.append({"org": org, "names": names, "date": date,
                           "rows": cluster})
    return [m["rows"] for m in merged]


def _params(row) -> object:
    raw = (row.get("Parameters") or "").strip()
    try:
        value = float(raw)
        return value if value > 0 else validate.NOT_DISCLOSED
    except ValueError:
        return validate.NOT_DISCLOSED


# Epoch AI records some parameter counts from reports by others: a rumour,
# a leak, an estimate, a newsletter, another party's paper, or a post on X
# (a lab CEO's post on X is still not an official lab publication). Its
# "Parameters notes" column says so. Those counts stay in the entry,
# labelled third_party, and are left out of every parameter finding.
_THIRD_PARTY_PARAM_RE = re.compile(
    r"\brumou?r|\bleak|\bestimat|\bspeculat|\breportedly\b"
    r"|newsletter|substack\.com|\bimport ai\b|semianalysis"
    r"|according to [^.]*\bpaper\b"
    r"|(?:^|[/.\s])x\.com/|twitter\.com/|\bon x\b|\btweet",
    re.I)


def parameters_basis(note: str) -> str:
    """"third_party" when Epoch's note marks the count as reported by
    others, otherwise "lab"."""
    return "third_party" if _THIRD_PARTY_PARAM_RE.search(note or "") else "lab"


def _params_fields(row) -> dict:
    """parameters, parameters_basis and, for a count reported by others,
    Epoch's note on where it came from."""
    value = _params(row)
    if value == validate.NOT_DISCLOSED:
        return {"parameters": value, "parameters_basis": validate.NOT_DISCLOSED}
    note = " ".join((row.get("Parameters notes") or "").split())
    basis = parameters_basis(note)
    out = {"parameters": value, "parameters_basis": basis}
    if basis == "third_party":
        out["parameters_note"] = note
    return out


def pick_flagship(cluster: list) -> dict:
    """Flagship = the row with the most parameters; ties and unknowns fall
    back to the shortest model name (base model over long variant names)."""
    def sort_key(r):
        p = _params(r)
        return (-(p if isinstance(p, float) else 0), len(r["Model"]), r["Model"])
    return sorted(cluster, key=sort_key)[0]


def load_hub_rows(zip_path: str, retrieval_date: str) -> list:
    """INDEPENDENT measurements from the Benchmarking Hub for the pinned
    pair, one dict per evaluation run, with the verbatim hub slug kept as
    the number's configuration string."""
    out = []
    z = zipfile.ZipFile(zip_path)
    for bench_key, filename in HUB_FILES.items():
        pin = config.BENCHMARKS[bench_key]
        rows = csv.DictReader(io.StringIO(z.read(filename).decode("utf-8-sig")))
        for r in rows:
            org = _EPOCH_NAME_TO_ORG.get((r.get("Organization") or "").strip())
            if org is None:
                continue
            slug = (r.get("Model version") or "").strip()
            if not slug:
                continue
            try:
                value = round(float(r["mean_score"]) * 100, 1)
            except (ValueError, KeyError):
                continue
            out.append({
                "org": org,
                "slug": slug,
                "benchmark": bench_key,
                "benchmark_name": pin["name"],
                "benchmark_version": pin["version"],
                "value": value,
                "started_at": (r.get("Started at") or "").strip(),
                "retrieval_date": retrieval_date,
            })
    return out


# Hub slugs are API model strings. Decorations that are serving-channel or
# packaging markers get stripped to find the model core; date stamps are
# revision markers and drive revision-aware matching. Tier and mode tokens
# (mini, nano, thinking, turbo, exp) are NEVER stripped: they name distinct
# models and stripping them would misattribute scores.
_STRIP_PREFIXES = ("open-", "meta-")
# "v" suffixes require a dot (v0.1, v0.3): a bare -v3 is a model version
# (DeepSeek-V3), not a packaging marker, and must survive.
_STRIP_SUFFIX_RE = re.compile(
    r"-(instruct|chat|it|hf|preview|pre-release|beta|reasoning"
    r"|v\d+\.\d+|\d{3})$")
_STAMP_FULL_RE = re.compile(r"-(\d{4})-(\d{2})-(\d{2})$")
_STAMP_8_RE = re.compile(r"-(\d{4})(\d{2})(\d{2})$")
_STAMP_4_RE = re.compile(r"-(\d{2})(\d{2})$")
_STAMP_WINDOW_DAYS = 45


def normalize_hub_slug(slug: str):
    """Return (core, stamp). core is the model base for matching; stamp is
    None or {"kind": "full"|"short", ...} describing a trailing date."""
    s = slug.lower().partition("_")[0]
    if "/" in s:
        s = s.split("/", 1)[1]
    for pre in _STRIP_PREFIXES:
        if s.startswith(pre):
            s = s[len(pre):]
    stamp = None
    changed = True
    while changed:
        changed = False
        if stamp is None:
            m = _STAMP_FULL_RE.search(s) or _STAMP_8_RE.search(s)
            if m and 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31:
                stamp = {"kind": "full",
                         "date": f"{m.group(1)}-{m.group(2)}-{m.group(3)}"}
                s = s[:m.start()]
                changed = True
                continue
            m = _STAMP_4_RE.search(s)
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                # Ambiguous 4-digit stamp: MMDD (deepseek-v3-0324) or YYMM
                # (mistral-large-2402). Record both readings.
                readings = []
                if 1 <= a <= 12 and 1 <= b <= 31:
                    readings.append(("mmdd", a, b))
                if 20 <= a <= 29 and 1 <= b <= 12:
                    readings.append(("yymm", a, b))
                if readings:
                    stamp = {"kind": "short", "readings": readings}
                    s = s[:m.start()]
                    changed = True
                    continue
        m = _STRIP_SUFFIX_RE.search(s)
        if m:
            s = s[:m.start()]
            changed = True
    return s, stamp


def _desc(text: str) -> tuple:
    """Sort key that orders ISO timestamps descending within an ascending sort."""
    return tuple(-ord(c) for c in text)


def _slug_probes(name: str) -> set:
    s = slugify(name)
    return {s, s.replace(".", "-"), s.replace("-", ""), s.replace(".", "")}


def _stamp_candidates(stamp, entry_date: str) -> list:
    """Possible calendar dates a stamp could mean, given a candidate entry's
    date (supplies the year for MMDD readings)."""
    if stamp["kind"] == "full":
        return [stamp["date"]]
    year = int(entry_date[:4])
    dates = []
    for kind, a, b in stamp["readings"]:
        if kind == "mmdd":
            for y in (year - 1, year, year + 1):
                dates.append(f"{y:04d}-{a:02d}-{b:02d}")
        else:
            dates.append(f"20{a:02d}-{b:02d}-15")
    return dates


_EFFORT_RANK = {"low": 0, "medium": 1, "high": 2, "xhigh": 3, "max": 4}


def _choose_run(runs: list, pref) -> tuple:
    """Pick one run from those matched to an entry and benchmark (already in
    plainest-first order). Returns (row, reason).

    Runs of a pre-release version are dropped when a released-model run
    exists. Then: the run at the lab's own stated setting; else the run
    already published; else, for a score new to the site, the highest
    effort run; else (no run carries an effort level) the plainest run."""
    released = [r for r in runs if "pre-release" not in r["slug"].lower()]
    runs = released or runs
    pref = pref or {}
    lvl = pref.get("lab_level")
    if lvl:
        for r in runs:
            if settings.ind_setting(r["slug"])[0] == lvl:
                return r, "lab_setting"
    pub = pref.get("published")
    if pub:
        for r in runs:
            if r["slug"] == pub:
                return r, "published"
    ranked = [(settings.ind_setting(r["slug"])[0], r) for r in runs]
    ranked = [(_EFFORT_RANK[l], r) for l, r in ranked if l in _EFFORT_RANK]
    if ranked:
        top = max(k for k, _ in ranked)
        return next(r for k, r in ranked if k == top), "highest_effort"
    return runs[0], "plainest_unranked"


def attach_hub_numbers(entries: list, hub_rows: list, prefer: dict = None,
                       choices: dict = None) -> int:
    """Attach INDEPENDENT numbers to entries, revision-aware.

    Matching: the hub slug's core must equal the entry's model slug (probes
    cover dot/hyphen spelling differences). Variant names never match: only
    the flagship name is indexed, so a mini/8B score cannot land on the
    flagship entry. Date-stamped slugs must additionally land within 45 days
    of the entry's date, which routes snapshot evals (gpt-4o-2024-11-20,
    deepseek-v3-0324) to the matching revision entry rather than the
    original release. Undated slugs attach to the earliest matching release.

    Choosing among several runs for one entry and benchmark: `prefer` maps
    (entry id, benchmark) to {"lab_level": ..., "published": ...}. A run
    whose effort level matches the setting the lab used for its own claim
    wins; failing that, the run already published (same run id); failing
    that, the highest-effort run; failing that, the plainest slug, then the
    most recent run. Pre-release runs lose to any released-model run. `choices`, if given,
    receives (entry id, benchmark) -> (reason, number of runs).

    Returns the count of entries that received at least one number.
    """
    index = {}
    for e in entries:
        names = {e["model_name"]}
        stripped = _REVISION_RE.sub("", e["model_name"]).strip()
        names.add(stripped)
        for name in names:
            for probe in _slug_probes(name):
                index.setdefault((e["org"], probe), []).append(e)

    picked = {}
    # Ordering rule for competing runs: the plainest slug wins (shortest,
    # then lexical); among identical slugs, the most recent run ("Started
    # at" descending) wins. Deterministic and documented in
    # docs/backfill_strategy.md.
    ordered = sorted(hub_rows, key=lambda r: (len(r["slug"]), r["slug"],
                                              _desc(r["started_at"])))
    for row in ordered:
        core, stamp = normalize_hub_slug(row["slug"])
        candidates = []
        seen_ids = set()
        for probe in {core, core.replace(".", "-"), core.replace("-", ""),
                      core.replace(".", "")}:
            for e in index.get((row["org"], probe), []):
                if e["id"] not in seen_ids:
                    seen_ids.add(e["id"])
                    candidates.append(e)
        if not candidates:
            continue

        if stamp is None:
            releases = [e for e in candidates if e["entry_type"] == "release"]
            pool = releases or candidates
            target = min(pool, key=lambda e: (e["date"], e["id"]))
        else:
            best = None
            for e in candidates:
                for d in _stamp_candidates(stamp, e["date"]):
                    diff = abs(_date_ordinal(d) - _date_ordinal(e["date"]))
                    if diff <= _STAMP_WINDOW_DAYS and (best is None or diff < best[0]):
                        best = (diff, e)
            if best is None:
                continue
            target = best[1]

        key = (target["id"], row["benchmark"])
        # Every run that lands here is kept in the sort order above, so the
        # first one is the plainest; _choose_run applies the tie-break.
        picked.setdefault(key, (target, []))[1].append(row)

    for key, (target, runs) in picked.items():
        row, reason = _choose_run(runs, (prefer or {}).get(key))
        if choices is not None:
            choices[key] = (reason, len(runs))
        num = {
            "benchmark": row["benchmark"],
            "value": row["value"],
            "configuration": row["slug"],
            "provenance": {
                "source_class": "INDEPENDENT",
                "source_url": HUB_URL,
                "benchmark_name": row["benchmark_name"],
                "benchmark_version": row["benchmark_version"],
                "retrieval_date": row["retrieval_date"],
            },
        }
        target["benchmarks"].append(num)

    touched = 0
    for e in entries:
        if e["benchmarks"]:
            e["benchmarks"].sort(key=lambda n: n["benchmark"])
            touched += 1
    return touched


def _availability_phrase(availability: str, access_raw: str) -> str:
    if availability == "open_weights":
        low = access_raw.lower()
        if "unrestricted" in low:
            return "with open weights under an unrestricted license"
        if "non-commercial" in low:
            return "with open weights under a non-commercial license"
        return "with open weights under a restricted-use license"
    if availability == "public_api":
        return "by public API"
    return "as a public service without an API"


# The first is true only while every score on the entry is Epoch's;
# apply_lab_numbers swaps in the second when it adds a lab-reported score.
EPOCH_ONLY_SENTENCE = ("Its benchmark scores are independent measurements "
                       "by Epoch AI.")
EPOCH_AND_LAB_SENTENCE = ("Its independent benchmark scores are measurements "
                          "by Epoch AI.")


def build_summary(org_display: str, model_name: str, entry_type: str,
                  availability: str, access_raw: str, has_ind: bool,
                  has_lab_links: bool = False) -> str:
    phrase = _availability_phrase(availability, access_raw)
    if entry_type == "revision":
        base = _REVISION_RE.sub("", model_name).strip()
        text = (f"{org_display} updated the {base} snapshot in service. "
                f"The change is recorded from Epoch AI's models dataset")
        text += ("; the lab documents it at the linked source."
                 if has_lab_links else
                 "; no lab announcement link is recorded for it.")
    else:
        text = (f"{org_display} released {model_name}, available {phrase}. "
                f"The entry is built from Epoch AI's models dataset.")
    if has_ind:
        text += " " + EPOCH_ONLY_SENTENCE
    return text


def build_entries(rows: list, hub_rows: list, retrieval_date: str):
    """Full pipeline: D3 filter, clustering, entry construction, hub-number
    attachment, predecessor chaining. Returns (entries, refusals, problems)."""
    corrections_applied = []
    for r in rows:
        org = primary_org_key(r["Organization"])
        fix = UPSTREAM_CORRECTIONS.get((org, r["Model"].strip()))
        if fix and r.get(fix["field"], "").strip() == fix["wrong"]:
            r[fix["field"]] = fix["corrected"]
            r["_corrected"] = fix
            corrections_applied.append((r["Model"].strip(), fix))

    kept, refusals = d3_filter(rows)
    clusters = cluster_variants(kept)

    entries = []
    for cluster in clusters:
        flagship = pick_flagship(cluster)
        org = flagship["_org"]
        model_name = flagship["Model"].strip()
        entry_type = "revision" if _REVISION_RE.search(model_name) else "release"
        entry_date = min(r["Publication date"].strip() for r in cluster)
        access_raw = flagship["Model accessibility"].strip()

        links = []
        for r in cluster:
            for u in split_links(r["Link"]):
                if u not in links:
                    links.append(u)
        paper = next((u for u in links if "arxiv.org" in u), None)
        sources = [{"kind": "epoch_csv", "url": config.EPOCH_CSV_URL,
                    "retrieval_date": retrieval_date}]
        for u in links:
            kind = "paper" if "arxiv.org" in u else "lab_link"
            sources.append({"kind": kind, "url": u,
                            "retrieval_date": retrieval_date})

        variants = sorted(r["Model"].strip() for r in cluster
                          if r["Model"].strip() != model_name)

        entry = {
            "id": validate.make_entry_id(org, model_name),
            "entry_type": entry_type,
            "model_name": model_name,
            "org": org,
            "date": entry_date,
            "availability_class": flagship["_availability"],
            **_params_fields(flagship),
            "summary": "",  # set after hub numbers attach
            "benchmarks": [],
            # The capture can establish a paper link (Epoch records arXiv
            # links). It cannot establish that a lab published nothing, so
            # every other artifact starts as not researched; apply_disclosures
            # turns that into NOT_DISCLOSED only where an APPROVED row says so.
            "disclosure_links": {
                "system_card": validate.NOT_RESEARCHED,
                "model_card": validate.NOT_RESEARCHED,
                "usage_policy": validate.NOT_RESEARCHED,
                "paper": paper or validate.NOT_RESEARCHED,
            },
            "predecessor": None,
            "license_note": _clean_license_note(
                access_raw, flagship.get("Accessibility notes", "")),
            "sources": sources,
            "origin": "backfill-epoch",
            "retracted": False,
        }
        if variants:
            entry["variants"] = variants
        correction = next((r["_corrected"] for r in cluster
                           if r.get("_corrected")), None)
        if correction:
            label = {"Model": "name", "Publication date": "date"}.get(
                correction["field"], correction["field"].lower())
            entry["correction_note"] = (
                f"The {label} corrects an upstream "
                f"dataset error ({correction['wrong']} in the source). "
                f"{correction['evidence']}")
        entry["_access_raw"] = access_raw
        entries.append(entry)

    # Epoch names snapshots with a "(Mon YYYY)" parenthetical, but the FIRST
    # occurrence of a base name is the model's launch, not a silent update
    # (observed: "GPT-4 (Mar 2023)" IS the GPT-4 launch). Reclassify: the
    # earliest entry per (org, base name) becomes a release carrying the base
    # name; later parenthetical entries remain revisions of it.
    by_base = {}
    for e in entries:
        base = _REVISION_RE.sub("", e["model_name"]).strip()
        by_base.setdefault((e["org"], slugify(base)), []).append((e, base))
    for group in by_base.values():
        group.sort(key=lambda t: (t[0]["date"], t[0]["id"]))
        first, base = group[0]
        if first["entry_type"] == "revision":
            first["entry_type"] = "release"
            first["epoch_row_name"] = first["model_name"]
            first["model_name"] = base
            first["id"] = validate.make_entry_id(first["org"], base)

    # Duplicate ids (same org, same model name, different clusters) get a
    # date suffix so both survive; rare, but Epoch has re-listed names.
    seen = Counter(e["id"] for e in entries)
    for e in entries:
        if seen[e["id"]] > 1:
            e["id"] = f"{e['id']}-{e['date']}"

    # Predecessor chaining: previous entry of the same org + family by date.
    entries.sort(key=lambda e: (e["date"], e["id"]))
    last_by_family = {}
    for e in entries:
        fam = (e["org"], family_key(e["model_name"]))
        if fam in last_by_family:
            e["predecessor"] = last_by_family[fam]["id"]
        last_by_family[fam] = e

    attach_hub_numbers(entries, hub_rows)
    for e in entries:
        has_lab_links = len(e["sources"]) > 1
        e["summary"] = build_summary(
            config.REGISTRY[e["org"]]["display"], e["model_name"],
            e["entry_type"], e["availability_class"],
            e.pop("_access_raw"), bool(e["benchmarks"]), has_lab_links)
        if e.get("correction_note"):
            what = "name" if e["correction_note"].startswith("The name") else "date"
            e["summary"] += (f" The recorded {what} corrects an upstream "
                             "dataset error; see the correction note.")

    problems = []
    for e in entries:
        errors = validate.validate_entry(e)
        for err in errors:
            problems.append(f"{e['id']}: {err}")
        violations = lint_voice.lint_entry_prose(e)
        for v in violations:
            problems.append(f"{e['id']}: voice lint {v['category']} {v['match']!r}")
    return entries, refusals, problems


def main():
    ap = argparse.ArgumentParser(description="Backfill Epoch-derived entries.")
    ap.add_argument("--epoch-csv", required=True)
    ap.add_argument("--hub-zip", required=True)
    ap.add_argument("--retrieval-date", required=True)
    ap.add_argument("--root", default=".")
    ap.add_argument("--allow-org-drift", action="store_true",
                    help="proceed even though a pinned Epoch organization "
                         "spelling matches no row; only correct when the lab "
                         "genuinely has no rows in the capture")
    ap.add_argument("--report", default=None,
                    help="write a JSON refusal/summary report here")
    args = ap.parse_args()

    with open(args.epoch_csv, encoding="utf-8-sig", newline="") as f:
        rows = load_epoch_rows(f.read())

    unmatched = check_org_names(rows)
    if unmatched and not args.allow_org_drift:
        for key, name in unmatched:
            print(f"ORG DRIFT: {key}: pinned Epoch spelling {name!r} matches "
                  f"no row in this capture")
        raise SystemExit(
            f"{len(unmatched)} pinned organization spelling(s) match nothing; "
            f"every row under them would be dropped and the entries built from "
            f"them would disappear. Update epoch_names in config deliberately, "
            f"or pass --allow-org-drift if the lab genuinely has no rows.")

    hub_rows = load_hub_rows(args.hub_zip, args.retrieval_date)
    entries, refusals, problems = build_entries(rows, hub_rows,
                                                args.retrieval_date)
    if problems:
        for p in problems:
            print("INVALID:", p)
        raise SystemExit(f"{len(problems)} validation problems; nothing written")

    # Carry before excluding, so a scope ruling binds carried entries too.
    # The other order let a carried entry re-enter the record every rebuild
    # no matter what it had been ruled.
    carried = carry_manual_entries(entries, root=args.root)
    for e in carried:
        print(f"CARRIED ({e.get('origin')}, not in this capture): {e['id']}")

    for eid in apply_predecessor_overrides(entries):
        print(f"PREDECESSOR OVERRIDE: {eid}")

    excluded = apply_scope_exclusions(entries, root=args.root)
    for e in excluded:
        print(f"EXCLUDED (ruled out of scope): {e['id']}")

    # Rows checked against the lab's own page; see apply_corrections.
    corrected = apply_corrections.apply_rows(entries, root=args.root)
    for eid in corrected["applied"]:
        print(f"CORRECTED: {eid}")
    for problem in corrected["problems"]:
        print(f"CORRECTION NOT APPLIED: {problem}")

    # Archive snapshots (D5) live in content/archive_map.json, not in the
    # capture; re-apply them so a rebuild keeps every archive link.
    archive.apply_map(entries, root=args.root)

    manifest = store.write_entries(entries, root=args.root)
    # Derived views rebuild in the same command so a backfill can never
    # leave stale derived hashes behind the manifest guard.
    from . import derive
    derive.build(root=args.root, run_date=args.retrieval_date)
    report = {
        "entries_written": manifest["entry_count"],
        "with_independent_numbers": sum(1 for e in entries if e["benchmarks"]),
        "releases": sum(1 for e in entries if e["entry_type"] == "release"),
        "revisions": sum(1 for e in entries if e["entry_type"] == "revision"),
        "with_predecessor": sum(1 for e in entries if e["predecessor"]),
        "carried_manual": sorted(e["id"] for e in carried),
        "scope_excluded": sorted(e["id"] for e in excluded),
        "refusals": dict(sorted(refusals.items())),
    }
    print(json.dumps(report, indent=2))
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, sort_keys=True)


if __name__ == "__main__":
    main()
