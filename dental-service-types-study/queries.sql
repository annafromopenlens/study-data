-- Study: which sources AI assistants link when asked for a dentist (dental service types, runs A-C, 11-12 Dec 2026)
-- Dialect: SQLite. Run every query, and the statistics on top of them, with:  python3 run.py
-- Tables loaded from the CSV files in this folder:
--   prompts(category, service, city, phrasing, prompt)            the 336 prompts we wrote
--   answers(platform, collected_via, run, date, category, prompt, outcome, usable)
--                                                                  one row per prompt, assistant and run (4,032)
--   links(platform, run, prompt, url, domain, openlens_domain)      every link stored with a usable answer; domain = the URL's host
--   domain_map(domain, url_contains, category, note)                the rows of the final OpenLens domain map these links can reach
--   domain_types(domain, category, kind, note)                      a host's registrable-domain map row, or OpenLens's own domain type
-- Definitions are in README.md ("Definitions used").

-- name: setup
CREATE VIEW usable AS
SELECT * FROM answers WHERE usable = 1;

-- Source type of each link, in this order: a URL rule (in domain_map order; the host or a subdomain of it matches and the
-- URL contains url_contains, case ignored), then the host itself in domain_map, then the host's registrable domain in
-- domain_map (domain_types kind "registrable domain's map row"), then OpenLens's own type of the domain OpenLens stored
-- for the link (domain_types kind "OpenLens domain type", matched on openlens_domain), else unclassified
CREATE VIEW classified AS
SELECT l.platform, l.run, l.prompt, l.url, l.domain,
  COALESCE(
    (SELECT m.category FROM domain_map m
      WHERE m.url_contains != '' AND (l.domain = m.domain OR l.domain LIKE '%.' || m.domain)
        AND instr(lower(l.url), lower(m.url_contains)) > 0
      ORDER BY m.rowid LIMIT 1),
    (SELECT m.category FROM domain_map m WHERE m.url_contains = '' AND m.domain = l.domain),
    (SELECT t.category FROM domain_types t WHERE t.kind = 'registrable domain''s map row' AND t.domain = l.domain),
    (SELECT t.category FROM domain_types t WHERE t.kind = 'OpenLens domain type' AND t.domain = l.openlens_domain),
    'unclassified') AS category
FROM links l
JOIN usable a ON a.platform = l.platform AND a.run = l.run AND a.prompt = l.prompt;

CREATE VIEW counted AS
SELECT * FROM classified WHERE category != 'not_a_source';

-- One row per prompt, assistant and run, with the three answer-level outcomes used by the figures:
--   d = links at least one directory_or_listing site, b = links at least one brand_or_business site, l = has a counted link
CREATE TABLE cells AS
SELECT a.run, a.platform, a.prompt, p.category, p.service, p.city, p.phrasing, a.outcome, a.usable,
       CASE WHEN a.usable = 1 THEN EXISTS (SELECT 1 FROM counted c WHERE c.platform = a.platform AND c.run = a.run
                                             AND c.prompt = a.prompt AND c.category = 'directory_or_listing') END AS d,
       CASE WHEN a.usable = 1 THEN EXISTS (SELECT 1 FROM counted c WHERE c.platform = a.platform AND c.run = a.run
                                             AND c.prompt = a.prompt AND c.category = 'brand_or_business') END AS b,
       CASE WHEN a.usable = 1 THEN EXISTS (SELECT 1 FROM counted c WHERE c.platform = a.platform AND c.run = a.run
                                             AND c.prompt = a.prompt) END AS l
FROM answers a JOIN prompts p ON p.prompt = a.prompt;

-- name: 1 coverage (usable answers per assistant and run; base: the 336 prompts)
SELECT platform, run, sum(usable) AS usable_answers, count(*) AS prompts_asked,
       round(100.0 * sum(usable) / count(*), 1) AS coverage_pct,
       sum(outcome = 'no_ai_overview') AS no_ai_overview, sum(outcome = 'off_intent') AS off_intent,
       sum(outcome = 'no_answer') AS no_answer, sum(outcome = 'answer_not_read_for_intent') AS not_read_for_intent,
       group_concat(DISTINCT collected_via) AS collected_via
FROM answers GROUP BY platform, run ORDER BY platform, run;

-- name: 2 answers linking a directory, a business or brand site, or any link (three runs; base: usable answers)
SELECT platform, count(*) AS usable_answers,
       sum(d) AS directory, round(100.0 * sum(d) / count(*), 1) AS directory_pct,
       sum(b) AS business_or_brand, round(100.0 * sum(b) / count(*), 1) AS business_or_brand_pct,
       sum(l) AS with_link, round(100.0 * sum(l) / count(*), 1) AS with_link_pct
FROM cells WHERE usable = 1 GROUP BY platform ORDER BY platform;

-- name: 3 the same, per run
SELECT platform, run, count(*) AS usable_answers,
       round(100.0 * sum(d) / count(*), 1) AS directory_pct,
       round(100.0 * sum(b) / count(*), 1) AS business_or_brand_pct,
       round(100.0 * sum(l) / count(*), 1) AS with_link_pct
FROM cells WHERE usable = 1 GROUP BY platform, run ORDER BY platform, run;

-- name: 4 answers linking a directory by prompt category and assistant (three runs)
SELECT category, platform, count(*) AS usable_answers, sum(d) AS directory,
       round(100.0 * sum(d) / count(*), 1) AS directory_pct
FROM cells WHERE usable = 1 GROUP BY category, platform ORDER BY category, platform;

-- name: 4b answers linking a business or brand site by prompt category and assistant (three runs)
SELECT category, platform, count(*) AS usable_answers, sum(b) AS business_or_brand,
       round(100.0 * sum(b) / count(*), 1) AS business_or_brand_pct
FROM cells WHERE usable = 1 GROUP BY category, platform ORDER BY category, platform;

-- name: 4c usable answers per prompt category, assistant and run (the plan's floor is 76 of 84)
SELECT category, platform, run, sum(usable) AS usable_answers, count(*) AS prompts_asked
FROM cells GROUP BY category, platform, run ORDER BY category, platform, run;

-- name: 5 answers linking a directory by phrasing and assistant (three runs)
SELECT phrasing, platform, count(*) AS usable_answers, sum(d) AS directory,
       round(100.0 * sum(d) / count(*), 1) AS directory_pct
FROM cells WHERE usable = 1 GROUP BY phrasing, platform ORDER BY phrasing, platform;

-- name: 6 same prompts, two assistants: answers linking a directory (three runs; base: prompt-runs usable on both)
SELECT x.platform AS first, y.platform AS second, count(*) AS pairs,
       sum(x.d = 1 AND y.d = 1) AS both_link, sum(x.d = 1 AND y.d = 0) AS only_first,
       sum(x.d = 0 AND y.d = 1) AS only_second, sum(x.d = 0 AND y.d = 0) AS neither,
       round(100.0 * (sum(x.d = 1 AND y.d = 0) - sum(x.d = 0 AND y.d = 1)) / count(*), 1) AS gap_points
FROM cells x JOIN cells y ON y.run = x.run AND y.prompt = x.prompt AND x.platform < y.platform
WHERE x.usable = 1 AND y.usable = 1
GROUP BY x.platform, y.platform ORDER BY x.platform, y.platform;

-- name: 7 run-to-run agreement tables (same prompt, same assistant, two runs; both answers usable)
SELECT x.platform, x.run || '-' || y.run AS runs, count(*) AS prompts,
       sum(x.d = y.d) AS directory_same, sum(x.d) AS directory_first, sum(y.d) AS directory_second,
       sum(x.b = y.b) AS business_same, sum(x.b) AS business_first, sum(y.b) AS business_second,
       sum(x.l = y.l) AS link_same, sum(x.l) AS link_first, sum(y.l) AS link_second
FROM cells x JOIN cells y ON y.platform = x.platform AND y.prompt = x.prompt AND x.run < y.run
WHERE x.usable = 1 AND y.usable = 1
GROUP BY x.platform, x.run, y.run ORDER BY x.platform, runs;

-- name: 8 source type of every counted link (three runs)
SELECT platform, category, count(*) AS links, count(DISTINCT run || '|' || prompt) AS answers
FROM counted GROUP BY platform, category ORDER BY platform, links DESC;
