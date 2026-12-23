"""Weekly full comparison of the record with Epoch AI and with license tags.

The nightly Epoch detector reads only rows changed inside a 14-day window, so
a release missed once is never looked at again, and nothing re-reads a
license after an entry is published. This pass has no window:

1. Missing models: every entry the backfill would build from Epoch's current
   file, minus the record, the review queue, rejections and scope exclusions.
2. Access: an entry whose recorded access (license_note or availability_class)
   differs from Epoch's current value.
3. License tags: an open-weights entry whose class does not fit the license
   tag on the Hugging Face repo it cites. Epoch's own license errors show up
   only here.

No model calls, and no writes to the record. Each difference is one file in
data/pending/ with no draft, so it cannot be promoted. A person fixes it (in
content/entry_corrections.json for a published entry) or rejects it with
`python -m pipeline.pending reject <id>`; a rejected difference stays out
until the value itself changes. A difference that no longer exists is removed
from the queue on the next run.

    python -m pipeline.record_check --run-date <date> [--epoch-csv FILE]
        [--no-hf] [--dry-run] [--root .]
"""
import argparse
import json
import os
import re
import sys

from . import apply_corrections, backfill, config, pending, store
from .correlate import base_slug, is_known, known_slugs
from .detectors import common

CHECK_PREFIX = "check--"
_HF_REPO_RE = re.compile(
    r"^https?://huggingface\.co/([\w.-]+/[\w.-]+)", re.IGNORECASE)
_NOT_REPOS = ("papers/", "collections/", "blog/", "docs/", "spaces/", "datasets/")
_UNRESTRICTED_TAGS = {"apache-2.0", "mit", "cc-by-4.0", "bsd-3-clause",
                      "cc0-1.0"}


def _item(cid, org, name, reason, url=None, date=None, detector="epoch-full"):
    """One queue file. No draft_entry: promote refuses it by construction."""
    return {"id": cid, "org": org, "model_hints": [name],
            "announcement_url": url, "date_hint": date, "confidence": 1,
            "detectors": [detector], "draft_entry": None,
            "signals": [common.signal(detector, org, name, url=url,
                                      date_hint=date, title=reason)]}


def access_class(note: str):
    """The access value a license_note opens with, or None when the note does
    not start with one (hand-written notes)."""
    m = re.match(r"(Open weights \([a-z -]+\)|API access|Hosted access"
                 r" \(no API\))", note or "")
    return m.group(1) if m else None


def _squash(name: str) -> str:
    """"Qwen 3.6 35B-A3B" and "Qwen3.6-35B-A3B" are one name."""
    return backfill.slugify(name).replace("-", "")


def missing_models(expected: list, record: list, known_ids: set) -> list:
    known = known_slugs(record)
    ids = {e["id"] for e in record} | known_ids
    names = {(r["org"], _squash(r["model_name"])) for r in record}
    out = []
    for e in expected:
        if e["id"] in ids or (e["org"], _squash(e["model_name"])) in names:
            continue
        # A name the record already holds as a variant or a fuller name.
        slug = base_slug(e["model_name"])
        if e["entry_type"] == "release" and is_known(e["org"], slug, known):
            exact = {backfill.slugify(v) for r in record
                     if r["org"] == e["org"]
                     for v in [r["model_name"], *r.get("variants", [])]}
            if backfill.slugify(e["model_name"]) in exact:
                continue
        lab = next((s["url"] for s in e["sources"]
                    if s["kind"] != "epoch_csv"), None)
        out.append(_item(CHECK_PREFIX + e["id"], e["org"], e["model_name"],
                         f"{e['model_name']}: in Epoch AI's data, not on "
                         "the record", lab, e["date"]))
    return out


def settled_access(rows: list) -> dict:
    """Entry id -> the Epoch value a correction row already answers: the
    class it replaced, or `epoch_access_seen` where the entry keeps its
    access at release and a dated sentence covers what changed."""
    out = {}
    for r in rows:
        seen = r.get("epoch_access_seen") or access_class(
            (r.get("license_note") or {}).get("from"))
        if seen:
            out[r["id"]] = seen
    return out


def access_differences(expected: list, record: list,
                       settled: dict = None) -> list:
    settled = settled or {}
    by_id = {e["id"]: e for e in expected}
    out = []
    for e in record:
        row = by_id.get(e["id"])
        if row is None or e.get("retracted"):
            continue
        theirs = access_class(row["license_note"])
        ours = access_class(e["license_note"])
        if theirs is None or settled.get(e["id"]) == theirs:
            continue
        same = (theirs == ours if ours
                else row["availability_class"] == e["availability_class"])
        if same:
            continue
        said = ours or e["availability_class"]
        out.append(_item(
            f"{CHECK_PREFIX}{e['id']}--epoch-{backfill.slugify(theirs)}",
            e["org"], e["model_name"],
            f"{e['id']}: the record says {said!r}, Epoch AI now says "
            f"{theirs!r}"))
    return out


def hf_repo(entry: dict):
    """The Hugging Face repo an entry cites: its model card, else a source."""
    urls = [entry["disclosure_links"].get("model_card")]
    urls += [s["url"] for s in entry["sources"]]
    for u in urls:
        m = _HF_REPO_RE.match(u or "")
        if m and not m.group(1).lower().startswith(_NOT_REPOS):
            return m.group(1)
    return None


def tag_fits(tag: str, note: str) -> bool:
    """Whether a Hugging Face license tag fits the recorded class. A custom
    tag cannot tell restricted use from non-commercial, so it only
    contradicts "unrestricted"."""
    cls = access_class(note)
    if not cls or not tag:
        return True
    if tag in _UNRESTRICTED_TAGS:
        return cls == "Open weights (unrestricted)"
    if "-nc" in tag:
        return cls == "Open weights (non-commercial)"
    return cls != "Open weights (unrestricted)"


def fetch_license_tag(repo: str):
    status, content = common.fetch(f"{config.HF_API_URL}/{repo}")
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    data = json.loads(content)
    tag = next((t.split(":", 1)[1] for t in data.get("tags") or []
                if t.startswith("license:")), None)
    # Some cards file a standard license under "other" and name it beside the
    # tag (Qwen2.5-Omni-7B: other, "apache-2.0").
    name = str((data.get("cardData") or {}).get("license_name") or "").lower()
    return name if tag == "other" and name in _UNRESTRICTED_TAGS else tag


def license_tag_differences(record: list, fetch=fetch_license_tag):
    """Returns (items, unread repos)."""
    out, unread = [], []
    for e in record:
        if e["availability_class"] != "open_weights" or e.get("retracted"):
            continue
        repo = hf_repo(e)
        if repo is None or not access_class(e["license_note"]):
            continue
        try:
            tag = fetch(repo)
        except Exception as err:
            unread.append(f"{e['id']}: {repo}: {err}")
            continue
        if tag_fits(tag, e["license_note"]):
            continue
        out.append(_item(
            f"{CHECK_PREFIX}{e['id']}--hf-{backfill.slugify(tag)}",
            e["org"], e["model_name"],
            f"{e['id']}: the record says {access_class(e['license_note'])!r}, "
            f"the Hugging Face license tag is {tag!r}",
            f"https://huggingface.co/{repo}", detector="hf-license"))
    return out, unread


def sync_queue(items: list, run_date: str, root: str, unread_ids=()) -> dict:
    """Write new differences, drop queued ones that no longer exist. A check
    that could not be read this run keeps its queued file."""
    directory = os.path.join(root, pending.PENDING_DIR)
    current = {i["id"] for i in items}
    cleared = []
    if os.path.isdir(directory):
        for name in sorted(os.listdir(directory)):
            cid = name[:-5]
            if not name.startswith(CHECK_PREFIX) or cid in current:
                continue
            if any(cid.startswith(f"{CHECK_PREFIX}{u}--hf-")
                   for u in unread_ids):
                continue
            os.remove(os.path.join(directory, name))
            cleared.append(cid)
    held = pending.existing_pending_ids(root)
    new = [i for i in items if i["id"] not in held]
    pending.write_candidates(new, run_date, root=root)
    return {"new": [i["id"] for i in new], "cleared": cleared}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-date", required=True)
    ap.add_argument("--epoch-csv", help="use a saved capture; default fetches")
    ap.add_argument("--no-hf", action="store_true",
                    help="skip the Hugging Face license tags")
    ap.add_argument("--dry-run", action="store_true",
                    help="print the differences and write nothing")
    ap.add_argument("--root", default=".")
    args = ap.parse_args()

    if args.epoch_csv:
        with open(args.epoch_csv, encoding="utf-8-sig", newline="") as f:
            text = f.read()
    else:
        status, content = common.fetch(config.EPOCH_CSV_URL)
        if status != 200:
            raise SystemExit(f"epoch: HTTP {status}")
        text = content.decode("utf-8-sig")
    rows = backfill.load_epoch_rows(text)
    if backfill.check_org_names(rows):
        # A renamed organization would empty its lab's half of the comparison
        # and clear real differences from the queue.
        raise SystemExit("epoch: a pinned organization name matches no row; "
                         "nothing compared")
    expected, _refusals, _problems = backfill.build_entries(
        rows, [], args.run_date)
    record = store.read_entries(root=args.root)

    # A model already queued or ruled on under its own id is not proposed
    # again as a check. Earlier check files are excluded here so a standing
    # difference still counts as current.
    ruled = {i for i in pending.existing_pending_ids(args.root)
             if not i.startswith(CHECK_PREFIX)}
    items = missing_models(expected, record, ruled)
    items += access_differences(
        expected, record,
        settled_access(apply_corrections.load_rows(args.root)))
    unread = []
    if not args.no_hf:
        found, unread = license_tag_differences(record)
        items += found

    for i in items:
        print(f"- {i['id']}: {i['signals'][0]['title']}")
    for u in unread:
        print(f"UNREAD: {u}")
    if args.dry_run:
        print(f"{len(items)} differences; dry run, nothing written")
        return 0
    if args.no_hf:
        unread = [f"{e['id']}: skipped" for e in record]
    report = sync_queue(items, args.run_date, args.root,
                        {u.split(":", 1)[0] for u in unread})
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
