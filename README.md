# OpenLens study data

The data and queries behind the studies OpenLens publishes. Every figure in a published article can be re-run from this repository with SQL, using nothing but Python 3.

Each study has its own folder with `STUDY.md` (the question, the method, the definitions, the limits), the data as CSV, `queries.sql`, and `run.py`.

| Study | Folder |
|---|---|
| Which sites appear beside Google AI Overviews (200 local searches, December 2026) | [`google-ai-overviews-local-2026`](google-ai-overviews-local-2026/) |

## What may never be in this repo

This repository is public. These rules are enforced by `scripts/check_guardrails.py`, which runs on every push and pull request.

1. **No identifying data from OpenLens's product.** No user, customer, organization, workspace, team, project or account identifiers. No names, emails or domains of customers. No customer prompts or brands.
2. **No counts of OpenLens users, customers, accounts or organizations.** Not as a figure, not in a sentence, not in a file name.
3. **Only OpenLens's own study projects.** A study project is one the marketing team created to run a study, with prompts we wrote ourselves. Its rows may be published, because they describe what AI platforms answered, not who uses OpenLens.
4. **Customer data only as an aggregate, and never here.** Aggregates over customer projects need at least thirty organizations or one hundred runs, exclude internal accounts and carry no names. They are published as a table in the article, not as rows in this repo.
5. **Every column is a deliberate choice.** A CSV may only have the columns listed in its study's `STUDY.md`. Adding a column means editing `STUDY.md` in the same pull request, where a reviewer sees it.
6. **No row-level identifiers.** No answer, run, prompt or response IDs, and no timestamps finer than a day.

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add a study.

## Licence

See [LICENSE](LICENSE).
