---
study: Which sources AI assistants cite when asked for a remodeling contractor (50 prompts, 10 US cities, December 2026)
source: own-study-project
customer_data: none
run_date: 2026-12-06
platforms: ChatGPT, Google AI, Perplexity, Gemini (US, English)
columns:
  prompts.csv: [topic, prompt]
  answers.csv: [platform, collected_via, date, topic, prompt, outcome, usable, answer_text]
  links.csv: [platform, prompt, url, domain]
  mentions.csv: [platform, prompt, brand, position]
  brands.csv: [brand]
  domain-map.csv: [domain, url_contains, category, note]
  domain-types.csv: [domain, category, note]
---

# Study: which sources AI assistants cite when asked for a remodeling contractor

**Question.** When someone asks an AI assistant to find remodeling contractors in a US city, which kinds of sites does the answer link to, and which directories does it name?

**What we ran.** One run on 6 December 2026, from the US, in English. We wrote 50 prompts: 5 phrasings, each asked for 10 cities (New York, Los Angeles, Chicago, Houston, Phoenix, Philadelphia, Austin, Denver, Atlanta, Seattle). Each prompt went to 4 assistants: ChatGPT, Google AI (AI Overviews in Google Search), Perplexity and Gemini. The prompts and the project belong to OpenLens's own study account. No customer project is involved.

The 5 phrasings (one topic each):

- Affordable remodeler (for example "affordable remodeler with good reviews in Atlanta, GA")
- Bathroom remodel (for example "who should I hire for a bathroom remodel in Atlanta, GA")
- Home addition contractor (for example "licensed contractor for a home addition in Atlanta, GA")
- Kitchen remodeling contractor (for example "best kitchen remodeling contractor in Atlanta, GA")
- Most trusted general contractor (for example "most trusted general contractor in Atlanta, GA")

**Coverage.** Usable answers per assistant: ChatGPT 50 of 50, Google AI 46 of 50, Perplexity 50 of 50, Gemini 50 of 50. Google showed no AI Overview for one prompt ("who should I hire for a bathroom remodel in Chicago, IL"); it is kept in `answers.csv` with `usable = 0`. Every other gap is a prompt with no stored answer.

**Re-run it.** `python3 run.py` loads the CSV files into SQLite and runs every query in `queries.sql`. Python 3 with the standard library is all you need. Or open `queries.sql` in any SQLite tool and run the queries after `setup` one by one. The answer text is in `answers.csv` for anything SQL can't count.

## Files

| File | One row per | Columns |
|---|---|---|
| `prompts.csv` | prompt we wrote (50) | `topic`, `prompt` |
| `answers.csv` | answer stored for a prompt on one assistant (197) | `platform`, `collected_via` (how OpenLens collected it), `date`, `topic`, `prompt`, `outcome`, `usable` (1 = parsed answer), `answer_text` (the answer as captured; email addresses replaced with `[email removed]`) |
| `links.csv` | link OpenLens stored with an answer (859) | `platform`, `prompt`, `url`, `domain` (the domain as stored) |
| `mentions.csv` | tracked brand named in an answer | `platform`, `prompt`, `brand`, `position` (1 = named first) |
| `brands.csv` | brand we tracked (6) | `brand` (Angi, BBB, HomeAdvisor, Houzz, Thumbtack, Yelp) |
| `domain-map.csv` | domain (shared map used for every OpenLens study) | `domain`, `url_contains`, `category`, `note` |
| `domain-types.csv` | cited domain the map doesn't cover | `domain`, `category`, `note` (OpenLens's own type for the domain) |

## Definitions used

- **Usable answer.** The answer was parsed and, on Google AI, an AI Overview was shown. Answers that aren't usable never enter a base.
- **Citation (link).** One distinct URL in one usable answer. The same URL twice in one answer counts once.
- **Domain.** The host, lowercased, without a leading `www.` or `m.`.
- **Source type.** Decided in this order: a URL rule (Google Maps links, Wirecutter), then the domain map (the domain, then its parent domain), then `domain-types.csv`, else `unclassified`. Image and asset hosts are `not_a_source` and left out. A type belongs to a domain, not to a page.
- **Share of citations.** Citations of a source type ÷ all citations, per assistant.
- **Share of answers.** Usable answers that link a source type at least once ÷ usable answers, per assistant. One answer can link several types, so these shares add to more than 100%.
- **All assistants.** The average of the four assistants' shares, so each assistant weighs the same.
- **Answer with links.** A usable answer with at least one citation. **Links per answer** = citations ÷ answers with links.
- **Homepage link.** A URL whose path is empty or `/` (query string and fragment ignored).
- **Named (visibility).** Usable answers naming a tracked brand ÷ usable answers. **Named first**: the brand is the first named. **Share of voice**: answers naming the brand ÷ the sum over all tracked brands of answers naming them.
- **Rounding.** The queries keep two decimals. Published copy uses whole percentages, or one decimal below 10%.

## What the data can't show

- One run, one day, US, English, 10 cities. A second run may differ.
- It describes answers to prompts we wrote, not how many people ask AI assistants for remodeling contractors.
- Links and brand mentions were extracted from each answer by OpenLens's parser. Some may be missing or added. A Google AI link list can be shortened to a homepage.
- Perplexity answers were collected through Perplexity's Agent API, not the Perplexity website (`collected_via`). Wording and links can differ from what the website shows.
- Brands are matched by name. A directory named in the text but not tracked in `brands.csv` isn't counted in `mentions.csv`; it can still appear as a link.
- `answer_text` is what the collector captured, including page furniture such as "Show more" or map labels.
- Sites are classified by domain. A directory domain counts as a directory whatever page was linked.
