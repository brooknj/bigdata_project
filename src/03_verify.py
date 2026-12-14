"""Independent verification of the pipeline results.

V1 recompute team_season_impact with Polars (different engine) from the RAW file
V2 cross-file reconciliation: sum of WAR by team stint == WAR in the player file
V3 external check: top team by WAR vs best regular-season record (basketball-reference)
"""
import sys
from pathlib import Path

import polars as pl

from common import connect, path

REF = Path(__file__).parent / "reference" / "best_record_by_season.csv"


def read(con, p: str, fmt: str) -> pl.DataFrame:
    fn = "read_csv_auto" if fmt == "csv" else "read_parquet"
    return pl.from_pandas(con.execute(f"SELECT * FROM {fn}('{p}')").fetchdf())


def main() -> int:
    con = connect()
    raw = read(con, path("raw", "modern_RAPTOR_by_team.csv"), "csv")
    players = read(con, path("raw", "modern_RAPTOR_by_player.csv"), "csv")
    impact = read(con, path("processed", "team_season_impact.parquet"), "parquet")
    ok = True

    # V1 -------------------------------------------------------------------
    rs = raw.filter((pl.col("season_type") == "RS") & (pl.col("mp") > 0)
                    & pl.col("raptor_offense").is_not_null() & pl.col("war_total").is_not_null())
    v1 = (rs.group_by("season", "team")
            .agg((5 * (pl.col("raptor_offense") * pl.col("poss")).sum() / pl.col("poss").sum()).alias("off_pl"),
                 pl.col("war_reg_season").sum().alias("war_pl"))
            .join(impact, on=["season", "team"]))
    d_off = (v1["off_pl"] - v1["team_off"]).abs().max()
    d_war = (v1["war_pl"] - v1["team_war"]).abs().max()
    print(f"V1 Polars vs DuckDB  rows={v1.height}/270  max|diff off|={d_off:.2e}  max|diff war|={d_war:.2e}")
    ok &= v1.height == 270 and d_off < 1e-9 and d_war < 1e-9

    # V2 -------------------------------------------------------------------
    s = raw.group_by("player_id", "season").agg(pl.col("war_total").sum().alias("war_sum"))
    v2 = players.join(s, on=["player_id", "season"])
    bad = v2.filter((pl.col("war_total") - pl.col("war_sum")).abs() > 1e-6).height
    print(f"V2 reconciliation    player-seasons={v2.height}  mismatches={bad}")
    ok &= bad == 0

    # V3 -------------------------------------------------------------------
    ref = pl.read_csv(REF)
    top = (impact.sort("team_war", descending=True).group_by("season").first()
                 .select("season", pl.col("team").alias("top_war")))
    v3 = ref.join(top, on="season").sort("season").with_columns(match=pl.col("team") == pl.col("top_war"))
    print("V3 best record vs top WAR\n", v3)
    print(f"   matches: {v3['match'].sum()}/{v3.height}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
