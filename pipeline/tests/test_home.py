"""The home page counts its figures from the record when it loads.

The release count, the labs' counts and the findings are filled by
site/js/home.js from the published files, so the page itself carries no
typed-in count that could drift from the data.
"""
import gzip
import json
import pathlib
import re

SITE = pathlib.Path(__file__).resolve().parents[2] / "site"
HTML = (SITE / "index.html").read_text(encoding="utf-8")
JS = (SITE / "js" / "home.js").read_text(encoding="utf-8")


def _el(id_):
    m = re.search(r'<(\w+)[^>]*id="' + id_ + r'"[^>]*>(.*?)</\1>', HTML, re.S)
    assert m, id_
    return m.group(2)


def test_home_loads_its_script():
    assert '<script src="js/home.js"></script>' in HTML


def test_no_count_is_typed_into_the_page():
    for id_ in ("hm-n", "hm-labs", "hm-first", "hm-day"):
        assert not re.search(r"\d", re.sub(r"<[^>]+>", "", _el(id_))), id_
    for id_ in ("t-card", "t-either", "t-pair"):
        assert not re.search(r"\d", re.sub(r"<[^>]+>", "", _el(id_))), id_


def test_the_findings_are_counted_from_the_record():
    assert "CR.load()" in JS
    assert 'CR.discCounts(rel, "system_card")' in JS  # shares divide by checked releases
    assert "CR.pairs(D)" in JS
    assert "D.views.tiles.releases_recorded" in JS


def test_the_score_line_says_only_that_the_sample_is_too_small():
    """How many times a lab's own score was higher reads as "labs inflate
    scores", which the story declines to claim. The home page gives the
    warning without that number, with the count of pairs read from the record."""
    assert "too few to say whether labs overstate" in JS and "too few to say whether labs overstate" in HTML
    assert "CR.pairs(D).length" in JS
    assert "score beat the independent" not in JS and "score beat the independent" not in HTML


def test_a_share_shows_how_many_were_checked():
    assert '"of " + sc.researched + " checked releases came with a document called a system card' in JS


def _recount():
    """Counted from the entry files, apart from the code that fills the pages:
    (with a system card, checked), (with either card, checked for both), last update."""
    root = SITE.parent
    entries = []
    for f in sorted((root / "data" / "entries").glob("*.json.gz")):
        x = json.loads(gzip.decompress(f.read_bytes()))
        entries += x if isinstance(x, list) else x["entries"]
    cells = [(e["disclosure_links"]["system_card"], e["disclosure_links"]["model_card"])
             for e in entries if e["entry_type"] == "release" and not e["retracted"]]
    sc = [s for s, _ in cells if s != "NOT_RESEARCHED"]
    both = [c for c in cells if "NOT_RESEARCHED" not in c]
    return ((sum(s != "NOT_DISCLOSED" for s in sc), len(sc)),
            (sum(set(c) != {"NOT_DISCLOSED"} for c in both), len(both)))


def test_the_system_card_share_stands_beside_the_share_with_either_card():
    """24% alone reads as "the rest have no safety information". The line says
    what was counted, shows the share with either document, and says that
    nobody graded them, on the home page, the story and the README."""
    (sk, sn), (ek, en) = _recount()
    system = f"{round(100 * sk / sn)}% of {sn} checked releases came with a document called a system card"
    either = f"Of {en} releases checked for both documents, {round(100 * ek / en)}% came with a system card or a model card."
    graded = "For this record, nobody graded what these documents say."
    story = (SITE / "story.html").read_text(encoding="utf-8")
    assert system in story and either in story and graded in story
    for page in (HTML, JS):
        assert "a system card or a model card. " + graded in page
        assert "safety report" not in page
    readme = (SITE.parent / "README.md").read_text(encoding="utf-8")
    assert "a system card or a model card. " + graded in readme and "safety report" not in readme
    if "holds 392 releases" in readme and sn == 353:  # the README names its date; its figures hold for that record
        assert (sk, sn, ek, en) == (85, 353, 276, 345)
        assert either in readme and "Of 353 releases that were checked, 24% came with a document called a system card." in readme


def test_the_story_says_when_the_labs_were_chosen():
    story = (SITE / "story.html").read_text(encoding="utf-8")
    line = "labs were chosen in July 2026 and the same list is applied back to 2022, so part of the rise reflects that choice."
    assert story.count(line) == 2  # the first step and the text version


def test_the_home_line_claims_no_more_than_the_scope():
    """Image, video, speech and preview models are out of scope, and entries
    wait for review, so the page cannot say "every new AI model". The title's
    pace is true only of twelve labs over the last 365 days, so the line under
    it says that, at every size."""
    assert "Every new AI model" not in HTML
    assert "The pace at twelve major labs over the past year." in HTML
    css = (SITE / "css" / "site.css").read_text(encoding="utf-8")
    assert not re.search(r"\.hm-what \{ display: none", css)
    assert "Pace on the home page" in (SITE / "methodology.html").read_text(encoding="utf-8")
