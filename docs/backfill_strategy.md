# Backfill strategy: reach and refusals

How the launch timeline was built, what it includes, and what it deliberately refuses to include. Run date: 2026-07-16 (UTC). The counts below describe the backfill as it ran on that date. The record has grown since through the nightly pipeline; the live figures are on the site. The backfill is deterministic and idempotent: re-running it against the same captured inputs produces byte-identical aggregates.

## Sources

- **Epoch AI, "Data on AI Models"** (CC-BY, attribution in `DATA_LICENSE.md`): the spine of the backfill. Captured 2026-07-16: 3,555 rows.
- **Epoch AI, "Capabilities & benchmarking"** (CC-BY; earlier called the AI Benchmarking Hub): the only source of benchmark numbers in the backfill, all carrying `INDEPENDENT` provenance. Captured 2026-07-16.
- No language model was used anywhere in the backfill entries. Summaries are fixed templates that pass the same voice lint as everything else. The disclosure-link research described below was drafted with AI tools, every URL was fetched, and Walker Robinson approved the rows.

## Inclusion (the scope test, applied in order)

| Step | Rule | Rows refused |
|---|---|---|
| 1 | Primary organization is one of the twelve registry orgs | 2,605 |
| 2 | Publication date on or after 2022-11-30 | 342 |
| 3 | Publicly usable: accessibility maps to open weights, public API, or public service ("Unreleased" and blank refused) | 118 |
| 4 | Language or multimodal domain | 84 |

406 rows survived, clustering into **292 entries: 278 releases and 14 revisions.** Sibling rows (size ladders, same-day same-announcement releases) cluster into one entry; the flagship is the largest-parameter row and siblings are recorded as variants. Epoch's parenthetical snapshot naming ("GPT-4o (Mar 2025)") maps to the `revision` entry type. Duplicate listings of one release (an announcement-dated row and a paper-dated row within 30 days, observed with GLM-5) merge, keeping the earliest date and every link.

Per-year entry counts: 2022: 1, 2023: 45, 2024: 98, 2025: 118, 2026: 30.

## Benchmark numbers: what attached and what was refused

The pinned pair only: GPQA Diamond and SWE-Bench Verified. The Benchmarking Hub carried 205 evaluation runs for registry-org models. 101 numbers attached to 80 entries (78 GPQA Diamond, 23 SWE-Bench Verified); every one carries `INDEPENDENT` provenance, the hub URL, the exact benchmark version, the retrieval date, and the verbatim hub model string as its configuration.

The join refuses a match whenever it is unsure:

- **Revision-aware routing.** A date-stamped evaluation (`gpt-4o-2024-11-20`, `DeepSeek-V3-0324`) attaches to the entry whose date falls within 45 days of the stamp, which routes snapshot evaluations to the matching revision entry, never to the original release. A stamp matching no entry within the window attaches nowhere.
- **Variants never inherit.** A `gpt-5-mini` score cannot land on the GPT-5 entry; tier and mode tokens (mini, nano, flash, thinking, turbo, exp) are never stripped during matching because they name different models.
- **Unmatched hub runs are dropped, not forced.** Runs whose model string could not be matched to an entry with confidence were left out. Missing numbers display as absent; no number was ever approximated into place.
- **Chat and instruct variants count as the release's serving form.** A hub run of `Llama-2-70b-chat-hf` attaches to the Llama 2-70B entry; the verbatim hub string is preserved as the number's configuration so the display states exactly what was evaluated. This is the least conservative rule in the join and the one most likely to change.
- **Competing runs resolve deterministically.** When the hub lists several runs for one model and benchmark, the plainest model string wins; among identical strings, the most recent run wins. An undated hub string attaches to the earliest matching release entry, which can predate the exact snapshot the hub evaluated; the configuration string preserves what was run.

**No LAB_REPORTED numbers exist in the backfill.** Lab-reported numbers require parsing the lab's own announcement, which the backfill does not do; they enter the record through the nightly extraction path going forward. Era sparsity is visible by design: a 2023 release with no independent measurement shows no number, because none with completable provenance exists.

## Disclosure links

Backfilled entries carry a paper link where Epoch's data recorded an arXiv link for the release; every other artifact (system card, model card, usage policy) is `NOT_DISCLOSED` in the entry pending review of the curated tables. The per-lab draft tables in `content/disclosure_links/` (278 rows across 12 labs) hold the drafted content pass: 126 major releases researched against the labs' own sites, 335 artifact URLs each fetched live and verified on 2026-07-16, 206 artifact cells recorded as `NOT_DISCLOSED` with a stated justification, and the remainder left blank and marked not researched. At the time of the backfill every row was `DRAFT_FLAGGED`: nothing publishes from these tables until a row is approved. Rows have since been reviewed and approved onto the record through the content pass.

Findings from the research pass that affect how to read the cells: OpenAI publishes system cards but no standalone model cards; Anthropic's system-cards hub lists nothing earlier than Claude 2; Google publishes model cards and technical reports but nothing in system-card format; Meta publishes model cards in its GitHub repos and blocks scripted fetches of ai.meta.com; xAI's safety index omits at least one card it actually published; Amazon has withdrawn its Titan service cards (the URLs now 404), so those cells are blank rather than asserted absent.

## Known limits

- **ChatGPT is recorded by hand.** Epoch's dataset carries no ChatGPT row (its nearest neighbour is a blank-organization GPT-3.5 row, refused by the registry filter), so the backfill alone would have opened the record on ChatGPT's release date without ChatGPT in it. The entry was therefore sourced by hand and carries `origin: manual`, which also keeps it through rebuilds that replace the captured record wholesale.
- **Upstream errors are corrected in the open, never silently.** Epoch dates OpenAI's Operator 2023-01-23; the product shipped 2025-01-23 (Epoch's own Computer-Using Agent row carries the correct date). The backfill applies a documented correction map (`UPSTREAM_CORRECTIONS` in `pipeline/backfill.py`); the corrected entry states the original value and the evidence in a rendered correction note. The row should also be reported to Epoch.

- **Predecessor chains are heuristic** (same organization, same coarse model family, nearest earlier entry; 105 of 292 entries are chained). A wrong chain can suppress or misdirect a delta chip but can never fabricate a comparison: delta computation independently requires identical benchmark, version, and provenance class, and refuses everything else.
- **Meta's announcement surfaces block scripted fetches** (HTTP 400, verified 2026-07-16), so Meta entries lean entirely on Epoch data.
- Epoch's `Link` field is empty on some recent rows; affected entries carry the Epoch dataset as their only source until the nightly pipeline or the content pass adds the lab's own link.

## Refreshing the scores

Independent scores refresh without rebuilding the record. Download `benchmark_data.zip` from Epoch's own page (https://epoch.ai/benchmarks/use-this-data) into a new empty folder outside the repo, then run, with `DATE` the download date:

```
python -m pipeline.refresh_scores --hub-zip DIR/benchmark_data.zip --retrieval-date DATE --report DIR/scores_report.json && python -m pipeline.build_story
```

It replaces each existing entry's `INDEPENDENT` numbers using the backfill's own matching. Where Epoch has several runs for one entry and benchmark, the run whose effort matches the lab's own stated setting wins, then the run already published, then for a score new to the site the highest-effort run, then the plainest run id; a pre-release run is used only when no released-model run exists (`_choose_run` in `pipeline/backfill.py`). It keeps lab-reported numbers and every other field, adds no entries, and rebuilds the derived views. The report lists every new, changed and dropped score; read it before committing. A full re-run of `backfill` against a new models CSV is a different job: it replaces nightly and manual entries that share an Epoch id, and needs its own ruling.
