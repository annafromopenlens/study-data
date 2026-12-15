# Evidence for the two medical guides

Every OpenLens study figure in "ChatGPT Visibility Audit for Medical Practices: 5 Checks to Run in 2027" and "Which Sites Do AI Assistants Link to When Asked for Medical Specialists?". Claims are copied from the guides. Each figure is printed by `python3 run.py` in this folder; the line it prints is named in the last column. Outside sources are checked in each guide's evidence document, not here.

Checked December 15, 2026: `run.py` prints 109 of 109 MATCH. This is a reproducibility kit: it reruns each figure from the recorded outcome of every answer, but the citations behind those outcomes are not public, so they can't be independently verified from this folder.

## Medical practice audit guide

| # | Section | Claim in the guide (verbatim) | Where the figure comes from |
|---|---|---|---|
| M1 | Headline answer | ChatGPT linked a directory or listing site in 55% of medical-care answers | `ChatGPT: answers linking a directory or listing site: share` 54.7% (210 of 384) |
| M2 | Step 1 | ChatGPT linked at least one directory or listing site in 55% (95% interval 44%–65%) of answers | same line, and its 95% interval 43.7% to 65.2% |
| M3 | Step 1 | Perplexity, collected through its Agent API, did so in 82% (95% interval 71%–89%) | `Perplexity: answers linking a directory or listing site` 81.5% (313 of 384), 71.4% to 88.6% |
| M4 | Step 1 | On ChatGPT, hospital and facility answers linked a directory 43 points less often than office-specialist answers (95% interval 11 to 64 points) | `Hospital or facility vs Office specialist, ChatGPT only` −42.7, −64.1 to −11.4 |
| M5 | Step 1 | On Perplexity (Agent API), the gap was 40 points (95% interval 11 to 61 points) | `Hospital or facility vs Office specialist, Perplexity only` −39.6, −61.3 to −11.1 |
| M6 | Different rates | Perplexity (Agent API) linked a directory in 27 points more answers than ChatGPT (95% interval 17 to 37 points) | `Perplexity vs ChatGPT, same prompts (paired)` +26.8, +17.2 to +36.5 |
| M7 | Different rates | It linked one in 42 points more answers than Gemini (33 to 52 points) | `Perplexity vs Gemini, same prompts (paired)` +42.4, +33.3 to +51.6 |
| M8 | Different rates | ChatGPT linked one in 16 points more answers than Gemini (4 to 27 points) | `ChatGPT vs Gemini, same prompts (paired)` +15.6, +4.2 to +27.1 |
| M9 | Figure caption | answers where both, one, or neither linked a directory, 384 prompt runs | `only Perplexity / only ChatGPT / both / neither` 126 / 23 / 187 / 48 |
| M10 | Step 1 and study | 128 prompts … 32 medical services and produced 1,152 answers | `answers_per_platform_run` (9 rows of 128) |

## Specialists guide

| # | Section | Claim in the guide (verbatim) | Where the figure comes from |
|---|---|---|---|
| S1 | Headline answer | 69% of answers about office-based specialists linked a directory or listing site, against 34% of answers about hospitals or other facilities | `Office specialist … (three platforms pooled)` 68.8% (198 of 288); `Hospital or facility …` 34.4% (99 of 288) |
| S2 | Gap table | 34 points lower for hospitals or other facilities | `Hospital or facility vs Office specialist (planned comparison 1)` −34.4, supported |
| S3 | Gap table | 30 points lower for hospitals or other facilities (vs primary care) | `Hospital or facility vs Primary care` −29.5 |
| S4 | Gap table | 32 points lower for hospitals or other facilities (vs surgeons) | `Hospital or facility vs Surgeon` −32.3 |
| S5 | Study accordion | The 95% ranges are 53% to 81% for office-based specialists, 22% to 50% for hospitals or other facilities, and 13 to 52 points for the gap between them | 53.3% to 80.9%; 21.6% to 49.9%; −52.0 to −12.5 |
| S6 | Study accordion | without it, the hospital gap is 34.0 points instead of 34.4 | As-run classification without practo.com: the 16 Gemini answers in the practo.com note of `README.md` set back to 0 |
