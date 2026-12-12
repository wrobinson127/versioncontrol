"""refresh_scores: replaces INDEPENDENT numbers only, through backfill's own
matching, and leaves every other field and every lab-reported number alone."""
import copy

from pipeline import refresh_scores
from pipeline.tests.test_backfill import _hub_row, _mini_entries


def _lab(value):
    return {"benchmark": "gpqa-diamond", "value": value,
            "provenance": {"source_class": "LAB_REPORTED", "source_url": "https://x"}}


def test_scores_refresh_touches_only_independent_numbers():
    entries = _mini_entries()
    entries[0]["benchmarks"] = [
        {"benchmark": "gpqa-diamond", "value": 40.0, "configuration": "gpt-4o",
         "provenance": {"source_class": "INDEPENDENT", "source_url": "u"}},
        _lab(53.6)]
    before = copy.deepcopy(entries)
    changes = refresh_scores.refresh(entries, [_hub_row("gpt-4o", 48.0)], {})
    for a, b in zip(before, entries):
        assert {k: v for k, v in a.items() if k != "benchmarks"} == \
               {k: v for k, v in b.items() if k != "benchmarks"}
    assert [n["value"] for n in entries[0]["benchmarks"]] == [48.0, 53.6]
    assert entries[1]["benchmarks"] == []
    assert changes == [{"id": "openai--gpt-4o", "benchmark": "gpqa-diamond",
                        "kind": "changed", "old": 40.0,
                        "old_configuration": "gpt-4o", "value": 48.0,
                        "configuration": "gpt-4o"}]


def test_scores_refresh_never_adds_entries():
    entries = _mini_entries()
    refresh_scores.refresh(entries, [_hub_row("gpt-9", 99.0)], {})
    assert len(entries) == 2 and all(e["benchmarks"] == [] for e in entries)
