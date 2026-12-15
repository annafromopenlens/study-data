---
study: AI answers by medical service type (128 prompts, 10 US cities, 3 assistants, three runs, December 2026)
source: own-study-project
customer_data: none
run_dates: 2026-12-10, 2026-12-11
platforms: ChatGPT, Perplexity (through its Agent API), Gemini (US, English)
columns:
  prompts.csv: [category, service, phrasing, city, prompt]
  answers.csv: [platform, collected_via, run, date, category, prompt, outcome, usable, links_directory]
  domain-map.csv: [domain, url_contains, category, note]
---

# Study: AI answers by medical service type

**Question.** When someone asks an AI assistant for medical care in a large US city, how often does the answer link a directory or listing site (Healthgrades, Zocdoc, WebMD's doctor finder, Google Maps and the like)? Does that differ by the kind of care asked for (primary care, office-based specialists, surgeons, hospitals or facilities), and by assistant?

**What we ran.** We wrote 128 prompts: 32 medical services, eight in each of four kinds of care, each asked in two of ten large US cities (Atlanta, Austin, Chicago, Denver, Houston, Los Angeles, New York, Philadelphia, Phoenix, Seattle), in two phrasings ("best {service} in {city}" and "{service} in {city} with good reviews"). Each prompt went to ChatGPT, Perplexity and Gemini three times: runs A and B on 10 December 2026 and run C on 11 December 2026, from the US, in English. Every assistant answered all 128 prompts usably in every run: 1,152 answers. Run A's Gemini answers come from a same-day repeat of the run, which filled the prompts the first pass left without an answer. The prompts and the project belong to OpenLens's own study account. No customer project is involved.

The study plan was written and approved before the first run. This folder is a **reproducibility kit** for the figures that the two guides using the study print, and for the comparisons behind them:

- [ChatGPT Visibility Audit for Medical Practices: 5 Checks to Run in 2027](https://openlens.com/blog/en/why-chatgpt-not-recommending-medical-practice)
- [Which Sites Do AI Assistants Link to When Asked for Medical Specialists?](https://openlens.com/blog/en/do-patients-use-chatgpt-find-specialists)

**Re-run it.** `python3 run.py` loads the CSV files into SQLite, prints every query in `queries.sql`, then computes the shares, gaps, 95% intervals, run-to-run agreement and the Benjamini–Hochberg family in Python, and prints each figure beside the value in the study's data file (`expected.json`) with MATCH or DIFF. Python 3 with the standard library is all you need.

## Files

| File | One row per | Columns |
|---|---|---|
| `prompts.csv` | prompt we wrote (128) | `category` (one of the four kinds of care), `service`, `phrasing` (`best` or `with good reviews`), `city`, `prompt` |
| `answers.csv` | prompt, assistant and run (1,152) | `platform`, `collected_via` (how OpenLens collected the answer), `run` (`A`, `B` or `C`), `date` (the run's day, UTC), `category`, `prompt`, `outcome` (`success` for every row), `usable` (1 = a usable answer; every row is usable), `links_directory` (1 = the answer links at least one directory or listing site) |
| `domain-map.csv` | row of the OpenLens domain map the answers were classified with (178) | `domain`, `url_contains` (a URL rule when filled), `category`, `note` |
| `expected.json` | | the values in the study's data file that `run.py` checks against |

**What the kit can and can't do.** You can rerun every published figure from the recorded outcomes in `answers.csv`: one row per answer, saying whether it linked a directory or listing site. You can't independently verify the original citations from what is public here: the links each answer cited and the answer text are not in this folder, so the outcome of each answer has to be taken as recorded.

## Definitions used

- **Usable answer.** OpenLens parsed the answer and stored it as a success. When a run had a usable answer from its original pass and from a same-day repeat, the original is used.
- **Answer linking a directory.** A usable answer with at least one link whose source type is `directory_or_listing`. The source type is decided from the link's host, in this order: a URL rule in `domain-map.csv` (for example Google Maps links), then the map row for the host, then the row for its registrable domain, then OpenLens's own type for the domain. Image and asset hosts (`not_a_source`) are left out. A type belongs to a domain, not to a page. Hospital and health-system websites are business or brand sites, not directories.
- **practo.com.** The doctor listing site practo.com was not in the map when the runs were classified. It was added as `directory_or_listing` after the runs (it held 1.0% of run C's links). Every published figure, and `links_directory` in `answers.csv`, counts it as a directory: 16 Gemini answers changed from 0 to 1. Without it, the two Gemini gaps are about 4 points larger and the hospital gap pooled over the three assistants is 34.0 points instead of 34.4.
- **Platform share.** Answers linking a directory ÷ answers of that platform, three runs pooled.
- **Category share.** Answers linking a directory ÷ answers in that kind of care, three platforms and three runs pooled (every platform answered every prompt, so this equals the average of the three platforms' shares).
- **95% interval.** Answers about the same service tend to be alike, so they count as fewer independent answers. Each interval uses an effective sample size: answers ÷ design effect, with design effect = 1 + (answers per service − 1) × ICC. ICC is a one-way ANOVA estimate by service on answers centred within run and platform. A share uses a Wilson interval on the effective sample size. A gap between kinds of care uses a Newcombe interval and a two-proportion z-test on the effective sample sizes.
- **Same-prompt gap between two platforms.** Gap = (prompt–run pairs where only the first links a directory − pairs where only the second does) ÷ pairs. The interval allows for clustering by service (12 answers per service per platform: four prompts × three runs); the p-value is an exact McNemar test on counts divided by the design effect.
- **Decision rule for the two planned comparisons** (hospitals or facilities minus office-based specialists; primary care minus office-based specialists). Supported only if, in each of the three runs, the gap points the same way, its Benjamini–Hochberg-adjusted p across the two planned comparisons is under 0.05, and it is at least 15 points.
- **Guide figure test.** (a) a planned comparison labelled supported; (b) an unplanned comparison whose Benjamini–Hochberg-adjusted p across all 16 comparisons the study ran is under 0.05 and that points the same way in all three runs; (c) a single share from a platform whose run-to-run agreement (Cohen's kappa, averaged over the three run pairs) is 0.40 or more.
- **Rounding.** Percentages and points to one decimal.

## Results

| Figure | Value | 95% interval | In the guides |
|---|---|---|---|
| ChatGPT: answers linking a directory | 54.7% (210 of 384) | 43.7% to 65.2% | yes (c) |
| Perplexity (Agent API): answers linking a directory | 81.5% (313 of 384) | 71.4% to 88.6% | yes (c) |
| Gemini: answers linking a directory | 39.1% (150 of 384) | 32.2% to 46.4% | no: run-to-run agreement 0.21 |
| Office-based specialists, three assistants | 68.8% (198 of 288) | 53.3% to 80.9% | yes (a) |
| Hospitals or facilities, three assistants | 34.4% (99 of 288) | 21.6% to 49.9% | yes (a) |
| Hospitals or facilities minus office-based specialists (planned) | −34.4 points | −52.0 to −12.5 | yes (a), supported |
| Hospitals or facilities minus primary care | −29.5 points | −47.8 to −7.6 | yes (b) |
| Hospitals or facilities minus surgeons | −32.3 points | −50.2 to −10.4 | yes (b) |
| Same, ChatGPT only | −42.7 points | −64.1 to −11.4 | yes (b) |
| Same, Perplexity only | −39.6 points | −61.3 to −11.1 | yes (b) |
| Perplexity minus ChatGPT, same prompts | +26.8 points (126 / 23 / 187 / 48) | +17.2 to +36.5 | yes (b) |
| Perplexity minus Gemini, same prompts | +42.4 points | +33.3 to +51.6 | yes (b) |
| ChatGPT minus Gemini, same prompts | +15.6 points | +4.2 to +27.1 | yes (b) |

`run.py` prints all 16 comparisons and 8 shares, including those that don't pass the guide figure test.

## What the data can't show

- It counts where the answers' links point, for prompts we wrote. It does not show how many patients ask AI assistants for care, what they type, what they do next, or why an assistant links what it links.
- It counts directory and listing sites together, not Healthgrades or Zocdoc one by one.
- Two days, ten large US cities, English. Nothing about rural areas, other wordings or change over weeks.
- Perplexity was collected through its Agent API, not its consumer website.
