"""P4.5 tests: derived narrative/explorer datasets. The ruled test: a
trajectory series must never mix eval versions or provenance classes, and a
seeded mixed input must be refused."""
import copy
import gzip
import json
import shutil

import pytest

from pipeline import derive_views, store, validate


def _num(value=50.0, source_class="INDEPENDENT", version="diamond",
         name="GPQA Diamond", benchmark="gpqa-diamond"):
    return {
        "benchmark": benchmark,
        "value": value,
        "provenance": {
            "source_class": source_class,
            "source_url": "https://epoch.ai/benchmarks",
            "benchmark_name": name,
            "benchmark_version": version,
            "retrieval_date": "2026-07-16",
        },
    }


def _entry(eid, date, benchmarks=None, entry_type="release",
           system_card="NOT_DISCLOSED"):
    return {
        "id": eid, "entry_type": entry_type, "model_name": eid.split("--")[1],
        "org": eid.split("--")[0], "date": date,
        "availability_class": "public_api", "parameters": "NOT_DISCLOSED",
        "parameters_basis": "NOT_DISCLOSED",
        "summary": "x", "benchmarks": benchmarks or [],
        "disclosure_links": {"system_card": system_card,
                             "model_card": "NOT_DISCLOSED",
                             "usage_policy": "NOT_DISCLOSED",
                             "paper": "NOT_DISCLOSED"},
        "predecessor": None, "license_note": None,
        "sources": [{"kind": "epoch_csv", "url": "https://example.com",
                     "retrieval_date": "2026-07-16"}],
        "origin": "backfill-epoch", "retracted": False,
    }


# ------------------------------------------------------------- trajectory

def test_series_partition_by_version_and_class():
    entries = [
        _entry("openai--a1", "2024-01-01", [_num(40.0, "INDEPENDENT")]),
        _entry("openai--a2", "2024-06-01", [_num(50.0, "LAB_REPORTED")]),
        _entry("openai--a3", "2025-01-01", [_num(60.0, "INDEPENDENT")]),
    ]
    t = derive_views.build_trajectory(entries)
    keys = {(s["benchmark_version"], s["source_class"],
             len(s["points"])) for s in t["series"]}
    assert keys == {("diamond", "INDEPENDENT", 2), ("diamond", "LAB_REPORTED", 1)}
    for s in t["series"]:
        assert s["points"] == sorted(s["points"], key=lambda p: p["date"])
        # every point carries its provenance retrieval date for the site's
        # per-chart source lines
        assert all(p["retrieval_date"] == "2026-07-16" for p in s["points"])


def test_seeded_mixed_series_is_refused():
    # A number whose provenance version disagrees with its pin fails P1
    # validation, and the views build refuses rather than repairing (D15).
    bad = _num(70.0)
    bad["provenance"]["benchmark_version"] = "main"
    entries = [_entry("openai--bad", "2024-01-01", [bad])]
    with pytest.raises(derive_views.ViewsError, match="refused"):
        derive_views.build_trajectory(entries)


def test_missing_provenance_field_refuses_build():
    bad = _num(70.0)
    del bad["provenance"]["source_url"]
    entries = [_entry("openai--bad", "2024-01-01", [bad])]
    with pytest.raises(derive_views.ViewsError, match="refused"):
        derive_views.build_trajectory(entries)


def test_eras_record_version_spans():
    entries = [
        _entry("openai--a1", "2024-01-01", [_num(40.0)]),
        _entry("openai--a2", "2025-01-01", [_num(60.0)]),
    ]
    t = derive_views.build_trajectory(entries)
    assert t["eras"]["gpqa-diamond"] == [
        {"version": "diamond", "start": "2024-01-01", "end": None}]


# ---------------------------------------------------------------- cadence

def test_cadence_monthly_and_median_gap():
    entries = [
        _entry("openai--m1", "2024-01-01"),
        _entry("openai--m2", "2024-01-31"),   # gap 30
        _entry("openai--m3", "2024-03-01"),   # gap 30
        _entry("openai--m4", "2024-03-11"),   # gap 10
        _entry("openai--r1", "2024-03-15", entry_type="revision"),
    ]
    c = derive_views.build_cadence(entries)
    assert {"month": "2024-01", "releases": 2, "revisions": 0} in c["monthly"]
    assert {"month": "2024-03", "releases": 2, "revisions": 1} in c["monthly"]
    assert c["yearly"] == [{"year": "2024", "releases": 4, "revisions": 1}]
    # median over gaps [30, 30] then [30, 30, 10]
    assert c["median_gap"][0] == {"date": "2024-03-01", "days": 30}
    assert c["median_gap"][1] == {"date": "2024-03-11", "days": 30}


# ------------------------------------------------------ matrix and tiles

def test_matrix_cells_carry_three_states_and_no_values():
    """A cell is one of three words. "not_researched" is the registrar's own
    gap: it is counted separately and never read as the lab's silence."""
    entries = [
        _entry("openai--a1", "2024-01-01",
               system_card="https://example.com/card.pdf"),
        _entry("openai--a2", "2024-02-01"),                       # researched, none
        _entry("openai--a3", "2024-02-15", system_card="NOT_RESEARCHED"),
        _entry("openai--r1", "2024-03-01", entry_type="revision"),  # excluded
    ]
    m = derive_views.build_disclosure_matrix(entries)
    assert len(m["rows"]) == 3
    assert m["counts"]["system_card"] == {
        "disclosed": 1, "not_disclosed": 1, "not_researched": 1}
    assert [r["cells"]["system_card"] for r in m["rows"]] == [
        "disclosed", "not_disclosed", "not_researched"]
    # state words only, no values or scores anywhere in a cell
    for r in m["rows"]:
        assert set(r["cells"].values()) <= {"disclosed", "not_disclosed",
                                            "not_researched"}
    assert m["artifact_status"]["system_card"]["researched"] == 2
    assert m["artifact_status"]["system_card"]["not_researched"] == 1


def test_matrix_artifact_status_carries_pending_review():
    # Zero links on record plus researched-but-unapproved rows is the
    # registrar's pending state; the site renders it as 'under review',
    # never as a zero (DESIGN rule 2).
    entries = [_entry("openai--a1", "2024-01-01")]
    m = derive_views.build_disclosure_matrix(entries, {"system_card": 5})
    assert m["artifact_status"]["system_card"] == {
        "links_on_record": 0, "researched": 1, "not_researched": 0,
        "pending_review": 5}
    assert m["artifact_status"]["paper"] == {
        "links_on_record": 0, "researched": 1, "not_researched": 0,
        "pending_review": 0}


def test_share_divides_by_researched_releases_only():
    """One link, one researched absence, two never researched: the share is
    1 of 2, not 1 of 4. The registrar cannot count a lab's silence it has
    not looked for. Found on the 2026-09-14 gauntlet: 733 never-researched
    cells were reading on the site as 'the lab did not disclose'."""
    entries = [
        _entry("openai--a1", "2024-01-01",
               system_card="https://example.com/card.pdf"),
        _entry("openai--a2", "2024-02-01"),
        _entry("openai--a3", "2024-03-01", system_card="NOT_RESEARCHED"),
        _entry("openai--a4", "2024-04-01", system_card="NOT_RESEARCHED"),
    ]
    t = derive_views.build_tiles(entries, "2024-05-01")
    assert t["system_card_researched"] == 2
    assert t["share_with_system_card"] == 0.5
    # nothing researched at all: no share, rather than a false zero
    none = [_entry("openai--a5", "2024-01-01", system_card="NOT_RESEARCHED")]
    assert derive_views.build_tiles(none, "2024-05-01")["share_with_system_card"] is None


def test_pending_link_counts_reads_draft_tables(tmp_path):
    d = tmp_path / "content" / "disclosure_links"
    d.mkdir(parents=True)
    (d / "openai.json").write_text(json.dumps({"rows": [
        {"system_card": "https://example.com/card", "model_card": "NOT_DISCLOSED",
         "usage_policy": "https://example.com/aup", "paper": "NOT_DISCLOSED",
         "status": "DRAFT_FLAGGED"},
        {"system_card": "https://example.com/approved", "model_card": "NOT_DISCLOSED",
         "usage_policy": "NOT_DISCLOSED", "paper": "NOT_DISCLOSED",
         "status": "APPROVED"},  # approved rows are not pending
    ]}), encoding="utf-8")
    counts = derive_views.pending_link_counts(root=str(tmp_path))
    assert counts["system_card"] == 1
    assert counts["usage_policy"] == 1
    assert counts["model_card"] == 0
    # no content dir at all: zeros, never an error
    assert derive_views.pending_link_counts(root=str(tmp_path / "nowhere")) == {
        a: 0 for a in validate.DISCLOSURE_ARTIFACTS}


def test_tiles():
    entries = [
        _entry("openai--a1", "2026-01-01",
               system_card="https://example.com/card.pdf"),
        _entry("openai--a2", "2026-01-21"),
        _entry("openai--a3", "2026-02-10"),
    ]
    t = derive_views.build_tiles(entries, "2026-02-20",
                                 {"system_card": 7})
    assert t["releases_recorded"] == 3
    assert t["entries_recorded"] == 3
    assert t["days_since_last_release"] == 10
    # the tile the site renders is a date, which cannot freeze into a
    # misleading day count when updates stop
    assert t["last_release_date"] == "2026-02-10"
    assert t["median_gap_days_this_year"] == 20
    assert t["average_gap_days_this_year"] == 20
    assert t["share_with_system_card"] == round(1 / 3, 3)
    assert t["papers_on_record"] == 0
    assert t["system_card_links_pending"] == 7


# ------------------------------------------- integration + manifest guard

def test_build_views_against_real_dataset_and_guard(tmp_path):
    shutil.copytree("data/entries", tmp_path / "data" / "entries")
    # Fresh root: drop the real manifest's derived registrations, since only
    # the views file is rebuilt here (the guard rightly flags absent files).
    manifest = json.loads(open("data/manifest.json", encoding="utf-8").read())
    manifest.pop("derived", None)
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    views = derive_views.build_views(root=str(tmp_path), run_date="2026-07-16")

    # Counted from the dataset rather than pinned: a literal breaks on every
    # capture refresh (2026-08-24 moved this from 282 to 315) and teaches the
    # reader to bump the number instead of asking why it moved.
    expected_releases = sum(1 for e in store.read_entries(root=str(tmp_path))
                            if e["entry_type"] == "release")
    assert views["tiles"]["releases_recorded"] == expected_releases
    assert expected_releases > 280, "the real dataset should be substantial"
    assert views["trajectory"]["series"], "real data yields series"
    for s in views["trajectory"]["series"]:
        assert s["source_class"] in ("INDEPENDENT", "LAB_REPORTED")

    with gzip.open(tmp_path / "data" / "derived" / "views.json.gz") as f:
        on_disk = json.loads(f.read())
    assert on_disk["tiles"] == views["tiles"]

    # Registered in the manifest and guard-covered.
    manifest = json.loads((tmp_path / "data" / "manifest.json").read_text())
    assert "data/derived/views.json.gz" in manifest["derived"]
    assert store.check_manifest(root=str(tmp_path)) == []

    # Tamper: guard catches derived drift.
    (tmp_path / "data" / "derived" / "views.json.gz").write_bytes(b"junk")
    problems = store.check_manifest(root=str(tmp_path))
    assert any("derived hash drift" in p for p in problems)
