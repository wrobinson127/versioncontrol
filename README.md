# Version Control

Version Control is a public record of AI model releases from twelve labs since ChatGPT, and it shows a new model about every three days over the past year.

Live: [versioncontrol.walker-robinson.com](https://versioncontrol.walker-robinson.com)

![The overview page: releases by lab and by week](docs/overview.png)

As of 24 December 2026, the record holds 392 releases. Of 353 releases that were checked, 24% came with a document called a system card. Of 345 releases checked for both documents, 80% came with a system card or a model card. For this record, nobody graded what these documents say.

Limits:
- The record covers twelve labs only.
- A lab's own score can be compared with an independent score only six times, which is too few to say whether labs overstate.
- A script generated the older entries from Epoch AI's data. A person approved their disclosure links, not the whole entries.

Walker Robinson specified and checked this project, and AI tools wrote the code.

## How it works

1. **Detection.** The nightly pipeline reads four sources: lab announcement feeds and news pages, organization-scoped Hugging Face listings, the OpenRouter catalog, and Epoch AI's models dataset (`pipeline/detectors/`). Signals about one model are grouped into one candidate, and anything already on record is dropped (`pipeline/correlate.py`).
2. **Drafting and research.** A small language model drafts each candidate's entry under a hard monthly spend cap (`pipeline/extract.py`, `pipeline/spend.py`). Code checks every draft: a benchmark number without full provenance is rejected (`pipeline/validate.py`), and a summary that fails the voice lint (`pipeline/lint_voice.py`) is dropped for a person to rewrite while the structured fields are kept. Disclosure links for the record built from Epoch AI's data were researched with AI tools; the evidence from the October 2026 research is in `docs/evidence/`.
3. **Human approval.** Candidates wait on a review branch. A person marks each one approved, `promote` turns approved candidates into entries, the workflow regenerates the story, and merging the branch is publication (`pipeline/pending.py`, `pipeline/promote.py`, `.github/workflows/promote.yml`). The entries built from Epoch AI's data did not go through this step: a script generated them (`pipeline/backfill.py`), and a person approved their disclosure links. Disclosure links publish only from approved rows in `content/disclosure_links/`.
4. **Static site.** The record is gzipped JSON, one file per year, with a checksummed manifest (`data/`). The pages in `site/` read those files directly; `pipeline/derive.py` precomputes the comparisons, and `pipeline/build_story.py` generates the story page from the data. GitHub Pages serves the site with the CSV files, sitemap and llms.txt built at deploy (`pipeline/site_files.py`).

## Honesty rules (enforced in code)

- Every benchmark score names its source (lab-reported or independent), URL, benchmark version and retrieval date, or it is not published.
- A missing document is recorded as "not disclosed" only after we checked the lab's pages; "not yet checked" is our own gap and never enters a percentage.
- A change against the previous model is shown only when both scores share the benchmark, its version and the kind of source; otherwise the entry says no change is shown, and why.

The full rules, the scope and the known limits are in `docs/METHODOLOGY.md`, which mirrors the site's methodology page. To report an error in the record, open an issue: https://github.com/wrobinson127/versioncontrol/issues/new

## Commands

```
python -m pytest -q                       # 416 tests
python -m pipeline.validate               # every entry against the schema and provenance rules
python -m pipeline.build_story --check    # fail if site/story.html has drifted from the data
python tools/check_pages.py .             # browser checks on every page (Playwright + Chromium)
python tools/check_explorer.py .          # browser checks on the explorer
```

CI runs the tests, the manifest-drift guard, `validate` and `build_story --check` on every push (`.github/workflows/ci.yml`).

## Licensing

- Code: MIT (`LICENSE`).
- Published dataset (the JSON and CSV files): CC-BY 4.0, with the required attribution for fields derived from Epoch AI (`DATA_LICENSE.md`).

Maintained by [Walker Robinson](https://walker-robinson.com).
