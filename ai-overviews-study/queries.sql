-- Study: which sites appear beside Google AI Overviews (200 local searches, run of 2 Dec 2026)
-- Dialect: SQLite. Run all queries with:  python3 run.py
-- Tables loaded from the CSV files in this folder:
--   answers(service, prompt, usable)         one row per stored answer (usable = 1 or 0)
--   links(service, prompt, url, domain)      one row per distinct link recorded in a usable answer
--   domain_map(domain, url_contains, category, note)   the shared domain map
--   domain_types(domain, category, note)     source types for domains that are not in the map
-- Definitions: ../definitions/metric-definitions.md

-- name: setup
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

-- name: 1 coverage
-- 200 searches were planned (10 services x 10 cities x 2 phrasings); answers.csv holds the 196 that came back.
SELECT 200 AS expected_searches,
       count(*) AS answers_stored,
       sum(usable) AS usable_answers,
       round(100.0 * sum(usable) / 200, 1) AS usable_pct,
       sum(1 - usable) AS stored_but_no_overview,
       200 - count(*) AS no_answer_stored
FROM answers;

-- name: 2 share of usable answers citing each source type (base: usable answers)
SELECT category,
       count(DISTINCT service || '|' || prompt) AS answers_citing,
       (SELECT sum(usable) FROM answers) AS usable_answers,
       round(100.0 * count(DISTINCT service || '|' || prompt) / (SELECT sum(usable) FROM answers), 1) AS share_pct
FROM classified WHERE category != 'not_a_source'
GROUP BY category ORDER BY answers_citing DESC, category;

-- name: 3 share of links by source type
SELECT category, count(*) AS links,
       (SELECT count(*) FROM classified WHERE category != 'not_a_source') AS all_links,
       round(100.0 * count(*) / (SELECT count(*) FROM classified WHERE category != 'not_a_source'), 1) AS share_pct
FROM classified WHERE category != 'not_a_source'
GROUP BY category ORDER BY links DESC, category;

-- name: 4 most cited sites
SELECT domain, category, count(*) AS links,
       count(DISTINCT service || '|' || prompt) AS answers_citing
FROM classified WHERE category != 'not_a_source'
GROUP BY domain, category ORDER BY answers_citing DESC, links DESC, domain LIMIT 12;

-- name: 5 link coverage (answers with links, links per answer, homepage links)
SELECT count(DISTINCT service || '|' || prompt) AS answers_with_links,
       (SELECT sum(usable) FROM answers) AS usable_answers,
       round(100.0 * count(DISTINCT service || '|' || prompt) / (SELECT sum(usable) FROM answers), 1) AS pct_with_links,
       count(*) AS links,
       round(1.0 * count(*) / count(DISTINCT service || '|' || prompt), 2) AS links_per_answer_with_links,
       sum(CASE WHEN url REGEXP '^https?://[^/?#]+/?([?#].*)?$' THEN 1 ELSE 0 END) AS homepage_links,
       round(100.0 * sum(CASE WHEN url REGEXP '^https?://[^/?#]+/?([?#].*)?$' THEN 1 ELSE 0 END) / count(*), 1) AS homepage_pct
FROM classified WHERE category != 'not_a_source';

-- name: 6 by service
SELECT a.service,
       sum(a.usable) AS usable_answers,
       (SELECT count(DISTINCT c.prompt) FROM classified c WHERE c.service = a.service AND c.category != 'not_a_source') AS with_links,
       (SELECT count(DISTINCT c.prompt) FROM classified c WHERE c.service = a.service AND c.category = 'directory_or_listing') AS citing_directory,
       (SELECT count(DISTINCT c.prompt) FROM classified c WHERE c.service = a.service AND c.category = 'brand_or_business') AS citing_business_site,
       (SELECT count(*) FROM classified c WHERE c.service = a.service AND c.category != 'not_a_source') AS links
FROM answers a GROUP BY a.service ORDER BY with_links DESC, a.service;

-- name: 7 top directories per service (answers citing; ties alphabetical; top 3)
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

-- name: 8 by phrasing
SELECT p.phrasing, sum(p.usable) AS usable_answers,
       (SELECT count(DISTINCT c.service || '|' || c.prompt) FROM classified c
         WHERE c.category != 'not_a_source'
           AND (CASE WHEN c.prompt LIKE 'best %' THEN 'best' WHEN c.prompt LIKE '% near %' THEN 'near' ELSE 'other' END) = p.phrasing) AS with_links
FROM phrasing_of p GROUP BY p.phrasing ORDER BY p.phrasing;
