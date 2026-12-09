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
| 7 | What the links point to | Google's guide says its AI features show prominent, clickable links to web pages that support the information in the response | showing prominent, clickable links to relevant web pages that support the information in the response | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Verified (paraphrase) | The article drops 'relevant'. |
| 8 | (cut Dec 9) | Google's AI features guide doesn't say when an overview shows | (absence claim, cut from the article after review round 1) | https://developers.google.com/search/docs/fundamentals/ai-optimization-guide | Absence claim | Two reviewers read the whole guide (Dec 7 and Dec 8) and found no statement about when an overview shows. |
| 9 | How often | The OpenLens docs say OpenLens retries a search when no AI Overview shows on the first try | When a search doesn't surface an AI Overview on the first try, OpenLens now retries before recording it as absent, so transient misses don't understate your visibility. | https://docs.openlens.com/changelog/overview#improved | Verified Dec 9 through OpenLens docs search | Changelog entry 'Google AI Overview retries'. |
| 10 | What the links point to | OpenLens requested Google's AI Overview for these searches | Google AI measures Google's AI Overviews. | https://docs.openlens.com/glossary#platforms | Verified Dec 9 through OpenLens docs search | The docs describe the platform in general. They don't prove this run's route; the article says engineering hasn't confirmed it. |

## OpenLens study figures

| # | Article section | Claim in the article (verbatim) | Where the figure comes from (`queries.sql`) |
|---|---|---|---|
| S1 | Coverage | Google showed no AI Overview for 4 of the 200 searches, and 4 more searches returned no stored answer | query 1: stored_but_no_overview 4, no_answer_stored 4 |
| S2 | Coverage | OpenLens captured a usable answer for 192 of 200 searches | query 1: usable_answers 192 of 200 (96.0%) |
| S3 | Coverage table | Answers stored | query 1: answers_stored 196 |
| S4 | Link coverage | 81 of them (42%) had stored links, 315 links in all | query 5: answers_with_links 81 (42.2%), links 315 |
| S5 | Link coverage | with an average of 3.9 links each | query 5: links_per_answer_with_links 3.89 |
| S6 | Link coverage | The other 111 (58%) had none | 192 minus 81 = 111; 111 / 192 = 57.8% |
| S7 | Link coverage | 215 (68%) point to a site's homepage | query 5: homepage_links 215 (68.3%) |
| S8 | Phrasing | stored links in 53 of 97 answers (55%) | query 8: best, 97 usable, 53 with links (54.6%) |
| S9 | Phrasing | 28 of 95 (29%) | query 8: near, 95 usable, 28 with links (29.5%) |
| S10 | Source types | 61 of 192 answers (32%) linked a directory | query 2: directory_or_listing 61 of 192 (31.8%) |
| S11 | Source types | Business websites came next, in 49 answers (26%) | query 2: brand_or_business 49 of 192 (25.5%) |
| S12 | Source types | 116 of the 315 links (37%) pointed to one | query 3: directory_or_listing 116 of 315 (36.8%) |
| S13 | Source types | Review sites appeared in 22 answers (11%) | query 2: review_site 22 (11.5%) |
| S14 | Source types | News and media sites appeared in 16 of 192 answers (8.3%) and made up 18 of 315 links (5.7%) | query 2: news_media 16 (8.3%); query 3: news_media 18 (5.7%) |
| S15 | Source types | Business websites appeared in 49 answers (26%) and made up 114 links (36%) | query 2: 49 (25.5%); query 3: brand_or_business 114 (36.2%) |
| S16 | Source types | Yelp | query 4: yelp.com 47 links, 34 answers; 34 / 192 = 17.7% |
| S17 | Source types | Reddit (13 links, in 13 answers, 6.8%) | query 4: reddit.com 13 links, 13 answers; 13 / 192 = 6.8% |
| S18 | Source types | Facebook (11 links, in 10 answers, 5.2%) | query 4: facebook.com 11, 10; 10 / 192 = 5.2% |
| S19 | Source types | Justia (10 links, in 10 answers, 5.2%) | query 4: justia.com 10, 10 |
| S20 | Source types | Super Lawyers (10 links, in 10 answers, 5.2%, across two hosts) | query 4: superlawyers.com 5, 5 plus attorneys.superlawyers.com 5, 5; query 7 merges them: 10 answers, 10 links |
| S21 | Source types | Angi had 8 links in 7 answers (3.6%) | query 4: angi.com 8, 7; 7 / 192 = 3.6% |
| S22 | Source types | Zillow 6 links in 6 answers (3.1%) | query 4: zillow.com 6, 6; 6 / 192 = 3.1% |
| S23 | Per service | ranged from 16 of 20 (80%) for personal injury lawyers to 2 of 18 (11%) for dentists | query 6: Personal injury lawyer 20 usable, 16 with links; Dentist 18, 2 |
| S24 | Per service | Seven of the 10 services had stored links in fewer than half their answers | query 6: with_links under half of usable for 7 services (vet, auto, chiropractor, electrician, hair salon, plumber, dentist) |
| S25 | Per service | Injury lawyers had the most stored links: 89 of the 315 | query 6: Personal injury lawyer links 89 |
| S26 | Per service | Justia and Super Lawyers were each linked in 10 of 20 injury lawyer answers (50%) | query 7: justia.com 10, superlawyers.com 10; query 6: 20 usable |
| S27 | Per service | Zillow was the most cited directory for agents, in 6 of 20 answers (30%) | query 7: Real estate agent zillow.com 6; query 6: 20 usable |
| S28 | Per service | Yelp led for roofers (8 of 19 answers, 42%) and Angi was second (4 of 19, 21%) | query 7: Roofing contractor yelp.com 8, angi.com 4; query 6: 19 usable |
| S29 | Per service | Yelp led or tied among directories for 8 of the 10 services | query 7: Yelp top or tied top for every service except personal injury lawyer and real estate agent |
| S30 | Per service | Dentists had the fewest stored links (2 of 18 answers) | query 6: Dentist 18 usable, 2 with links |
| S31 | Per service table | Healthgrades, Yelp (1 each) | query 7: Dentist healthgrades.com 1, yelp.com 1 |
| S32 | Coverage table | Searches run 200, 100% | query 1: searches planned 200 |
| S33 | Coverage table | Answers stored 196, 98% | query 1: 196 / 200 = 98.0% |
| S34 | Coverage table | Usable answers 192, 96% | query 1: 192 / 200 = 96.0% |
| S35 | Coverage table | Usable answers with stored links 81, 42% of the 192 usable | query 5: 81 / 192 = 42.2% |
| S36 | Headline | 58% had no stored links | 111 / 192 = 57.8% |
| S37 | Source types table | Community 23, 12%, 26 links, 8.3%; Review site 22, 11%, 25, 7.9%; Ranked list 10, 5.2%, 12, 3.8%; Reference 2, 1.0%, 2, 0.6%; Other 2, 1.0%, 2, 0.6% | queries 2 and 3 |

## What this record does not cover

- Two sentences in the article rest on a code check made on December 7, 2026 (OpenLens dev commit 9bfc9119): that a language model extracts the links from Google's reference list and the overview text, and that the route requests the AI Overview block. They were not re-checked on December 9.
- Engineering has not confirmed which Google surface this run used. The OpenLens docs say Google AI measures Google's AI Overviews.
- The article keeps internal links to other OpenLens posts and one product sentence about the in-app agent, as published. Their claims were not re-checked.
