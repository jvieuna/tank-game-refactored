#!/usr/bin/env python3
"""V10Ln5: export per-match sha/outcome rows from server collector.db (READ ONLY).

Writes ~/tankgo/v10ln5/pairs.tsv (tab-separated) — no writes to the DB, no collector changes.
"""
import json
import os
import sqlite3
import sys
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
DB = HOME / "tankgo" / "collector" / "collector.db"
OUTDIR = HOME / "tankgo" / "v10ln5"
OUTDIR.mkdir(parents=True, exist_ok=True)
OUT = OUTDIR / "pairs.tsv"

uri = f"file:{DB}?mode=ro"
con = sqlite3.connect(uri, uri=True)
c = con.cursor()

print("sqlite", sqlite3.sqlite_version)
print("count", c.execute("select count(*) from matches").fetchone()[0])
print("json1", c.execute("select json_extract('{\"a\":1}','$.a')").fetchone())

rows = c.execute(
    """
    SELECT match_id, mode, ranked, status, started_at,
           home_team_id, away_team_id, home_name, away_name,
           home_score, away_score, winner,
           json_extract(match_json,'$.home_model_sha256'),
           json_extract(match_json,'$.away_model_sha256'),
           json_extract(match_json,'$.home_is_teacher'),
           json_extract(match_json,'$.away_is_teacher'),
           json_extract(match_json,'$.home_models.mode'),
           json_extract(match_json,'$.away_models.mode'),
           json_extract(match_json,'$.home_models.assault_sha256'),
           json_extract(match_json,'$.home_models.sniper_sha256'),
           json_extract(match_json,'$.away_models.assault_sha256'),
           json_extract(match_json,'$.away_models.sniper_sha256'),
           json_extract(match_json,'$.rules_version'),
           json_extract(match_json,'$.seed'),
           json_extract(match_json,'$.ticks')
    FROM matches
    ORDER BY started_at
    """
).fetchall()

hdr = ["match_id", "mode", "ranked", "status", "started_at",
       "home_team_id", "away_team_id", "home_name", "away_name",
       "home_score", "away_score", "winner",
       "home_sha", "away_sha", "home_is_teacher", "away_is_teacher",
       "home_models_mode", "away_models_mode",
       "home_assault_sha", "home_sniper_sha", "away_assault_sha", "away_sniper_sha",
       "rules_version", "seed", "ticks"]

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\t".join(hdr) + "\n")
    for r in rows:
        vals = []
        for v in r:
            if v is None:
                vals.append("")
            else:
                s = str(v).replace("\t", " ").replace("\n", " ")
                vals.append(s)
        f.write("\t".join(vals) + "\n")

print("wrote", OUT, OUT.stat().st_size, "rows", len(rows))
con.close()
