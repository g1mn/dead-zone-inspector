#!/usr/bin/env python3
"""Merge dzi-replay/1 records from one router run that was split by a free daily quota (11-16 23 photos + 11-17 13 photos).

  python3 -I bench/merge-replay.py --out app/public/replay/run-public-cc-test-YYYYMMDD.json --photos-out app/public/replay/photos \
      --machine "<text shown as 'Recorded on ...'>" --recorded-at "<text>" A.json B.json [...]

Standard library plus macOS sips. Results and photos are sorted by photo id (the order a single run would use).
Each photo is copied from photos/ next to its input record and shrunk to a 1024 px long edge at JPEG quality 85
(sips -Z 1024 -s formatOptions 85, the same command as the 11-16 app copy). Inputs must agree on schema, sample,
router and models; a photo id may appear in only one input. Nothing is called over the network.
"""
import argparse
import json
import os
import subprocess
import sys


def load(p):
    d = json.load(open(p, encoding="utf-8"))
    if d.get("schema") != "dzi-replay/1":
        raise SystemExit(f"{p}: schema {d.get('schema')}")
    if d.get("sample") is not False:
        raise SystemExit(f"{p}: sample must be false")
    if len(d["photos"]) != len(d["results"]):
        raise SystemExit(f"{p}: photos {len(d['photos'])} != results {len(d['results'])}")
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--photos-out", required=True)
    ap.add_argument("--machine", required=True)
    ap.add_argument("--recorded-at", required=True)
    a = ap.parse_args()
    docs = [(p, load(p)) for p in a.inputs]
    first = docs[0][1]
    for p, d in docs[1:]:
        for k in ("router", "models", "title"):
            if d[k] != first[k]:
                raise SystemExit(f"{p}: {k} differs from {docs[0][0]}")
    photos, results, src = {}, {}, {}
    for p, d in docs:
        for ph in d["photos"]:
            if ph["id"] in photos:
                raise SystemExit(f"photo {ph['id']} in two inputs")
            photos[ph["id"]] = ph
            src[ph["id"]] = os.path.join(os.path.dirname(os.path.abspath(p)), ph["file"])
        for r in d["results"]:
            if r["photoId"] in results:
                raise SystemExit(f"result {r['photoId']} in two inputs")
            results[r["photoId"]] = r
    if set(photos) != set(results):
        raise SystemExit("photo ids and result ids differ")
    os.makedirs(a.photos_out, exist_ok=True)
    for pid in sorted(photos):
        dst = os.path.join(a.photos_out, f"{pid}.jpg")
        subprocess.run(["sips", "-Z", "1024", "-s", "formatOptions", "85", src[pid], "--out", dst],
                       check=True, stdout=subprocess.DEVNULL)
        photos[pid] = dict(photos[pid], file=f"photos/{pid}.jpg")
    merged = {
        "schema": "dzi-replay/1", "sample": False, "title": first["title"], "recorded_at": a.recorded_at,
        "machine": a.machine, "router": first["router"], "models": first["models"],
        "photos": [photos[k] for k in sorted(photos)], "results": [results[k] for k in sorted(results)],
    }
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(json.dumps(merged, indent=1, ensure_ascii=False))
    print(f"[merge-replay] {a.out}: {len(results)} results from {len(docs)} records, photos in {a.photos_out}")


if __name__ == "__main__":
    sys.exit(main())
