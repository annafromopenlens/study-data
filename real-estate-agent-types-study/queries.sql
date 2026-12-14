-- Study: AI answers by real estate agent type (384 prompts, ChatGPT, Perplexity, Gemini, three runs, 11-12 Dec 2026)
-- Dialect: SQLite. Run everything with:  python3 run.py
-- Tables loaded from the CSV files in this folder:
--   prompts(category, service, phrasing, city, prompt)      the 384 prompts we wrote
--   answers(platform, collected_via, run, date, category, prompt, outcome, usable)
--                                                           one row per prompt, platform and run (3,456 rows)
--   links(platform, run, prompt, url, domain, openlens_domain)
--                                                           every link stored with a usable answer; domain = the URL's host
--   domain_map(domain, url_contains, category, note)        the rows of the shared OpenLens domain map these links reach
--   domain_types(domain, category, note)                    OpenLens's own type of a stored domain (links.openlens_domain)
-- run.py adds one SQL function, parent_domain(host): the registrable domain ("reviews.example.com" -> "example.com";
-- "a.example.co.uk" -> "example.co.uk"), so a subdomain falls back to its parent's row in the map.
-- Definitions are in README.md ("Definitions used"). run.py takes the per_answer view below and computes the
-- shares, gaps, 95% intervals, run-to-run agreement and the Benjamini-Hochberg family in Python.

-- name: setup
CREATE INDEX answers_key ON answers(platform, run, prompt);
CREATE VIEW usable AS
SELECT * FROM answers WHERE usable = 1;

-- One row per distinct link per answer (the URL compared in lower case)
CREATE TABLE cited AS
SELECT DISTINCT l.platform, l.run, l.prompt, lower(l.url) AS url, lower(l.domain) AS host, lower(l.openlens_domain) AS openlens_domain
FROM links l
JOIN usable a ON a.platform = l.platform AND a.run = l.run AND a.prompt = l.prompt;

-- Source type of each link, decided from the link's own host in this order: a URL rule (in domain_map order; the host or a
-- subdomain of it matches and the URL contains url_contains, case ignored), then the host itself in domain_map (so a
-- subdomain row such as reviews.birdeye.com applies), then the host's registrable domain in domain_map, then OpenLens's own
-- type of the domain OpenLens stored for the link (domain_types, matched on openlens_domain), else unclassified
CREATE INDEX map_domain ON domain_map(domain);
CREATE INDEX types_domain ON domain_types(domain);
CREATE TABLE classified AS
SELECT c.*,
  COALESCE(
    (SELECT m.category FROM domain_map m
      WHERE m.url_contains != '' AND (c.host = m.domain OR c.host LIKE '%.' || m.domain)
        AND instr(c.url, lower(m.url_contains)) > 0
      ORDER BY m.rowid LIMIT 1),
    (SELECT m.category FROM domain_map m WHERE m.url_contains = '' AND m.domain = c.host),
    (SELECT m.category FROM domain_map m WHERE m.url_contains = '' AND m.domain = parent_domain(c.host)),
    (SELECT t.category FROM domain_types t WHERE t.domain = c.openlens_domain),
    'unclassified') AS category
FROM cited c;

-- Image and asset hosts (not_a_source) are not links to a source and are left out
CREATE TABLE counted AS
SELECT * FROM classified WHERE category != 'not_a_source';
CREATE INDEX counted_answer ON counted(platform, run, prompt, category);

-- One row per usable answer: does it link a directory or listing site (d), a business or brand site (b), anything (l)?
CREATE TABLE per_answer AS
SELECT a.run, a.platform, a.prompt, a.outcome, p.category, p.service, p.city, p.phrasing,
       EXISTS (SELECT 1 FROM counted c WHERE c.platform = a.platform AND c.run = a.run AND c.prompt = a.prompt
                 AND c.category = 'directory_or_listing') AS d,
       EXISTS (SELECT 1 FROM counted c WHERE c.platform = a.platform AND c.run = a.run AND c.prompt = a.prompt
                 AND c.category = 'brand_or_business') AS b,
       EXISTS (SELECT 1 FROM counted c WHERE c.platform = a.platform AND c.run = a.run AND c.prompt = a.prompt) AS l
FROM usable a JOIN prompts p ON p.prompt = a.prompt;

-- name: 1 coverage: usable answers per run and platform (base: the 384 prompts)
SELECT run, platform, sum(usable) AS usable_answers, count(*) AS prompts,
       sum(CASE WHEN outcome = 'success, intent not read' THEN 1 ELSE 0 END) AS usable_not_read,
       round(100.0 * sum(usable) / count(*), 1) AS coverage_pct
FROM answers GROUP BY run, platform ORDER BY run, platform;

-- name: 2 answers linking a directory, a business or brand site, or anything, per platform, three runs pooled
SELECT platform, count(*) AS usable_answers, sum(d) AS linking_directory, sum(b) AS linking_business_site,
       sum(l) AS with_any_link,
       round(100.0 * sum(d) / count(*), 1) AS directory_pct,
       round(100.0 * sum(b) / count(*), 1) AS business_pct,
       round(100.0 * sum(l) / count(*), 1) AS any_link_pct
FROM per_answer GROUP BY platform ORDER BY platform;

-- name: 3 the same, per run
SELECT run, platform, count(*) AS usable_answers, sum(d) AS linking_directory, sum(b) AS linking_business_site,
       sum(l) AS with_any_link
FROM per_answer GROUP BY run, platform ORDER BY run, platform;

-- name: 4 same-prompt pairs: Perplexity against ChatGPT, and Perplexity against Gemini (directory outcome, three runs)
SELECT 'Perplexity vs ChatGPT' AS pair,
       sum(x.d = 1 AND y.d = 0) AS only_perplexity, sum(x.d = 0 AND y.d = 1) AS only_other,
       sum(x.d = 1 AND y.d = 1) AS both, sum(x.d = 0 AND y.d = 0) AS neither, count(*) AS pairs
FROM per_answer x JOIN per_answer y ON y.run = x.run AND y.prompt = x.prompt AND y.platform = 'ChatGPT'
WHERE x.platform = 'Perplexity'
UNION ALL
SELECT 'Perplexity vs Gemini',
       sum(x.d = 1 AND y.d = 0), sum(x.d = 0 AND y.d = 1), sum(x.d = 1 AND y.d = 1), sum(x.d = 0 AND y.d = 0), count(*)
FROM per_answer x JOIN per_answer y ON y.run = x.run AND y.prompt = x.prompt AND y.platform = 'Gemini'
WHERE x.platform = 'Perplexity';

-- name: 5 answers linking a directory per agent category and platform (three runs)
SELECT category, platform, count(*) AS usable_answers, sum(d) AS linking_directory,
       round(100.0 * sum(d) / count(*), 1) AS directory_pct
FROM per_answer GROUP BY category, platform ORDER BY category, platform;

-- name: 6 the per-answer rows run.py analyses (first rows only; run.py reads them all)
SELECT run, platform, category, service, city, phrasing, outcome, d, b, l FROM per_answer
ORDER BY run, platform, category, service, city, phrasing LIMIT 5;
