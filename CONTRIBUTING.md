# Adding a study

Only OpenLens team members open pull requests. Others can open an issue.

1. Create a folder named for the study, for example `ai-overviews-study/`, with a `README.md` that says what the data is for.
2. Export the rows from the study project only. Check that the project was created for the study (not a customer project) and name it in your pull request.
3. Keep only the columns you need. Drop every ID. Round dates to the day.
4. Write `README.md`. Its front matter must say `source: own-study-project`, `customer_data: none`, and list each CSV with its allowed columns.
5. Write `queries.sql` and `run.py` so every published figure comes out of a query. Run `python3 run.py` and compare against the article.
6. Run `python3 scripts/check_guardrails.py`. It must pass.
7. Push, or open a pull request. Anna checks the project, the columns and the figures, and an outside re-run (someone who didn't build the study) recomputes the figures from these files before the article goes live.

Never add a figure that counts OpenLens users, customers, accounts or organizations. If an article needs a customer-based figure, publish the aggregate table in the article, with at least 30 organizations or 100 runs behind it, and keep the rows out of this repo.
