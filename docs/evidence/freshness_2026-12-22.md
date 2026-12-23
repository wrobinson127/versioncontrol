# Verification notes: freshness check of 2026-12-22

Every page was opened on 2026-12-22. Row-by-row evidence links are in `content/entry_corrections.json`.

## Licenses

All 189 open-weights entries were compared with the license on their model card. Sixteen had the wrong class and are corrected with a public note. Three more had a wrong note under a right class. Eleven notes were cut short or repeated when Epoch's links were stripped on import; ten were tidied without a note, since the terms do not change, and Qwen3.5 397B-A17B's also said "Modified", so it has one.

- **Judgment call:** Kimi K2.5, K2.6 and K2.7 Code. Their modified MIT license only requires large products to display the model's name. Epoch calls Kimi K2 and K2 Thinking "restricted use" and these three "unrestricted" under the same terms. The record now uses "restricted use" for all five.
- **Left as they are:** Janus 1.3B and Janus-Pro-7B carry an `mit` tag, but their READMEs put the model under the DeepSeek Model License, so restricted use stands.
- **Could not be checked:** DeepSeek-Prover-V2-671B (its card points to a LICENSE-MODEL file that returns 404), AgentFounder-30B (its repository returns 401), OPT-IML 175B (its note says "unclear license").
- **Open question:** FunSearch is recorded as open weights, but its own note says the code was released and the model was not.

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
- **gpt-realtime-2**: speech-to-speech model; out by the 2026-10-19 voice ruling. gpt-realtime and gpt-realtime-2.1-mini stay because they were already on the record.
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

Every entry that is not open weights was then checked for limited access. Nothing below was changed. Each needs a ruling.

No sign the public could use the model:

- **FunSearch**: the repository "does not contain language models for generating new programs". Only code was released.
- **LearnLM-Tutor**: nothing found in the paper says it was offered to the public. It mentions a Study Hall course at Arizona State University.
- **AgentFounder-30B**: its Hugging Face page returns 401 and Alibaba's DeepResearch repository does not mention it. Not confirmed either way.
- **Grok-1.5V**: xAI's post says it "will be available soon to our early testers and existing Grok users". No page found shows that it opened. The post is dated 2024-04-12; the record has 2024-03-28.
- **Nova 2** lists "Nova 2 Pro (Preview)" as a variant. That is the model already kept off the record.

Research preview or beta on a paid plan, which the 2026-10-19 ruling keeps out until general availability:

- **Operator** and **Computer-Using Agent (CUA)**: a research preview for ChatGPT Pro users in the U.S. (2025-01-23).
- **o3 Operator**: replaced the model in the same preview (2025-05-23).
- **codex-1**: Codex opened as a research preview for ChatGPT Pro, Enterprise and Business users (2025-05-16).
- **Grok 4.3 Beta**: press reports say it opened on the SuperGrok Heavy plan on 2026-04-17, with API access on 2026-04-30. No xAI page was found.

## Weekly check on real data (2026-12-23)

`python -m pipeline.record_check --dry-run` was run with the 12 December Epoch capture and the live Hugging Face API. It read 136 repositories and none failed. Two faults were found and fixed: a standard license filed under the tag "other" was reported as a difference (Qwen2.5-Omni-7B, Qwen3-Omni-30B-A3B), and a model that Epoch spells differently was reported as missing (Qwen3.6-35B-A3B). Run against the record as it stood before the 22 December corrections, the license half found 11 of the 16 wrong classes.

It does not read 55 open-weights entries: 32 cite no Hugging Face repository, and 23 have no access class in their license note.

## Other translation models from the twelve labs (2026-12-23)

Not on the record, and in scope under the 2026-12-23 ruling:

- **Command A Translate** (Cohere, 2025-08-28): API and open weights for research (cohere.com/blog/command-a-translate).
- **TranslateGemma** (Google, 2026-01-15): open weights in 4B, 12B and 27B (blog.google, "TranslateGemma"). Trained from Gemma 3 by Google itself, so not a third-party fine-tune.
- **Qwen-MT** (Alibaba, 2025-07-24): API model qwen-mt-turbo (qwenlm.github.io/blog/qwen-mt). The post calls it an update, so there was an earlier version to date.

Need a closer look:

- **SeamlessM4T** (Meta, 2023-08-22): open weights; translates text to text, but speech is its main job, so the 2026-10-19 voice ruling may keep it out.
- **Omnilingual MT** (Meta, 2026-03-17): the paper's page does not say whether the weights were released.
