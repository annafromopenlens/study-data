# Evidence for the AI Overviews guide

Every outside source and every study figure behind the article "How Google AI Overviews Decide Which Local Businesses to Show in 2026". Claims are copied from the article draft. Source lines are copied from the source. Search this page for a phrase, then search the source for the same phrase.

Checked December 9, 2026. Study figures: the full SQL and its output are at the end of this file (section "The SQL behind every study figure"). To re-run, use `python3 run.py` in this folder.

## Outside sources

| # | Article section | Claim in the article (verbatim) | Source line (verbatim) | Source | Check | Note |
|---|---|---|---|---|---|---|
| 1 | Business Profile | can help your products and services to be visible in both AI responses and other Google Search results | can help your products and services to be visible in both AI responses and other Google Search results. | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified Dec 8 in a browser; re-fetched Dec 9 |  |
| 2 | Checklist, phase 2 | must be indexed and eligible to be shown in Google Search with a snippet | a page must be indexed and eligible to be shown in Google Search with a snippet | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified |  |
| 3 | Checklist, phase 2 | must be included in Search generative AI features in Search Console | a site must be included in Search generative AI features in Search Console | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified |  |
| 4 | Schema | there's no special schema.org markup you need to add | there's no special schema.org markup you need to add | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified |  |
| 5 | Schema | structured data isn't required for generative AI search | Structured data isn't required for generative AI search | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified |  |
| 6 | Rebuttal | these features are rooted in its core Search ranking and quality systems | are rooted in our core Search ranking and quality systems | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified | The article's wording is a paraphrase of the source's 'our'. In the guide this sentence explains why SEO still matters. |
| 9 | How often | OpenLens retries a search when no AI Overview shows on the first try | When a search doesn't surface an AI Overview on the first try, OpenLens now retries before recording it as absent, so transient misses don't understate your visibility. | https://docs.openlens.com/changelog/overview#improved | Verified Dec 9 through OpenLens docs search | Changelog entry 'Google AI Overview retries'. |
| 10 | What the links point to | OpenLens's Google AI platform measures Google's AI Overviews | Google AI measures Google's AI Overviews. | https://docs.openlens.com/glossary#platforms | Verified Dec 9 | The run's export doesn't record which Google surface was asked |
| 11 | Introduction | Google tells searchers to click the links to "supporting information from the web" | Click the links to supporting information from the web | https://support.google.com/websearch/answer/14901683 | Checked Dec 9 through a page fetch summary; reopen the page in a browser to confirm the exact line | Section "How AI Overviews work"; the sentence continues "and try other Google Search results too" and sits in the double-check guidance |
| 12 | How often | Google's Search Help page says AI Overviews appear "when our systems determine that generative AI can be especially helpful" | when our systems determine that generative AI can be especially helpful | https://support.google.com/websearch/answer/14901683 | Checked Dec 9 through a page fetch summary; reopen the page in a browser to confirm the exact line | Section "AI Overviews in Search results" |
| 14 | The OpenLens agent | the 13 platforms OpenLens tracks | Track mentions and cited sources for your brand or every client you manage across 13 AI assistants, coding agents, and search APIs. | https://openlens.com/blog/en/track-coding-agent-recommendations | Checked in the browser Dec 9 | The glossary's stored copy (Sept 15) still says seven systems, so the article now cites the 1.9.0 post for the count |
| 15 | TL;DR | Google Business Profile: Google says it can help your business be visible in AI responses | can help your products and services to be visible in both AI responses and other Google Search results | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified | Paraphrase of row 1 |
| 16 | TL;DR | Schema: Google says no special markup is needed, but that it’s a good idea to continue using it as part of your overall SEO strategy | Structured data isn't required for generative AI search, and there's no special schema.org markup you need to add. ... it's a good idea to continue using it as part of your overall SEO strategy. | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Checked via fetch summary Dec 9 (page last updated 2026-12-02) | Two sentences of the guide, joined with "but" |
| 17 | FAQ | Google doesn’t name a most important signal for AI features | The page doesn't name a single top factor or list ranking signals for AI features (fetch summary; absence of a claim) | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Checked via fetch summary Dec 9 | Absence claim: the guide names no ranking factor |
| 18 | FAQ | continue to be relevant | continue to be relevant | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Checked via fetch summary Dec 9 | Quoted fragment; full phrase is "The best practices for SEO continue to be relevant" |
| 19 | FAQ | up to 10 minutes to review, but sometimes it can take up to 30 days | Edits usually take up to 10 minutes to review, but sometimes it can take up to 30 days. | https://support.google.com/business/answer/3038311 | Checked via fetch summary Dec 9 (stored copy Nov 27) | Describes review of an edit, not when a change shows in an AI Overview |
| 20 | Schema-marked services | it’s a good idea to continue using structured data as part of your overall SEO strategy, and that it helps with eligibility for rich results | it's a good idea to continue using it as part of your overall SEO strategy; structured data "helps with being eligible for rich results on Google Search" | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Checked via fetch summary Dec 9 | Second quote is a fragment from the fetch summary; reopen the page to confirm the full sentence |
| 21 | Business Profile fields | You can add up to 20 service areas. | You can set up to 20 service areas based on the cities, postal codes, or other areas you serve. | https://support.google.com/business/answer/9157481 | Checked via fetch summary Dec 9 (stored copy Dec 8) | Replaces the earlier third-party gmbeverywhere.com link |
| 22 | Optimization checklist | To test whether structured data on your page can produce rich results, use Google’s Rich Results Test. | structured data "helps with being eligible for rich results on Google Search" (row 20); the tool itself is Google's | https://search.google.com/test/rich-results | Tool name checked via row 20; tool page not fetched | The sentence no longer claims the tool checks indexing or snippet eligibility |
| 23 | Business Profile fields | A Chrome extension called GMB Everywhere lets you compare your categories against competitors’ and see how you stand on review quantity and rating. | Compare your categories against competitors to spot what you are missing. / See exactly where you stand against the competition in terms of review quantity and rating. | https://chromewebstore.google.com/detail/gmb-everywhere-gbp-audit/oibcaeeplepnjfjhokfcabnaafodppik | Checked via fetch summary Dec 9 | Third-party tool listing; the listing does not mention keywords in descriptions or the term review velocity, so the article no longer claims them |
| 24 | Optimization checklist | You can check this under the Performance tab of Google Search Console. | The Performance report shows important metrics about how your site performs in Google Search results. / you can use Search Console to see how people are finding your content through AI experiences like AI Overviews and AI Mode. | https://support.google.com/webmasters/answer/7576553 ; https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Checked via fetch summary Dec 9 | The help page does not say the Performance report covers AI features; the AI guide names a Generative AI performance report in Search Console. Anna confirmed the Performance tab exists |
| 25 | OpenLens closing section | OpenLens was founded by AI researchers Cameron Witkowski and Aman Bhargava | OpenLens was founded by Cameron Witkowski and Aman Bhargava as a product of Bread Technologies. | marketing-brain-OL: For humans/OpenLens Brand Story.md (and the About Brand Section standard text) | Confirmed by Anna Dec 9 | Brand fact from the team's own brand documents; openlens.com/about does not name them
| 26 | Business Profile fields | GMB Everywhere: compare your categories against competitors’ and see how you stand on review quantity and rating | View any business's primary & secondary categories directly on Google Maps. / Track Review & Rating Trends Over Time. | https://www.gmbeverywhere.com | Checked via fetch summary Dec 9 | The vendor site does not say keywords in descriptions (it covers keywords in reviews) and does not use the term review velocity |

## OpenLens study figures

| # | Article section | Claim in the article (verbatim) | Where the figure comes from (`queries.sql`) |
|---|---|---|---|
| S2 | Method | Of the 200 searches, 196 stored an answer and 192 were usable | query 1: answers_stored 196, usable_answers 192 |
| S10 | Source types | 61 of 192 answers (32%) linked a directory | query 2: directory_or_listing 61 of 192 (31.8%) |
| S11 | Source types | business websites (26%) | query 2: brand_or_business 49 of 192 (25.5%) |
| S12 | Source types | 116 of the 315 links (37%) pointed to one | query 3: directory_or_listing 116 of 315 (36.8%) |
| S13 | Source types | Review sites appeared in 22 answers (11%) | query 2: review_site 22 (11.5%) |
| S14 | Source types | News and media sites appeared in 16 of 192 answers (8.3%) and made up 18 of 315 links (5.7%) | query 2: news_media 16 (8.3%); query 3: news_media 18 (5.7%) |
| S16 | Source types | Yelp | query 4: yelp.com 47 links, 34 answers; 34 / 192 = 17.7% |
| S17 | Source types | Reddit (13 links, in 13 answers, 6.8%) | query 4: reddit.com 13 links, 13 answers; 13 / 192 = 6.8% |
| S18 | Source types | Facebook (11 links, in 10 answers, 5.2%) | query 4: facebook.com 11, 10; 10 / 192 = 5.2% |
| S19 | Source types | Justia (10 links, in 10 answers, 5.2%) | query 4: justia.com 10, 10 |
| S20 | Source types | Super Lawyers (10 links, in 10 answers, 5.2%, across two hosts) | query 4: superlawyers.com 5, 5 plus attorneys.superlawyers.com 5, 5; query 7 merges them: 10 answers, 10 links |
| S21 | Source types | Angi had 8 links in 7 answers (3.6%) | query 4: angi.com 8, 7; 7 / 192 = 3.6% |
| S22 | Source types | Zillow 6 links in 6 answers (3.1%) | query 4: zillow.com 6, 6; 6 / 192 = 3.1% |
| S26 | Per service | Justia and Super Lawyers were each linked in 10 of 20 injury lawyer answers (50%) | query 7: justia.com 10, superlawyers.com 10; query 6: 20 usable |
| S27 | Per service | Zillow was the most cited directory for agents, in 6 of 20 answers (30%) | query 7: Real estate agent zillow.com 6; query 6: 20 usable |
| S28 | Per service | Yelp led for roofers (8 of 19 answers, 42%) and Angi was second (4 of 19, 21%) | query 7: Roofing contractor yelp.com 8, angi.com 4; query 6: 19 usable |
| S29 | Per service | Yelp was the most-linked or tied directory in 8 of the 10 services, including veterinarians, auto repair, electricians, plumbers and hair salons, though for hair salons and dentists that rests on 1 answer | query 7: Yelp top or tied top for every service except personal injury lawyer and real estate agent |
| S31 | Per service table | Healthgrades, Yelp (1 each) | query 7: Dentist healthgrades.com 1, yelp.com 1 |
| S38 | Source types | OpenLens stored links for 81 of the 192 usable answers, 315 links in all | query 5: answers_with_links 81, usable 192, links 315 |
| S39 | Limits | 111 of 192 answers (58%) had no stored links | 192 minus 81 = 111; 111 / 192 = 57.8% |
| S40 | Limits | Each service has 18 to 20 usable answers | query 6: usable_answers range 18 to 20 |
| S41 | Source types table | (table row) Community (forums, social networks) 23 12% 26 8.3% | queries 2 and 3: community 23 (12.0%), 26 links (8.3%) |
| S42 | Source types table | (table row) Review site 22 11% 25 7.9% | queries 2 and 3: review_site 22 (11.5%), 25 (7.9%) |
| S43 | Source types table | (table row) Ranked list 10 5.2% 12 3.8% | queries 2 and 3: ranked_list 10, 12 |
| S44 | Source types table | (table row) Reference 2 1.0% 2 0.6% | queries 2 and 3: reference 2, 2 |
| S45 | Source types table | (table row) Other 2 1.0% 2 0.6% | queries 2 and 3: other 2, 2 |
| S46 | Source types table | (table row) Business or brand site 49 26% 114 36% | queries 2 and 3: brand_or_business 49 (25.5%), 114 (36.2%) |
| S47 | Source types table | (table row) Directory or listing 61 32% 116 37% | queries 2 and 3: directory_or_listing 61 (31.8%), 116 (36.8%) |
| S48 | Limits | with two exceptions: Google Maps links count as directories and Wirecutter links as review sites | queries.sql classification rules (url rules before the domain map) |
| S49 | Limits | Reddit and Facebook count as community | domain-map.csv: reddit.com, facebook.com category community |
| S50 | Method | We ran 200 Google searches once, on December 2, 2026, from the US | ai-overviews-study/README.md, Method section |
| S51 | Source types | Community sites were linked in 12% of answers | query 2: community 23 of 192 (12.0%) |
| S52 | Limits | OpenLens recorded no AI Overview for 4 of the 200 searches, and 4 more searches returned no stored answer | query 1: stored_but_no_overview 4, no_answer_stored 4 |
| S53 | TL;DR | Reviews and directory listings: in the 81 of 192 answers with stored links, the links pointed most often to directories, Yelp for most services, Justia and Super Lawyers for injury lawyers, Zillow for real estate agents | queries 2 and 7: directory_or_listing most answers (61 of 192); top directory per service |
| S54 | TL;DR | Press that names you: news and media sites were a smaller source of links than directories or business sites | query 2: news_media 16 of 192 (8.3%) against directory 61 and business 49 |
| S55 | Per service table (table row) | Personal injury lawyer | 20 | 15 | 11 | Justia, Super Lawyers (10 each) | queries 6 and 7: usable, with a directory, with a business site, top directory by answers citing |
| S56 | Per service table (table row) | Real estate agent | 20 | 12 | 5 | Zillow (6) | queries 6 and 7: usable, with a directory, with a business site, top directory by answers citing |
| S57 | Per service table (table row) | Roofing contractor | 19 | 9 | 8 | Yelp (8) | queries 6 and 7: usable, with a directory, with a business site, top directory by answers citing |
| S58 | Per service table (table row) | Veterinarian | 20 | 6 | 5 | Yelp (6) | queries 6 and 7: usable, with a directory, with a business site, top directory by answers citing |
| S59 | Per service table (table row) | Auto repair | 19 | 4 | 3 | Yelp (4) | queries 6 and 7: usable, with a directory, with a business site, top directory by answers citing |
| S60 | Per service table (table row) | Chiropractor | 19 | 3 | 6 | Yelp, Zocdoc (2 each) | queries 6 and 7: usable, with a directory, with a business site, top directory by answers citing |
| S61 | Per service table (table row) | Electrician | 19 | 6 | 4 | Yelp (4) | queries 6 and 7: usable, with a directory, with a business site, top directory by answers citing |
| S62 | Per service table (table row) | Hair salon | 18 | 1 | 4 | Yelp (1) | queries 6 and 7: usable, with a directory, with a business site, top directory by answers citing |
| S63 | Per service table (table row) | Plumber | 20 | 4 | 2 | Yelp (3) | queries 6 and 7: usable, with a directory, with a business site, top directory by answers citing |
| S64 | Headline answer | In the 81 of 192 local-search answers where OpenLens stored links, the links most often pointed to directories such as Yelp, then to business and community sites | query 2 and 4: directory 61 of 192 answers, business 49, community 23; Yelp 34 answers |
| S65 | Introduction | what Google says where it says anything | wording only: Google is cited for Business Profile eligibility and schema, not for reviews or press |
| S67 | Limits | A language model extracted the links from Google's reference list and the overview text, so some may be missing, added or shortened to a homepage | ai-overviews-study/README.md, data notes: links were extracted by a language model; some may be missing, added or shortened to a homepage |
| S68 | Limits | This study is a single run, from the US, in English, across 10 cities. | ai-overviews-study/README.md, Method section |
| S69 | Limits | The business or brand category includes company sites that sell their own product, so it is not only local providers' own sites | domain-map.csv notes on business_or_brand entries |
| S70 | Per service | Dentist | 18 | 1 | 1 | Healthgrades, Yelp (1 each) | queries 6 and 7: dentist usable 18, with a directory 1, with a business site 1; Healthgrades 1, Yelp 1 |
| S71 | Per service | Healthgrades and Yelp were each linked in 1 of 18 dentist answers, too few to name a leader. | query 7: Dentist healthgrades.com 1, yelp.com 1; query 6: 18 usable |
| S72 | Method | The searches covered 10 local services in 10 US cities, each phrased | ai-overviews-study/README.md, Method section; query 6: 10 services; query 8: best and near phrasings |
| S73 | Per service | We ran 10 local services. | query 6: 10 services |
| S74 | Method | Each link's source type comes from the domain map and a short list of our own domain types in the study-data repository on GitHub. | ai-overviews-study/domain-map.csv and domain-types.csv; README: type decided by URL rule, then domain map, then domain types |
| S75 | Per service | Reddit and Facebook are the two community sites in that list. | domain-map.csv: reddit.com and facebook.com are category community; the other listed sites are not |
| S76 | Reviews and directory listings | The searches covered 10 local services (personal injury lawyers, real estate agents, roofing contractors, veterinarians, auto repair, chiropractors, electricians, hair salons, plumbers and dentists) in 10 US cities, phrased “best <service> in <city>” and “<service> near <city>”. 192 searches produced usable answers. | query 6: the 10 services and 192 usable answers in total; query 8: the two phrasings (best, near); ai-overviews-study/README.md Method section: 10 cities |
| S77 | Figure: by service | Share of usable answers per service linking a directory: 75%, 60%, 47%, 32%, 30%, 21%, 20%, 16%, 5.6%, 5.6% | query 6: citing_directory over usable_answers per service: 15/20, 12/20, 9/19, 6/19, 6/20, 4/19, 4/20, 3/19, 1/18, 1/18 |

## What this record does not cover

- Which Google surface this run asked is not recorded in the run's export. The article cites only the public docs sentence in row 10.
- Rows 11 and 12 were checked through a page fetch summary, not a raw copy of the page. Reopen the Search Help page to confirm the exact lines.
- The article keeps two internal links to other OpenLens posts and one product sentence about the in-app agent, as published. Their claims were not re-checked here.
- Advice on Business Profile fields is the article's own advice, not evidence.

## The SQL behind every study figure

Each row above that says "query N" refers to the numbered query below. These are copied from `queries.sql` in this folder, with the output of `python3 run.py`. The tables they read are the CSV files in this folder (`answers.csv`, `links.csv`, `domain-map.csv`, `domain-types.csv`).

### Setup (loads the CSV files)

```sql
CREATE VIEW phrasing_of AS
SELECT service, prompt, usable,
       CASE WHEN prompt LIKE 'best %' THEN 'best' WHEN prompt LIKE '% near %' THEN 'near' ELSE 'other' END AS phrasing
FROM answers;

CREATE VIEW classified AS
SELECT l.service, l.prompt, l.url, l.domain,
  COALESCE(
    -- 1. URL rules
    CASE
      WHEN (l.domain = 'google.com' OR l.domain LIKE '%.google.com') AND l.url LIKE '%/maps%' THEN 'directory_or_listing'
      WHEN (l.domain = 'goo.gl' OR l.domain LIKE '%.goo.gl') AND l.url LIKE '%/maps%' THEN 'directory_or_listing'
      WHEN (l.domain = 'nytimes.com' OR l.domain LIKE '%.nytimes.com') AND l.url LIKE '%/wirecutter%' THEN 'review_site'
    END,
    -- 2. The domain map: the domain itself, then its parent domain
    (SELECT category FROM domain_map m WHERE m.domain = l.domain AND m.url_contains = ''),
    (SELECT category FROM domain_map m WHERE m.url_contains = '' AND m.domain =
        CASE WHEN length(l.domain) - length(replace(l.domain, '.', '')) >= 2
             THEN substr(l.domain, instr(l.domain, '.') + 1) ELSE l.domain END),
    -- 3. OpenLens's own domain type
    (SELECT category FROM domain_types t WHERE t.domain = l.domain),
    'unclassified') AS category
FROM links l;
```

### Query 1 coverage

```sql
-- 200 searches were planned (10 services x 10 cities x 2 phrasings); answers.csv holds the 196 that came back.
SELECT 200 AS expected_searches,
       count(*) AS answers_stored,
       sum(usable) AS usable_answers,
       round(100.0 * sum(usable) / 200, 1) AS usable_pct,
       sum(1 - usable) AS stored_but_no_overview,
       200 - count(*) AS no_answer_stored
FROM answers;
```

Output:

```
expected_searches | answers_stored | usable_answers | usable_pct | stored_but_no_overview | no_answer_stored
200 | 196 | 192 | 96.0 | 4 | 4
```

### Query 2 share of usable answers citing each source type (base: usable answers)

```sql
SELECT category,
       count(DISTINCT service || '|' || prompt) AS answers_citing,
       (SELECT sum(usable) FROM answers) AS usable_answers,
       round(100.0 * count(DISTINCT service || '|' || prompt) / (SELECT sum(usable) FROM answers), 1) AS share_pct
FROM classified WHERE category != 'not_a_source'
GROUP BY category ORDER BY answers_citing DESC, category;
```

Output:

```
category | answers_citing | usable_answers | share_pct
directory_or_listing | 61 | 192 | 31.8
brand_or_business | 49 | 192 | 25.5
community | 23 | 192 | 12.0
review_site | 22 | 192 | 11.5
news_media | 16 | 192 | 8.3
ranked_list | 10 | 192 | 5.2
other | 2 | 192 | 1.0
reference | 2 | 192 | 1.0
```

### Query 3 share of links by source type

```sql
SELECT category, count(*) AS links,
       (SELECT count(*) FROM classified WHERE category != 'not_a_source') AS all_links,
       round(100.0 * count(*) / (SELECT count(*) FROM classified WHERE category != 'not_a_source'), 1) AS share_pct
FROM classified WHERE category != 'not_a_source'
GROUP BY category ORDER BY links DESC, category;
```

Output:

```
category | links | all_links | share_pct
directory_or_listing | 116 | 315 | 36.8
brand_or_business | 114 | 315 | 36.2
community | 26 | 315 | 8.3
review_site | 25 | 315 | 7.9
news_media | 18 | 315 | 5.7
ranked_list | 12 | 315 | 3.8
other | 2 | 315 | 0.6
reference | 2 | 315 | 0.6
```

### Query 4 most cited sites

```sql
SELECT domain, category, count(*) AS links,
       count(DISTINCT service || '|' || prompt) AS answers_citing
FROM classified WHERE category != 'not_a_source'
GROUP BY domain, category ORDER BY answers_citing DESC, links DESC, domain LIMIT 12;
```

Output:

```
domain | category | links | answers_citing
yelp.com | directory_or_listing | 47 | 34
reddit.com | community | 13 | 13
facebook.com | community | 11 | 10
justia.com | directory_or_listing | 10 | 10
angi.com | directory_or_listing | 8 | 7
zillow.com | directory_or_listing | 6 | 6
attorneys.superlawyers.com | directory_or_listing | 5 | 5
superlawyers.com | directory_or_listing | 5 | 5
thumbtack.com | directory_or_listing | 5 | 5
realtrends.com | ranked_list | 5 | 4
lawyers.findlaw.com | directory_or_listing | 4 | 4
ontoplist.com | ranked_list | 4 | 4
```

### Query 5 link coverage (answers with links, links per answer, homepage links)

```sql
SELECT count(DISTINCT service || '|' || prompt) AS answers_with_links,
       (SELECT sum(usable) FROM answers) AS usable_answers,
       round(100.0 * count(DISTINCT service || '|' || prompt) / (SELECT sum(usable) FROM answers), 1) AS pct_with_links,
       count(*) AS links,
       round(1.0 * count(*) / count(DISTINCT service || '|' || prompt), 2) AS links_per_answer_with_links,
       sum(CASE WHEN url REGEXP '^https?://[^/?#]+/?([?#].*)?$' THEN 1 ELSE 0 END) AS homepage_links,
       round(100.0 * sum(CASE WHEN url REGEXP '^https?://[^/?#]+/?([?#].*)?$' THEN 1 ELSE 0 END) / count(*), 1) AS homepage_pct
FROM classified WHERE category != 'not_a_source';
```

Output:

```
answers_with_links | usable_answers | pct_with_links | links | links_per_answer_with_links | homepage_links | homepage_pct
81 | 192 | 42.2 | 315 | 3.89 | 215 | 68.3
```

### Query 6 by service

```sql
SELECT a.service,
       sum(a.usable) AS usable_answers,
       (SELECT count(DISTINCT c.prompt) FROM classified c WHERE c.service = a.service AND c.category != 'not_a_source') AS with_links,
       (SELECT count(DISTINCT c.prompt) FROM classified c WHERE c.service = a.service AND c.category = 'directory_or_listing') AS citing_directory,
       (SELECT count(DISTINCT c.prompt) FROM classified c WHERE c.service = a.service AND c.category = 'brand_or_business') AS citing_business_site,
       (SELECT count(*) FROM classified c WHERE c.service = a.service AND c.category != 'not_a_source') AS links
FROM answers a GROUP BY a.service ORDER BY with_links DESC, a.service;
```

Output:

```
service | usable_answers | with_links | citing_directory | citing_business_site | links
Personal injury lawyer | 20 | 16 | 15 | 11 | 89
Real estate agent | 20 | 13 | 12 | 5 | 54
Roofing contractor | 19 | 13 | 9 | 8 | 55
Veterinarian | 20 | 8 | 6 | 5 | 28
Auto repair | 19 | 6 | 4 | 3 | 13
Chiropractor | 19 | 6 | 3 | 6 | 19
Electrician | 19 | 6 | 6 | 4 | 30
Hair salon | 18 | 6 | 1 | 4 | 9
Plumber | 20 | 5 | 4 | 2 | 14
Dentist | 18 | 2 | 1 | 1 | 4
```

### Query 7 top directories per service (answers citing; ties alphabetical; top 3)

```sql
SELECT service, domain, answers_citing, links_total FROM (
  SELECT service, domain, answers_citing, links_total,
         row_number() OVER (PARTITION BY service ORDER BY answers_citing DESC, links_total DESC, domain) AS rn
  FROM (
    SELECT service,
           CASE WHEN domain LIKE '%.%.%' THEN substr(domain, instr(domain, '.') + 1) ELSE domain END AS domain,
           count(DISTINCT prompt) AS answers_citing, count(*) AS links_total
    FROM classified WHERE category = 'directory_or_listing'
    GROUP BY service, 2))
WHERE rn <= 3 ORDER BY service, rn;
```

Output:

```
service | domain | answers_citing | links_total
Auto repair | yelp.com | 4 | 9
Chiropractor | yelp.com | 2 | 3
Chiropractor | zocdoc.com | 2 | 2
Chiropractor | healthgrades.com | 1 | 1
Dentist | healthgrades.com | 1 | 1
Dentist | yelp.com | 1 | 1
Electrician | yelp.com | 4 | 8
Electrician | angi.com | 2 | 3
Electrician | bbb.org | 1 | 1
Hair salon | yelp.com | 1 | 3
Personal injury lawyer | justia.com | 10 | 10
Personal injury lawyer | superlawyers.com | 10 | 10
Personal injury lawyer | findlaw.com | 4 | 4
Plumber | yelp.com | 3 | 3
Plumber | angi.com | 2 | 2
Plumber | thumbtack.com | 2 | 2
Real estate agent | zillow.com | 6 | 6
Real estate agent | yelp.com | 4 | 5
Real estate agent | fastexpert.com | 3 | 4
Roofing contractor | yelp.com | 8 | 8
Roofing contractor | angi.com | 4 | 4
Roofing contractor | bbb.org | 2 | 2
Veterinarian | yelp.com | 6 | 6
```

### Query 8 by phrasing

```sql
SELECT p.phrasing, sum(p.usable) AS usable_answers,
       (SELECT count(DISTINCT c.service || '|' || c.prompt) FROM classified c
         WHERE c.category != 'not_a_source'
           AND (CASE WHEN c.prompt LIKE 'best %' THEN 'best' WHEN c.prompt LIKE '% near %' THEN 'near' ELSE 'other' END) = p.phrasing) AS with_links
FROM phrasing_of p GROUP BY p.phrasing ORDER BY p.phrasing;
```

Output:

```
phrasing | usable_answers | with_links
best | 97 | 53
near | 95 | 28
```

