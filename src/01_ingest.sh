#!/usr/bin/env bash
# Download the raw dataset, check its size (1-5 MB) and push it to Onyxia S3.
# Usage: export S3_BUCKET=<bucket> ; bash src/01_ingest.sh
set -euo pipefail
: "${S3_BUCKET:?export S3_BUCKET=<your bucket>}"
PREFIX="${S3_PREFIX:-bigdata_project}"
BASE="https://raw.githubusercontent.com/fivethirtyeight/data/master/nba-raptor"
FILES="modern_RAPTOR_by_player.csv modern_RAPTOR_by_team.csv"
TMP="$(mktemp -d)"

for f in $FILES; do
  curl -fsSL "$BASE/$f" -o "$TMP/$f"
done

TOTAL=$(cat "$TMP"/*.csv | wc -c)
echo "raw size: $TOTAL bytes"
if [ "$TOTAL" -lt 1000000 ] || [ "$TOTAL" -gt 5000000 ]; then
  echo "ERROR: raw data must be between 1 and 5 MB"; exit 1
fi
(cd "$TMP" && sha256sum *.csv > SHA256SUMS && date -u +%FT%TZ > DOWNLOADED_AT)

# AWS CLI: endpoint and temporary credentials are injected by Onyxia (AWS_* variables)
aws s3 cp "$TMP/" "s3://$S3_BUCKET/$PREFIX/raw/" --recursive
aws s3 ls --recursive --human-readable "s3://$S3_BUCKET/$PREFIX/"
