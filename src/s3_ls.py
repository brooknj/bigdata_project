"""List the project objects on S3 with sizes (evidence of raw and processed data).

Usage: python src/s3_ls.py [raw|processed|metadata|all]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402


def main() -> int:
    area = sys.argv[1] if len(sys.argv) > 1 else "all"
    cfg = C.load_config()
    bkt = C.bucket()
    C.banner(f"s3_ls ({area})", bucket=bkt, s3_endpoint=C.s3_endpoint_url() or "aws default")
    s3 = C.s3_client()
    base = cfg["s3"]["project_prefix"] + "/"
    prefix = base if area == "all" else base + {"raw": cfg["s3"]["raw"], "metadata": cfg["s3"]["metadata"],
                                                "processed": "processed"}[area] + "/"
    objs = C.list_objects(s3, bkt, prefix)
    print(f"{'last modified (UTC)':<20} {'bytes':>12}  s3://{bkt}/")
    for o in objs:
        print(f"{o['LastModified']:%Y-%m-%d %H:%M:%S} {o['Size']:>12,}  {o['Key']}")
    total = sum(o["Size"] for o in objs)
    print(f"\n{len(objs)} objects, {total:,} bytes under s3://{bkt}/{prefix}")
    raw = [o for o in C.list_objects(s3, bkt, base + cfg["s3"]["raw"] + "/")]
    raw_total = sum(o["Size"] for o in raw)
    lo, hi = cfg["raw_size_limits_bytes"]
    print(f"RAW TOTAL: {raw_total:,} bytes = {raw_total / 1e6:.3f} MB = {raw_total / 2**20:.3f} MiB "
          f"({len(raw)} files) -> within [1, 5] Mo: {lo <= raw_total <= hi}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
