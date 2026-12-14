---
study: Which sources AI assistants link when asked for a restaurant, by type of restaurant (192 prompts, 4 assistants, 3 runs, December 2026)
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

# Study: which sources AI assistants link when asked for a restaurant, by type of restaurant

**Question.** When someone asks an AI assistant for a restaurant in a US city, how often does the answer link a directory or listing site (OpenTable, Tripadvisor, Yelp, Resy, delivery apps, Google and Apple Maps and similar)? Does that depend on the kind of restaurant, and on the assistant?

**What we ran.** We wrote 192 prompts: 48 kinds of restaurant in 4 categories (12 cuisines, 12 dietary needs, 12 occasions, 12 everyday or walk-in kinds), each asked for two of ten large US cities, in two wordings ("best X restaurant in city" and "X restaurant in city with good reviews"). Every prompt went to 4 assistants (ChatGPT, Google AI, Perplexity and Gemini) three times: runs A and B on 11 December 2026, an hour apart, and run C on 12 December 2026. The prompts and the project belong to OpenLens's own study account. No customer project is involved. This is not the 50-prompt pilot in [`restaurants-study`](../restaurants-study/); that folder is a separate, exploratory run.

**How each assistant was collected.** ChatGPT, Google AI (AI Overviews in Google Search) and Gemini were collected from their consumer websites. Perplexity was collected through its API in all three runs, not its website, so its answers may differ from what a person sees on the site. These answers count as Perplexity answers in every figure.

**Answer text is not in this folder yet.** Every figure here is computed from the stored links, which are complete. The answer text will be added once it can be read; until then `answers.csv` has no `answer_text` column.

**Re-run it.** `python3 run.py` loads the CSV files into SQLite, runs every query in `queries.sql`, then re-computes every figure the study's guides may use (shares with 95% intervals, run-to-run agreement, the planned comparisons and all 21 comparisons the study ran) and prints each beside the value OpenLens published. Python 3 with the standard library is all you need. On 14 December 2026 all 70 printed values matched.

## Files

| File | One row per | Columns |
|---|---|---|
| `prompts.csv` | prompt we wrote (192) | `category` (Cuisine, Dietary need, Occasion, Everyday and walk-in), `service` (the kind of restaurant), `city`, `phrasing` (`best` or `with good reviews`), `prompt` |
| `answers.csv` | prompt, assistant and run (2,304) | `platform`, `collected_via` (consumer website, Perplexity API, or consumer website (same-day retry)), `run` (A, B or C), `date` (day only), `category`, `prompt`, `outcome`, `usable` (1 = counted in the figures) |
| `links.csv` | link stored with a usable answer (9,511) | `platform`, `run`, `prompt`, `url` (as cited), `domain` (the URL's host, lowercased, without a leading `www.` or `m.`), `openlens_domain` (the domain OpenLens stored for the link, used only to look up OpenLens's own domain type. It equals `domain` in 9,325 rows; in the other 186 it is a parent domain, such as `eater.com` for `philly.eater.com`, or once a differently spelled domain, `nutfreenyork.com` for a `nutfreenewyork.com` link) |
| `domain-map.csv` | row of the final OpenLens domain map that these links can reach (141) | `domain`, `url_contains` (a URL rule when filled), `category`, `note` |
| `domain-types.csv` | type used when no row of `domain-map.csv` matches the host (1,012) | `domain`, `category`, `kind` (`registrable domain's map row`: a host whose registrable domain is a map row, matched on `links.domain`; `OpenLens domain type`: OpenLens's own type of a stored domain, matched on `links.openlens_domain`), `note` |
| `queries.sql` | | the counting queries (SQLite) |
| `run.py` | | loads the files, runs the queries, re-computes and checks the figures |

In 44 links, an identifier in the URL (a UUID or long hexadecimal string) is replaced with `[id removed]`, as this repository requires. No figure depends on those characters.

`outcome` values: `answer` (usable); `answer_not_read_for_intent` (usable in version (i), see Limits); `no_ai_overview` (Google showed no AI Overview; never counted); `off_intent` (the answer did not name a fitting restaurant or directory; never counted); `no_answer` (no usable answer stored).

## Definitions used

- **Usable answer.** One answer per prompt, assistant and run: parsed, on Google AI with an AI Overview shown, and naming a fitting restaurant or directory. For 16 Google AI prompts in run B with no usable answer, a same-day Google AI retry supplied it (`collected_via` says so).
- **Link.** One distinct URL in one usable answer (URLs compared lowercased). Links to image and asset hosts (`not_a_source`) are not links.
- **Source type of a link.** Decided from the link's own host, in this order: a URL rule in `domain-map.csv` (the host is the rule's domain or a subdomain of it, and the URL contains `url_contains`, case ignored; for example Google Maps and Apple Maps links count as directories, other Google links count as other), then the host itself in `domain-map.csv` (so a subdomain row such as `reviews.birdeye.com` or `toprestaurants.pricelisto.com` applies), then the host's registrable domain in `domain-map.csv`, then OpenLens's own type of the domain it stored for the link, else unclassified. A type belongs to a site, not to a page. For hosts the map does not cover, OpenLens's own type is looked up by `openlens_domain`, so a few links on the same site can carry different types (for example `na.310nutrition.com` typed as a business, `310nutrition.com` as media).
- **Answer linking a directory.** A usable answer with at least one link of type `directory_or_listing`. Booking-only sites (`retailer_or_booking`) and ranked "best of" lists (`ranked_list`) are not directories. **Answer linking a business or brand site**: at least one `brand_or_business` link. **Answer with a link**: at least one link.
- **Share.** Answers with the outcome ÷ usable answers, three runs pooled. A category share averages the four assistants' shares, so each assistant weighs the same.
- **Same prompts, two assistants (paired).** Only prompt-runs with a usable answer on both assistants; the gap is (only the first links one − only the second links one) ÷ pairs.
- **Run-to-run agreement.** Cohen's kappa between two runs of the same assistant on the same prompts, averaged over the three pairs of runs (A-B, A-C, B-C).

## Statistics (what `run.py` does)

- **Clustering.** Answers about the same kind of restaurant, or the same city, are alike. The intraclass correlation is a one-way ANOVA estimate on answers centred within assistant and category, by kind of restaurant and by city. The design effect is 1 + (m − 1) × ICC, with m the mean usable answers per cluster in the figure; the larger of the two is used.
- **Shares.** 95% Wilson interval on the effective sample size (answers ÷ design effect).
- **Category comparisons.** Two-proportion z-test and Newcombe interval on effective sizes; a planned comparison uses the larger of the two sides' design effects for both.
- **Paired comparisons.** Gap with a normal interval widened by the square root of the design effect (ICC by kind of restaurant on the two assistants and the paired prompts); exact McNemar test on the disagreement counts shrunk by the design effect.
- **Multiple comparisons.** Benjamini-Hochberg: within each run over the three planned comparisons, and over all 21 comparisons the study ran.
- **Decision rule for a planned comparison (set before the runs).** Supported only if the gap is 15 points or more, below 5% after Benjamini-Hochberg, and in the same direction in all three runs; exploratory if only the direction holds in every run.
- **Which figures a guide may use.** A planned comparison labelled supported; an unplanned comparison below 5% after Benjamini-Hochberg across all 21 and in the same direction in every run, written as found in the data; or a single share with its 95% interval for an assistant whose mean run-to-run kappa on that outcome is 0.40 or more (a share that is 100% or 0% in every run counts as fully consistent).

## Limits

- **The domain map changed after collection.** Which sites count as directories was settled on 14 December 2026, after the runs, by two independent labellers, with disagreements settled by OpenLens; two more rows were corrected in review the same day. Every figure here uses that final map. On the map as it stood when the runs were first analysed, some figures differ (for example the occasion-versus-everyday gap was +23.4 points instead of +15.0); the Perplexity-versus-ChatGPT gap and Perplexity's directory share hold on both maps.
- **215 run C answers have not been read yet** (ChatGPT 87, Google AI 111, Gemini 17), because their text could not be retrieved in December 2026. Each has links, but whether it names a fitting restaurant is not yet checked. Version (i) counts them; version (ii) leaves them out. `run.py` prints both. Until they are read, whether ChatGPT, Google AI and Gemini reach 90% usable answers in run C is open, and figures that use those three assistants are provisional. Perplexity is not affected: all its run C answers had a fitting link.
- **Google AI.** Google showed no AI Overview for 19 of 576 prompt-runs; those are never counted. Many Google AI links are Google redirect links; they count as other, whatever site they lead to.
- **Answers vary between runs.** Only Perplexity agreed with itself on the directory outcome at a kappa of 0.40 or more.
- Links show where an answer points, not why an assistant recommends a restaurant. Three runs over two days; ten large US cities; English; prompts we wrote, not real searches. Nothing here says how many diners use AI assistants.
