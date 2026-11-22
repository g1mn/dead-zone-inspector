#!/usr/bin/env python3
"""Build a judge-mode record (dzi-replay/1) from a router run's per-photo log (*.detail.json). No network, no model.

  python3 -I bench/replay-from-detail.py bench/results/fb12/router-test-r1-20261120-0621.detail.json \
      --result bench/results/fb12/router-test-r1-20261120-0621.json --dataset-dir field/public-cc-2 \
      --out app/public/replay/run-public-cc-2-test-20261120.json --photos-out app/public/replay/photos \
      --machine "<text shown as 'Recorded on ...'>" --recorded-at "<text>" --title "<text>"

Why: the 11-20 run (fb12) was measured without --record, so run-bench.mjs did not write the record. The detail log keeps
the same per-photo object that --record would have stored (run-bench.mjs pushes out.result for router run 1), so the
results are copied as they are, sorted by photo id. Photos come from <dataset-dir>/images and are shrunk the same way as
bench/merge-replay.py (sips -Z 1024, JPEG quality 85). Author, licence and source come from <dataset-dir>/manifest.json.
Stops if a photo is missing, the condition is not router, or the sha256 of a source image differs from the manifest.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("detail")
    ap.add_argument("--result", required=True)
    ap.add_argument("--dataset-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--photos-out", required=True)
    ap.add_argument("--machine", required=True)
    ap.add_argument("--recorded-at", required=True)
    ap.add_argument("--title", required=True)
    a = ap.parse_args()
    det = json.load(open(a.detail, encoding="utf-8"))
    res = json.load(open(a.result, encoding="utf-8"))
    if res.get("condition") != "router":
        raise SystemExit(f"{a.result}: condition {res.get('condition')}, not router")
    if res.get("sample") is not False:
        raise SystemExit(f"{a.result}: sample must be false")
    man = json.load(open(os.path.join(a.dataset_dir, "manifest.json"), encoding="utf-8"))
    rows_by_id = {r["id"]: r for r in man["rows"]}
    results = {}
    for row in det["rows"]:
        r = row["result"]
        if r["photoId"] != row["photo_id"] or r["photoId"] in results:
            raise SystemExit(f"bad or repeated row {row['photo_id']}")
        results[r["photoId"]] = r
    ids = sorted(results)
    bench_ids = sorted(x["photo_id"] for x in res["rows"])
    if ids != bench_ids:
        raise SystemExit("detail and result files list different photos")
    os.makedirs(a.photos_out, exist_ok=True)
    photos = []
    for pid in ids:
        m = rows_by_id.get(pid)
        if not m:
            raise SystemExit(f"{pid}: not in manifest")
        src = os.path.join(a.dataset_dir, m["file"])
        if sha(src) != m["sha256"]:
            raise SystemExit(f"{pid}: image sha256 differs from manifest")
        dst = os.path.join(a.photos_out, f"{pid}.jpg")
        subprocess.run(["sips", "-Z", "1024", "-s", "formatOptions", "85", src, "--out", dst], check=True, stdout=subprocess.DEVNULL)
        photos.append({"id": pid, "file": f"photos/{pid}.jpg", "license": m.get("license_raw") or m.get("license"),
                       "author": m.get("author"), "source_url": m.get("source_url")})
    md = res["models"]
    rec = {
        "schema": "dzi-replay/1", "sample": False, "title": a.title, "recorded_at": a.recorded_at, "machine": a.machine,
        "router": det.get("page_status", {}).get("router", "self_check"),
        "models": {"device": md["device"], "cloudLight": md["cloud_light"], "cloudStrong": md["cloud_strong"]},
        "photos": photos, "results": [results[k] for k in ids],
    }
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(json.dumps(rec, indent=1, ensure_ascii=False))
    print(f"[replay-from-detail] {a.out}: {len(ids)} results, photos in {a.photos_out}, human checks {sum(1 for k in ids if results[k].get('humanCheck'))}")


if __name__ == "__main__":
    sys.exit(main())
