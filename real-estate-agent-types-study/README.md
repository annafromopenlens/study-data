---
study: AI answers by real estate agent type (384 prompts, 10 US cities, 3 assistants, three runs, December 2026)
source: own-study-project
customer_data: none
run_dates: 2026-12-11, 2026-12-12
platforms: ChatGPT, Perplexity (through its Agent API), Gemini (US, English)
columns:
  prompts.csv: [category, service, phrasing, city, prompt]
  answers.csv: [platform, collected_via, run, date, category, prompt, outcome, usable]
  links.csv: [platform, run, prompt, url, domain, openlens_domain]
  domain-map.csv: [domain, url_contains, category, note]
  domain-types.csv: [domain, category, note]
---

# Study: AI answers by real estate agent type

**Question.** When someone asks an AI assistant for a real estate agent in a large US city, how often does the answer link a directory or listing site (Zillow, Realtor.com, Homes.com, HAR, LoopNet and the like)? Does that differ by the kind of agent asked for (buyer's agents, seller's agents, property specialists, commercial agents), and by assistant?

**What we ran.** We wrote 384 prompts: 96 kinds of agent, 24 in each of four categories, each asked in two of ten large US cities (New York, Los Angeles, Chicago, Houston, Phoenix, Philadelphia, Austin, Denver, Atlanta, Seattle), in two phrasings ("best {kind of agent} in {city}" and "{kind of agent} in {city} with good reviews"). Each prompt went to ChatGPT, Perplexity and Gemini three times: runs A and B on 11 December 2026 and run C on 12 December 2026, from the US, in English. A platform that answered fewer than 90% of the prompts usably in a run was asked again the same day; a repeat only filled prompts still without a usable answer. The prompts and the project belong to OpenLens's own study account. No customer project is involved.

The study plan was written and approved before the first run. This folder is a re-run kit for the figures the two guides that use the study print, and for the comparisons behind them.

**Re-run it.** `python3 run.py` loads the CSV files into SQLite, runs every query in `queries.sql`, then computes the shares, gaps, 95% intervals, run-to-run agreement and the Benjamini–Hochberg family in Python, and prints each figure beside the value in the study's data file with MATCH or DIFF. Python 3 with the standard library is all you need. The queries use one helper function, `parent_domain`, that `run.py` defines; to run `queries.sql` in another SQLite tool, define it the same way (see `run.py`).

## Files

| File | One row per | Columns |
|---|---|---|
| `prompts.csv` | prompt we wrote (384) | `category` (one of the four agent categories), `service` (the kind of agent), `phrasing` (`best` or `with good reviews`), `city`, `prompt` |
| `answers.csv` | prompt, assistant and run (3,456) | `platform`, `collected_via` (how OpenLens collected the answer), `run` (`A`, `B` or `C`), `date` (day of the answer, UTC; the run's day when there is no usable answer), `category`, `prompt`, `outcome` (see below), `usable` (1 = a usable answer) |
| `links.csv` | link OpenLens stored with a usable answer (22,906) | `platform`, `run`, `prompt`, `url` (as cited, with long ID strings replaced by `[id removed]`), `domain` (the URL's host, lower case, without a leading `www.` or `m.`), `openlens_domain` (the domain OpenLens stored for the link, often the registrable domain; used only to look up OpenLens's own domain type) |
| `domain-map.csv` | row of the shared OpenLens domain map that a link in this study can reach (202) | `domain`, `url_contains` (a URL rule when filled), `category`, `note` |
| `domain-types.csv` | stored domain (`links.openlens_domain`) of a link whose host the map doesn't cover | `domain`, `category` (OpenLens's own type for the domain, translated to the map's categories), `note` |

`outcome` is one of:
- `success`: a usable answer, checked for the intent rule.
- `success, intent not read`: a usable answer whose fit to the prompt could not be read (see "Unread answers"). Version (i) of every figure keeps it; version (ii) leaves it out.
- `no usable answer`: no usable answer was stored for the prompt in that run, after the same-day repeats.
- `no usable answer (intent check failed)`: the only answer stored did not name a fitting agent, team, brokerage or agent directory.

**No answer text yet.** `answers.csv` has no answer text. The OpenLens call limit was used up when the runs were checked, so the full text of every answer could not be read and screened before publication. The text will be added once it can be read; every figure here is built from links and needs no text.

## Definitions used

- **Usable answer.** OpenLens parsed the answer, and it named at least one fitting agent, team, brokerage or agent directory in its text or its links. When a run had a usable answer from its original pass and from a same-day repeat, the original is used.
- **Link.** One distinct URL in one usable answer (compared in lower case).
- **Source type.** Decided from the link's own host, in this order: a URL rule in `domain-map.csv` (the host is the rule's domain or a subdomain of it, and the URL contains `url_contains`, for example Google Maps links; case is ignored), then the map row for the host itself (so a subdomain row such as `reviews.birdeye.com` or `realestate.usnews.com` applies), then the row for the host's parent domain, then OpenLens's own type of the domain it stored for the link (`domain-types.csv`, matched on `openlens_domain`), else `unclassified`. Image and asset hosts (`not_a_source`) are left out. A type belongs to a domain, not to a page.
- **Answer linking a directory.** A usable answer with at least one link of type `directory_or_listing`. **Answer linking a business or brand site:** at least one link of type `brand_or_business` (brokerages, agent teams and other companies, not only the agent's own website). **Answer with at least one link:** any link that is not `not_a_source`.
- **Platform share.** Answers with the outcome ÷ usable answers of that platform, three runs pooled.
- **Category share.** The average of the three platforms' shares, so each platform weighs the same.
- **95% interval.** Answers about the same kind of agent, or the same city, tend to be alike, so they count as fewer independent answers. Each interval uses an effective sample size: answers ÷ design effect, with design effect = 1 + (answers per cluster − 1) × ICC, the larger of the kind-of-agent and city versions. ICC is a one-way ANOVA estimate on answers centred within platform and category. A share uses a Wilson interval on the effective sample size. A gap between categories uses a Newcombe interval and a two-proportion z-test on the effective sample sizes.
- **Same-prompt gap between two platforms.** Only prompt–run pairs both platforms answered usably. Gap = (pairs where only the first links a directory − pairs where only the second does) ÷ pairs. The interval allows for clustering by kind of agent (the mean of the two platforms' own ICCs); the p-value is an exact McNemar test on counts divided by the design effect.
- **Decision rule for the three planned comparisons** (seller's minus buyer's agents, commercial minus buyer's agents, Perplexity minus ChatGPT on the same prompts). Supported only if, in each of the three runs, the gap points the same way, its Benjamini–Hochberg-adjusted p across the three planned comparisons is under 0.05, and it is at least 15 points.
- **Guide figure test.** (a) a planned comparison labelled supported; (b) an unplanned comparison whose Benjamini–Hochberg-adjusted p across all 16 comparisons the study ran is under 0.05 and that points the same way in all three runs; (c) a single share from a platform whose run-to-run agreement on that share's own outcome (Cohen's kappa, averaged over the three run pairs) is 0.40 or more. A share that is 100% (or 0%) in all three runs counts as fully consistent.
- **Rounding.** Percentages and points to one decimal.

## What the data can't show

- It counts where the answers' links point, for prompts we wrote. It does not show how many people ask AI assistants for real estate agents, what they type, or why an assistant links what it links.
- Two days, ten large US cities, English. Nothing about rural areas, other wordings or change over weeks.
- **Domain labels changed after the runs.** 885 rows were added to the domain map on 14 December 2026, after collection, each labelled by two independent labellers with disagreements settled by a third person; two rows were corrected the same day in review (birdeye.com from business site to review site, omniestimate.com from directory to ranked list). The files here use the final map. Several category results differ on the map as it stood when the answers were collected; the study's data files keep those figures beside these.
- **Unread answers.** 72 usable answers (Gemini 18, 28 and 14 in runs A, B and C; ChatGPT 12 in run C) could not be read for the intent rule. Run C and the Gemini repeats were screened on links only. `run.py` shows every figure with these answers kept (version i) and left out (version ii).
- **Perplexity** answers came through Perplexity's Agent API, not the Perplexity website (`collected_via`). Wording and links can differ from what the website shows.
- **Google AI** (AI Overviews in Google Search) is in no figure and not in these files.
- Links were extracted by OpenLens's parser. Some may be missing or added. A domain's type comes from the map or from OpenLens's own type for the domain, not from reading each page. Sites are classified by host.
- In `links.csv`, strings of 24 or more hexadecimal characters, UUIDs and email addresses inside URLs are replaced, so two such URLs in one answer can look identical. No source type depends on the replaced part.
