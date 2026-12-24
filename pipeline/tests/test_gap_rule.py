"""One gap rule on every page.

A pooled gap counts only between two releases in the same calendar year.
The story prints its per-year median from pipeline/build_story.py, and the
views file carries the current year's. These tests work the median out again
from the published entries and fail if either figure differs.
"""
import gzip
import json
import pathlib
import re
from datetime import date
from statistics import median

ROOT = pathlib.Path(__file__).resolve().parents[2]
STORY = (ROOT / "site" / "story.html").read_text(encoding="utf-8")


def _releases():
    manifest = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
    out = []
    for f in manifest["files"]:
        if not f.startswith("data/entries/"):
            continue
        for e in json.loads(gzip.decompress((ROOT / f).read_bytes())):
            if e["entry_type"] == "release":
                out.append(e["date"])
    return sorted(out)


def _medians(years):
    out = {}
    for y in years:
        days = [date.fromisoformat(d).toordinal() for d in _releases() if d[:4] == y]
        out[y] = median([b - a for a, b in zip(days, days[1:])])
    return out


def _story_medians():
    """Year -> the median printed in the story's text version."""
    found = {}
    for y, body in re.findall(r"<h3>(\d{4}): [^<]*</h3><p>(.*?)</p>", STORY):
        m = re.search(r"Median time between one release and the next: ([\d.]+) days?", body)
        if m:
            found[y] = float(m.group(1))
    return found


def test_story_and_record_agree_on_2023_and_2026():
    story = _story_medians()
    record = _medians(["2023", "2026"])
    for y in ("2023", "2026"):
        assert y in story, f"the story's text version gives no median for {y}"
        assert record[y] == story[y], f"{y}: record {record[y]}, story {story[y]}"


def test_story_and_record_agree_on_every_year():
    story = _story_medians()
    record = _medians(sorted(story))
    assert {y: record[y] for y in story} == story


def test_current_year_matches_the_derived_tile():
    views = json.loads(gzip.decompress((ROOT / "data" / "derived" / "views.json.gz").read_bytes()))
    year = json.loads((ROOT / "data" / "derived" / "site_meta.json").read_text(encoding="utf-8"))["last_successful_update"][:4]
    assert _medians([year])[year] == views["tiles"]["median_gap_days_this_year"]
