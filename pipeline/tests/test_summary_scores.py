"""An entry's summary must agree with the scores the entry shows."""
import os
import pathlib
import shutil

import pytest

from pipeline import apply_lab_numbers, backfill, store, validate

ROOT = str(pathlib.Path(__file__).resolve().parents[2])

NO_IND = "No independent benchmark score is on record for this release."
NO_PAIR = "No benchmark score in the pinned pair is on record for this release."
NO_ANY = "No benchmark score is on record for this release."
BY_EPOCH = backfill.EPOCH_ONLY_SENTENCE
IND_BY_EPOCH = backfill.EPOCH_AND_LAB_SENTENCE


def _entry(summary, *classes):
    return {"id": "x", "summary": summary,
            "benchmarks": [{"provenance": {"source_class": c}} for c in classes]}


@pytest.mark.parametrize("summary,classes,ok", [
    (NO_IND, (), True),
    (NO_IND, ("LAB_REPORTED",), True),
    (NO_IND, ("INDEPENDENT",), False),
    (NO_PAIR, (), True),
    (NO_PAIR, ("INDEPENDENT",), False),
    (NO_ANY, ("LAB_REPORTED",), False),
    (BY_EPOCH, ("INDEPENDENT",), True),
    (BY_EPOCH, ("LAB_REPORTED",), False),
    (BY_EPOCH, (), False),
    (BY_EPOCH, ("INDEPENDENT", "LAB_REPORTED"), False),
    (IND_BY_EPOCH, ("INDEPENDENT", "LAB_REPORTED"), True),
    (IND_BY_EPOCH, ("LAB_REPORTED",), False),
])
def test_rule(summary, classes, ok):
    assert (validate.check_summary_scores(_entry(summary, *classes)) == []) is ok


def test_the_record_agrees_with_itself():
    bad = [f"{e['id']}: {m}" for e in store.read_entries(root=ROOT)
           for m in validate.check_summary_scores(e)]
    assert bad == []


def test_adding_a_lab_score_rewords_the_epoch_sentence(tmp_path):
    """A record rebuild writes the Epoch-only sentence, then this step adds
    the lab scores; the rebuilt summary must not credit those to Epoch."""
    entries = store.read_entries(root=ROOT)
    e = next(x for x in entries if x["id"] == "openai--gpt-5.5")
    e["benchmarks"] = [n for n in e["benchmarks"]
                       if n["provenance"]["source_class"] == "INDEPENDENT"]
    e["summary"] = backfill.build_summary(
        "OpenAI", "GPT-5.5", "release", "public_api", "API access", True)
    assert BY_EPOCH in e["summary"]
    store.write_entries(entries, root=str(tmp_path))
    shutil.copytree(os.path.join(ROOT, "content"), tmp_path / "content")
    report = apply_lab_numbers.apply(root=str(tmp_path), run_date="2026-12-22")
    assert "openai--gpt-5.5: gpqa-diamond" in report["applied"]
    after = {x["id"]: x for x in store.read_entries(root=str(tmp_path))}
    assert BY_EPOCH not in after[e["id"]]["summary"]
    assert IND_BY_EPOCH in after[e["id"]]["summary"]
    assert validate.check_summary_scores(after[e["id"]]) == []
