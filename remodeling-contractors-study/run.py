#!/usr/bin/env python3
"""Load the CSV files in this folder into an in-memory SQLite database and run every query in queries.sql.
Standard library only:  python3 run.py"""
import csv, re, sqlite3, pathlib

here = pathlib.Path(__file__).parent
db = sqlite3.connect(":memory:")
db.create_function("regexp", 2, lambda pattern, value: 1 if value is not None and re.search(pattern, value) else 0)

def load(table, file, cols):
    db.execute(f"CREATE TABLE {table} ({', '.join(cols)})")
    with open(here / file, newline="", encoding="utf-8") as f:
        rows = [[r.get(c, "") or "" for c in cols] for r in csv.DictReader(f)]
    db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(cols))})", rows)

load("prompts", "prompts.csv", ["topic", "prompt"])
load("answers", "answers.csv", ["platform", "collected_via", "date", "topic", "prompt", "outcome", "usable", "answer_text"])
db.execute("UPDATE answers SET usable = CAST(usable AS INTEGER)")
load("links", "links.csv", ["platform", "prompt", "url", "domain"])
load("mentions", "mentions.csv", ["platform", "prompt", "brand", "position"])
db.execute("UPDATE mentions SET position = CAST(position AS INTEGER)")
load("brands", "brands.csv", ["brand"])
load("domain_map", "domain-map.csv", ["domain", "url_contains", "category", "note"])
load("domain_types", "domain-types.csv", ["domain", "category", "note"])

blocks = re.split(r"^-- name: ", (here / "queries.sql").read_text(encoding="utf-8"), flags=re.M)[1:]
for b in blocks:
    title, _, sql = b.partition("\n")
    print(f"\n== {title}")
    if title == "setup":
        db.executescript(sql)
        continue
    cur = db.execute(sql.strip().rstrip(";"))
    print(" | ".join(d[0] for d in cur.description))
    for row in cur:
        print(" | ".join(str(v) for v in row))
