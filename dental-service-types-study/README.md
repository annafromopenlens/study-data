---
study: How often AI answers link a directory or a business site when asked for a dentist, by type of dental need (336 prompts, 4 assistants, 3 runs, December 2026)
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

# Study: how often AI answers link a directory or a business site when asked for a dentist

**Question.** When someone asks an AI assistant for a dentist in a US city, how often does the answer link a directory or listing site, or a business or brand site? Does that depend on the kind of dentist asked for, the wording, or the assistant?

**What we ran.** We wrote 336 prompts: 84 kinds of dentist in 4 prompt categories of 21 each:

- **Everyday and patient-fit** (for example "family dentist", "Spanish-speaking dentist", "fear-free dentist")
- **Treatment named** (for example "implant dentist", "Invisalign dentist", "root canal dentist")
- **Urgent or low-cost** (for example "emergency dentist", "weekend dentist", "sliding-scale dentist")
- **Insurer named** (for example "Delta Dental dentist", "Medicaid dentist", "Cigna dentist")

Each kind was asked in 2 of 10 US cities (New York, Los Angeles, Chicago, Houston, Phoenix, Philadelphia, Austin, Denver, Atlanta, Seattle), in 2 wordings: "best {service} in {city}" and "{service} in {city} with good reviews". Each prompt went to 4 assistants (ChatGPT, Perplexity, Google AI Overviews in Google Search, and Gemini) in 3 runs: run A and run B on 11 December 2026, run C on 12 December 2026. That is 4,032 prompt, assistant and run combinations.

The study plan (questions, sample size, comparisons, decision rule) was approved on 11 December 2026, before the first run. The rules for which figures may go in a guide (below) were set after the runs; the last of them were settled on 14 December 2026.

**Answer text is not in this folder yet.** The answer text could not be read when this folder was built (December 2026). Every figure below is computed from the links, so nothing here depends on the text. The text will be added to `answers.csv` once it can be read, with email addresses removed, and this README will list the new column.

**Re-run it.** `python3 run.py` loads the CSV files into SQLite, runs every query in `queries.sql`, then re-computes every figure the guides may print and every comparison the guide test corrects over, and prints each one beside the value OpenLens published. It ends with the number that match (419 of 419 when this folder was built). Python 3 with the standard library is all you need (about 15 seconds).

## Files

| File | One row per | Columns |
|---|---|---|
| `prompts.csv` | prompt we wrote (336) | `category` (prompt category), `service` (the kind of dentist), `city`, `phrasing` ("best" or "with good reviews"), `prompt` |
| `answers.csv` | prompt, assistant and run (4,032) | `platform`, `collected_via` (how OpenLens collected it), `run` (A, B or C), `date` (day of the run), `category`, `prompt`, `outcome` (see below), `usable` (1 = counts as an answer in version (i)) |
| `links.csv` | link stored with a usable answer (20,389) | `platform`, `run`, `prompt`, `url` (as cited), `domain` (the URL's host, lowercased, without a leading `www.` or `m.`), `openlens_domain` (the domain OpenLens stored for the link, often the registrable domain; used only to look up OpenLens's own domain type) |
| `domain-map.csv` | row of the final OpenLens domain map (14 December 2026) that a link in this study can reach (292) | `domain`, `url_contains` (a URL rule when filled), `category`, `note` |
| `domain-types.csv` | type used when no row of `domain-map.csv` matches the host (2,475) | `domain`, `category`, `kind` (`registrable domain's map row`: a host whose registrable domain is a map row, matched on `links.domain`; `OpenLens domain type`: OpenLens's own type of a stored domain, matched on `links.openlens_domain`), `note` |

`outcome` values: `answer` (a usable answer), `answer_not_read_for_intent` (usable in version (i), left out in version (ii); see "Two versions"), `off_intent` (the only answers were read and did not name a dentist, practice, clinic or dental directory), `no_ai_overview` (Google showed no AI Overview; counts against Google AI), `no_answer` (no usable answer was stored).

In 262 links, an identifier in the URL (a long hexadecimal or UUID string) is replaced with `[id removed]`, as this repository requires. No figure depends on those characters.

## Definitions used

- **Usable answer.** An answer that was parsed and names a dentist, practice, clinic or dental directory, in its text or its links. On Google AI, a prompt with no AI Overview has no usable answer. When an assistant fell under 90% usable answers in a run, its prompts were re-run the same day; a re-run only fills prompts with no usable answer, and the original answer always counts.
- **Link.** One distinct URL stored with a usable answer. Links typed `not_a_source` (image and asset hosts) are left out.
- **Source type.** Decided from the link's own host, in this order: a URL rule in `domain-map.csv` (the host is the rule's domain or a subdomain of it, and the URL contains `url_contains`; case is ignored), then the host itself in `domain-map.csv` (so a subdomain row such as `doctor.webmd.com` applies), then the host's registrable domain in `domain-map.csv`, then OpenLens's own type of the domain it stored for the link, else `unclassified`. A type belongs to a site, not a page.
- **Answer linking a directory.** A usable answer with at least one link typed `directory_or_listing`. This is the study's main outcome. **Answer linking a business or brand site**: at least one link typed `brand_or_business` (a practice's own site, a dental chain or a brand). **Answer with a link**: at least one counted link.
- **Share for one assistant.** Answers with the outcome ÷ that assistant's usable answers, three runs pooled.
- **Share for a prompt category or wording.** The average of the assistants' shares, each over its own usable answers, so each assistant weighs the same.
- **Same-prompt gap between two assistants.** Over the prompt-runs where both have a usable answer: (first only − second only) ÷ pairs.
- **Run-to-run agreement.** Cohen's kappa for one assistant and one outcome, over the prompts usable in both runs, averaged over the three run pairs (A-B, A-C, B-C). When an outcome is 100% (or 0%) in every run, kappa can't be computed and the share counts as fully consistent.

## How the intervals and tests work

The 3,982 usable answers come from 336 prompts repeated over 4 assistants and 3 runs, so they are not independent: answers about the same kind of dentist, or the same city, tend to be alike. Every interval and test allows for that.

- **Clustering.** For each outcome, the intraclass correlation (one-way ANOVA) is estimated by service and by city, on answers centred within assistant × category. The design effect is 1 + (m − 1) × ICC, where m is the average number of answers per service (or city) in the figure; the larger of the two is used. Shares for a prompt category or wording use the ICC pooled over the assistants; shares for one assistant use that assistant's own ICC.
- **Shares.** 95% Wilson interval on the effective sample size (answers ÷ design effect).
- **Gaps between prompt categories.** Two-proportion z-test and Newcombe 95% interval, with the larger of the two categories' design effects used for both sides (as the plan sets). **Gaps between wordings** use each side's own design effect.
- **Same-prompt gaps.** Paired difference with its standard error widened by the design effect (ICC = the mean of the two assistants' own service ICCs, m = pairs per service); exact McNemar test on the discordant counts divided by the design effect.
- **Planned comparisons** (urgent or low-cost vs everyday and patient-fit, treatment named vs everyday and patient-fit, Perplexity vs ChatGPT): supported only if, in each of the three runs, the gap points the same way, its Benjamini-Hochberg p (within that run's three planned comparisons) is under 0.05, and it is at least 15 points. A planned category comparison is also held to the plan's floor: every kept assistant needs 76 of 84 usable answers in both categories in every run.
- **Which figures may go in a guide.** (a) A planned comparison labelled supported. (b) An unplanned comparison that stays under 0.05 after Benjamini-Hochberg across every comparison the study ran (21 here) and points the same way in every run; it is written as found in the data. Category gaps within one assistant stay in the data. (c) A single share for an assistant whose run-to-run agreement on that share's own outcome is a kappa of 0.40 or more, or whose share is 100% or 0% in every run. A gap that involves an assistant under a directory kappa of 0.40 is printed only with its 95% interval and a note that the assistant's answers varied a lot between runs.
- **Publish-ready.** A figure goes in a guide only if it passes the same test in version (i) and in both forms of version (ii) (below). Five passed: the insurer-named category minus each of the other three (+24.6, +35.9 and +34.5 points; test (b), with the note), Perplexity minus Gemini on the same prompts (+40.8 points; test (b), with the note), and Perplexity's share of answers linking a business or brand site (92.2%, 915 of 992; test (c), kappa 0.51). The planned Perplexity vs ChatGPT gap (+33.7 points) is supported in version (i) but has no test in version (ii) with assistants re-chosen, because ChatGPT is left out there.

## Two versions

- **Version (i), the main analysis:** answers never read for intent count as usable (`usable = 1`, outcome `answer_not_read_for_intent`).
- **Version (ii):** those answers are left out, and a same-day re-run answer that was read fills the prompt where one exists. It is run with all four assistants, and with the assistants re-chosen by the 90% rule (ChatGPT and Google AI fall under 90% in run C and are left out of every run).
- `run.py` re-computes version (i) and version (ii) with assistants re-chosen. Version (ii) with all four assistants is not re-computed here: it uses 44 run A Google AI re-run answers that fill unread prompts, and this folder keeps one answer per prompt, assistant and run. Those results are in OpenLens's study files.

## What the data can't show

- **Domain labels were changed after the runs.** On 14 December 2026, after collection, sites found in the vertical studies' answers were added to the shared domain map, each labelled by two independent labellers (agreement on directory or not: Cohen's kappa 0.81; on the full label: kappa 0.78). Later relabels moved birdeye.com (not its blog) from business site to review site, omniestimate.com from directory to ranked list and findcpa.co from business site to directory; omniestimate.com and findcpa.co are not linked in this study. This folder uses that final map. With the map as it stood when the answers were collected, the publish-ready figures are: insurer named minus everyday and patient-fit +24.6 points, minus treatment named +38.2, minus urgent or low-cost +48.5; Perplexity minus Gemini +30.2; Perplexity's business-site share 94.2%. Each passes the guide test under both maps.
- **Unread answers.** Some answers had no link to a dentist, practice, clinic or dental directory, and their text could not be read for intent before this folder was built: run A ChatGPT 31, Google AI 65 (44 of them filled by a read same-day re-run), Gemini 33; run B Google AI 23, Gemini 29; run C ChatGPT 56, Google AI 116, Gemini 13, Perplexity 1. They count as usable in version (i).
- **Perplexity was collected through its Agent API**, not the Perplexity website, in all three runs (`collected_via`). Wording and links can differ from what the website shows.
- **Google AI.** Whether Google AI meets the 90% rule in run C depends on the unread answers (198 to 314 usable of 336). 110 of its answers carry `google.com` redirect links whose destination is not stored, so its directory share may be low.
- **Ranked lists.** Three "best dentists in {city}" sites (dentistsranked.com, dentistshortlist.com, toprateddentist.com) are labelled ranked list, not directory. They are the largest non-directory sources in the study. Labelled as directories, the insurer-named gaps would be +22.3, +26.8 and +23.3 points, and each would still pass the guide test; Perplexity minus Gemini stays +40.8, and Perplexity's business-site share does not change.
- **Answers vary between runs.** Run-to-run kappa on the directory outcome is 0.21 to 0.38, so the exact size of a gap is less certain than its direction.
- Answers to prompts we wrote, in 10 US cities, in English, over two days. It doesn't show how many people ask AI assistants for dentists, why an assistant links a site, or what patients do with the answers.
- Links were extracted by OpenLens's collector and parser. Some may be missing or added.
- Sites are classified by host. A directory site counts as a directory whatever page was linked.
