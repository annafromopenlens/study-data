# Evidence for the AI Overviews guide

Every outside source and every study figure behind the article "How Google AI Overviews Decide Which Local Businesses to Show in 2026". Claims are copied from the article draft. Source lines are copied from the source. Search this page for a phrase, then search the source for the same phrase.

Checked December 9, 2026. Study figures: run `python3 run.py` in this folder and compare each value with `queries.sql`.

## Outside sources

| # | Article section | Claim in the article (verbatim) | Source line (verbatim) | Source | Check | Note |
|---|---|---|---|---|---|---|
| 1 | Signal 1 | can help your products and services to be visible in both AI responses and other Google Search results | can help your products and services to be visible in both AI responses and other Google Search results. | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified Dec 8 in a browser; re-fetched Dec 9 |  |
| 2 | Checklist, phase 2 | must be indexed and eligible to be shown in Google Search with a snippet | a page must be indexed and eligible to be shown in Google Search with a snippet | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified |  |
| 3 | Checklist, phase 2 | must be included in Search generative AI features in Search Console | a site must be included in Search generative AI features in Search Console | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified |  |
| 4 | Signal 3 | there's no special schema.org markup you need to add | there's no special schema.org markup you need to add | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified |  |
| 5 | Signal 3 | structured data isn't required for generative AI search | Structured data isn't required for generative AI search | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified |  |
| 6 | Rebuttal | these features are rooted in its core Search ranking and quality systems | are rooted in our core Search ranking and quality systems | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified | The article's wording is a paraphrase of the source's 'our'. In the guide this sentence explains why SEO still matters. |
| 9 | How often | OpenLens retries a search when no AI Overview shows on the first try | When a search doesn't surface an AI Overview on the first try, OpenLens now retries before recording it as absent, so transient misses don't understate your visibility. | https://docs.openlens.com/changelog/overview#improved | Verified Dec 9 through OpenLens docs search | Changelog entry 'Google AI Overview retries'. |
| 10 | What the links point to | OpenLens's Google AI platform measures Google's AI Overviews | Google AI measures Google's AI Overviews. | https://docs.openlens.com/glossary#platforms | Verified Dec 9 | The run's export doesn't record which Google surface was asked |
| 11 | Introduction | Google tells searchers to click the links to "supporting information from the web" | Click the links to supporting information from the web | https://support.google.com/websearch/answer/14901683 | Checked Dec 9 through a page fetch summary; reopen the page in a browser to confirm the exact line | Section "How AI Overviews work"; the sentence continues "and try other Google Search results too" and sits in the double-check guidance |
| 12 | How often | Google's Search Help page says AI Overviews appear "when our systems determine that generative AI can be especially helpful" | when our systems determine that generative AI can be especially helpful | https://support.google.com/websearch/answer/14901683 | Checked Dec 9 through a page fetch summary; reopen the page in a browser to confirm the exact line | Section "AI Overviews in Search results" |
| 14 | The OpenLens agent | the 13 platforms OpenLens tracks | One of the thirteen AI systems OpenLens measures | https://docs.openlens.com/glossary | Checked by a reviewer Dec 9 | Counts may change |
| 15 | TL;DR | Google Business Profile: Google says it can help your business be visible in AI responses | can help your products and services to be visible in both AI responses and other Google Search results | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified | Paraphrase of row 1 |
| 16 | TL;DR | Schema: Google says no special markup is needed, so it is an optional check | there's no special schema.org markup you need to add | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified | Paraphrase of row 4; "so it is an optional check" is the article's inference |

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
| S53 | TL;DR | Reviews and directory listings: in the 192 answers OpenLens recorded, the links pointed most often to directories, Yelp for most services, Justia and Super Lawyers for injury lawyers, Zillow for real estate agents | queries 2 and 7: directory_or_listing most answers (61 of 192); top directory per service |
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
| S64 | Headline answer | In the 192 local-search answers OpenLens recorded, the links captured from each answer pointed most often to directories such as Yelp, then to business sites and community sites | query 2 and 4: directory 61 of 192 answers, business 49, community 23; Yelp 34 answers |
| S65 | Introduction | what Google says where it says anything | wording only: Google is cited for Business Profile eligibility and schema, not for reviews or press |
| S67 | Limits | A language model extracted the links from Google's reference list and the overview text, so some may be missing or shortened to a homepage | ai-overviews-study/README.md, data notes: links were extracted by a language model; some may be missing, added or shortened to a homepage |
| S68 | Limits | The study is one run, from the US, in English, across 10 cities | ai-overviews-study/README.md, Method section |
| S69 | Limits | The business or brand category includes company sites that sell their own product, so it is not only local providers' own sites | domain-map.csv notes on business_or_brand entries |
| S70 | Per service | Dentist | 18 | 1 | 1 | Healthgrades, Yelp (1 each) | queries 6 and 7: dentist usable 18, with a directory 1, with a business site 1; Healthgrades 1, Yelp 1 |
| S71 | Per service | Healthgrades and Yelp were each linked in 1 of 18 dentist answers, too few to name a leader. | query 7: Dentist healthgrades.com 1, yelp.com 1; query 6: 18 usable |
| S72 | Method | The searches covered 10 local services in 10 US cities, each phrased | ai-overviews-study/README.md, Method section; query 6: 10 services; query 8: best and near phrasings |
| S73 | Per service | We ran 10 local services. | query 6: 10 services |
| S74 | Method | Each link's source type comes from the domain map and a short list of our own domain types in the study-data repository on GitHub. | ai-overviews-study/domain-map.csv and domain-types.csv; README: type decided by URL rule, then domain map, then domain types |
| S75 | Per service | Reddit and Facebook are the two community sites in that list. | domain-map.csv: reddit.com and facebook.com are category community; the other listed sites are not |

## What this record does not cover

- Which Google surface this run asked is not recorded in the run's export. The article cites only the public docs sentence in row 10.
- Rows 11 and 12 were checked through a page fetch summary, not a raw copy of the page. Reopen the Search Help page to confirm the exact lines.
- The article keeps two internal links to other OpenLens posts and one product sentence about the in-app agent, as published. Their claims were not re-checked here.
- Advice on Business Profile fields is the article's own advice, not evidence.
