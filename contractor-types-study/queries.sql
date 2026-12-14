-- Study: AI answers by remodeling contractor type (400 prompts, 4 assistants, runs A, B, C, December 2026)
-- Dialect: SQLite. Run everything with:  python3 run.py
-- Tables loaded from the CSV files in this folder:
--   prompts(topic, category, phrasing, city, prompt)          the 400 prompts we wrote
--   answers(platform, collected_via, run, date, topic, category, prompt, outcome, usable)
--                                                              one row per run x assistant x prompt: the answer every figure uses
--   links(platform, run, prompt, url, domain, openlens_domain) every link stored with a usable answer; domain = the URL's host
--   domain_map(domain, url_contains, category, note)          rows of the shared OpenLens domain map (final, 14 Dec 2026)
--   domain_types(domain, category, note)                       OpenLens's own type of a stored domain (links.openlens_domain)
-- run.py adds one SQL function: parent(host), the registrable domain ("first significant subdomain": the last two labels,
-- or the last three when the second-to-last is com, net, org or co).
-- Definitions are in README.md ("Definitions used").

-- name: setup
CREATE VIEW usable AS
SELECT a.*, p.city, p.phrasing FROM answers a JOIN prompts p ON p.prompt = a.prompt WHERE a.usable = 1;

-- One row per distinct link per answer (URL compared lowercased); host = the URL's own host (links.domain), lowercased, without
-- a leading www. or m.; openlens_domain = the domain OpenLens stored for the link, the same way (used only for OpenLens's type)
CREATE VIEW cited AS
SELECT DISTINCT l.platform, l.run, l.prompt, lower(l.url) AS url,
       CASE WHEN lower(l.domain) LIKE 'www.%' THEN substr(lower(l.domain), 5)
            WHEN lower(l.domain) LIKE 'm.%' THEN substr(lower(l.domain), 3)
            ELSE lower(l.domain) END AS host,
       CASE WHEN lower(l.openlens_domain) LIKE 'www.%' THEN substr(lower(l.openlens_domain), 5)
            WHEN lower(l.openlens_domain) LIKE 'm.%' THEN substr(lower(l.openlens_domain), 3)
            ELSE lower(l.openlens_domain) END AS openlens_domain
FROM links l
JOIN usable a ON a.platform = l.platform AND a.run = l.run AND a.prompt = l.prompt;

-- Source type, from the link's own host: the first matching URL rule (map order; the host or a parent of it matches, case ignored),
-- then the map (the host, then its parent domain), then OpenLens's type of the stored domain (openlens_domain), else unclassified
CREATE VIEW classified AS
SELECT c.*,
  COALESCE(
    (SELECT m.category FROM domain_map m
      WHERE m.url_contains != '' AND (c.host = m.domain OR c.host LIKE '%.' || m.domain)
        AND instr(c.url, lower(m.url_contains)) > 0
      ORDER BY m.rowid LIMIT 1),
    (SELECT m.category FROM domain_map m WHERE m.url_contains = '' AND m.domain = c.host ORDER BY m.rowid DESC LIMIT 1),
    (SELECT m.category FROM domain_map m WHERE m.url_contains = '' AND m.domain = parent(c.host) ORDER BY m.rowid DESC LIMIT 1),
    (SELECT t.category FROM domain_types t WHERE t.domain = c.openlens_domain),
    'unclassified') AS category
FROM cited c;

CREATE VIEW counted AS
SELECT * FROM classified WHERE category != 'not_a_source';

-- One row per usable answer: d = links a directory or listing site, b = links a business or brand site, l = has a counted link
CREATE VIEW flags AS
SELECT a.platform, a.run, a.prompt, a.topic, a.category, a.city,
       EXISTS (SELECT 1 FROM counted c WHERE c.platform = a.platform AND c.run = a.run AND c.prompt = a.prompt
                 AND c.category = 'directory_or_listing') AS d,
       EXISTS (SELECT 1 FROM counted c WHERE c.platform = a.platform AND c.run = a.run AND c.prompt = a.prompt
                 AND c.category = 'brand_or_business') AS b,
       EXISTS (SELECT 1 FROM counted c WHERE c.platform = a.platform AND c.run = a.run AND c.prompt = a.prompt) AS l
FROM usable a;
CREATE TABLE f AS SELECT * FROM flags;

-- name: 1 coverage (usable answers per assistant and run; base: the 400 prompts)
SELECT platform, run, min(date) AS day, sum(usable) AS usable_answers, count(*) AS prompts,
       round(100.0 * sum(usable) / count(*), 1) AS coverage_pct,
       sum(outcome = 'no_overview') AS no_ai_overview, sum(outcome = 'excluded_intent') AS excluded_intent,
       group_concat(DISTINCT collected_via) AS collected_via
FROM answers GROUP BY platform, run ORDER BY platform, run;

-- name: 2 single shares, three runs pooled (base: usable answers of the assistant)
SELECT platform, count(*) AS usable_answers, sum(d) AS directory, sum(b) AS business_or_brand_site, sum(l) AS any_link,
       round(100.0 * sum(d) / count(*), 1) AS directory_pct, round(100.0 * sum(b) / count(*), 1) AS business_pct,
       round(100.0 * sum(l) / count(*), 1) AS any_link_pct
FROM f GROUP BY platform ORDER BY platform;

-- name: 3 single shares per run
SELECT platform, run, count(*) AS usable_answers, sum(d) AS directory, sum(b) AS business_or_brand_site, sum(l) AS any_link
FROM f GROUP BY platform, run ORDER BY platform, run;

-- name: 4 same prompts, two assistants: answers linking a directory (first assistant x second), per run and pooled
WITH pairs(a, b) AS (VALUES ('Perplexity', 'ChatGPT'), ('Perplexity', 'Gemini'), ('ChatGPT', 'Gemini')),
j AS (SELECT p.a, p.b, x.run, x.d AS da, y.d AS db FROM pairs p
      JOIN f x ON x.platform = p.a JOIN f y ON y.platform = p.b AND y.run = x.run AND y.prompt = x.prompt)
SELECT a || ' vs ' || b AS pair, run, count(*) AS pairs, sum(da AND db) AS both_link, sum(da AND NOT db) AS only_first,
       sum(db AND NOT da) AS only_second, sum(NOT da AND NOT db) AS neither,
       round(100.0 * (sum(da AND NOT db) - sum(db AND NOT da)) / count(*), 2) AS gap_points
FROM j GROUP BY a, b, run
UNION ALL
SELECT a || ' vs ' || b, 'A+B+C', count(*), sum(da AND db), sum(da AND NOT db), sum(db AND NOT da), sum(NOT da AND NOT db),
       round(100.0 * (sum(da AND NOT db) - sum(db AND NOT da)) / count(*), 2)
FROM j GROUP BY a, b
ORDER BY 1, 2;

-- name: 5 run-to-run agreement inputs (prompts usable in both runs of a pair; outcome yes/no counts)
WITH rp(r1, r2) AS (VALUES ('A', 'B'), ('A', 'C'), ('B', 'C'))
SELECT x.platform, rp.r1 || '-' || rp.r2 AS runs, count(*) AS prompts,
       sum(x.d = y.d) AS agree_directory, sum(x.b = y.b) AS agree_business, sum(x.l = y.l) AS agree_any_link
FROM rp JOIN f x ON x.run = rp.r1 JOIN f y ON y.run = rp.r2 AND y.platform = x.platform AND y.prompt = x.prompt
GROUP BY x.platform, rp.r1, rp.r2 ORDER BY 1, 2;
