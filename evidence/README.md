# Preuves d'exécution

Chaque capture doit montrer **le namespace Onyxia** (`user-b-nkengoue-ece`) **et la date/heure**, sinon elle n'est pas prise en compte.
Avant chaque commande, lancer : `echo "=== Onyxia: $KUBERNETES_NAMESPACE | $(date '+%d/%m/%Y %H:%M:%S %Z') ==="`

Service : **VSCode-python** sur https://onyxia.adm.adaltas.cloud, terminal ouvert dans `~/work/bigdata_project`,
après `export S3_BUCKET=user-b-nkengoue-ece`.

| Fichier | Commande | Ce qui doit être visible |
|---|---|---|
| `01_ingest_s3_upload.jpg` | `bash src/01_ingest.sh` | taille brute (1-5 Mo), upload vers `s3://…/raw/` |
| `02_s3_bucket_contents.jpg` | `aws s3 ls --recursive --human-readable s3://$S3_BUCKET/bigdata_project/` (après 03) | dossiers `raw/`, `processed/`, `quality/` |
| `03_pipeline_duckdb.jpg` | `python src/02_pipeline.py` | rapport qualité (JSON) + tableau par saison |
| `04_verification_polars.jpg` | `python src/03_verify.py; echo "exit code: $?"` | V1, V2, V3 et `exit code: 0` |
| `05_benchmark.jpg` | `python src/04_benchmark.py` | temps B1/B2 et tailles B3 |

Recadrer chaque capture sur le terminal, garder exactement ces noms de fichiers.
Le rapport (`report/rapport.html`) les affiche en annexe : l'ouvrir dans Chrome → Imprimer → Enregistrer en PDF (A4) pour régénérer `rapport.pdf`.
