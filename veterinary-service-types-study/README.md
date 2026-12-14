---
study: Which sources AI assistants link when asked for a vet, by type of vet care (240 prompts, 4 assistants, 3 runs, December 2026)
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

# Study: which sources AI assistants link when asked for a vet

**Question.** When someone asks an AI assistant for a vet in a US city, how often does the answer link a directory or listing site, and does that depend on the kind of vet care asked for, the wording, or the assistant?

**What we ran.** We wrote 240 prompts: 60 vet services in 4 care categories (everyday care, emergency and urgent care, species-specific care, specialist referral; 15 services each). Each service was asked in 2 of 10 US cities (New York, Los Angeles, Chicago, Houston, Phoenix, Philadelphia, Austin, Denver, Atlanta, Seattle), in 2 wordings: "best {service} in {city}" and "{service} in {city} with good reviews". Each prompt went to 4 assistants (ChatGPT, Perplexity, Google AI Overviews in Google Search, and Gemini) in 3 runs: run A and run B on 11 December 2026, run C on 12 December 2026. That is 2,880 prompt-assistant-run cells. The prompts and the project belong to OpenLens's own study account. No customer project is involved.

The study plan (questions, sample size, decision rule) was written and approved before the first run. The rules for which figures may go in a guide (below) were set on 11 December 2026, after the runs.

**Answer text is not in this folder yet.** The answer text could not be read when this folder was built (December 2026). Every figure below is computed from the links, so nothing here depends on the text. The text will be added to `answers.csv` once it can be read, with email addresses removed, and this README will list the new column.

**Re-run it.** `python3 run.py` loads the CSV files into SQLite, runs every query in `queries.sql`, then re-computes every figure the guides may print and every comparison the guide test corrects over, and prints each one beside the value OpenLens published. It ends with the number that match. Python 3 with the standard library is all you need (about 10 seconds).

## Files

| File | One row per | Columns |
|---|---|---|
| `prompts.csv` | prompt we wrote (240) | `category` (care category), `service`, `city`, `phrasing` ("best" or "with good reviews"), `prompt` |
| `answers.csv` | prompt, assistant and run (2,880) | `platform`, `collected_via` (how OpenLens collected it), `run` (A, B or C), `date` (day of the run), `category`, `prompt`, `outcome` (see below), `usable` (1 = counts as an answer in version (i)) |
| `links.csv` | link stored with a usable answer (15,726) | `platform`, `run`, `prompt`, `url` (as cited), `domain` (the URL's host, lowercased, without a leading `www.` or `m.`), `openlens_domain` (the domain OpenLens stored for the link, often the registrable domain; used only to look up OpenLens's own domain type) |
| `domain-map.csv` | row of the final OpenLens domain map (14 December 2026) that a link in this study can reach (219) | `domain`, `url_contains` (a URL rule when filled), `category`, `note` |
| `domain-types.csv` | type used when no row of `domain-map.csv` matches the host (1,087) | `domain`, `category`, `kind` (`registrable domain's map row`: a host whose registrable domain is a map row, matched on `links.domain`; `OpenLens domain type`: OpenLens's own type of a stored domain, matched on `links.openlens_domain`), `note` |

`outcome` values: `answer` (a usable answer), `answer_not_read_for_intent` (usable in version (i), left out in version (ii); see Limits), `off_intent` (the only answers were read and did not name a vet, clinic or vet directory), `no_ai_overview` (Google showed no AI Overview; counts against Google AI), `no_answer` (no usable answer was stored).

In 100 links, an identifier in the URL (a long hexadecimal or UUID string) is replaced with `[id removed]`, as this repository requires. No figure depends on those characters.

## Definitions used

- **Usable answer.** An answer that was parsed and names a vet, clinic or vet directory, in its text or its links. On Google AI, a prompt with no AI Overview has no usable answer. When an assistant fell under 90% usable answers in a run, its prompts were re-run the same day; a re-run only fills prompts with no usable answer, and the original answer always counts.
- **Link.** One distinct URL stored with a usable answer. Links typed `not_a_source` (image and asset hosts) are left out.
- **Source type.** Decided from the link's own host, in this order: a URL rule in `domain-map.csv` (the host is the rule's domain or a subdomain of it, and the URL contains `url_contains`; case is ignored), then the host itself in `domain-map.csv` (so a subdomain row such as `reviews.birdeye.com` or `local.yahoo.com` applies), then the host's registrable domain in `domain-map.csv`, then OpenLens's own type of the domain it stored for the link, else `unclassified`. A type belongs to a site, not a page.
- **Answer linking a directory.** A usable answer with at least one link typed `directory_or_listing`. This is the study's main outcome. **Answer linking a business or brand site**: at least one link typed `brand_or_business` (a clinic's own site, a chain or a brand). **Answer with a link**: at least one counted link.
- **Share for one assistant.** Answers with the outcome ÷ that assistant's usable answers, three runs pooled.
- **Share for a care category or wording.** The average of the four assistants' shares, each over its own usable answers, so each assistant weighs the same.
- **Same-prompt gap between two assistants.** Over the prompt-runs where both have a usable answer: (first only − second only) ÷ pairs.
- **Run-to-run agreement.** Cohen's kappa for one assistant and one outcome, over the prompts usable in both runs, averaged over the three run pairs (A-B, A-C, B-C). When an outcome is 100% (or 0%) in every run, kappa can't be computed and the share counts as fully consistent.

## How the intervals and tests work

The 2,851 usable answers come from 240 prompts repeated over 4 assistants and 3 runs, so they are not independent: answers about the same service, or the same city, tend to be alike. Every interval and test allows for that.

- **Clustering.** For each outcome, the intraclass correlation (one-way ANOVA) is estimated by service and by city, on answers centred within assistant × category. The design effect is 1 + (m − 1) × ICC, where m is the average number of answers per service (or city) in the figure; the larger of the two is used. Shares for a care category or wording use the ICC pooled over the assistants; shares for one assistant use that assistant's own ICC.
- **Shares.** 95% Wilson interval on the effective sample size (answers ÷ design effect).
- **Gaps between categories or wordings.** Two-proportion z-test and Newcombe 95% interval on the two effective sample sizes.
- **Same-prompt gaps.** Paired difference with its standard error widened by the design effect (ICC = the mean of the two assistants' own service ICCs, m = pairs per service); exact McNemar test on the discordant counts divided by the design effect.
- **Planned comparisons** (everyday vs specialist referral, everyday vs emergency, Perplexity vs ChatGPT): supported only if, in each of the three runs, the gap points the same way, its Benjamini-Hochberg p (within that run's three planned comparisons) is under 0.05, and it is at least 15 points.
- **Which figures may go in a guide.** (a) A planned comparison labelled supported. (b) An unplanned comparison that stays under 0.05 after Benjamini-Hochberg across every comparison the study ran (21 here, 16 with Google AI left out) and points the same way in every run; it is written as found in the data. Category gaps within one assistant stay in the data. (c) A single share for an assistant whose run-to-run agreement on that share's own outcome is a kappa of 0.40 or more, or whose share is 100% or 0% in every run.

## Two versions

- **Version (i), the main analysis:** the 84 run C answers never read for intent count as usable (`usable = 1`).
- **Version (ii):** those answers are left out. Google AI then has 158 usable answers of 240 in run C, under the 90% rule, so version (ii) is run twice: with all four assistants, and with Google AI left out of every run. `run.py` checks all three.

## What the data can't show

- **Domain labels were added after the runs.** On 14 December 2026, after collection, sites found in the vertical studies' answers were added to the shared domain map, each labelled by two independent labellers. This folder uses that final map. With the map as it stood when the answers were collected, some figures differ: the gaps between species-specific care and emergency or everyday care were 2.4 and 3.3 points and not significant, against 19.1 and 13.3 points with the final map. The Perplexity vs ChatGPT gap (50.5 points) and the wording gap (6.6 points) hold both ways.
- **Unread answers.** 84 run C answers with no link to a vet, clinic or vet directory were not read for intent (Google AI 73, Gemini 8, ChatGPT 3), and neither were 22 run B Gemini answers. They count as usable in version (i).
- **Perplexity was collected through its Agent API**, not the Perplexity website, in all three runs (`collected_via`). Wording and links can differ from what the website shows.
- **Google AI.** Whether Google AI meets the 90% rule in run C depends on the unread answers (158 to 231 usable of 240). 83 of its answers carry `google.com/goto` redirect links whose destination is not stored, so its directory share may be low. Guide figures that hold only with Google AI counted are not used.
- **Answers vary between runs.** Run-to-run kappa on the directory outcome is 0.07 to 0.32, so the exact size of a gap is less certain than its direction.
- Answers to prompts we wrote, in 10 US cities, in English, over two days. It doesn't show how many people ask AI assistants for vets, why an assistant links a site, or what pet owners do with the answers.
- Links were extracted by OpenLens's collector and parser. Some may be missing or added.
- Sites are classified by host. A directory site counts as a directory whatever page was linked.
