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

OpenAI's model page: "GPT-5.6 Cyber is available to all Daybreak Red customers." OpenAI's announcement: "Daybreak Blue and Daybreak Red access are available for approved individuals and organizations conducting authorized work." The wording is corrected; whether the entry stays is Walker's ruling.

## Releases missing from the record

Drafted in `freshness_2026-12-22_drafts/`, unapproved and not on the record:

- **Qwen3.6-35B-A3B** (2026-04-17). Alibaba Cloud's blog and release log give 17 April; the repository was created on 15 April and Epoch has 14 April. The card's 73.4 is labelled "SWE-bench Verified", with settings; its 86.0 is labelled only "GPQA", so it is unpinned.
- **Leanstral** (2026-03-16). The announcement says 120B, the card 119B with 6.5B active. If added, it becomes the predecessor of Leanstral 1.5.
- **Gemini Embedding 2** (2026-03-10, public preview; general availability 2026-04-22). In scope by the 2026-10-19 embedding ruling.
- **Qwen3.7-Text-Embedding** (2026-07-15). Same ruling. Alibaba's Chinese release log dates it 15 July (Beijing region); the English log dates it 31 July (international) and 8 December (global).
- **North Small Translate** (2026-09-10). Text in, text out, open weights, free API tier. No rule keeps it out.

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
