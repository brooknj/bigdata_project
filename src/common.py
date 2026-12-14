"""Shared settings: S3 paths (Onyxia) or a local folder for offline tests."""
import os
import duckdb

LOCAL_ROOT = os.environ.get("LOCAL_ROOT")          # set it to run without S3
BUCKET = os.environ.get("S3_BUCKET", "")           # Onyxia: your personal bucket
PREFIX = os.environ.get("S3_PREFIX", "bigdata_project")


def path(layer: str, name: str) -> str:
    """layer = raw | processed | quality"""
    if LOCAL_ROOT:
        d = os.path.join(LOCAL_ROOT, layer)
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, name)
    if not BUCKET:
        raise SystemExit("S3_BUCKET is not set (export S3_BUCKET=<your bucket>)")
    return f"s3://{BUCKET}/{PREFIX}/{layer}/{name}"


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    if not LOCAL_ROOT:
        # Onyxia injects these variables in every service
        con.execute("INSTALL httpfs; LOAD httpfs;")
        con.execute(f"""
            CREATE SECRET onyxia (
                TYPE s3,
                KEY_ID '{os.environ["AWS_ACCESS_KEY_ID"]}',
                SECRET '{os.environ["AWS_SECRET_ACCESS_KEY"]}',
                SESSION_TOKEN '{os.environ.get("AWS_SESSION_TOKEN", "")}',
                ENDPOINT '{os.environ["AWS_S3_ENDPOINT"]}',
                REGION '{os.environ.get("AWS_DEFAULT_REGION", "us-east-1")}',
                URL_STYLE 'path'
            );""")
    return con
