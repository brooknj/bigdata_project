# CO2 fossile par habitant, 1990-2019 : pipeline Spark de bout en bout sur Onyxia

**Auteurs :** NKENGOUE Brooklyn ; RIVAT Lucien (groupe GrXX)

## Prérequis
- Service Onyxia **vscode-pyspark** ou **jupyter-pyspark** (Spark 3.5, Java et identifiants S3 fournis). Pour `make k8s-verify`, activer le rôle **admin** dans l'onglet *Kubernetes* du service.
- `make setup` (paquets Python de `requirements.txt`), `kubectl`, accès sortant à GitHub et PyPI.

## Jeu de données
| | Émissions de CO2 | Population |
|---|---|---|
| Nom | CDIAC-FF, émissions nationales de CO2 (combustibles fossiles et ciment), 1751-2020 | Banque mondiale, population totale (SP.POP.TOTL), 1960-2025 |
| URL | https://github.com/datasets/co2-fossil-by-nation (commit `a0d67be`) | https://github.com/datasets/population (commit `d4b1a4a`) |
| Licence | ODC-PDDL-1.0 | ODC-PDDL-1.0 (données Banque mondiale sous CC BY 4.0) |
| Date de téléchargement | AAAA-MM-JJ | AAAA-MM-JJ |
| Taille | 969 077 octets | 556 718 octets |

Taille brute totale : **1 525 795 octets (1,53 Mo)**. Les URL exactes des fichiers et leurs empreintes SHA-256 sont dans `config.yaml`.

## Problématique
Entre 1990 (année de référence du protocole de Kyoto) et 2019 (dernière année avant la COVID-19), quels pays ont le plus réduit leurs émissions de CO2 fossile par habitant, et quel est le rang de la France ? La réponse joint deux fichiers bruts publics sur un code pays harmonisé. Elle est vérifiée de façon indépendante par un second moteur et par comparaison avec les valeurs par habitant publiées par la source.

## Chemins S3
Bucket : l'identifiant Onyxia de l'utilisateur (`s3://<bucket>/`, déduit du namespace `user-<bucket>` ou fixé par `S3_BUCKET`).
- Données brutes : `bigdata_project/raw/cdiac_co2/`, `bigdata_project/raw/wb_population/` ; manifeste dans `bigdata_project/metadata/`
- Données traitées : `bigdata_project/processed/{silver,quality,gold,verification,benchmark,figures,runs}/`

## Reproduction
```bash
git clone https://github.com/brooknj/bigdata_project.git && cd bigdata_project
make setup         # installe les dépendances Python
make check         # accès S3, bucket, bibliothèques, outils
make all           # 01 ingestion -> 02 transformation (Spark) -> 03 agrégation (Spark) -> 04 vérification (DuckDB) -> tests -> figure
make k8s-verify    # étape 04 et tests rejoués dans un pod Kubernetes séparé (k8s/job-verify.yaml)
make benchmark     # pandas, DuckDB et Spark à x1, x10, x100, plus CSV contre Parquet (environ 5 min)
make report        # rapport PDF de 4 pages généré depuis les sorties S3 -> results/report.pdf
make s3-ls         # liste les objets bruts et traités avec leur taille
```
**Méthodes de relance**
- Chaque étape est idempotente : elle écrase des chemins fixes, on peut donc relancer une étape seule (`make transform`, `make verify`...).
- `make reset CONFIRM=yes` supprime uniquement `processed/`. `raw/` n'est jamais modifié.
- Erreur 403 ou `ExpiredToken` : les identifiants S3 d'Onyxia ont expiré. Relancer le service, puis `make k8s-secret`.
- Si le connecteur Hadoop S3A est absent, Spark bascule sur une copie via boto3. Le mode utilisé est écrit dans les logs.
- Pour lancer les exécuteurs Spark comme pods Kubernetes : `SPARK_MASTER=cluster-defaults make transform`.
