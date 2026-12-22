#!/usr/bin/env python3
"""V10Ln5: export seat/rating context rows from server collector.db (READ ONLY)."""
import os
import sqlite3
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
DB = HOME / "tankgo" / "collector" / "collector.db"
OUT = HOME / "tankgo" / "v10ln5" / "seat.tsv"

con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
c = con.cursor()
rows = c.execute("""
SELECT match_id, ranked, started_at, home_team_id, away_team_id,
       home_score, away_score, winner,
       home_rating_before, away_rating_before,
       json_extract(match_json,'$.home_model_sha256'),
       json_extract(match_json,'$.away_model_sha256'),
       json_extract(match_json,'$.home_is_teacher'),
       json_extract(match_json,'$.away_is_teacher')
FROM matches ORDER BY started_at
""").fetchall()
hdr = ["match_id","ranked","started_at","home_team_id","away_team_id","home_score",
       "away_score","winner","home_rating","away_rating","home_sha","away_sha",
       "home_teacher","away_teacher"]
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\t".join(hdr) + "\n")
    for r in rows:
        f.write("\t".join("" if v is None else str(v).replace("\t"," ").replace("\n"," ") for v in r) + "\n")
print("wrote", OUT, OUT.stat().st_size, "rows", len(rows))
con.close()
