"""Corrections table: idempotent, durable across a rebuild, never silent."""
import json

import pytest

from pipeline import apply_corrections as ac
from pipeline import store


def _table(tmp_path, rows):
    (tmp_path / "content").mkdir(exist_ok=True)
    (tmp_path / "content" / "entry_corrections.json").write_text(
        json.dumps({"rows": rows}), encoding="utf-8")


@pytest.fixture
def entry():
    return next(e for e in store.read_entries(root=".")
                if e["id"] == "google-deepmind--gemma-4-26b-a4b")


def test_applies_once_and_is_idempotent(tmp_path, entry):
    old = entry["license_note"]
    _table(tmp_path, [{"id": entry["id"], "evidence": [],
                       "license_note": {"from": old, "to": "New terms."},
                       "summary_add": "As of today, a fact.",
                       "correction_note": "It said otherwise."}])
    entries = [{**entry, "correction_note": "Earlier note."}]
    assert ac.apply_rows(entries, str(tmp_path))["applied"] == [entry["id"]]
    assert entries[0]["license_note"] == "New terms."
    assert entries[0]["correction_note"] == "Earlier note. It said otherwise."
    again = ac.apply_rows(entries, str(tmp_path))
    assert again == {"applied": [], "problems": []}


def test_a_moved_upstream_value_is_reported_and_left_alone(tmp_path, entry):
    _table(tmp_path, [{"id": entry["id"], "evidence": [],
                       "license_note": {"from": "gone", "to": "New"},
                       "summary_add": "Never added."}])
    entries = [dict(entry)]
    report = ac.apply_rows(entries, str(tmp_path))
    assert report["applied"] == [] and "license_note is now" in report["problems"][0]
    assert entries[0] == entry


def test_the_published_record_carries_every_row():
    entries = store.read_entries(root=".")
    assert ac.apply_rows(entries, ".") == {"applied": [], "problems": []}


def test_every_row_names_its_evidence_and_changes_of_class_are_explained():
    from pipeline.record_check import access_class
    for row in ac.load_rows("."):
        assert row["evidence"], row["id"]
        fix = row.get("license_note")
        if fix and access_class(fix["from"]) and access_class(fix["to"]) \
                and access_class(fix["from"]) != access_class(fix["to"]):
            assert "correction_note" in row, row["id"]


def test_sets_a_date_and_removes_a_variant(tmp_path, entry):
    row = {"id": entry["id"], "evidence": [],
           "set": {"date": {"from": entry["date"], "to": "2026-05-01"}},
           "remove_variants": ["Preview"]}
    _table(tmp_path, [row])
    entries = [{**entry, "variants": ["Preview", "Small"]}]
    assert ac.apply_rows(entries, str(tmp_path))["applied"] == [entry["id"]]
    assert entries[0]["date"] == "2026-05-01"
    assert entries[0]["variants"] == ["Small"]
    assert ac.apply_rows(entries, str(tmp_path)) == {"applied": [], "problems": []}


def test_a_moved_date_or_an_unlisted_field_is_reported(tmp_path, entry):
    for field in ("date", "org"):
        _table(tmp_path, [{"id": entry["id"], "evidence": [],
                           "set": {field: {"from": "gone", "to": "new"}}}])
        entries = [dict(entry)]
        assert ac.apply_rows(entries, str(tmp_path))["problems"]
        assert entries[0] == entry


def test_a_source_about_another_version_is_taken_off(tmp_path, entry):
    gone = {"kind": "lab_link", "url": "https://example.com/preview", "retrieval_date": "2026-08-24"}
    row = {"id": entry["id"], "evidence": [], "remove_sources": [gone["url"]]}
    _table(tmp_path, [row])
    entries = [{**entry, "sources": entry["sources"] + [gone]}]
    assert ac.apply_rows(entries, str(tmp_path))["applied"] == [entry["id"]]
    assert entries[0]["sources"] == entry["sources"]
    assert ac.apply_rows(entries, str(tmp_path)) == {"applied": [], "problems": []}
