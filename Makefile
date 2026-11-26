# Big Data project - one command per pipeline step.  `make help` lists the targets.
SHELL      := /bin/bash
PYTHON     ?= python3
export TZ  := Europe/Paris
export PYTHONUNBUFFERED := 1

BUCKET      := $(or $(S3_BUCKET),$(shell $(PYTHON) src/common.py --bucket 2>/dev/null))
# GitHub repository "owner/name" used by the Kubernetes Job (derived from the git remote)
GITHUB_REPO ?= $(shell git remote get-url origin 2>/dev/null | sed -E 's#(git@github.com:|https://github.com/)##; s#\.git$$##')
GIT_REF     ?= main

.PHONY: help setup check ingest transform aggregate verify test benchmark figures report all s3-ls s3-ls-raw \
        s3-ls-processed reset k8s-secret k8s-verify k8s-logs k8s-clean

help: ## list the targets
	@grep -E '^[a-z0-9-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*## "}{printf "  make %-16s %s\n", $$1, $$2}'

setup: ## install Python dependencies (pyspark comes with the Onyxia pyspark image)
	$(PYTHON) -m pip install -q -r requirements.txt

check: ## check S3 access, bucket, libraries and tools
	@$(PYTHON) src/check_env.py

ingest: ## 1. download raw files (pinned URLs, sha256 checked) and store them on S3 raw/
	@$(PYTHON) src/01_ingest.py

transform: ## 2. Spark: raw -> silver Parquet + data-quality report
	@$(PYTHON) src/02_transform_spark.py

aggregate: ## 3. Spark: silver -> gold datasets answering the question
	@$(PYTHON) src/03_aggregate_spark.py

verify: ## 4. DuckDB: independent verification of the gold results
	@$(PYTHON) src/04_verify_duckdb.py

test: ## automated data tests on the S3 outputs (pytest)
	@$(PYTHON) -m pytest -q -p no:cacheprovider src/tests

benchmark: ## 5. measurements: pandas vs DuckDB vs Spark at x1, x10, x100 + CSV vs Parquet
	@$(PYTHON) src/05_benchmark.py

figures: ## 6. result figure from the gold dataset
	@$(PYTHON) src/06_figures.py

report: ## 7. 4-page PDF report generated from the S3 outputs + evidence/ -> results/report.pdf
	@$(PYTHON) src/07_report.py

all: ingest transform aggregate verify test figures ## run the full pipeline (steps 1-4, tests, figure)

s3-ls: ## list every project object on S3 with sizes
	@$(PYTHON) src/s3_ls.py all

s3-ls-raw: ## list raw objects + raw total size check
	@$(PYTHON) src/s3_ls.py raw

s3-ls-processed: ## list processed objects
	@$(PYTHON) src/s3_ls.py processed

reset: ## delete processed/ outputs only (raw/ is never touched). Usage: make reset CONFIRM=yes
	@[ "$(CONFIRM)" = "yes" ] || { echo "add CONFIRM=yes to delete s3://$(BUCKET)/bigdata_project/processed/"; exit 1; }
	@$(PYTHON) -c "import sys; sys.path.insert(0,'src'); import common as C; \
	n=C.delete_prefix(C.s3_client(), C.bucket(), 'bigdata_project/processed/'); print(n, 'objects deleted')"

k8s-secret: ## create/refresh the Kubernetes Secret with the (temporary) Onyxia S3 credentials
	@kubectl create secret generic s3-creds \
	  --from-literal=AWS_ACCESS_KEY_ID="$$AWS_ACCESS_KEY_ID" \
	  --from-literal=AWS_SECRET_ACCESS_KEY="$$AWS_SECRET_ACCESS_KEY" \
	  --from-literal=AWS_SESSION_TOKEN="$$AWS_SESSION_TOKEN" \
	  --from-literal=AWS_S3_ENDPOINT="$$AWS_S3_ENDPOINT" \
	  --from-literal=AWS_DEFAULT_REGION="$${AWS_DEFAULT_REGION:-us-east-1}" \
	  --dry-run=client -o yaml | kubectl apply -f -

k8s-verify: k8s-secret ## run the independent verification + tests as a Kubernetes Job (separate pod)
	@[ -n "$(GITHUB_REPO)" ] || { echo "set GITHUB_REPO=owner/repo"; exit 1; }
	@echo "Job image python:3.12-slim | repo $(GITHUB_REPO)@$(GIT_REF) | bucket $(BUCKET) | $$(date '+%F %T %Z')"
	@kubectl delete job co2-verify --ignore-not-found
	@sed -e 's|__S3_BUCKET__|$(BUCKET)|g' -e 's|__GITHUB_REPO__|$(GITHUB_REPO)|g' -e 's|__GIT_REF__|$(GIT_REF)|g' \
	  k8s/job-verify.yaml | kubectl apply -f -
	@kubectl wait --for=condition=complete job/co2-verify --timeout=900s \
	  || { kubectl describe job co2-verify | tail -20; kubectl logs job/co2-verify --tail=50; exit 1; }
	@$(MAKE) --no-print-directory k8s-logs

k8s-logs: ## show the Job, its pod and its full logs
	@date '+%F %T %Z'; kubectl get job,pod -l app=bigdata-project -o wide
	@kubectl logs job/co2-verify --tail=-1

k8s-clean: ## delete the Job and the Secret
	@kubectl delete job co2-verify --ignore-not-found; kubectl delete secret s3-creds --ignore-not-found
