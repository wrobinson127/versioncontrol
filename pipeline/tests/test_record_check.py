"""Weekly full comparison: names differences, writes only to the queue."""
import json
import os

import pytest

from pipeline import pending, promote
from pipeline import record_check as rc


def _e(eid="openai--gpt-x", name="GPT-X", note="API access.",
       access="public_api", **kw):
    e = {"id": eid, "org": eid.split("--")[0], "model_name": name,
         "date": "2026-04-17", "entry_type": "release",
         "availability_class": access, "license_note": note,
         "disclosure_links": {"model_card": "NOT_RESEARCHED"},
         "sources": [{"kind": "epoch_csv", "url": "https://epoch.ai/x"}]}
    e.update(kw)
    return e


def test_missing_model_is_found_whatever_its_age():
    gap = _e("alibaba-qwen--qwen-3.6-35b-a3b", "Qwen 3.6 35B-A3B")
    rec = [_e("alibaba-qwen--qwen3.6-27b", "Qwen3.6 27B")]
    items = rc.missing_models([gap], rec, set())
    assert [i["id"] for i in items] == ["check--alibaba-qwen--qwen-3.6-35b-a3b"]
    assert rc.missing_models([gap], rec, {gap["id"]}) == []
    as_variant = [_e("alibaba-qwen--qwen3.6", "Qwen3.6",
                     variants=["Qwen 3.6 35B-A3B"])]
    assert rc.missing_models([gap], as_variant, set()) == []


def test_a_differently_spelled_name_is_not_missing():
    gap = _e("alibaba-qwen--qwen-3.6-35b-a3b", "Qwen 3.6 35B-A3B")
    rec = [_e("alibaba-qwen--qwen3.6-35b-a3b", "Qwen3.6-35B-A3B")]
    assert rc.missing_models([gap], rec, set()) == []


def test_a_standard_license_filed_under_other(monkeypatch):
    def card(name):
        body = {"tags": ["license:other"], "cardData": {"license_name": name}}
        monkeypatch.setattr(rc.common, "fetch",
                            lambda url: (200, json.dumps(body).encode()))
        return rc.fetch_license_tag("a/b")
    assert card("apache-2.0") == "apache-2.0"
    assert card("modified-mit") == "other"
    assert card(None) == "other"


def test_access_difference_and_a_settled_one():
    ours = _e(note="Open weights (non-commercial). X.", access="open_weights")
    theirs = _e(note="Open weights (restricted use). X.", access="open_weights")
    items = rc.access_differences([theirs], [ours])
    assert [i["id"] for i in items] == [
        "check--openai--gpt-x--epoch-open-weights-restricted-use"]
    settled = {ours["id"]: "Open weights (restricted use)"}
    assert rc.access_differences([theirs], [ours], settled) == []
    assert rc.access_differences([ours], [ours]) == []


def test_hand_written_note_falls_back_to_the_availability_class():
    ours = _e(note=None, access="public_service")
    assert len(rc.access_differences([_e()], [ours])) == 1
    assert rc.access_differences([_e()], [_e(note=None)]) == []


@pytest.mark.parametrize("tag,cls,fits", [
    ("apache-2.0", "unrestricted", True), ("apache-2.0", "restricted use", False),
    ("cc-by-nc-4.0", "restricted use", False), ("cc-by-nc-4.0", "non-commercial", True),
    ("other", "unrestricted", False), ("gemma", "restricted use", True),
    ("other", "non-commercial", True), (None, "unrestricted", True)])
def test_tag_fits(tag, cls, fits):
    assert rc.tag_fits(tag, f"Open weights ({cls}). Terms.") is fits


def test_license_tags_read_the_cited_repo_and_report_failures():
    def weights(eid, repo):
        return _e(eid, note="Open weights (restricted use).",
                  access="open_weights", disclosure_links={
                      "model_card": f"https://huggingface.co/{repo}"})
    rec = [weights("openai--a", "openai/a"), weights("openai--b", "openai/b"),
           weights("openai--c", "papers/2401.1")]

    def fetch(repo):
        if repo == "openai/b":
            raise RuntimeError("HTTP 401")
        return "mit"
    items, unread = rc.license_tag_differences(rec, fetch)
    assert [i["id"] for i in items] == ["check--openai--a--hf-mit"]
    assert unread == ["openai--b: openai/b: HTTP 401"]


def test_queue_sync(tmp_path):
    root = str(tmp_path)
    one = rc._item("check--openai--a--hf-mit", "openai", "A", "why")
    two = rc._item("check--openai--b--hf-mit", "openai", "B", "why")
    assert rc.sync_queue([one, two], "2026-12-27", root)["new"] == [
        one["id"], two["id"]]
    # Unchanged: nothing rewritten. Gone: cleared. Unread: kept.
    assert rc.sync_queue([one, two], "2027-01-03", root) == {
        "new": [], "cleared": []}
    assert rc.sync_queue([one], "2027-01-03", root, {"openai--b"})["cleared"] == []
    assert rc.sync_queue([one], "2027-01-03", root)["cleared"] == [two["id"]]
    # Rejected: stays out.
    pending.reject(one["id"], "Checked; the record is right.", "2027-01-04", root)
    assert rc.sync_queue([one], "2027-01-10", root)["new"] == []


def test_a_check_cannot_be_promoted(tmp_path):
    item = rc._item("check--openai--a", "openai", "A", "why")
    with pytest.raises(promote.PromotionError):
        promote.candidate_to_entry(item, [])


def test_other_queue_files_are_untouched(tmp_path):
    d = tmp_path / "data" / "pending"
    d.mkdir(parents=True)
    (d / "openai--gpt-y.json").write_text("{}", encoding="utf-8")
    rc.sync_queue([], "2026-12-27", str(tmp_path))
    assert os.listdir(d) == ["openai--gpt-y.json"]


def test_rebuild_keeps_one_entry_when_epoch_spells_the_name_differently():
    from pipeline import backfill
    epoch = {"id": "alibaba-qwen--qwen-3.6-35b-a3b", "org": "alibaba-qwen",
             "model_name": "Qwen 3.6 35B-A3B", "date": "2026-04-14"}
    entries = [epoch]
    backfill.carry_manual_entries(entries, root=".")
    ids = [e["id"] for e in entries if "35b-a3b" in e["id"] and "3.6" in e["id"]]
    assert ids == ["alibaba-qwen--qwen3.6-35b-a3b"]


def test_a_removed_model_is_listed_and_not_counted():
    from pipeline import store
    with open("data/derived/site_meta.json", encoding="utf-8") as f:
        meta = json.load(f)
    removed = {x["id"] for x in meta["removed"]}
    assert "openai--gpt-5.6-cyber" in removed
    assert not removed & {e["id"] for e in store.read_entries(root=".")}
