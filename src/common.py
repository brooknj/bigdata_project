"""Shared helpers: configuration, S3 access, evidence-friendly logging and run records.

Every script of the pipeline imports this module. It never contains credentials:
S3 access keys are read from the environment variables injected by Onyxia
(AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN, AWS_S3_ENDPOINT).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import os
import platform
import socket
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
REF = SRC / "reference"
LOCAL_OUT = ROOT / "results"          # local copies of small outputs (git-ignored)
PARIS = ZoneInfo("Europe/Paris")
SA_NAMESPACE_FILE = Path("/var/run/secrets/kubernetes.io/serviceaccount/namespace")


# --------------------------------------------------------------------------- config
def load_config() -> dict:
    with open(ROOT / "config.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def namespace() -> str:
    """Kubernetes namespace of the pod (e.g. user-jdoe) = Onyxia identifier shown on evidence."""
    try:
        return SA_NAMESPACE_FILE.read_text().strip()
    except OSError:
        return os.environ.get("KUBERNETES_NAMESPACE", os.environ.get("NAMESPACE", "local"))


def bucket() -> str:
    """S3 bucket: $S3_BUCKET, otherwise the Onyxia personal bucket derived from the namespace."""
    b = os.environ.get("S3_BUCKET", "").strip()
    if b:
        return b
    ns = namespace()
    if ns.startswith("user-"):
        return ns[len("user-"):]
    raise SystemExit("S3_BUCKET is not set and cannot be derived from the namespace. "
                     "Run: export S3_BUCKET=<your Onyxia bucket>")


def s3_key(cfg: dict, area: str, *parts: str) -> str:
    """Build an S3 key under the project prefix, e.g. s3_key(cfg, 'gold', 'x') -> bigdata_project/processed/gold/x."""
    base = [cfg["s3"]["project_prefix"], cfg["s3"][area]]
    return "/".join(p.strip("/") for p in base + list(parts) if p)


def raw_key(cfg: dict, source_id: str) -> str:
    src = cfg["sources"][source_id]
    return s3_key(cfg, "raw", source_id, src["filename"])


# --------------------------------------------------------------------------- logging / evidence
class _ParisFormatter(logging.Formatter):
    def formatTime(self, record, datefmt=None):  # noqa: N802 (logging API)
        return dt.datetime.fromtimestamp(record.created, PARIS).strftime("%Y-%m-%d %H:%M:%S")


def get_logger(step: str) -> logging.Logger:
    logger = logging.getLogger(step)
    if not logger.handlers:
        h = logging.StreamHandler(sys.stdout)
        h.setFormatter(_ParisFormatter(f"%(asctime)s | {namespace()} | {step} | %(levelname)s | %(message)s"))
        logger.addHandler(h)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def git_commit() -> str:
    if os.environ.get("GIT_COMMIT"):
        return os.environ["GIT_COMMIT"][:12]
    try:
        out = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=ROOT,
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() or "n/a"
    except (OSError, subprocess.SubprocessError):
        return "n/a"


def now_paris() -> dt.datetime:
    return dt.datetime.now(PARIS)


def banner(step: str, **extra) -> dict:
    """Print an evidence banner (date/time, namespace, pod, commit) and return the run context."""
    ctx = {
        "step": step,
        "started_at_paris": now_paris().strftime("%Y-%m-%d %H:%M:%S %Z"),
        "started_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "namespace": namespace(),
        "pod": socket.gethostname(),
        "git_commit": git_commit(),
        "python": platform.python_version(),
    }
    ctx.update({k: str(v) for k, v in extra.items()})
    width = 78
    print("=" * width)
    print(f" EVIDENCE | {step}".ljust(width))
    print("-" * width)
    for k, v in ctx.items():
        if k != "step":
            print(f" {k:<18}: {v}")
    print("=" * width, flush=True)
    return ctx


# --------------------------------------------------------------------------- S3
def s3_endpoint_url() -> str | None:
    ep = os.environ.get("AWS_S3_ENDPOINT", "").strip()
    if not ep:
        return None
    return ep if ep.startswith("http") else f"https://{ep}"


def s3_client():
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=s3_endpoint_url(),
        region_name=os.environ.get("AWS_DEFAULT_REGION", "us-east-1"),
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 3}),
    )


def list_objects(s3, bkt: str, prefix: str) -> list[dict]:
    out, token = [], None
    while True:
        kw = {"Bucket": bkt, "Prefix": prefix}
        if token:
            kw["ContinuationToken"] = token
        resp = s3.list_objects_v2(**kw)
        out.extend(resp.get("Contents", []))
        if not resp.get("IsTruncated"):
            return out
        token = resp["NextContinuationToken"]


def delete_prefix(s3, bkt: str, prefix: str) -> int:
    objs = list_objects(s3, bkt, prefix)
    for i in range(0, len(objs), 1000):
        s3.delete_objects(Bucket=bkt, Delete={"Objects": [{"Key": o["Key"]} for o in objs[i:i + 1000]]})
    return len(objs)


def upload_dir(s3, local_dir: Path, bkt: str, prefix: str) -> int:
    """Replace s3://bkt/prefix/ by the content of local_dir (skips Hadoop .crc files)."""
    delete_prefix(s3, bkt, prefix.rstrip("/") + "/")
    n = 0
    for p in sorted(Path(local_dir).rglob("*")):
        if p.is_file() and not p.name.endswith(".crc"):
            rel = p.relative_to(local_dir).as_posix()
            s3.upload_file(str(p), bkt, f"{prefix.rstrip('/')}/{rel}")
            n += 1
    return n


def download_prefix(s3, bkt: str, prefix: str, dest: Path, suffix: str | None = None) -> list[Path]:
    dest = Path(dest)
    paths = []
    for o in list_objects(s3, bkt, prefix.rstrip("/") + "/"):
        if suffix and not o["Key"].endswith(suffix):
            continue
        rel = o["Key"][len(prefix.rstrip("/")) + 1:]
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        s3.download_file(bkt, o["Key"], str(target))
        paths.append(target)
    return paths


def put_json(s3, bkt: str, key: str, obj, local_name: str | None = None) -> None:
    body = json.dumps(obj, indent=2, ensure_ascii=False, default=str).encode("utf-8")
    s3.put_object(Bucket=bkt, Key=key, Body=body, ContentType="application/json")
    LOCAL_OUT.mkdir(parents=True, exist_ok=True)
    (LOCAL_OUT / (local_name or Path(key).name)).write_bytes(body)


def get_json(s3, bkt: str, key: str):
    return json.loads(s3.get_object(Bucket=bkt, Key=key)["Body"].read())


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_run_record(s3, cfg: dict, ctx: dict, metrics: dict) -> str:
    """Persist an execution trace of the step on S3 (processed/runs/) and locally."""
    ctx = dict(ctx)
    ctx["finished_at_paris"] = now_paris().strftime("%Y-%m-%d %H:%M:%S %Z")
    ctx["metrics"] = metrics
    stamp = now_paris().strftime("%Y%m%dT%H%M%S")
    key = s3_key(cfg, "runs", f"{ctx['step']}_{stamp}.json")
    put_json(s3, bucket(), key, ctx, local_name=f"run_{ctx['step']}.json")
    return key


if __name__ == "__main__":
    # Small CLI used by the Makefile:  python src/common.py --bucket | --namespace
    if "--bucket" in sys.argv:
        print(bucket())
    elif "--namespace" in sys.argv:
        print(namespace())
