---
study: Which sources AI assistants link when asked for a financial advisor, CPA or tax professional, by type of advice (400 prompts, 4 assistants, 3 runs, December 2026)
source: own-study-project
customer_data: none
run_date: 2026-12-11 to 2026-12-12
platforms: ChatGPT, Perplexity (Agent API), Google AI, Gemini (US, English)
columns:
  prompts.csv: [category, service, city, phrasing, prompt]
  answers.csv: [platform, collected_via, run, date, category, prompt, outcome, usable]
  links.csv: [platform, run, prompt, url, domain, openlens_domain]
  domain-map.csv: [domain, url_contains, category, note]
  domain-types.csv: [domain, category, kind, note]
---

# Study: which sources AI assistants link when asked for a financial advisor

**Question.** When someone asks an AI assistant for a financial advisor, CPA or tax professional in a US city, how often does the answer link a directory or listing site, and does that depend on the kind of advice asked for, the wording, or the assistant?

**What we ran.** We wrote 400 prompts: 100 kinds of financial or tax help in 4 advice categories (financial planning, wealth management, tax and accounting, advisor for a client group; 25 each). Each was asked in 2 of 10 US cities (New York, Los Angeles, Chicago, Houston, Phoenix, Philadelphia, Austin, Denver, Atlanta, Seattle), in 2 wordings: "best {service} in {city}" and "{service} in {city} with good reviews". Each prompt went to 4 assistants (ChatGPT, Perplexity, Google AI Overviews in Google Search, and Gemini) in 3 runs: run A and run B on 11 December 2026, run C on 12 December 2026. That is 4,800 prompt-assistant-run cells. The prompts and the project belong to OpenLens's own study account. No customer project is involved.

The study plan (questions, sample size, decision rule) was written before the first run. The rules for which figures may go in a guide (below) were set on 11 and 14 December 2026, after the runs.

**Answer text is not in this folder yet.** The answer text could not be read when this folder was built (December 2026). Every figure below is computed from the links, so nothing here depends on the text. The text will be added to `answers.csv` once it can be read, with email addresses removed, and this README will list the new column.

**Re-run it.** `python3 run.py` loads the CSV files into SQLite, runs every query in `queries.sql`, then re-computes every figure the guides may print and every comparison the guide test corrects over, and prints each one beside the value OpenLens published. It ends with the number that match (861 of 861 when this folder was built). Python 3 with the standard library is all you need (about 30 seconds).

## Files

| File | One row per | Columns |
|---|---|---|
| `prompts.csv` | prompt we wrote (400) | `category` (advice category), `service`, `city`, `phrasing` ("best" or "with good reviews"), `prompt` |
| `answers.csv` | prompt, assistant and run (4,800) | `platform`, `collected_via` (how OpenLens collected it), `run` (A, B or C), `date` (day of the run), `category`, `prompt`, `outcome` (see below), `usable` (1 = counts as an answer in version (i)) |
| `links.csv` | link stored with a usable answer (26,879) | `platform`, `run`, `prompt`, `url` (as cited), `domain` (the URL's host, lowercased, without a leading `www.` or `m.`), `openlens_domain` (the domain OpenLens stored for the link, often the registrable domain; used only to look up OpenLens's own domain type) |
| `domain-map.csv` | row of the final OpenLens domain map (14 December 2026) that a link in this study can reach (262) | `domain`, `url_contains` (a URL rule when filled), `category`, `note` |
| `domain-types.csv` | host whose registrable domain is a row of `domain-map.csv`, or stored domain with an OpenLens domain type (2,494) | `domain`, `category`, `kind` (`registrable domain's map row`: matched on `links.domain`; `OpenLens domain type`: matched on `links.openlens_domain`), `note` |

`outcome` values: `answer` (a usable answer, 4,486), `answer_not_read_for_intent` (usable in version (i), left out in version (ii); 266, see Limits), `off_intent` (the only answers were read and did not name a fitting advisor, firm or directory; 23), `no_ai_overview` (Google showed no AI Overview; counts against Google AI; 6), `no_answer` (no usable answer was stored; 19).

In 113 links, an identifier in the URL (a long hexadecimal or UUID string) is replaced with `[id removed]`, as this repository requires. No figure depends on those characters.

## Definitions used

- **Usable answer.** An answer that was parsed and names a fitting advisor, firm or directory, in its text or its links. On Google AI, a prompt with no AI Overview has no usable answer. When an assistant fell under 90% usable answers in a run, its prompts were re-run the same day; a re-run only fills prompts with no usable answer, and the original answer always counts. Most answers to the "CFA" service read CFA as Chick-fil-A; those are `off_intent` or `no_answer`.
- **Link.** One distinct URL stored with a usable answer. Links typed `not_a_source` (image and asset hosts) are left out.
- **Source type.** Decided in this order: a URL rule in `domain-map.csv` (the host or a subdomain of it matches and the URL contains `url_contains`), then the link's host in `domain-map.csv`, then its registrable domain's row in `domain-map.csv`, then OpenLens's own type of the domain it stored for the link, else `unclassified`. So a host row such as adviserinfo.sec.gov or brokercheck.finra.org applies to that host, not to the rest of its registrable domain. A type belongs to a site, not a page.
- **Answer linking a directory.** A usable answer with at least one link typed `directory_or_listing` (for example advisor finders, Yelp, Google Maps, Thumbtack, regulator lookups such as adviserinfo.sec.gov and BrokerCheck, and lawyer and CPA directories). This is the study's main outcome. **Answer linking a business or brand site**: at least one link typed `brand_or_business`. **Answer with a link**: at least one counted link.
- **Share for one assistant.** Answers with the outcome ÷ that assistant's usable answers, three runs pooled.
- **Share for an advice category or wording.** The average of the assistants' shares, each over its own usable answers, so each assistant weighs the same.
- **Same-prompt gap between two assistants.** Over the prompt-runs where both have a usable answer: (first only − second only) ÷ pairs.
- **Most-linked directories.** Usable answers linking a directory site, per assistant; a link's site is its host when that host is a row of `domain-map.csv`, else its registrable domain (so find.wellspent.co counts as wellspent.co).
- **Run-to-run agreement.** Cohen's kappa for one assistant and one outcome, over the prompts usable in both runs, averaged over the three run pairs (A-B, A-C, B-C). When an outcome is 100% (or 0%) in every run, kappa can't be computed and the share counts as fully consistent.

## How the intervals and tests work

The 4,752 usable answers (version (i)) come from 400 prompts repeated over 4 assistants and 3 runs, so they are not independent: answers about the same service, or the same city, tend to be alike. Every interval and test allows for that.

- **Clustering.** For each outcome, the intraclass correlation (one-way ANOVA) is estimated by service and by city, on answers centred within assistant × category. The design effect is 1 + (m − 1) × ICC, where m is the average number of answers per service (or city) in the figure; the larger of the two is used. Shares for a category or wording use the ICC pooled over the assistants; shares for one assistant use that assistant's own ICC.
- **Shares.** 95% Wilson interval on the effective sample size (answers ÷ design effect).
- **Gaps between categories or wordings.** Two-proportion z-test and Newcombe 95% interval on the two effective sample sizes.
- **Same-prompt gaps.** Paired difference with its standard error widened by the design effect (ICC = the mean of the two assistants' own service ICCs, m = pairs per service); exact McNemar test on the discordant counts divided by the design effect.
- **Planned comparisons** (tax and accounting vs financial planning, wealth management vs financial planning, ChatGPT vs Perplexity): supported only if, in each of the three runs, the gap points the same way, its Benjamini-Hochberg p (within that run's planned comparisons) is under 0.05, and it is at least 15 points.
- **Which figures may go in a guide.** (a) A planned comparison labelled supported. (b) An unplanned comparison that stays under 0.05 after Benjamini-Hochberg across every comparison the study ran (21 with four assistants, 16 with Google AI left out, 12 with Perplexity and Gemini only) and points the same way in every run; it is written as found in the data. Category gaps within one assistant stay in the data. (c) A single share for an assistant whose run-to-run agreement on that share's own outcome is a kappa of 0.40 or more, or whose share is 100% or 0% in every run. A same-prompt gap with an assistant whose kappa is under 0.40 is printed with a note that its exact size is less certain than its direction.

## Versions checked

- **Version (i), the main analysis:** the 266 run C answers never read for intent count as usable (`usable = 1`), with their outcome taken from their links.
- **Version (ii):** those answers are left out. ChatGPT then has 305 and Google AI 238 usable answers of 400 in run C, both under the 90% rule.
- `run.py` checks five sets: version (i) and (ii) with all four assistants, both versions with Google AI left out (its run C coverage is unsettled), and version (ii) with the assistants re-chosen by the 90% rule on its own data (Perplexity and Gemini; the ChatGPT vs Perplexity comparison is dropped there, as the plan says).

## What the data can't show

- **Domain labels were added after the runs.** On 14 December 2026, after collection, sites found in the vertical studies' answers were added to the shared domain map, each labelled by two independent labellers, with disagreements settled by the study owner. This folder uses that final map. With the map as it stood when the answers were collected, many figures differ: Perplexity's directory share was 55.5% against 80.7%, and ChatGPT's 24.9% against 61.3%, mainly because adviserinfo.sec.gov, wellspent.co and other advisor finders were not yet labelled directories. The wording gap (+12.3 points against +6.9) and the Perplexity vs Gemini gap (+18.8 against +20.1) pass the guide test on both maps; the ChatGPT vs Google AI and ChatGPT vs Gemini gaps do not hold.
- **Unread answers.** 266 run C answers with no fitting link on the map at collection were not read for intent, because the text could not be read before the call limit (ChatGPT 91, Google AI 151, Gemini 24). They count as usable in version (i) and are left out in version (ii).
- **Perplexity was collected through its Agent API**, not the Perplexity website, in all three runs (`collected_via`). Wording and links can differ from what the website shows.
- **Google AI.** Whether Google AI meets the 90% rule in run C depends on the unread answers (238 to 389 usable of 400), and the same holds for ChatGPT (327 to 396 on this folder's final map, where 22 of its 91 unread answers link a directory, a fitting entity; 305 to 396 on the map at collection). Guide figures that hold only with Google AI or ChatGPT counted are not used.
- **Answers vary between runs.** Run-to-run kappa on the directory outcome is 0.16 to 0.44, so the exact size of a gap is less certain than its direction.
- Answers to prompts we wrote, in 10 US cities, in English, over two days. It doesn't show how many people ask AI assistants for financial advisors, why an assistant links a site, or what people do with the answers.
- Links were extracted by OpenLens's collector and parser. Some may be missing or added.
- Sites are classified by domain. A directory domain counts as a directory whatever page was linked.
