"""An entry's summary must agree with the scores the entry shows."""
import pathlib

import pytest

from pipeline import store, validate

ROOT = str(pathlib.Path(__file__).resolve().parents[2])

NO_IND = "No independent benchmark score is on record for this release."
NO_PAIR = "No benchmark score in the pinned pair is on record for this release."
NO_ANY = "No benchmark score is on record for this release."
BY_EPOCH = "Its benchmark scores are independent measurements by Epoch AI."

# These summaries call every score on the entry an Epoch measurement, and
# each entry also shows a lab-reported score. The wording awaits a ruling;
# the list may shrink, never grow.
MIXED_SOURCES = {
    "anthropic--claude-fable-5", "anthropic--claude-sonnet-5",
    "deepseek--deepseek-v4-pro", "google-deepmind--gemini-3.1-flash-lite",
    "openai--gpt-5.4", "openai--gpt-5.5", "zai--glm-5.2",
}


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
])
def test_rule(summary, classes, ok):
    assert (validate.check_summary_scores(_entry(summary, *classes)) == []) is ok


def test_the_record_agrees_with_itself():
    bad = [f"{e['id']}: {m}" for e in store.read_entries(root=ROOT)
           for m in validate.check_summary_scores(e)]
    assert bad == []


def test_no_new_summary_credits_epoch_with_a_lab_score():
    found = {e["id"] for e in store.read_entries(root=ROOT)
             if BY_EPOCH in e["summary"]
             and any(n["provenance"]["source_class"] == "LAB_REPORTED"
                     for n in e["benchmarks"])}
    assert found <= MIXED_SOURCES
