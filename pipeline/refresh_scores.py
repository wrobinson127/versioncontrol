"""Refresh INDEPENDENT benchmark scores from a new Epoch benchmark export.

Scores only. Entries already on the record keep every other field as it
is; no entry is added or removed. Each entry's INDEPENDENT numbers are
replaced by what the export holds for it, matched by backfill's own code
(attach_hub_numbers). Where Epoch has several runs, the run at the lab's
own stated setting wins, then the run already published, then the
highest-effort run; pre-release runs lose to released ones. LAB_REPORTED numbers are kept in
place. Derived views are rebuilt in the same command.

    python -m pipeline.refresh_scores --hub-zip DIR/benchmark_data.zip --retrieval-date DATE
"""
import argparse
import copy
import json

from . import archive, backfill, derive, settings, store, validate

INDEPENDENT = "INDEPENDENT"


def _is_ind(n: dict) -> bool:
    return (n.get("provenance") or {}).get("source_class") == INDEPENDENT


def refresh(entries: list, hub_rows: list, amap: dict) -> list:
    """Update entries in place. Returns a list of change records."""
    # Match against copies holding no numbers, so attach_hub_numbers sees
    # exactly what the backfill would hand it.
    shadows = []
    for e in entries:
        s = copy.deepcopy(e)
        s["benchmarks"] = []
        shadows.append(s)
    prefer = {}
    for e in entries:
        for n in e.get("benchmarks", []):
            p = prefer.setdefault((e["id"], n["benchmark"]), {})
            if _is_ind(n):
                p["published"] = n.get("configuration")
            else:
                lvl = settings.lab_setting(n.get("configuration"))[0]
                if lvl:
                    p["lab_level"] = lvl
    choices = {}
    backfill.attach_hub_numbers(shadows, hub_rows, prefer=prefer,
                                choices=choices)

    changes = []
    for (eid, bench), (reason, n_runs) in sorted(choices.items()):
        if n_runs > 1:
            changes.append({"id": eid, "benchmark": bench, "kind": "choice",
                            "reason": reason, "runs": n_runs})
    for e, s in zip(entries, shadows):
        old_ind = {n["benchmark"]: n for n in e.get("benchmarks", []) if _is_ind(n)}
        new_ind = sorted(s["benchmarks"], key=lambda n: n["benchmark"])
        for n in new_ind:
            # Re-apply any archive snapshot of the score's source URL.
            a = archive.lookup(amap, n["provenance"]["source_url"], e["id"])
            if a:
                n["provenance"]["archived_url"] = a
        for n in new_ind:
            o = old_ind.get(n["benchmark"])
            if o is None:
                changes.append({"id": e["id"], "benchmark": n["benchmark"],
                                "kind": "new", "value": n["value"],
                                "configuration": n["configuration"]})
            elif (o["value"], o.get("configuration")) != (n["value"], n["configuration"]):
                changes.append({"id": e["id"], "benchmark": n["benchmark"],
                                "kind": "changed", "old": o["value"],
                                "old_configuration": o.get("configuration"),
                                "value": n["value"],
                                "configuration": n["configuration"]})
        for b in old_ind:
            if b not in {n["benchmark"] for n in new_ind}:
                changes.append({"id": e["id"], "benchmark": b, "kind": "dropped",
                                "old": old_ind[b]["value"]})
        if not old_ind and not new_ind:
            continue
        others = [n for n in e.get("benchmarks", []) if not _is_ind(n)]
        e["benchmarks"] = new_ind + others
    return changes


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hub-zip", required=True)
    ap.add_argument("--retrieval-date", required=True)
    ap.add_argument("--root", default=".")
    ap.add_argument("--report", default=None)
    args = ap.parse_args()

    entries = store.read_entries(root=args.root)
    hub_rows = backfill.load_hub_rows(args.hub_zip, args.retrieval_date)
    changes = refresh(entries, hub_rows, archive.load_map(args.root))

    problems = [f"{e['id']}: {err}" for e in entries
                for err in validate.validate_entry(e)]
    if problems:
        for p in problems:
            print("INVALID:", p)
        raise SystemExit(f"{len(problems)} validation problems; nothing written")

    entries.sort(key=lambda e: (e["date"], e["id"]))
    store.write_entries(entries, root=args.root)
    derive.build(root=args.root, run_date=args.retrieval_date)

    summary = {k: sum(1 for c in changes if c["kind"] == k)
               for k in ("new", "changed", "dropped", "choice")}
    print(json.dumps({"summary": summary, "changes": changes}, indent=2))
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump({"summary": summary, "changes": changes}, f, indent=2)


if __name__ == "__main__":
    main()
