---
study: Which sources AI assistants link when asked for an HVAC company or plumber, by type of job (192 prompts, 4 assistants, 3 runs, December 2026)
source: own-study-project
customer_data: none
run_date: 2026-12-11 to 2026-12-12
platforms: ChatGPT, Google AI, Perplexity (API), Gemini (US, English)
columns:
  prompts.csv: [category, service, city, phrasing, prompt]
  answers.csv: [platform, collected_via, run, date, category, prompt, outcome, usable]
  links.csv: [platform, run, prompt, url, domain, openlens_domain]
  domain-map.csv: [domain, url_contains, category, note]
  domain-types.csv: [domain, category, kind, note]
---

# Study: which sources AI assistants link when asked for an HVAC company or plumber, by type of job

**Question.** When someone asks an AI assistant for an HVAC or plumbing job in a large US city, how often does the answer link a directory or listing site (Thumbtack, HomeAdvisor, Angi, Yelp, Google and Apple Maps and similar)? Does that depend on the kind of job (repair, or installation and replacement), on the trade (HVAC or plumbing), and on the assistant?

**What we ran.** We wrote 192 prompts: 48 HVAC and plumbing services in 4 categories (12 each of HVAC repair, HVAC installation, plumbing repair and plumbing installation), each asked for two of ten large US cities, in two wordings ("best X in city" and "X in city with good reviews"). Every prompt went to 4 assistants (ChatGPT, Google AI, Perplexity and Gemini) three times: runs A and B on 11 December 2026, an hour apart, and run C on 12 December 2026. In run C, Gemini was collected in a separate run 36 minutes after the other three assistants. The prompts and the project belong to OpenLens's own study account. No customer project is involved. This is not the pilot in [`hvac-plumbing-study`](../hvac-plumbing-study/); that folder is a separate, exploratory run.

**How each assistant was collected.** ChatGPT, Google AI (AI Overviews in Google Search) and Gemini were collected from their consumer websites. Perplexity was collected through its API in all three runs, not its website, so its answers may differ from what a person sees on the site. These answers count as Perplexity answers in every figure.

**Answer text is not in this folder yet.** Every figure here is computed from the stored links, which are complete. The answer text will be added later; until then `answers.csv` has no `answer_text` column.

**Re-run it.** `python3 run.py` loads the CSV files into SQLite, runs every query in `queries.sql`, then re-computes every figure the study's guides may use (shares with 95% intervals, run-to-run agreement, the planned comparisons and all 23 comparisons the study ran) and prints each beside the value OpenLens published. Python 3 with the standard library is all you need. On 14 December 2026 all 65 printed values matched.

## Files

| File | One row per | Columns |
|---|---|---|
| `prompts.csv` | prompt we wrote (192) | `category` (HVAC repair, HVAC installation, Plumbing repair, Plumbing installation), `service` (the job), `city`, `phrasing` (`best` or `with good reviews`), `prompt` |
| `answers.csv` | prompt, assistant and run (2,304) | `platform`, `collected_via` (consumer website, Perplexity API, or consumer website (same-day retry)), `run` (A, B or C), `date` (day only), `category`, `prompt`, `outcome`, `usable` (1 = counted in the figures) |
| `links.csv` | link stored with a usable answer (10,785) | `platform`, `run`, `prompt`, `url` (as cited), `domain` (the URL's host, lowercased, without a leading `www.` or `m.`; the source type is looked up by this column), `openlens_domain` (the domain OpenLens stored for the link, used only to look up OpenLens's own domain type; it differs from `domain` in 125 rows, mostly a parent domain such as `birdeye.com` for `reviews.birdeye.com`, and in two rows it carries stray spaces as stored) |
| `domain-map.csv` | row of the final OpenLens domain map that these links can reach (171) | `domain`, `url_contains` (a URL rule when filled), `category`, `note` |
| `domain-types.csv` | type used when no row of `domain-map.csv` matches the host (1,201) | `domain`, `category`, `kind` (`registrable domain's map row`: a host whose registrable domain is a map row, matched on `links.domain`; `OpenLens domain type`: OpenLens's own type of a stored domain, matched on `links.openlens_domain`), `note` |
| `queries.sql` | | the counting queries (SQLite) |
| `run.py` | | loads the files, runs the queries, re-computes and checks the figures |

In 3 links, an identifier in the URL (a UUID or long hexadecimal string) is replaced with `[id removed]`, as this repository requires. No figure depends on those characters.

`outcome` values: `answer` (usable); `no_ai_overview` (Google showed no AI Overview; never counted); `off_intent` (the answer did not name a fitting business or directory; never counted); `no_answer` (no usable answer stored).

## Definitions used

- **Usable answer.** One answer per prompt, assistant and run: parsed, on Google AI with an AI Overview shown, and naming a fitting business or directory. For 56 Google AI prompts in runs A and B with no usable answer in the run, a same-day Google AI retry supplied it (`collected_via` says so).
- **Link.** One distinct URL in one usable answer (URLs compared lowercased). Links to image and asset hosts (`not_a_source`) are not links.
- **Source type of a link.** Decided in this order: a URL rule in `domain-map.csv` (for example Google Maps links count as directories, other Google links count as other, and `birdeye.com` blog pages count as a business site), then the host itself in `domain-map.csv` (so a subdomain row such as `reviews.birdeye.com` or `local.yahoo.com` applies), then the host's registrable domain in `domain-map.csv`, then OpenLens's own type of the domain it stored for the link, else unclassified. Each step reads the link's own host (`domain`); URL rules ignore case. A type belongs to a site, not to a page.
- **Answer linking a directory.** A usable answer with at least one link of type `directory_or_listing`. Ranked "best of" lists (`ranked_list`) and review sites (`review_site`) are not directories. **Answer linking a business website**: at least one `brand_or_business` link. **Answer with a link**: at least one link.
- **Share.** Answers with the outcome ÷ usable answers, three runs pooled. A category share averages the four assistants' shares, so each assistant weighs the same.
- **Same prompts, two assistants (paired).** Only prompt-runs with a usable answer on both assistants; the gap is (only the first links one − only the second links one) ÷ pairs.
- **Run-to-run agreement.** Cohen's kappa between two runs of the same assistant on the same prompts, averaged over the three pairs of runs (A-B, A-C, B-C). When an assistant's share is 100% (or 0%) in both runs, kappa can't be computed; `run.py` prints "not computable: 100% in every run (fully consistent)" (Perplexity's answers with a link).

## Statistics (what `run.py` does)

- **Clustering.** Answers about the same service, or the same city, are alike. The intraclass correlation is a one-way ANOVA estimate on answers centred within assistant and category, by service and by city. The design effect is 1 + (m − 1) × ICC, with m the mean usable answers per cluster in the figure; the larger of the two is used.
- **Shares.** 95% Wilson interval on the effective sample size (answers ÷ design effect).
- **Category comparisons.** Two-proportion z-test and Newcombe interval on effective sizes, each side with its own design effect.
- **Paired comparisons.** Gap with a normal interval widened by the square root of the design effect (ICC by service on the two assistants and the paired prompts); exact McNemar test on the disagreement counts shrunk by the design effect.
- **Multiple comparisons.** Benjamini-Hochberg: within each run over the three planned comparisons, and over all 23 comparisons the study ran.
- **Decision rule for a planned comparison (set before the runs).** Supported only if the gap is 15 points or more, below 5% after Benjamini-Hochberg, and in the same direction in all three runs; exploratory if only the direction holds in every run.
- **Which figures a guide may use.** A planned comparison labelled supported; an unplanned comparison below 5% after Benjamini-Hochberg across all 23 and in the same direction in every run, written as found in the data; or a single share with its 95% interval for an assistant whose mean run-to-run kappa on that outcome is 0.40 or more (a share that is 100% or 0% in every run counts as fully consistent).

## Results that pass

- Perplexity linked a directory more often than ChatGPT on the same prompts: +50.2 points over 576 prompt-run pairs (95% interval +43.6 to +56.7), in every run. Planned, supported.
- Found in the data, not planned: Perplexity over Google AI +47.3 points, Perplexity over Gemini +39.2, ChatGPT under Gemini −11.1; HVAC repair under plumbing installation −18.2 points, HVAC installation under plumbing installation −12.9.
- Perplexity gave at least one link in 100% of its 576 answers (95% interval 99.3% to 100%).

## Results that don't pass

- The planned plumbing-versus-HVAC gap (+11.6 points) is exploratory: plumbing answers linked a directory more often in every run, but by under 15 points. Repair versus installation is too small to tell. No assistant's own directory share passes the agreement bar (Perplexity's mean kappa is 0.39).

## Limits

- **The domain map changed after collection.** Which sites count as directories was settled on 14 December 2026, after the runs, by two independent labellers, with disagreements settled by OpenLens. A few rows were corrected in review the same day (for example omniestimate.com, top-10 list pages, became a ranked list, and birdeye.com became a review site except its blog pages). Every figure here uses that final map. On the map as it stood when the runs were first analysed, some figures differ: the plumbing-versus-HVAC gap was +17.4 points (supported) instead of +11.6 (exploratory), Perplexity's directory share was 66.1% instead of 85.6%, and the Perplexity-versus-ChatGPT gap was +38.2 instead of +50.2. Every result listed under "Results that pass" passes on both maps.
- **Every run C answer has a verdict.** No answer is left unread for intent, so there is one version of every figure.
- **Google AI.** Google showed no AI Overview for 3 of 576 prompt-runs; those are never counted. Google AI had 176 of 192 usable answers in run C (91.7%), above the study's 90% rule. Some Google AI links are Google redirect links (`google.com/goto`) whose destination isn't stored; they count as other, so Google AI's directory share may be understated by up to 8 points.
- **Answers vary between runs.** No assistant agreed with itself on the directory outcome at a kappa of 0.40 or more.
- Links show where an answer points, not why an assistant recommends a business. Three runs over two days; ten large US cities; English; prompts we wrote, not real searches. Nothing here says how many homeowners use AI assistants.
