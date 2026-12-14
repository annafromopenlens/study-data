#!/usr/bin/env python3
"""Guardrail check for this repository. Fails (exit 1) when a file could expose identifying data.

Rules (see README.md, "What may never be in this repo"):
  1. Every study folder has README.md with front matter: source: own-study-project, customer_data: none.
  2. Every CSV column is on the allowed list in the study's README.md (`columns:`), so a new column is a deliberate choice.
  3. No UUIDs, email addresses, or long hex identifiers anywhere in the repo.
  4. No sentence that counts OpenLens users, customers, accounts, organizations, workspaces or teams.
Run:  python3 scripts/check_guardrails.py
"""
import csv, pathlib, re, sys

root = pathlib.Path(__file__).resolve().parent.parent
errors = []

# No lookarounds and no \b: the 8-4-4-4-12 shape is specific enough on its own, and an identifier glued to a word or hex
# character (e.g. "item-paleo_<uuid>" or "...-7<uuid>-overview") must still be caught.
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
HEX = re.compile(r"(?<![0-9a-f])[0-9a-f]{24,}(?![0-9a-f])", re.I)
COUNT = re.compile(
    r"\b\d[\d,.]*\s*(k|m|thousand|million)?\s+(active\s+|paying\s+|total\s+|registered\s+)?"
    r"(users?|customers?|accounts?|organi[sz]ations?|workspaces?|teams?|clients?|seats?|subscribers?)\b"
    r"|\b(users?|customers?|accounts?|organi[sz]ations?|workspaces?|clients?)\b[^.\n]{0,25}\b(number|count|total|has|have|had)\b[^.\n]{0,25}\d",
    re.I,
)
SKIP_DIRS = {".git", "scripts", ".github"}

def files():
    for p in sorted(root.rglob("*")):
        if p.is_file() and not (set(p.relative_to(root).parts) & SKIP_DIRS):
            yield p

for p in files():
    rel = p.relative_to(root)
    if rel.name != "LICENSE" and p.suffix.lower() not in {".csv", ".md", ".sql", ".py", ".json", ".txt", ".yml"}:
        errors.append(f"{rel}: file type not allowed in this repo")
        continue
    if rel.name == "LICENSE":
        continue
    text = p.read_text(encoding="utf-8", errors="replace")
    for name, rx in (("UUID", UUID), ("email address", EMAIL), ("long hex identifier", HEX)):
        if rx.search(text):
            errors.append(f"{rel}: contains a {name}")
    if p.suffix.lower() in {".md", ".sql", ".txt"} and rel.name not in {"CONTRIBUTING.md"}:
        for m in COUNT.finditer(text):
            errors.append(f"{rel}: counts users, customers or accounts: '{m.group(0).strip()}'")

for study in sorted(d for d in root.iterdir() if d.is_dir() and not d.name.startswith(".") and d.name not in SKIP_DIRS):
    manifest = study / "README.md"
    if not manifest.exists():
        errors.append(f"{study.name}: missing README.md")
        continue
    head = manifest.read_text(encoding="utf-8").split("---")
    fm = head[1] if len(head) > 2 else ""
    if not re.search(r"^source:\s*own-study-project\s*$", fm, re.M):
        errors.append(f"{study.name}/README.md: front matter must say 'source: own-study-project'")
    if not re.search(r"^customer_data:\s*none\s*$", fm, re.M):
        errors.append(f"{study.name}/README.md: front matter must say 'customer_data: none'")
    allowed = {}
    for m in re.finditer(r"^\s{2}([\w.-]+\.csv):\s*\[(.*?)\]\s*$", fm, re.M):
        allowed[m.group(1)] = [c.strip() for c in m.group(2).split(",")]
    for csv_path in sorted(study.glob("*.csv")):
        with open(csv_path, newline="", encoding="utf-8") as f:
            header = next(csv.reader(f), [])
        if csv_path.name not in allowed:
            errors.append(f"{study.name}/{csv_path.name}: columns not listed in README.md")
        elif header != allowed[csv_path.name]:
            errors.append(f"{study.name}/{csv_path.name}: columns {header} differ from the allowed {allowed[csv_path.name]}")

if errors:
    print("GUARDRAIL CHECK FAILED")
    print("\n".join(" - " + e for e in errors))
    sys.exit(1)
print("Guardrail check passed.")
