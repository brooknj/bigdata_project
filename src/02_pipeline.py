"""Raw CSV (S3) -> cleaning -> team_season_impact (Parquet, S3).

Usage on Onyxia:  export S3_BUCKET=<bucket> ; python src/02_pipeline.py
Offline test:     LOCAL_ROOT=./local python src/02_pipeline.py
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from common import connect, path

SQL = Path(__file__).parent / "sql"
RAW_TEAM = path("raw", "modern_RAPTOR_by_team.csv")
RAW_PLAYER = path("raw", "modern_RAPTOR_by_player.csv")


def main() -> None:
    t0 = time.perf_counter()
    con = connect()

    # --- data quality audit on the raw file (before cleaning) ---
    q = con.execute(f"""
        SELECT
            COUNT(*)                                                  AS rows_raw,
            COUNT(*) FILTER (WHERE mp = 0)                            AS r1_mp_zero,
            COUNT(*) FILTER (WHERE raptor_box_total IS NULL
                               OR war_total IS NULL)                  AS r2_null_ratings,
            COUNT(*) FILTER (WHERE poss < 100)                        AS r3_low_sample,
            COUNT(*) FILTER (WHERE abs(raptor_total) > 20)            AS extreme_values,
            COUNT(*) - COUNT(DISTINCT (player_id, season, season_type, team)) AS duplicate_keys
        FROM read_csv_auto('{RAW_TEAM}')
    """).fetchdf().iloc[0].to_dict()
    q["r4_ids_with_several_names"] = con.execute(f"""
        SELECT COUNT(*) FROM (
            SELECT player_id FROM read_csv_auto('{RAW_PLAYER}')
            GROUP BY player_id HAVING COUNT(DISTINCT player_name) > 1)
    """).fetchone()[0]

    # --- transformations ---
    con.execute((SQL / "01_clean_team_stints.sql").read_text().replace("{raw_team}", RAW_TEAM))
    con.execute((SQL / "02_team_season_impact.sql").read_text())
    q["rows_clean"] = con.execute("SELECT COUNT(*) FROM team_stints").fetchone()[0]

    # --- write processed layer ---
    for table in ("team_stints", "team_season_impact", "season_summary"):
        con.execute(f"COPY {table} TO '{path('processed', table + '.parquet')}' (FORMAT parquet)")

    q = {k: int(v) for k, v in q.items()}
    q["run_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    q["duration_s"] = round(time.perf_counter() - t0, 3)
    con.execute(f"COPY (SELECT '{json.dumps(q)}' AS report) TO '{path('quality', 'quality_report.csv')}'")

    print(json.dumps(q, indent=2))
    print(con.execute("SELECT * FROM season_summary").fetchdf().round(2).to_string(index=False))


if __name__ == "__main__":
    main()
