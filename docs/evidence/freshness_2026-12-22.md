# Verification notes: freshness check of 2026-12-22

Every page was opened on 2026-12-22. Row-by-row evidence links are in `content/entry_corrections.json`.

## Licenses

All 189 open-weights entries were compared with the license on their model card. Sixteen had the wrong class and are corrected with a public note. Three more had a wrong note under a right class. Eleven notes were cut short or repeated when Epoch's links were stripped on import; ten were tidied without a note, since the terms do not change, and Qwen3.5 397B-A17B's also said "Modified", so it has one.

- **Judgment call:** Kimi K2.5, K2.6 and K2.7 Code. Their modified MIT license only requires large products to display the model's name. Epoch calls Kimi K2 and K2 Thinking "restricted use" and these three "unrestricted" under the same terms. The record now uses "restricted use" for all five.
- **Left as they are:** Janus 1.3B and Janus-Pro-7B carry an `mit` tag, but their READMEs put the model under the DeepSeek Model License, so restricted use stands.
- **Could not be checked:** DeepSeek-Prover-V2-671B (its card points to a LICENSE-MODEL file that returns 404), AgentFounder-30B (its repository returns 401), OPT-IML 175B (its note says "unclear license").

## Released since the entry was written

- **Kimi K3.1 Pro**: card "Total Parameters: 2.8T", "Activated Parameters: 104B". The repository was created on 2 November and press reports date the opening to 4 or 5 November; no page of Moonshot's gives the day, so the entry says "As of December 22, 2026". GPQA Diamond 94.2 is a DRAFT_FLAGGED row in `content/lab_numbers/moonshot.json`.
- **GLM-5.3**: weights uploaded 27 and 28 August (repository commits). No Z.ai page gives the day.
- **GLM-5.4**: the documentation calls it through the Chat Completion API as `glm-5.4`, and the pricing page lists $1.4 and $4.4. Search results date the API to 2 December from a post on X, which was not opened.
- **Mistral Large 4**: the repository's first commit, "Initial release", is dated 2026-10-29. The 49 and 52 billion figures are both Mistral's. Card: "49 billion active parameters per token (52 billion including embeddings and output layers)".

These entries keep their availability at release.

## GPT-5.6 Cyber

OpenAI's model page: "GPT-5.6 Cyber is available to all Daybreak Red customers." OpenAI's announcement: "Daybreak Blue and Daybreak Red access are available for approved individuals and organizations conducting authorized work." The wording was corrected on 2026-12-22, and the entry was taken off the record on 2026-12-23 (see below).

## Releases missing from the record

All five were checked again on 2026-12-23 and added.

- **Qwen3.6-35B-A3B** (2026-04-17). Alibaba Cloud's blog and release log give 17 April; the repository was created on 15 April and Epoch has 14 April. The card's 73.4 is labelled "SWE-bench Verified", with settings; its 86.0 is labelled only "GPQA", so it is unpinned.
- **Leanstral** (2026-03-16). The announcement says 120B, the card 119B with 6.5B active. It is now the predecessor of Leanstral 1.5. Mistral's documentation lists it as retired on 30 June 2026.
- **Gemini Embedding 2** (2026-03-10, public preview; general availability 2026-04-22). In scope by the 2026-10-19 embedding ruling.
- **Qwen3.7-Text-Embedding** (2026-07-15). Same ruling. Alibaba's Chinese release log dates it 15 July (Beijing region); the English log dates it 31 July (international) and 8 December (global).
- **North Small Translate** (2026-09-10). Text in, text out, open weights, free API tier. Added under the 2026-12-23 ruling on translation models.

Kept out by a recorded rule:

- **Qwen3.6-Flash**: Alibaba's blog says Qwen3.6-35B-A3B is called through the API as `qwen3.6-flash`. Same weights served differently.
- **gpt-realtime-2**: speech-to-speech model; out by the 2026-10-19 voice ruling. gpt-realtime was already on the record; gpt-realtime-2.1-mini was approved on 2026-11-12.
- **GPT-6 Cyber**: open only to selected Daybreak Red customers.
- **GPT-Ada**: OpenAI grants access "to partners on specific use cases".

Need a ruling or a date first:

- **Gemini Decision 1** (2026-11-11): public API, reads text and returns probabilities, writes no text. No ruling covers decision models. Gemini Decision 2 in the queue raises the same question.
- **Qwen3.6-Max-Preview**: no rule excludes an open preview (Mistral Large 4 was one), but Alibaba's log says 14 April and its blog, posted 22 April, says the API is coming.
- **qwen3-rerank**: rerankers are on the record (Rerank 5, Qwen3 Reranker). Alibaba's log dates it 27 January 2026 and does not say whether it is new weights.

## Second check

A separate agent read every changed fact against its source on 23 December. It questioned three: the Qwen3.7-Text-Embedding date, corrected above; and the Mistral weights and GLM-5.3 upload dates, both of which the repositories' commit histories support.

## GPT-5.6 Cyber removed, and other entries with limited access (2026-12-23)

GPT-5.6 Cyber is in `content/scope_exclusions.json` with `removed_on`, which puts it in the Retractions list on the changes page. Its rows in `content/entry_corrections.json` and `content/disclosure_links/openai.json` were deleted with it; the disclosure research stays in `disclosure_research_2026-10-19/openai.md`.

## Weekly check on real data (2026-12-23)

`python -m pipeline.record_check --dry-run` was run with the 12 December Epoch capture and the live Hugging Face API. It read 136 repositories and none failed. Two faults were found and fixed: a standard license filed under the tag "other" was reported as a difference (Qwen2.5-Omni-7B, Qwen3-Omni-30B-A3B), and a model that Epoch spells differently was reported as missing (Qwen3.6-35B-A3B). Run against the record as it stood before the 22 December corrections, the license half found 11 of the 16 wrong classes.

It does not read 55 open-weights entries: 32 cite no Hugging Face repository, and 23 have no access class in their license note.

## Translation models (2026-12-23)

Added: Command A Translate (Cohere blog, 2025-08-28), TranslateGemma (Google blog, 2026-01-15) and Qwen-MT (Qwen blog, 2025-07-24).

- **Qwen-MT dates.** Alibaba's Chinese release log lists qwen-mt-turbo and qwen-mt-plus on 22 July in the Beijing region and 24 July globally. The entry uses the blog's date. The log goes back to 2024-07-12 and shows no earlier Qwen-MT, so the version before this one has no date.
- **SeamlessM4T** (Meta, 2023-08-22): out by the 2026-10-19 voice ruling. Meta lists five tasks, and four take or return speech. gpt-realtime-2 also accepts text and was left out under the same ruling.
- **Omnilingual MT** (Meta, 2026-03-17): could not confirm. The paper releases its test data and leaderboard and does not say whether the models are available.
- **Second pass, same day,** so the ruling covers all twelve labs evenly. Six more added:
  - Translation LLM (Google): dated 2024-05-09, the Google Cloud post that calls it new and offers it in the Translation API. That post does not say preview or generally available. Adaptive translation, an earlier feature built on Google's language models, was in preview from 2023-12-12 and generally available from 2024-02-14; the release notes do not name its model.
  - Marco-MT-Algharb (Alibaba): weights uploaded 2025-09-22, Apache 2.0. The paper came out in November 2025.
  - Qwen-MT-Flash (Alibaba): 2025-11-06 in the Beijing region, 2025-11-11 globally. Alibaba logs it as its own release. Whether it replaces qwen-mt-turbo could not be confirmed on a current page.
  - Qwen-MT-Lite (Alibaba): 2025-11-19 in Alibaba's release log.
  - Qwen-MT-Lumen (Alibaba): dated 2026-08-12, when the weights were uploaded. The repository was created on 2026-08-07 without them.
  - Qwen-MT-Uni (Alibaba): 2026-09-16 in Alibaba's Chinese release log. It also takes images and audio. It stays in because it reads and returns text, as the Qwen Omni models on the record do.
- **Not added:** qwen-mt-image (returns images), NLLB-200 (July 2022, before the record starts), Z.ai's Translation Agent (a service, not a model), and the speech translators gpt-realtime-translate and Gemini Live Translate (voice ruling).
- **No translation model found** from Anthropic, Amazon, xAI, Mistral, DeepSeek or Moonshot. For Amazon, Mistral and Z.ai the Hugging Face accounts were searched too.

## All entries against two questions (2026-12-23)

Could the public use it, and is its type in scope? All 400 entries were read. Reasons for each removal are in `content/scope_exclusions.json`, and changes to entries that stay are in `content/entry_corrections.json`.

- **Removed:** FunSearch, Operator, Computer-Using Agent, o3 Operator, codex-1, Grok-0, Gemma 3 QAT, and the variants "Nova 2 Pro (Preview)" and "FragLlama".
- **codex-1:** no OpenAI page shows it generally available. codex-mini was sold in the API from 2025-05-16, so it has its own entry.
- **Grok 4.3:** stays, dated 2026-04-30. xAI's documentation lists it in the API with a price but no launch day. OpenRouter's catalog listed it on 2026-04-30 (`pipeline/tests/fixtures/captures/2026-07-16/openrouter_models.json`), and press reports give the same day.
- **Grok-1.5V:** date corrected to xAI's post, 2024-04-12.
- **Gemini 2.0 Pro:** date corrected from 2024-12-11, when Google announced Gemini 2.0 Flash, to 2025-02-05. Google's post of that day releases an experimental 2.0 Pro in AI Studio, Vertex AI and Gemini Advanced. Access changed from public service to public API: Google's developer blog of the same day lists 2.0 Pro among models available in the Gemini API.

Still open. An entry comes off only if the lab's own pages show the public could not use the model. For the first four nothing found shows that, so they stay:

- **LearnLM-Tutor:** the paper describes a trial with learners in one Arizona State University course (113 opted in). Neither the paper nor Google's LearnLM post says whether anyone else could use it.
- **AgentFounder-30B:** the paper links to Alibaba's DeepResearch repository, which offers a different model. The Hugging Face page returns 401.
- **Grok-1.5V:** xAI said it would come "soon to our early testers and existing Grok users". No page found shows that it did.
- **PaLM-2 Otter**, a variant of PaLM-2 Bison: Google named the size; no page found offers it.
- **LLaMA 65B and 33B, OPT-IML 175B:** the weights were given out by application.
- **Grok 4.20, Grok-2 and Grok 3** opened as betas for paying subscribers, and xAI does not call them research previews. All three later reached the API. xAI dates Grok 4.20's API release only to March 2026.
- **GPT-Realtime-2.1 Mini** is on the record and gpt-realtime-2 is not, though both are voice models.
- **o3, Gemini 1.5 Pro and Gemini 3 Deep Think** are dated by announcement, as the methods page says, and opened to the public later (2025-04-16, 2024-04-09 and 2025-12-04).
