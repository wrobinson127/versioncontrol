"""The home page counts its figures from the record when it loads.

The release count, the labs' counts and the findings are filled by
site/js/home.js from the published files, so the page itself carries no
typed-in count that could drift from the data.
"""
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
    for id_ in ("t-card", "t-pair"):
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
    assert '"of " + sc.researched + " checked releases came with a system card' in JS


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
