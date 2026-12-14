"""Figures for the report (read from the processed layer)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from common import connect, path

con = connect()
s = con.execute(f"SELECT * FROM read_parquet('{path('processed', 'season_summary.parquet')}') ORDER BY season").fetchdf()
t = con.execute(f"SELECT * FROM read_parquet('{path('processed', 'team_season_impact.parquet')}')").fetchdf()

fig, ax = plt.subplots(1, 2, figsize=(9, 3.2))
ax[0].plot(s.season, s.sd_off, "o-", label="Offence")
ax[0].plot(s.season, s.sd_def, "s--", label="Defence")
ax[0].set_title("Spread between teams (std, pts/100 poss.)", fontsize=9)
ax[0].legend(fontsize=8); ax[0].tick_params(labelsize=8)
ax[1].scatter(t.team_off, t.team_war, s=8, label="Offence")
ax[1].scatter(t.team_def, t.team_war, s=8, marker="x", label="Defence")
ax[1].set_xlabel("Team rating (pts/100 poss.)", fontsize=8); ax[1].set_ylabel("Team WAR", fontsize=8)
ax[1].set_title("Rating vs WAR, 270 team-seasons", fontsize=9)
ax[1].legend(fontsize=8); ax[1].tick_params(labelsize=8)
fig.tight_layout()
fig.savefig("report/fig_results.png", dpi=200)
print("saved report/fig_results.png")
