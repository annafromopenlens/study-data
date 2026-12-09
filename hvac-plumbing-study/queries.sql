-- Study: which sources AI assistants cite when asked for a local business (one vertical, run of 6 Dec 2026)
-- Dialect: SQLite. Run every query with:  python3 run.py
-- Tables loaded from the CSV files in this folder:
--   prompts(topic, prompt)                                  the 50 prompts we wrote
--   answers(platform, collected_via, date, topic, prompt, outcome, usable, answer_text)
--   links(platform, prompt, url, domain)                    every link stored with a usable answer
--   mentions(platform, prompt, brand, position)             every tracked brand named in a usable answer
--   brands(brand)                                           the directories and platforms we tracked
--   domain_map(domain, url_contains, category, note)        the shared OpenLens domain map
--   domain_types(domain, category, note)                    OpenLens's own type for domains not in the map
-- Definitions are in README.md ("Definitions used").

-- name: setup
CREATE VIEW usable AS
SELECT * FROM answers WHERE usable = 1;

-- One row per distinct link per answer; the domain lowercased without a leading www. or m.
CREATE VIEW cited AS
SELECT DISTINCT l.platform, l.prompt, lower(l.url) AS url,
       CASE WHEN lower(l.domain) LIKE 'www.%' THEN substr(lower(l.domain), 5)
            WHEN lower(l.domain) LIKE 'm.%' THEN substr(lower(l.domain), 3)
            ELSE lower(l.domain) END AS host
FROM links l
JOIN usable a ON a.platform = l.platform AND a.prompt = l.prompt;

-- Source type: a URL rule, then the domain map (the domain, then its parent domain), then OpenLens's own type, else unclassified
CREATE VIEW classified AS
SELECT c.*,
  COALESCE(
    (SELECT m.category FROM domain_map m
      WHERE m.url_contains != '' AND (c.host = m.domain OR c.host LIKE '%.' || m.domain)
        AND instr(c.url, lower(m.url_contains)) > 0
      ORDER BY m.rowid LIMIT 1),
    (SELECT m.category FROM domain_map m WHERE m.url_contains = '' AND m.domain = c.host),
    (SELECT m.category FROM domain_map m WHERE m.url_contains = '' AND m.domain =
        CASE WHEN length(c.host) - length(replace(c.host, '.', '')) >= 2
             THEN substr(c.host, instr(c.host, '.') + 1) ELSE c.host END),
    (SELECT t.category FROM domain_types t WHERE t.domain = c.host),
    'unclassified') AS category,
  CASE
    WHEN EXISTS (SELECT 1 FROM domain_map m WHERE m.url_contains != '' AND (c.host = m.domain OR c.host LIKE '%.' || m.domain)
                   AND instr(c.url, lower(m.url_contains)) > 0) THEN 'url_rule'
    WHEN EXISTS (SELECT 1 FROM domain_map m WHERE m.url_contains = '' AND m.domain IN (c.host,
                   CASE WHEN length(c.host) - length(replace(c.host, '.', '')) >= 2
                        THEN substr(c.host, instr(c.host, '.') + 1) ELSE c.host END)) THEN 'domain_map'
    WHEN EXISTS (SELECT 1 FROM domain_types t WHERE t.domain = c.host) THEN 'openlens_type'
    ELSE 'none' END AS classified_by
FROM cited c;

CREATE VIEW counted AS
SELECT * FROM classified WHERE category != 'not_a_source';

CREATE VIEW categories AS
SELECT 'directory_or_listing' AS category UNION ALL SELECT 'ranked_list' UNION ALL SELECT 'review_site'
UNION ALL SELECT 'retailer_or_booking' UNION ALL SELECT 'community' UNION ALL SELECT 'news_media'
UNION ALL SELECT 'reference' UNION ALL SELECT 'brand_or_business' UNION ALL SELECT 'other' UNION ALL SELECT 'unclassified';

CREATE VIEW per_answer AS
SELECT a.platform, a.topic, a.prompt,
       (SELECT count(*) FROM counted c WHERE c.platform = a.platform AND c.prompt = a.prompt) AS links_n,
       (SELECT count(*) FROM counted c WHERE c.platform = a.platform AND c.prompt = a.prompt
          AND c.url REGEXP '^https?://[^/?#]+/?([?#].*)?$') AS homepage_n,
       (SELECT count(*) FROM counted c WHERE c.platform = a.platform AND c.prompt = a.prompt
          AND c.category = 'directory_or_listing') AS directory_n,
       (SELECT count(*) FROM counted c WHERE c.platform = a.platform AND c.prompt = a.prompt
          AND c.category = 'brand_or_business') AS business_n
FROM usable a;

-- name: 1 coverage (usable answers per platform; base: the 50 prompts)
SELECT a.platform,
       sum(a.usable) AS usable_answers,
       (SELECT count(*) FROM prompts) AS expected_answers,
       round(100.0 * sum(a.usable) / (SELECT count(*) FROM prompts), 1) AS coverage_pct,
       CASE WHEN sum(a.usable) * 10 >= (SELECT count(*) FROM prompts) * 9 THEN 1 ELSE 0 END AS meets_90_pct,
       count(DISTINCT CASE WHEN a.usable = 1 THEN a.date END) AS days_used,
       min(CASE WHEN a.usable = 1 THEN a.date END) AS day,
       sum(CASE WHEN a.outcome = 'no_overview' THEN 1 ELSE 0 END) AS prompts_no_overview,
       group_concat(DISTINCT a.collected_via) AS collected_via
FROM answers a GROUP BY a.platform ORDER BY a.platform;

-- name: 2 share of citations by source type (base: all citations of the platform; ALL = average of the platforms)
WITH grid AS (
  SELECT p.platform, k.category FROM (SELECT DISTINCT platform FROM usable) p CROSS JOIN categories k),
per AS (
  SELECT g.platform, g.category,
         (SELECT count(*) FROM counted c WHERE c.platform = g.platform AND c.category = g.category) AS citations,
         (SELECT count(*) FROM counted c WHERE c.platform = g.platform) AS platform_citations
  FROM grid g)
SELECT platform, category, citations, platform_citations,
       round(100.0 * citations / platform_citations, 2) AS share_pct
FROM per
UNION ALL
SELECT 'ALL (equal weight)', category, sum(citations), sum(platform_citations),
       round(avg(100.0 * citations / platform_citations), 2)
FROM per GROUP BY category
ORDER BY 1, 5 DESC, 2;

-- name: 3 share of usable answers citing each source type at least once (base: usable answers of the platform)
WITH grid AS (
  SELECT p.platform, p.answers, k.category
  FROM (SELECT platform, count(*) AS answers FROM usable GROUP BY platform) p CROSS JOIN categories k),
per AS (
  SELECT g.platform, g.category, g.answers AS usable_answers,
         (SELECT count(DISTINCT c.prompt) FROM counted c WHERE c.platform = g.platform AND c.category = g.category) AS answers_citing
  FROM grid g)
SELECT platform, category, answers_citing, usable_answers,
       round(100.0 * answers_citing / usable_answers, 2) AS share_pct
FROM per
UNION ALL
SELECT 'ALL (equal weight)', category, sum(answers_citing), sum(usable_answers),
       round(avg(100.0 * answers_citing / usable_answers), 2)
FROM per GROUP BY category
ORDER BY 1, 5 DESC, 2;

-- name: 4 link coverage (answers with links, links per answer with links, homepage links)
SELECT platform,
       count(*) AS usable_answers,
       sum(links_n > 0) AS answers_with_links,
       round(100.0 * sum(links_n > 0) / count(*), 2) AS answers_with_links_pct,
       sum(links_n) AS links_total,
       round(1.0 * sum(links_n) / sum(links_n > 0), 2) AS avg_links_per_answer_with_links,
       sum(homepage_n) AS homepage_links,
       round(100.0 * sum(homepage_n) / sum(links_n), 2) AS homepage_links_pct
FROM per_answer GROUP BY platform ORDER BY platform;

-- name: 5 most-cited domains per platform (top 10 by answers citing)
SELECT platform, domain, category, citations, answers_citing FROM (
  SELECT platform, host AS domain, category, count(*) AS citations, count(DISTINCT prompt) AS answers_citing,
         row_number() OVER (PARTITION BY platform ORDER BY count(DISTINCT prompt) DESC, count(*) DESC, host) AS rn
  FROM counted GROUP BY platform, host, category)
WHERE rn <= 10 ORDER BY platform, rn;

-- name: 6 tracked brands named (visibility, named first, share of voice; base: usable answers of the platform)
WITH named AS (
  SELECT m.platform, m.prompt, m.brand, min(m.position) AS first_position
  FROM mentions m JOIN usable a ON a.platform = m.platform AND a.prompt = m.prompt
  WHERE m.brand IN (SELECT brand FROM brands)
  GROUP BY m.platform, m.prompt, m.brand),
grid AS (
  SELECT p.platform, p.answers, b.brand
  FROM (SELECT platform, count(*) AS answers FROM usable GROUP BY platform) p CROSS JOIN brands b),
per AS (
  SELECT g.platform, g.brand, g.answers AS usable_answers,
         (SELECT count(*) FROM named n WHERE n.platform = g.platform AND n.brand = g.brand) AS answers_naming,
         (SELECT count(*) FROM named n WHERE n.platform = g.platform AND n.brand = g.brand AND n.first_position = 1) AS answers_naming_first
  FROM grid g)
SELECT platform, brand, answers_naming, usable_answers,
       round(100.0 * answers_naming / usable_answers, 2) AS named_pct,
       answers_naming_first,
       round(100.0 * answers_naming_first / usable_answers, 2) AS named_first_pct,
       round(100.0 * answers_naming / NULLIF(sum(answers_naming) OVER (PARTITION BY platform), 0), 2) AS share_of_voice_pct
FROM per ORDER BY platform, answers_naming DESC, brand;

-- name: 7 domains the map doesn't cover, with their share of all citations (classify every one at 1% or more)
SELECT host AS domain, category AS category_now, classified_by, count(*) AS citations,
       round(100.0 * count(*) / (SELECT count(*) FROM counted), 2) AS share_of_all_citations_pct
FROM counted WHERE classified_by NOT IN ('domain_map', 'url_rule')
GROUP BY host, category, classified_by
HAVING 100.0 * count(*) / (SELECT count(*) FROM counted) >= 1
ORDER BY citations DESC, host;

-- name: 8 by topic (all platforms together)
SELECT topic,
       count(*) AS usable_answers,
       sum(links_n > 0) AS answers_with_links,
       sum(directory_n > 0) AS answers_citing_directory,
       sum(business_n > 0) AS answers_citing_business_site,
       sum(links_n) AS links_total
FROM per_answer GROUP BY topic ORDER BY answers_with_links DESC, topic;

-- name: 9 three most-cited directory or listing domains per topic
SELECT topic, domain, answers_citing, links_total FROM (
  SELECT a.topic,
         CASE WHEN c.host IN (SELECT domain FROM domain_map WHERE url_contains = '') THEN c.host
              WHEN length(c.host) - length(replace(c.host, '.', '')) >= 2 THEN substr(c.host, instr(c.host, '.') + 1)
              ELSE c.host END AS domain,
         count(DISTINCT c.platform || '|' || c.prompt) AS answers_citing, count(*) AS links_total,
         row_number() OVER (PARTITION BY a.topic ORDER BY count(DISTINCT c.platform || '|' || c.prompt) DESC, count(*) DESC,
           CASE WHEN c.host IN (SELECT domain FROM domain_map WHERE url_contains = '') THEN c.host
                WHEN length(c.host) - length(replace(c.host, '.', '')) >= 2 THEN substr(c.host, instr(c.host, '.') + 1)
                ELSE c.host END) AS rn
  FROM counted c JOIN usable a ON a.platform = c.platform AND a.prompt = c.prompt
  WHERE c.category = 'directory_or_listing'
  GROUP BY a.topic, domain)
WHERE rn <= 3 ORDER BY topic, rn;
