"""Step 1 - Ingestion: download the raw files and store them unchanged on Onyxia S3.

* downloads each source from a URL pinned to a Git commit (the file can never change);
* checks the SHA-256 fingerprint and the 1-5 Mo size constraint of the subject;
* uploads the bytes unchanged to s3://<bucket>/bigdata_project/raw/<source_id>/<file>;
* writes a manifest (URL, licence, size, sha256, download date) to metadata/;
* is idempotent: an object already present with the same sha256 is not uploaded again.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

STEP = "01_ingest"


def download(url: str, dest: Path, retries: int = 3) -> None:
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp, open(dest, "wb") as fh:
                fh.write(resp.read())
            return
        except OSError as exc:
            if attempt == retries:
                raise
            time.sleep(2 * attempt)
            print(f"retry {attempt} after error: {exc}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--force", action="store_true", help="re-upload even if the object already exists")
    args = ap.parse_args()

    cfg = C.load_config()
    bkt = C.bucket()
    log = C.get_logger(STEP)
    ctx = C.banner(STEP, bucket=bkt, s3_endpoint=C.s3_endpoint_url() or "aws default")
    s3 = C.s3_client()
    t0 = time.perf_counter()

    manifest = {"downloaded_at_paris": C.now_paris().isoformat(timespec="seconds"),
                "namespace": C.namespace(), "bucket": bkt, "sources": {}}
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        for sid, src in cfg["sources"].items():
            local = Path(tmp) / src["filename"]
            log.info("downloading %s <- %s", sid, src["url"])
            download(src["url"], local)
            size, digest = local.stat().st_size, C.sha256_file(local)
            total += size
            if digest != src["sha256"]:
                log.error("sha256 mismatch for %s: got %s expected %s", sid, digest, src["sha256"])
                return 1
            log.info("%s: %s bytes, sha256 %s... OK (matches config.yaml)", sid, f"{size:,}", digest[:16])

            key = C.raw_key(cfg, sid)
            status = "uploaded"
            try:
                head = s3.head_object(Bucket=bkt, Key=key)
                if head.get("Metadata", {}).get("sha256") == digest and not args.force:
                    status = "already present (same sha256), skipped"
            except s3.exceptions.ClientError:
                pass
            if status == "uploaded":
                s3.upload_file(str(local), bkt, key, ExtraArgs={"Metadata": {
                    "sha256": digest, "source-url": src["url"][:1000],
                    "downloaded-at": manifest["downloaded_at_paris"]}})
            log.info("s3://%s/%s -> %s", bkt, key, status)
            manifest["sources"][sid] = {
                "name": src["name"], "url": src["url"], "landing_page": src["landing_page"],
                "license": src["license"], "bytes": size, "sha256": digest,
                "s3_uri": f"s3://{bkt}/{key}", "status": status}

    lo, hi = cfg["raw_size_limits_bytes"]
    manifest["raw_total_bytes"] = total
    manifest["raw_total_MB"] = round(total / 1e6, 3)
    manifest["raw_total_MiB"] = round(total / 2**20, 3)
    manifest["raw_size_within_limits"] = lo <= total <= hi
    log.info("TOTAL RAW = %s bytes = %.3f MB (10^6) = %.3f MiB -> within [1, 5] Mo: %s",
             f"{total:,}", total / 1e6, total / 2**20, manifest["raw_size_within_limits"])
    if not manifest["raw_size_within_limits"]:
        log.error("raw size outside the limits of the subject")
        return 1

    C.put_json(s3, bkt, C.s3_key(cfg, "metadata", "ingest_manifest.json"), manifest)
    C.write_run_record(s3, cfg, ctx, {"raw_total_bytes": total,
                                      "duration_s": round(time.perf_counter() - t0, 2)})
    log.info("ingestion finished in %.1f s", time.perf_counter() - t0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
