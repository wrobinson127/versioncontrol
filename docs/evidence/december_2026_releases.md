# Verification notes: December 2026 releases (retrieval 2026-12-22)

Every page below was fetched on 2026-12-22 and returned HTTP 200. HTML was reduced to text and PDFs were read with pdftotext. Results published only as images (Qwen, Kimi) were read by eye. Links not found on a release's own pages are left NOT_RESEARCHED.

## On the record

### openai--gpt-6.3-astra (2026-12-11, public_api)
- https://openai.com/index/introducing-gpt-6-3-astra/: "GPT-6.3 Astra is rolling out starting today in ChatGPT and Codex for all Plus, Pro, Business, Edu, and Enterprise users, as well as in the API as gpt-6.3-astra." Prices "unchanged from GPT-6.2 Astra ($8 for input, $0.40 for cached input, and $40 for output, all per million tokens)". "for the first time, Astra can perceive motion and sound directly".
- Date: the page carries none. OpenAI's news feed dates the post Fri, 11 Dec 2026, and the API changelog lists gpt-6.3-astra under Dec 11.
- https://deploymentsafety.openai.com/gpt-6-3-astra: the system card. It states GPQA Diamond (no tools), 96.6%. That number is a DRAFT_FLAGGED row in `content/lab_numbers/openai.json` and is not on the entry.

### google-deepmind--gemini-helium (2026-12-18, public_api)
- https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/, dated Dec 18, 2026: "priced at $1.50 per million input tokens and $7.50 per million output tokens, with a 1 million-token context window".
- https://ai.google.dev/gemini-api/docs/changelog, December 18, 2026: "generally available (GA)" and "Succeeding gemini-4-hydrogen". This is the basis for the predecessor.
- https://deepmind.google/models/model-cards/gemini-helium/, "Published 18 December 2026": inputs are "Text strings ... images, audio, and video files". No GPQA or SWE-bench Verified figure there or in the Safety and Security Report.
- The deepmind.google feed dates its copy of the post 2026-12-08. The three pages above all say December 18, so the entry uses that.

### anthropic--claude-opus-5.6 and anthropic--claude-sonnet-5.6 (2026-12-21, public_api)
- https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6, dated Dec 21, 2026: "available today on all platforms, including Amazon Web Services, Google Cloud, and Microsoft Foundry". "Opus 5.6 costs $4 per million input tokens and $20 per million output tokens; Sonnet 5.6 costs $2 per million input tokens and $10 per million output tokens."
- https://www.anthropic.com/document/claude-opus-5-6-sonnet-5-6-system-card: one system card for both. It gives no GPQA score and says "We have retired SWE-bench".
- Two entries from one post follows openai--gpt-6.2-astra and openai--gpt-6.2-sol.

## Drafted, not approved

The files in `december_2026_drafts/` are complete candidates with no approval. To publish one after approval: copy it to `data/pending/`, set `"approved": true`, run `promote` with `--ids`, then `build_story`.

- **alibaba-qwen--qwen4-35b-a3b** (2026-12-04, open_weights). Card: "35B with 3B activated, plus 20B n-gram embedding and 2B MTP"; licence apache-2.0. Date from Alibaba Cloud's model release log. The chart on the card says "GPQA" 86.9 with no version, so it is an unpinned claim. The nightly did not queue it.
- **meta--muse-ember-1.1** (2026-12-08, public_api). "available today on Muse Code and the Meta Model API as muse-ember-1.1".
- **deepseek--deepseek-v4.1-flash-1214** (2026-12-14, revision, open_weights). "Now live across Web, App & API"; MIT licence on the card. A revision, following deepseek--deepseek-v4.1-flash-1017.
- **meta--muse-glimmer-1.5** (2026-12-18, open_weights). "available now on dev.meta.ai and Hugging Face"; the card gives total parameters "~29.6B" and Apache 2.0.
- **moonshot--kimi-k3.2-flash** (2026-12-22, public_service). "available today in Kimi Work, Kimi Code, Kimi.com, and the Kimi app"; "We'll roll out API access and open the model weights in the coming weeks." Page metadata gives datePublished 2026-12-22. The results image gives GPQA-Diamond 93.2 at "'max' reasoning effort", temperature 1.0, top-p 0.95; it is in the draft as LAB_REPORTED.
