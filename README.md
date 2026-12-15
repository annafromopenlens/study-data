# OpenLens study data

The data and queries behind the studies OpenLens publishes. Every figure in a published article can be re-run from this repository with SQL, using nothing but Python 3.

Each study has its own folder with `README.md` (the question, the method, the definitions, the limits), the data as CSV, `queries.sql`, and `run.py`.

| Study | Folder |
|---|---|
| Which sites appear beside Google AI Overviews (200 local searches, December 2026) | [`ai-overviews-study`](ai-overviews-study/) |
| Which sources AI assistants cite when asked for a dentist (50 prompts, 4 assistants, December 2026) | [`dentists-study`](dentists-study/) |
| Which sources AI assistants cite when asked for a real estate agent (50 prompts, 4 assistants, December 2026) | [`real-estate-agents-study`](real-estate-agents-study/) |
| Which sources AI assistants cite when asked for a restaurant (50 prompts, 4 assistants, December 2026) | [`restaurants-study`](restaurants-study/) |
| Which sources AI assistants cite when asked for a remodeling contractor (50 prompts, 4 assistants, December 2026) | [`remodeling-contractors-study`](remodeling-contractors-study/) |
| Which sources AI assistants cite when asked for an HVAC company or plumber (50 prompts, 4 assistants, December 2026) | [`hvac-plumbing-study`](hvac-plumbing-study/) |
| Which sources AI assistants link when asked for a restaurant, by type of restaurant (192 prompts, 4 assistants, 3 runs, December 2026) | [`restaurant-types-study`](restaurant-types-study/) |
| Which sources AI assistants link when asked for a vet, by type of vet care (240 prompts, 4 assistants, 3 runs, December 2026) | [`veterinary-service-types-study`](veterinary-service-types-study/) |
| How often AI answers link a directory, by kind of real estate agent and by assistant (384 prompts, 3 assistants, 3 runs, December 2026) | [`real-estate-agent-types-study`](real-estate-agent-types-study/) |
| How often AI answers link a directory when asked for a remodeling contractor, by type of project and by assistant (400 prompts, 4 assistants, 3 runs, December 2026) | [`contractor-types-study`](contractor-types-study/) |
| Which sources AI assistants link when asked for a financial advisor, CPA or tax professional, by type of advice (400 prompts, 4 assistants, 3 runs, December 2026) | [`financial-advisor-types-study`](financial-advisor-types-study/) |
| How often AI answers link a directory or a business site when asked for a dentist, by type of dental need and by assistant (336 prompts, 4 assistants, 3 runs, December 2026) | [`dental-service-types-study`](dental-service-types-study/) |
| Which sources AI assistants link when asked for an HVAC company or plumber, by type of job (192 prompts, 4 assistants, 3 runs, December 2026) | [`hvac-plumbing-service-types-study`](hvac-plumbing-service-types-study/) |
| How often AI answers link a directory when asked for medical care, by kind of care and by assistant (128 prompts, 3 assistants, 3 runs, December 2026; reproducibility kit) | [`medical-service-types-study`](medical-service-types-study/) |

## What may never be in this repo

This repository is public. These rules are enforced by `scripts/check_guardrails.py`, which runs on every push and pull request.

1. **No identifying data from OpenLens's product.** No user, customer, organization, workspace, team, project or account identifiers. No names, emails or domains of customers. No customer prompts or brands.
2. **No counts of OpenLens users, customers, accounts or organizations.** Not as a figure, not in a sentence, not in a file name.
3. **Only OpenLens's own study projects.** A study project is one the marketing team created to run a study, with prompts we wrote ourselves. Its rows may be published, because they describe what AI platforms answered, not who uses OpenLens. That includes the full answer text, with email addresses removed.
4. **Customer data only as an aggregate, and never here.** Aggregates over customer projects need at least thirty organizations or one hundred runs, exclude internal accounts and carry no names. They are published as a table in the article, not as rows in this repo.
5. **Every column is a deliberate choice.** A CSV may only have the columns listed in its study's `README.md`. Adding a column means editing `README.md` in the same pull request, where a reviewer sees it.
6. **No row-level identifiers.** No answer, run, prompt or response IDs, and no timestamps finer than a day.

7. **Denominators and small groups count too.** A percentage can reveal how many customers or sites exist through its base (for example "x% of N sites checked in OpenLens"). Study figures may only use bases we created ourselves: our own prompts, searches and answers. A figure built on customer data is never published with a base or group smaller than thirty organizations, and its base is not stated.

8. **Only OpenLens team members open pull requests.** Everyone else is welcome to open an issue. A pull request from anyone outside the OpenLens team is closed without review.

9. **Never cite private product code.** No file paths, line numbers, constants, commit hashes or code excerpts from OpenLens's private repositories, in any file here. Product facts come only from public documentation.

Each study lives in its own folder with a README that says what the data is for, how it was collected, what each file holds, and how to re-run it.

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add a study.

## Licence

See [LICENSE](LICENSE).
