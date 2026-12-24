"""The site's copy rules, held in place.

A copy review removed framing phrases and sentences that restate a chart;
these tests fail if one comes back. They also hold the decisions that came
with it: the overview's fourth measure is the open-weights share (the
newest release is the feed's job), a revision is glossed where it first
appears, the two kinds of absence read "not disclosed (we checked)" and
"not yet checked", the explorer explains a missing change in one line, the
prehistory note is gone, and every required disclosure survives the cuts.
"""
import gzip
import json
import pathlib
import re

from pipeline import config, lint_voice, store

ROOT = pathlib.Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
PAGES = {p.name: p.read_text(encoding="utf-8") for p in sorted(SITE.glob("*.html"))}
JS = {p.name: p.read_text(encoding="utf-8") for p in sorted((SITE / "js").glob("*.js"))}

FRAMING = [
    "What the record shows, in", "in four findings", "The record, in two lines", "Here is what", "Here's what",
    "It turns out", "Other trackers list releases", "Three things here are different", "The reason it exists",
    "Before this record begins", "It tracks releases of AI models.",
]


def _visible_strings():
    for name, text in PAGES.items():
        for s in lint_voice.page_strings(text):
            yield name, s
    for name, text in JS.items():
        for s in lint_voice.js_strings(text):
            yield name, s


def test_no_framing_phrases_anywhere():
    hits = [f"{n}: {f!r} in {s[:70]!r}" for n, s in _visible_strings() for f in FRAMING if f.lower() in s.lower()]
    assert not hits, "\n".join(hits)


def test_prehistory_note_is_gone():
    assert "prehistory" not in PAGES["overview.html"]
    assert not (ROOT / "content" / "prehistory.md").exists()
    assert ".prehistory" not in (SITE / "css" / "site.css").read_text(encoding="utf-8")


def test_overview_measures_open_weights_not_the_newest_release():
    ov = JS["overview.js"]
    assert '"Newest release' not in ov and "Newest release" not in PAGES["overview.html"]
    assert 'e.availability_class === "open_weights"' in ov
    # the feed keeps every entry and names what a revision revises
    assert ">Newest entries</button>" in PAGES["overview.html"]
    assert """'">revision of ' + esc(pred.model_name)""" in ov


def test_a_revision_is_glossed_where_it_first_appears():
    gloss = "an update to a model already on record"
    assert "revision only (" + gloss + ")" in JS["overview.js"]
    assert '["revision", "Revision (' + gloss + ')"]' in JS["explorer.js"]
    assert "Revisions, updates to a model already on record," in PAGES["story.html"]
    assert 'REVISION_GLOSS = "Revision: ' + gloss + '."' in JS["app.js"]
    assert "revision of " in JS["app.js"]


def test_absence_reads_the_same_everywhere():
    app = JS["app.js"]
    assert 'not_disclosed: "not disclosed (we checked)"' in app
    assert 'not_researched: "not yet checked"' in app
    # one paragraph explains the difference, on the methodology page only
    explain = re.compile(r"a fact about the lab", re.I)
    for name, s in _visible_strings():
        if explain.search(s):
            assert name == "methodology.html", name
    assert explain.search(PAGES["methodology.html"])


def test_explorer_explains_a_missing_change_in_one_line():
    ex = JS["explorer.js"]
    assert "No change shown: the predecessor's score is from a different source or test version." in ex
    assert "Reason on record" not in ex and "No comparable measurement" not in ex


def test_required_disclosures_survive_the_cuts():
    m = PAGES["methodology.html"]
    for must in ('id="who-decides"', "Claude Haiku", "Walker Robinson approved", 'id="corrections"', 'id="limits"',
                 "https://epoch.ai/data/ai-models", "https://epoch.ai/benchmarks", "CC-BY 4.0",
                 "the record cannot support a comparison between countries"):
        assert must in m, must
    d = PAGES["data.html"]
    for must in ("https://creativecommons.org/licenses/by/4.0/", "https://epoch.ai/data/ai-models", "https://epoch.ai/benchmarks"):
        assert must in d, must
    a = PAGES["about.html"]
    assert "methodology.html#who-decides" in a and "issues/new" in a
    assert "issues/new" in PAGES["changes.html"]
    # stale references to the retired timeline cards are gone
    for name in ("methodology.html", "data.html"):
        assert "timeline" not in PAGES[name], name


def test_not_yet_checked_shows_only_where_the_view_holds_one():
    """With the disclosure research done (5 of 1,408 cells unchecked), the
    "not yet checked" legend item and counts appear only when the releases
    in view contain one; no page carries a paragraph explaining it."""
    assert 'var nr = marks.some(function (m) { return m.t === "d" && m.cell === "not_researched"; });' in JS["story.js"]
    assert "function discLegend(list)" in JS["overview.js"] and 'concat(nr ? ["not_researched"] : [])' in JS["overview.js"]
    # the label renders only when a cell is unchecked; narrow cells use a
    # short form instead of clipping the long one
    assert "(c.not_researched ? '<span class=\"wf-long\">' + c.not_researched + ' not yet checked</span>" in JS["overview.js"]
    assert ' unchecked</span>" : "")' in JS["overview.js"]
    assert '["disclosed", "not_disclosed"].concat(rows.some(' in JS["explorer.js"]
    assert '(sc.not_researched ? "<li>"' in JS["doc.js"]
    for name, s in _visible_strings():
        assert "so it can move as we check more" not in s, name


def test_the_lean_caveat_needs_a_material_lean():
    """The caveat that checked releases lean toward the newest ones is said
    only when a material part of the year is unchecked; the merged record
    no longer supports it, so the story does not say it. The overview's
    disclosure finding, which carried the same caveat, is cut, so the
    overview carries no copy of it at all."""
    src = (ROOT / "pipeline" / "build_story.py").read_text(encoding="utf-8")
    assert "material = len(res) < 0.9 * len(ys) and k / len(res) - m / len(ys) >= 0.1" in src
    assert "a period holding" not in JS["overview.js"] and "skewSentence" not in JS["overview.js"]
    assert "a period holding" not in PAGES["story.html"]


def test_overview_keeps_only_the_finding_no_panel_draws():
    ov = JS["overview.js"]
    assert ov.count("t: shorter.length === 2") == 1
    assert "(the median of a lab's first third of gaps on record, and of its last third)" in ov
    for cut in ("The highest independent GPQA Diamond score ", "checked releases come with a paper",
                "The lab's score is above Epoch's in ", '"Select " + y'):
        assert cut not in ov, cut
    # the panel's title is the finding's own sentence, set from the record by overview.js
    assert 'data-view="waits">The wait between releases shortened at OpenAI and Anthropic</button>' in PAGES["overview.html"]
    assert '$("#h-waits").textContent = waits().t;' in ov


def test_refusals_appear_only_in_the_explorer_inspector():
    """A refused comparison is shown in one place only, the explorer
    inspector's one line; every other page and script carries none, and the
    overview panel, its styles and the grid chip are removed."""
    hits = []
    for name, text in {**PAGES, **JS}.items():
        for line in text.splitlines():
            if "refus" in line.lower() or "REFUSED_COMPARISON" in line:
                hits.append((name, line.strip()[:120]))
    assert len(hits) == 1 and hits[0][0] == "explorer.js" and "ib-refused" in hits[0][1], hits
    assert 'id="p-refused"' not in PAGES["overview.html"] and "renderRefused" not in JS["overview.js"]
    css = (SITE / "css" / "site.css").read_text(encoding="utf-8")
    assert ".refusals" not in css and ".rf-big" not in css and ".rf {" not in css


def test_the_story_close_carries_no_filler():
    """The two live boxes added only to satisfy an inspector rule are gone:
    the story's charts are its pictures."""
    story = PAGES["story.html"]
    assert "sclose-specs" not in story and 'id="sp-newest"' not in story and 'id="sp-record"' not in story
    assert "closeSpecimens" not in JS["story.js"]


def test_entry_summaries_use_current_registry_display_names():
    """config.REGISTRY display names must match what backfill-epoch summaries say.

    backfill.build_summary names the lab from config.REGISTRY[org]["display"].
    If the display name is changed without regenerating the record, the
    committed summaries use the old name and the explorer inspector shows it.
    Only backfill-epoch entries are checked: nightly-pipeline and manual entries
    have hand-written summaries that may use shorter forms (e.g., "Google"
    instead of "Google DeepMind") and are not generated from the display name.
    This test fails on that drift so CI catches it without a full rebuild.
    """
    entries = store.read_entries(root=str(ROOT))
    mismatches = []
    for e in entries:
        if e.get("origin") != "backfill-epoch":
            continue
        org = e.get("org")
        summary = e.get("summary", "")
        if not org or not summary:
            continue
        display = config.REGISTRY.get(org, {}).get("display", "")
        if not display:
            continue
        if not summary.startswith(display + " ") and not summary.startswith(display + "'"):
            first_word_end = summary.find(" ")
            first_segment = summary[:first_word_end + 20] if first_word_end > 0 else summary[:40]
            mismatches.append(f"{e['id']}: summary starts {first_segment!r}, expected display {display!r}")
    assert not mismatches, "Entry summaries use stale display names:\n" + "\n".join(mismatches[:10])


HELPER_CAPTIONS = [
    "Drag across the grid to filter every panel.", "Select a lab to filter the overview.",
    "Computed from the record at each load.", "A vertical line joins the lab's score",
    "The same release and benchmark, scored by the lab and by Epoch AI.", "Hover a row to find it in the grid.",
    "Escape or Clear filters returns to the whole record.", "Select a row for its sources.",
    "Each keeps its note, with the old value and the evidence, in the explorer.",
    "Each entry in the explorer links its copies with their dates.",
]


def test_helper_captions_stay_cut():
    """Let the layout do the explaining: captions that describe a panel or
    an obvious affordance are gone. Caveats that change how a number reads
    stay, as short as they can be."""
    hits = [f"{n}: {c!r}" for n, s in _visible_strings() for c in HELPER_CAPTIONS if c in s]
    assert not hits, "\n".join(hits)
    ov = PAGES["overview.html"]
    assert '<p class="pmeta">Shares: checked releases only.</p>' in ov
    assert "both scores, one release" in JS["overview.js"]


def test_overview_opens_on_one_chart_with_the_others_closed_in_a_list():
    ov = PAGES["overview.html"]
    lead = ov.index('id="heat"')
    views = re.findall(r'aria-expanded="(\w+)" aria-controls="(b-\w+)" data-view="(\w+)"', ov)
    assert [v for _, _, v in views] == ["newest", "labs", "waits", "scores", "pairs", "disclosure", "access"]
    for state, body, v in views:
        assert state == "false" and body == "b-" + v
        assert re.search(rf'id="{body}"[^>]* hidden>', ov), body
        assert ov.index(f'id="{body}"') > lead
    # the list in the page and the list the script reads from the address agree
    assert 'VIEWS = ["newest", "labs", "waits", "scores", "pairs", "disclosure", "access"]' in JS["overview.js"]


def test_no_page_prints_lab_or_ind_as_a_tag():
    for n, s in _visible_strings():
        assert not re.search(r"\b(LAB|IND)\b(?!_)", s), (n, s)


def test_long_lists_open_at_twenty():
    assert "var PAGE = 20, shown = PAGE;" in JS["explorer.js"]
    assert "var PAGE = 20;" in JS["doc.js"]
