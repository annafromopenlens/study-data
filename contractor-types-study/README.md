---
study: How often AI answers link a directory when asked for a remodeling contractor, by type of project and by assistant (400 prompts, 4 assistants, 3 runs, December 2026)
source: own-study-project
customer_data: none
run_date: 2026-12-11 to 2026-12-12
platforms: ChatGPT, Perplexity (Agent API), Google AI, Gemini (US, English)
columns:
  prompts.csv: [topic, category, phrasing, city, prompt]
  answers.csv: [platform, collected_via, run, date, topic, category, prompt, outcome, usable]
  links.csv: [platform, run, prompt, url, domain, openlens_domain]
  domain-map.csv: [domain, url_contains, category, note]
  domain-types.csv: [domain, category, note]
---

# Study: how often AI answers link a directory when asked for a remodeling contractor

**Question.** When someone asks an AI assistant for a remodeling contractor in a US city, how often does the answer link a directory or listing site (Houzz, Angi, Thumbtack, Yelp and the like)? Does that depend on the type of project, or on the assistant?

**What we ran.** We wrote 400 prompts: 100 remodeling services (the `topic`) in 4 project categories of 25 services each (room remodel; whole-home or structural; exterior; single-trade finish work). Each service was asked in 2 of 10 US cities (New York, Los Angeles, Chicago, Houston, Phoenix, Philadelphia, Austin, Denver, Atlanta, Seattle), in 2 wordings: "best {service} in {city}" and "{service} in {city} with good reviews". Each prompt went to 4 assistants (ChatGPT, Perplexity, Google AI Overviews in Google Search, and Gemini) in 3 runs: run A and run B on 11 December 2026, run C on 12 December 2026. That is 4,800 prompt-assistant-run cells. The prompts and the project belong to OpenLens's own study account. No customer project is involved.

The study plan (questions, sample size, decision rule) was written and approved before the first run. The rules for which figures may go in a guide (below) were set on 11 December 2026, after run A had started.

**Answer text is not in this folder yet.** Part of the answer text could not be read when this folder was built (December 2026). Every figure below is computed from the links, so nothing here depends on the text. The text will be added to `answers.csv` once it can be read, with email addresses removed, and this README will list the new column.

**Re-run it.** `python3 run.py` loads the CSV files into SQLite, runs every query in `queries.sql`, then re-computes every figure that passes the guide test (counts, shares, same-prompt gaps, 95% intervals, design effects, run-to-run agreement) and prints each one beside the value OpenLens published. It ends with the number that match. Python 3 with the standard library is all you need (a few seconds).

## Files

| File | One row per | Columns |
|---|---|---|
| `prompts.csv` | prompt we wrote (400) | `topic` (the remodeling service), `category` (project category), `phrasing` ("best" or "reviews" = "with good reviews"), `city`, `prompt` |
| `answers.csv` | prompt, assistant and run (4,800) | `platform`, `collected_via` (how OpenLens collected it), `run` (A, B or C), `date` (day of the run), `topic`, `category`, `prompt`, `outcome` (see below), `usable` (1 = counts as an answer) |
| `links.csv` | link as stored with a usable answer (22,367 rows; 3 repeat another row's URL once lowercased, and the queries count them once) | `platform`, `run`, `prompt`, `url` (as cited), `domain` (the URL's host, lowercased, without a leading `www.` or `m.`), `openlens_domain` (the domain OpenLens stored for the link, often the registrable domain; used only to look up OpenLens's own domain type) |
| `domain-map.csv` | row of the final OpenLens domain map (14 December 2026) that a link in this study can reach (151) | `domain`, `url_contains` (a URL rule when filled), `category`, `note` |
| `domain-types.csv` | stored domain (`links.openlens_domain`) of a link whose host and registrable domain have no row in `domain-map.csv` (2,569) | `domain`, `category`, `note` (OpenLens's own type for the domain, as of the 14 December 2026 pull) |

`outcome` values: `success` (a usable answer), `no_overview` (Google showed no AI Overview; counts against Google AI), `excluded_intent` (the only answers were read and did not name a contractor or a contractor directory), `no_usable_answer` (no usable answer was stored).

In 9 links, an identifier in the URL (a long hexadecimal or UUID string) is replaced with `[id removed]`, as this repository requires. No figure depends on those characters.

## Definitions used

- **Usable answer.** An answer that was parsed and, on Google AI, came with an AI Overview. When an assistant fell under 90% usable answers in a run, its prompts were re-run the same day; a re-run only fills prompts with no usable answer, and the original answer always counts. `answers.csv` holds the one answer each figure uses per prompt, assistant and run.
- **Link.** One distinct URL stored with a usable answer: the queries compare URLs lowercased, so the 22,367 rows of `links.csv` are 22,364 links. Links typed `not_a_source` (image and asset hosts, 2 here) are left out, which leaves 22,362 counted links.
- **Source type.** Decided from the link's own host, in this order: the first URL rule in `domain-map.csv` that matches (the host is the rule's domain or a subdomain of it, and the URL contains `url_contains`; case is ignored), then the host itself in `domain-map.csv` (so a subdomain row such as `local.yahoo.com` applies), then the host's registrable domain there, then OpenLens's own type of the domain it stored for the link (`domain-types.csv`, matched on `openlens_domain`), else `unclassified`. A type belongs to a site, not a page.
- **Answer linking a directory.** A usable answer with at least one link typed `directory_or_listing`. This is the study's main outcome. **Answer linking a business or brand site**: at least one link typed `brand_or_business` (a contractor's own site, but also national brands, retailers and contractor blog pages that list other firms). **Answer with a link**: at least one counted link.
- **Share for one assistant.** Answers with the outcome ÷ that assistant's usable answers, three runs pooled.
- **Share for a project category or wording.** The average of the four assistants' shares, each over its own usable answers, so each assistant weighs the same.
- **Same-prompt gap between two assistants.** Over the prompt-runs where both have a usable answer: (first only − second only) ÷ pairs.
- **Run-to-run agreement.** Cohen's kappa for one assistant and one outcome, over the prompts usable in both runs, averaged over the three run pairs (A-B, A-C, B-C). When an outcome is 100% (or 0%) in every run, kappa can't be computed and the share counts as fully consistent.

## How the intervals and tests work

The 4,717 usable answers come from 400 prompts repeated over 4 assistants and 3 runs, so they are not independent: answers about the same service, or the same city, tend to be alike. Every interval and test allows for that.

- **Clustering.** For each outcome, the intraclass correlation (one-way ANOVA) is estimated by service and by city, on answers centred within assistant × category. The design effect is 1 + (m − 1) × ICC, where m is the average number of answers per service (or city) in the figure; the larger of the two is used. Shares for one assistant use that assistant's own ICC.
- **Shares.** 95% Wilson interval on the effective sample size (answers ÷ design effect).
- **Same-prompt gaps.** Paired difference with its standard error widened by the design effect (ICC = the mean of the two assistants' own service ICCs, m = pairs per service); exact McNemar test on the discordant counts divided by the design effect.
- **Planned comparisons** (whole-home or structural vs room remodel, single-trade finish work vs room remodel, Perplexity vs ChatGPT): supported only if, in each of the three runs, the gap points the same way, its Benjamini-Hochberg p (within that run's three planned comparisons) is under 0.05, and it is at least 15 points. The two category comparisons were not supported: about the same (−2.7 points, −8.1 to +2.6; −2.5 points, −7.8 to +2.8).
- **Which figures may go in a guide.** (a) A planned comparison labelled supported. (b) An unplanned comparison that stays under 0.05 after Benjamini-Hochberg across all 21 comparisons the study ran and points the same way in every run; it is written as found in the data. (c) A single share for an assistant whose run-to-run agreement on that share's own outcome is a kappa of 0.40 or more, or whose share is 100% or 0% in every run. A gap that involves an assistant under 0.40 on the directory outcome is printed with its interval and a note that the exact size is less certain than the direction.

The figures `run.py` checks: Perplexity vs ChatGPT (+53.5 points, supported), Perplexity vs Gemini (+26.7) and ChatGPT vs Gemini (−26.8) on the same prompts; Perplexity answers with a link (100.0%); ChatGPT and Perplexity answers linking a business or brand site (35.3% and 91.1%), with each one's interval, run gaps or run-to-run agreement. All six pass the test; the three that use ChatGPT (Perplexity vs ChatGPT, ChatGPT vs Gemini, ChatGPT's business-or-brand-site share) wait for ChatGPT's run C verdict before they go in a guide.

## Two versions

- **Version (i), the main analysis, used in this folder:** answers that could not be read for intent count as usable when they were parsed (`usable = 1`).
- **Version (ii):** those answers are left out (439 answers, all of them answers without a link to a contractor directory: run C ChatGPT 115, Google AI 173, Gemini 33; runs A and B Google AI re-run answers 25 and 26, Gemini 42 and 25). A figure may go in a guide only if it passes in both versions. Version (ii) moves the same-prompt gaps to +48.8 (Perplexity vs ChatGPT), +20.5 and −27.5, and ChatGPT's business-or-brand-site share to 39.0%; Perplexity has no unread answers. This folder does not mark which answers were unread, so `run.py` checks version (i) only.

## What the data can't show

- **Domain labels were added after the runs.** On 14 December 2026, after collection, 885 sites found in the vertical studies' answers were added to the shared domain map, each labelled by two independent labellers, and two sites were relabelled the same day (birdeye.com to review site, omniestimate.com to ranked list). This folder uses that final map. With the map as it stood when the answers were collected, the figures differ: Perplexity vs ChatGPT +56.8 points (supported both ways), Perplexity vs Gemini +23.5 and ChatGPT vs Gemini −33.3 (both pass both ways), Perplexity answers with a link 100.0% (both ways), Perplexity answers linking a business or brand site 91.2% (run-to-run agreement 0.41, passes both ways). ChatGPT's business-or-brand-site share passes only with the final map: 38.1%, with run-to-run agreement of 0.38, under 0.40.
- **Licence lookups.** The final map counts four state contractor licence lookups (California, Washington, Arizona, Texas) as directories through URL rules. 46 ChatGPT and 2 Gemini answers link a directory only through one of them.
- **Unread answers.** Part of the intent check could not be done (see Two versions). Those answers are judged by their links alone.
- **Perplexity was collected through its Agent API**, not the Perplexity website, in all three runs (`collected_via`). These answers count as Perplexity answers. Wording and links can differ from what the website shows.
- **ChatGPT.** Whether ChatGPT meets the 90% rule in run C also depends on the unread answers (284 to 399 usable of 400; 0 of the 58 read answers without a fitting link failed). Until they are read (after 1 January 2027), the three figures that use ChatGPT stay out of the guides; their values here won't change unless some of those answers fail.
- **Google AI.** Whether Google AI meets the 90% rule in run C depends on the unread answers (197 to 370 usable of 400, about a 56% chance it ends under 360). 127 of its 1,147 usable answers link only through `google.com/goto` redirects whose destination is not stored, so its directory share may be low by up to about 11 points. No figure `run.py` checks uses Google AI.
- **Run B.** Run B's main run ended with status "failed" in OpenLens (no Gemini answers). Gemini's run B answers come from a same-day re-run; the other three assistants' answers from that run are used.
- **Answers vary between runs.** Run-to-run kappa on the directory outcome is 0.03 to 0.31, so the exact size of a gap is less certain than its direction.
- **Business or brand site** depends partly on OpenLens's own domain types (`domain-types.csv`), which keep changing; the types here are frozen as of the 14 December 2026 pull.
- Answers to prompts we wrote, in 10 US cities, in English, over two days. It doesn't show how many people ask AI assistants for contractors, why an assistant links a site, or what homeowners do with the answers.
- Links were extracted by OpenLens's collector and parser. Some may be missing or added.
- Sites are classified by host. A directory site counts as a directory whatever page was linked.
