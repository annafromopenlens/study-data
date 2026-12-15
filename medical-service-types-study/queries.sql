-- Medical service types study: the counts behind every published figure.
-- run.py loads prompts.csv and answers.csv into SQLite tables of the same names and runs each query below.
-- One answer = one prompt asked of one assistant in one run; links_directory = 1 when it links a directory or listing site.

-- name: answers_per_platform_run
SELECT platform, run, count(*) AS answers, sum(usable) AS usable, sum(links_directory) AS linking_directory
FROM answers GROUP BY platform, run ORDER BY platform, run;

-- name: share_by_platform
SELECT platform, sum(links_directory) AS linking_directory, count(*) AS answers,
       round(100.0 * sum(links_directory) / count(*), 1) AS share_pct
FROM answers WHERE usable = 1 GROUP BY platform ORDER BY platform;

-- name: share_by_category
SELECT category, sum(links_directory) AS linking_directory, count(*) AS answers,
       round(100.0 * sum(links_directory) / count(*), 1) AS share_pct
FROM answers WHERE usable = 1 GROUP BY category ORDER BY category;

-- name: share_by_platform_and_category
SELECT platform, category, sum(links_directory) AS linking_directory, count(*) AS answers,
       round(100.0 * sum(links_directory) / count(*), 1) AS share_pct
FROM answers WHERE usable = 1 GROUP BY platform, category ORDER BY platform, category;

-- name: same_prompts_perplexity_vs_chatgpt
SELECT sum(a.links_directory = 1 AND b.links_directory = 1) AS both_linked,
       sum(a.links_directory = 1 AND b.links_directory = 0) AS only_perplexity,
       sum(a.links_directory = 0 AND b.links_directory = 1) AS only_chatgpt,
       sum(a.links_directory = 0 AND b.links_directory = 0) AS neither
FROM answers a JOIN answers b ON a.prompt = b.prompt AND a.run = b.run
WHERE a.platform = 'Perplexity' AND b.platform = 'ChatGPT';
