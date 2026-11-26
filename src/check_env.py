"""Environment check before running the pipeline (first evidence screenshot).

Never prints secret values: only whether each variable is set.
"""
from __future__ import annotations

import importlib
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402


def main() -> int:
    ok = True
    C.banner("check_env")
    for var in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_S3_ENDPOINT", "S3_BUCKET"):
        print(f" {var:<22}: {'set' if os.environ.get(var) else 'NOT SET'}")
    try:
        bkt = C.bucket()
        print(f" {'bucket used':<22}: {bkt}")
        C.s3_client().list_objects_v2(Bucket=bkt, MaxKeys=1)
        print(f" {'S3 access':<22}: OK ({C.s3_endpoint_url()})")
    except Exception as exc:  # noqa: BLE001
        ok = False
        print(f" {'S3 access':<22}: FAILED -> {str(exc)[:150]}")
    for mod in ("pyspark", "duckdb", "pandas", "pyarrow", "boto3", "yaml", "matplotlib", "pytest"):
        try:
            m = importlib.import_module(mod)
            print(f" {mod:<22}: {getattr(m, '__version__', 'ok')}")
        except ImportError:
            ok = ok and mod not in ("pyspark", "duckdb", "boto3", "yaml")
            print(f" {mod:<22}: MISSING (pip install -r requirements.txt)")
    for tool in ("java", "kubectl", "mc", "git"):
        print(f" {tool:<22}: {shutil.which(tool) or 'not found'}")
    print(" RESULT                : " + ("READY" if ok else "NOT READY"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
