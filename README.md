# Big Data project : impact offensif vs défensif en NBA (2014-2022)

**Auteurs** : NKENGOUE Brooklyn, RIVAT Lucien (ING5 APP Data & IA)

## Prérequis
- Un service Onyxia **VSCode-python** ou **Jupyter-python** (Python ≥ 3.10, AWS CLI et variables `AWS_*` injectées par Onyxia)
- Paquets : `pip install -r src/requirements.txt` (duckdb, pandas, polars, pyarrow, matplotlib)

## Dataset
| | |
|---|---|
| Nom | FiveThirtyEight NBA RAPTOR, fichiers *modern* (`modern_RAPTOR_by_player.csv`, `modern_RAPTOR_by_team.csv`) |
| URL | https://github.com/fivethirtyeight/data/tree/master/nba-raptor |
| Licence | CC BY 4.0 |
| Date de téléchargement | 2026-12-15 (fichier `DOWNLOADED_AT` dans `raw/`) |
| Taille | 3,15 Mo au total (1,23 Mo + 1,92 Mo), 4 685 + 7 289 lignes |

## Problématique
Dans la NBA « moderne » (saisons 2014 à 2022), les écarts de niveau entre équipes en saison régulière viennent-ils plutôt de l'attaque ou de la défense de leurs joueurs ? On compare, saison par saison, la dispersion des notes offensives et défensives des 30 équipes et leur corrélation avec les victoires produites (WAR).

## Chemins S3
- Bucket : `user-b-nkengoue-ece` (namespace Onyxia `user-b-nkengoue-ece`)
- Données brutes : `s3://user-b-nkengoue-ece/bigdata_project/raw/`
- Données traitées : `s3://user-b-nkengoue-ece/bigdata_project/processed/` (`team_stints`, `team_season_impact`, `season_summary` en Parquet)
- Rapport qualité : `s3://user-b-nkengoue-ece/bigdata_project/quality/quality_report.csv`

## Reproduction
```bash
git clone https://github.com/brooknj/bigdata_project.git && cd bigdata_project
export S3_BUCKET=<bucket>          # votre bucket Onyxia
bash src/run_all.sh                # ou étape par étape :
pip install -r src/requirements.txt
bash src/01_ingest.sh              # téléchargement, contrôle 1-5 Mo, envoi sur S3
python src/02_pipeline.py          # nettoyage + jeux finaux en Parquet sur S3
python src/03_verify.py            # vérification indépendante (Polars + source externe)
python src/04_benchmark.py         # mesures CSV/Parquet et DuckDB/pandas/Polars
python src/05_figures.py           # figure du rapport
```
- **Relancer** : chaque étape est idempotente (écrasement des fichiers S3), on peut relancer n'importe laquelle seule.
- **Hors cluster** : `LOCAL_ROOT=./local` remplace S3 par un dossier local (copier les deux CSV dans `./local/raw/`).
- `03_verify.py` renvoie un code de sortie ≠ 0 si un contrôle échoue.

## Preuves
Captures numérotées dans `evidence/` (liste et commandes : `evidence/README.md`).
