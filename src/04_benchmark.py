"""Measurements used to justify the technical choices (5 runs, median).

B1 same aggregation on CSV vs Parquet (DuckDB)
B2 same aggregation with DuckDB vs pandas vs Polars (raw CSV)
B3 storage size CSV vs Parquet
"""
import statistics
import time

import pandas as pd
import polars as pl

from common import connect, path

RUNS = 5
AGG = """SELECT season, team, 5*SUM(raptor_offense*poss)/SUM(poss) AS off, SUM(war_reg_season) AS war
         FROM {src} WHERE season_type='RS' AND mp>0 GROUP BY season, team"""


def bench(fn) -> float:
    times = []
    for _ in range(RUNS):
        t = time.perf_counter(); fn(); times.append(time.perf_counter() - t)
    return statistics.median(times) * 1000


def main() -> None:
    con = connect()
    csv = path("raw", "modern_RAPTOR_by_team.csv")
    pq = path("processed", "team_stints.parquet")
    csv_bytes = con.execute(f"SELECT content FROM read_blob('{csv}')").fetchone()[0]

    local = "/tmp/raptor_team.csv"
    open(local, "wb").write(csv_bytes)
    res = {
        "B1 DuckDB on CSV (S3)": bench(lambda: con.execute(AGG.format(src=f"read_csv_auto('{csv}')")).fetchall()),
        "B1 DuckDB on Parquet (S3)": bench(lambda: con.execute(AGG.format(src=f"read_parquet('{pq}')")).fetchall()),
        "B2 DuckDB (local CSV)": bench(lambda: con.execute(AGG.format(src=f"read_csv_auto('{local}')")).fetchall()),
        "B2 pandas (local CSV)": bench(lambda: pd.read_csv(local)
                                       .query("season_type=='RS' and mp>0")
                                       .assign(w=lambda d: d.raptor_offense * d.poss)
                                       .groupby(["season", "team"]).agg(w=("w", "sum"), poss=("poss", "sum"),
                                                                        war=("war_reg_season", "sum"))),
        "B2 Polars (local CSV)": bench(lambda: pl.read_csv(local)
                                       .filter((pl.col("season_type") == "RS") & (pl.col("mp") > 0))
                                       .group_by("season", "team")
                                       .agg((pl.col("raptor_offense") * pl.col("poss")).sum(),
                                            pl.col("war_reg_season").sum())),
    }
    pq_size = con.execute(f"SELECT size FROM read_blob('{pq}')").fetchone()[0]
    for k, v in res.items():
        print(f"{k:<28} {v:8.1f} ms")
    print(f"B3 CSV raw team file: {len(csv_bytes)/1e6:.2f} MB | Parquet clean: {pq_size/1e6:.2f} MB")



if __name__ == "__main__":
    main()
