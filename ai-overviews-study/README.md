---
study: Which sites appear beside Google AI Overviews (200 local searches)
source: own-study-project
customer_data: none
run_date: 2026-12-02
platform: Google AI (US, English)
columns:
  answers.csv: [service, prompt, usable]
  links.csv: [service, prompt, url, domain]
  domain-map.csv: [domain, url_contains, category, note]
  domain-types.csv: [domain, category, note]
---

# Study: which sites appear beside Google AI Overviews

**Question.** When OpenLens captured a Google AI Overview for a local service search, which kinds of sites did the links stored beside it point to?

**What we ran.** One run on 2 December 2026, from the US, in English: 200 Google searches. That is 10 local services in 10 US cities, each phrased two ways ("best <service> in <city>" and "<service> near <city>"). The searches and the project belong to OpenLens's own study account. No customer project is involved.

**Re-run it.** `python3 run.py` loads the four CSV files into SQLite and runs every query in `queries.sql`. Python 3 with the standard library is all you need. Or open `queries.sql` in any SQLite tool; the queries after `setup` can be run one by one.

## Files

| File | One row per | Columns |
|---|---|---|
| `answers.csv` | search that returned an answer (196 of the 200) | `service`, `prompt`, `usable` (1 = parsed and an AI Overview was captured) |
| `links.csv` | distinct link recorded in a usable answer (315) | `service`, `prompt`, `url`, `domain` (the domain as stored) |
| `domain-map.csv` | domain (shared map used for every OpenLens study) | `domain`, `url_contains`, `category`, `note` |
| `domain-types.csv` | domain not in the map | `domain`, `category`, `note` (OpenLens's own type for the domain) |

## Definitions used

- **Usable answer.** The answer was parsed and Google showed an AI Overview. Four stored answers had no AI Overview and four searches returned no answer, so 192 of 200 searches (96%) are usable.
- **Share of answers.** Usable answers that link a source type at least once, divided by all 192 usable answers. One answer can link several types, so the shares add to more than 100%.
- **Link.** One distinct URL in one usable answer. **Share of links** divides by all 315 links.
- **Source type.** Decided in this order: a URL rule (Google Maps links, Wirecutter), then the domain map (the domain, then its parent domain), then `domain-types.csv`, else `unclassified`. A type belongs to a domain, not to a page.
- **Homepage link.** A URL with no path beyond `/`.
- **Rounding.** Whole numbers, or one decimal below 10%.

## What the data can't show

- One run, US, English. A second run may differ.
- The links were extracted by a language model that reads Google's reference list and the overview text. Some may be missing, added or shortened to a homepage.
- 111 of the 192 usable answers (58%) have no stored links. We can't tell whether Google showed none or the capture returned none.
- The counts describe links OpenLens stored, not what Google itself linked or recommended.
- The sites are classified by domain. A directory domain counts as a directory whatever page was linked.
