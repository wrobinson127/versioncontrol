"""Apply hand-checked corrections and dated updates to entries.

`content/entry_corrections.json` holds one row per entry: what the entry
said, what it should say, and the page that shows it. UPSTREAM_CORRECTIONS
in backfill.py covers a wrong name or date in an Epoch row before entries
are built; this table covers everything read off a built entry (license
notes, the summary's license phrase, a sentence added when a lab later ships
weights or an API). `backfill` calls apply_rows, so a rebuild keeps them.

Row fields, all but `id` and `evidence` optional:
  license_note      {"from": old, "to": new}
  summary           {"from": old phrase, "to": new phrase}
  summary_add       sentence placed at the end of the summary
  set               {field: {"from": old, "to": new}} for `date`,
                    `model_name` and `availability_class`
  remove_variants   names to take off the entry's variant list
  parameters        a lab-stated count, where the entry had none
  remove_sources    URLs to take off, where a page is about another version
  add_sources       lab pages to cite, each {"url", "retrieval_date"}
  epoch_access_seen Epoch's newer access value, where the entry keeps its
                    access at release (read by record_check only)
  correction_note   shown to readers; appended to a note already there

A `from` value that is neither the current text nor already replaced means
the upstream value moved. That row is reported and its entry left alone,
never overwritten.

    python -m pipeline.apply_corrections --run-date <date> [--root .]
"""
import argparse
import json
import os
import sys

from . import archive, store, validate

TABLE_PATH = os.path.join("content", "entry_corrections.json")
SETTABLE = ("date", "model_name", "availability_class")


def load_rows(root: str = ".") -> list:
    path = os.path.join(root, TABLE_PATH)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)["rows"]


def _apply_row(entry: dict, row: dict) -> dict:
    """The corrected copy of one entry. Raises ValueError when stale."""
    e = {**entry, "sources": list(entry["sources"])}
    for field, fix in row.get("set", {}).items():
        if field not in SETTABLE:
            raise ValueError(f"{field} cannot be set here")
        if e[field] != fix["to"]:
            if e[field] != fix["from"]:
                raise ValueError(f"{field} is now {e[field]!r}")
            e[field] = fix["to"]
    if row.get("remove_variants"):
        kept = [v for v in e.get("variants", []) if v not in row["remove_variants"]]
        e.pop("variants", None)
        if kept:
            e["variants"] = kept
    fix = row.get("license_note")
    if fix and e["license_note"] != fix["to"]:
        if e["license_note"] != fix["from"]:
            raise ValueError(f"license_note is now {e['license_note']!r}")
        e["license_note"] = fix["to"]
    fix = row.get("summary")
    if fix and fix["to"] not in e["summary"]:
        if fix["from"] not in e["summary"]:
            raise ValueError(f"summary no longer says {fix['from']!r}")
        e["summary"] = e["summary"].replace(fix["from"], fix["to"], 1)
    add = row.get("summary_add")
    if add and add not in e["summary"]:
        e["summary"] += " " + add
    if row.get("parameters") and e["parameters"] != row["parameters"]:
        if isinstance(e["parameters"], (int, float)):
            raise ValueError(f"parameters is now {e['parameters']!r}")
        e["parameters"] = float(row["parameters"])
        e["parameters_basis"] = "lab"
    if row.get("remove_sources"):
        e["sources"] = [s for s in e["sources"] if s["url"] not in row["remove_sources"]]
    cited = {s["url"] for s in e["sources"]}
    for s in row.get("add_sources", []):
        if s["url"] not in cited:
            e["sources"].append({"kind": "lab_link", **s})
    note = row.get("correction_note")
    if note and note not in e.get("correction_note", ""):
        e["correction_note"] = f"{e.get('correction_note', '')} {note}".strip()
    errors = validate.validate_entry(e)
    if errors:
        raise ValueError("; ".join(errors))
    return e


def apply_rows(entries: list, root: str = ".") -> dict:
    """Correct `entries` in place. Returns {"applied", "problems"}."""
    index = {e["id"]: i for i, e in enumerate(entries)}
    applied, problems = [], []
    for row in load_rows(root):
        i = index.get(row["id"])
        if i is None:
            problems.append(f"{row['id']}: not on the record")
            continue
        try:
            fixed = _apply_row(entries[i], row)
        except ValueError as err:
            problems.append(f"{row['id']}: {err}")
            continue
        if fixed != entries[i]:
            entries[i] = fixed
            applied.append(row["id"])
    return {"applied": applied, "problems": problems}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-date", required=True)
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    entries = store.read_entries(root=args.root)
    report = apply_rows(entries, root=args.root)
    if report["applied"]:
        archive.apply_map(entries, root=args.root)
        store.write_entries(entries, root=args.root)
        from . import derive
        derive.build(root=args.root, run_date=args.run_date)
    print(json.dumps(report, indent=2))
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
