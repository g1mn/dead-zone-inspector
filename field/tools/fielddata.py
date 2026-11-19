#!/usr/bin/env python3
"""field data pipeline for the Dead-Zone Inspector bench (FB07).

Run with python3 -I. Single file on purpose (-I drops the script dir from sys.path).
Paths below are relative to the repo root (/Users/g1mn/work/firebase-2026).

Public CC set (fallback, user 0 min). Truth = our label (Claude looked at every image).
  python3 -I spike/l0/fetch-cc.py --n 70 --out field/public-cc/candidates   (FB01 fetcher)
  python3 -I field/tools/fielddata.py fetch-more --queries field/tools/public-queries.json \
      --out field/public-cc/candidates-q --exclude field/public-cc/candidates/manifest.json spike/l0/images/public-cc/manifest.json
      (targeted Commons/Openverse queries through fetch-cc.py's own search and download code;
       --reject KEYS --only CATS drops wrong picks and refills those groups)
  Claude looks at every candidate in both dirs and writes field/public-cc/review.json
  {"rows": {"<id>": {"keep": true, "item": "균열", "status": "문제", "privacy": ["face"], "note": ""}}}
  python3 -I field/tools/fielddata.py finalize-public --dir field/public-cc --risk field/risk-map.json
  python3 -I field/tools/fielddata.py split --dir field/public-cc
  python3 -I field/tools/fielddata.py check --dir field/public-cc --repo . --criteria field/criteria.md

Second public set public-cc-2 (11-20): sealed test-only set, no calibration half.
  python3 -I field/tools/fielddata.py fetch-more --queries field/tools/public-queries-2.json \
      --out field/public-cc-2/candidates --curl --ua "FieldPhotoSetBuilder/0.2 (public CC test photo set)" \
      --exclude field/public-cc/candidates/manifest.json field/public-cc/candidates-q/manifest.json spike/l0/images/public-cc/manifest.json
      (--curl: upload.wikimedia.org answers 429 to HTTP/1.1, so image files come through curl over HTTP/2)
  Claude looks at every candidate and writes field/public-cc-2/review.json (same format as above)
  python3 -I field/tools/fielddata.py finalize-public --dir field/public-cc-2 --risk field/risk-map.json --candidates candidates
  python3 -I field/tools/fielddata.py split --dir field/public-cc-2 --all-test   (writes sealed.test_sha256 to manifest.json)
  python3 -I field/tools/fielddata.py check --dir field/public-cc-2 --repo . --criteria field/criteria.md

Real photos (truth = card row, i.e. the photographer's intent). Dataset dir = field/.
  python3 -I field/tools/fielddata.py ingest --raw field/photos/raw --out field/photos/clean --manifest field/manifest.json
  Claude looks at field/photos/clean and writes field/markers.json (format below)
  python3 -I field/tools/fielddata.py pair --dir field --card field/card-rows.csv --risk field/risk-map.json
  python3 -I field/tools/fielddata.py split --dir field
  python3 -I field/tools/fielddata.py check --dir field --images photos/clean --repo . --criteria field/criteria.md

Other subcommands
  strip FILE...    remove EXIF/XMP/IPTC/COM from JPEGs in place (keeps JFIF, ICC, Adobe)
  exif FILE...     parsed EXIF summary (gps, device, taken_at, orientation)
  selftest         builds a fake shoot in a temp dir (EXIF with GPS and device, one HEIC,
                   one rotated, marker photos) and runs ingest, pair, split, check on it

markers.json (real photos; Claude fills it after looking at photos/clean, never renames files):
  {"markers":  [{"id": "IMG_0101", "row": 3}],   line-number paper photo -> card row ("W" = walk)
   "statusbar":["IMG_0102"],                      'no service' status bar captures (evidence only)
   "assign":   [{"id": "IMG_0150", "row": 5}],    photos without capture time, row given by hand
   "exclude":  [{"id": "IMG_0109", "reason": "blur"}],
   "privacy":  [{"id": "IMG_0111", "kind": "face"}],   face | plate
   "mismatch": [{"id": "IMG_0120", "note": "card says crack, photo shows drain",
                 "suggest": {"item": "배수구 막힘", "status": "문제"}}]}
labels.json keeps the card row as truth. Claude's suggested fixes go to label-edits.json only.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile

SIPS = "/usr/bin/sips"
IMG_EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".tif", ".tiff"}
HERE = os.path.dirname(os.path.abspath(__file__))

# Canonical 8 items (tasks.json FB05, criteria.md). Korean name -> enum code.
# Codes match spike/l0/fetch-cc.py and the probe.mjs enum.
ITEMS = {
    "누수 얼룩": "water_leak",
    "균열": "crack",
    "통로 적치": "passage",
    "열어 고정한 방화문": "fire_door",
    "소화기 접근 막힘": "extinguisher_access",
    "비상구·유도 표시 가림·훼손": "exit_sign",
    "배수구 막힘": "drain",
    "소화기 압력계 범위": "extinguisher_gauge",
}
NORMAL = "정상"
STATUS = {"정상", "문제"}
FETCH_STATUS = {"problem": "문제", "ok": "정상"}
PRIVACY_KINDS = {"face", "plate"}
EM_DASH = "\u2014"


def die(msg):
    print("error: " + msg, file=sys.stderr)
    sys.exit(2)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now_kst():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M:%S KST")


def write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def read_json(path, default=None):
    if not os.path.exists(path):
        if default is not None:
            return default
        die("missing " + path)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def risk_for(item, status, risk_map):
    if status != "문제" or item == NORMAL:
        return "none"
    return risk_map["risk_if_problem"][item]


def check_label(item, status, where):
    if item != NORMAL and item not in ITEMS:
        die("bad item %r for %s" % (item, where))
    if status not in STATUS:
        die("bad status %r for %s" % (status, where))
    if item == NORMAL and status != "정상":
        die("item 정상 needs status 정상 (%s)" % where)


# ---------------------------------------------------------------- JPEG / EXIF

def jpeg_segments(data):
    """Yield (marker, payload_start, payload_end, seg_start) for header segments; stops at SOS."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("not a JPEG")
    i = 2
    n = len(data)
    while i < n:
        if data[i] != 0xFF:
            raise ValueError("bad marker at %d" % i)
        while i < n and data[i] == 0xFF:
            i += 1
        marker = data[i]
        i += 1
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            yield marker, i, i, i - 2
            continue
        if marker == 0xD9:
            return
        seglen = struct.unpack(">H", data[i:i + 2])[0]
        yield marker, i + 2, i + seglen, i - 2
        if marker == 0xDA:
            return
        i += seglen


def jpeg_size(data):
    for marker, s, e, _ in jpeg_segments(data):
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", data[s + 1:s + 5])
            return w, h
    return None, None


def parse_tiff(tiff):
    """Return dict with orientation, gps(bool), gps_tags(int), make, model, taken_at, offset."""
    out = {"orientation": None, "gps": False, "gps_tags": 0, "make": None, "model": None,
           "taken_at": None, "offset": None}
    if len(tiff) < 8 or tiff[:2] not in (b"II", b"MM"):
        return out
    end = "<" if tiff[:2] == b"II" else ">"

    def u16(o):
        return struct.unpack(end + "H", tiff[o:o + 2])[0]

    def u32(o):
        return struct.unpack(end + "I", tiff[o:o + 4])[0]

    sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8}

    def entries(off):
        res = {}
        if off <= 0 or off + 2 > len(tiff):
            return res
        cnt = u16(off)
        for k in range(cnt):
            e = off + 2 + 12 * k
            if e + 12 > len(tiff):
                break
            tag, typ, count = u16(e), u16(e + 2), u32(e + 4)
            size = sizes.get(typ, 1) * count
            voff = e + 8 if size <= 4 else u32(e + 8)
            res[tag] = (typ, count, voff, e + 8)
        return res

    def ascii_at(t):
        typ, count, voff, _ = t
        return tiff[voff:voff + count].split(b"\0")[0].decode("utf-8", "replace").strip() or None

    ifd0 = entries(u32(4))
    if 0x0112 in ifd0:
        out["orientation"] = u16(ifd0[0x0112][3])
    if 0x010F in ifd0:
        out["make"] = ascii_at(ifd0[0x010F])
    if 0x0110 in ifd0:
        out["model"] = ascii_at(ifd0[0x0110])
    if 0x8825 in ifd0:
        gps = entries(u32(ifd0[0x8825][3]))
        out["gps_tags"] = len(gps)
        out["gps"] = len(gps) > 0
    if 0x8769 in ifd0:
        ex = entries(u32(ifd0[0x8769][3]))
        if 0x9003 in ex:
            out["taken_at"] = ascii_at(ex[0x9003])
        if 0x9011 in ex:
            out["offset"] = ascii_at(ex[0x9011])
    return out


def exif_summary(path):
    """EXIF summary of a JPEG file. Non-JPEG -> {'error':...}."""
    with open(path, "rb") as f:
        data = f.read()
    res = {"exif_segments": 0, "xmp_segments": 0, "gps": False, "gps_tags": 0, "make": None,
           "model": None, "taken_at": None, "offset": None, "orientation": None,
           "xmp_gps": False}
    try:
        for marker, s, e, _ in jpeg_segments(data):
            if marker == 0xE1:
                p = data[s:e]
                if p.startswith(b"Exif\0\0"):
                    res["exif_segments"] += 1
                    t = parse_tiff(p[6:])
                    for k in ("orientation", "make", "model", "taken_at", "offset"):
                        res[k] = res[k] or t[k]
                    res["gps"] = res["gps"] or t["gps"]
                    res["gps_tags"] += t["gps_tags"]
                elif b"http://ns.adobe.com/xap/1.0/" in p[:40]:
                    res["xmp_segments"] += 1
                    if re.search(rb"exif:GPS|GPSLatitude|GPSLongitude", p):
                        res["xmp_gps"] = True
    except (ValueError, struct.error) as ex:
        res["error"] = str(ex)
    return res


def strip_jpeg_bytes(data):
    """Drop APP1 (EXIF/XMP), APP3..APP13, APP15, COM and non-ICC APP2. Keep APP0, ICC, APP14."""
    out = bytearray(b"\xff\xd8")
    sos_at = None
    for marker, s, e, seg_start in jpeg_segments(data):
        if marker == 0xD8:
            continue
        if marker == 0xDA:
            sos_at = seg_start
            break
        keep = True
        if marker == 0xE1 or marker == 0xFE:
            keep = False
        elif marker == 0xE2:
            keep = data[s:s + 12] == b"ICC_PROFILE\0"
        elif 0xE3 <= marker <= 0xEF and marker != 0xEE:
            keep = False
        if keep:
            out += data[seg_start:e]
    if sos_at is None:
        raise ValueError("no SOS")
    out += data[sos_at:]
    return bytes(out)


def strip_file(path):
    with open(path, "rb") as f:
        data = f.read()
    new = strip_jpeg_bytes(data)
    with open(path, "wb") as f:
        f.write(new)


# orientation -> sips ops applied in order (rotate is clockwise)
ORIENT_OPS = {
    1: [], 2: [["-f", "horizontal"]], 3: [["-r", "180"]], 4: [["-f", "vertical"]],
    5: [["-r", "90"], ["-f", "horizontal"]], 6: [["-r", "90"]],
    7: [["-r", "270"], ["-f", "horizontal"]], 8: [["-r", "270"]],
}


def sips(args):
    r = subprocess.run([SIPS] + args, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("sips failed: %s %s" % (args, r.stderr.strip()))


def to_clean_jpeg(src, dst, max_px=None):
    """src (any sips-readable) -> dst JPEG, orientation baked into pixels, metadata stripped.
    Returns the EXIF summary read BEFORE stripping (taken_at etc.)."""
    tmpdir = tempfile.mkdtemp(prefix="fb07-")
    try:
        mid = os.path.join(tmpdir, "a.jpg")
        args = ["-s", "format", "jpeg", "-s", "formatOptions", "92"]
        if max_px:
            args += ["-Z", str(max_px)]
        sips(args + [src, "--out", mid])
        before = exif_summary(mid)
        orient = before.get("orientation") or 1
        for op in ORIENT_OPS.get(orient, []):
            sips(op + [mid])
        strip_file(mid)
        shutil.move(mid, dst)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    return before


# ---------------------------------------------------------------- public CC set

def load_fetcher(path):
    """spike/l0/fetch-cc.py as a module (its API calls, license filter and download are reused)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("fetch_cc", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def curl_download(fc):
    """fetch-cc.py download() with curl (HTTP/2) instead of urllib. 11-20: upload.wikimedia.org answered
    429 to every HTTP/1.1 request from this address (urllib, curl --http1.1) and 200 to curl over HTTP/2.
    Same contract: size cap, JPEG magic check, returns (bytes, sha256)."""
    def download(url, dest, pace, max_bytes):
        pace.wait("download")
        tmp = dest + ".part"
        try:
            subprocess.run(["curl", "-sS", "-f", "-L", "--http2", "--retry", "3", "--retry-delay", "10",
                            "--max-time", "180", "--max-filesize", str(max_bytes), "-A", fc.UA, "-o", tmp, url],
                           check=True, capture_output=True, text=True)
            with open(tmp, "rb") as f:
                data = f.read()
            if len(data) > max_bytes:
                raise ValueError("too big >%d" % max_bytes)
            if data[:3] != b"\xff\xd8\xff":
                raise ValueError("not a JPEG")
            os.replace(tmp, dest)
        except subprocess.CalledProcessError as ex:
            raise RuntimeError("curl exit %d: %s" % (ex.returncode, (ex.stderr or "").strip()[:200]))
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        return len(data), hashlib.sha256(data).hexdigest()
    return download


def cmd_fetch_more(a):
    """Targeted queries (field/tools/public-queries.json) through fetch-cc.py's search and download.
    Writes fetch-cc style rows to OUT/manifest.json; --reject drops keys and refills on the next run."""
    fc = load_fetcher(a.fetcher)
    if getattr(a, "ua", ""):
        fc.UA = a.ua
    if getattr(a, "curl", False):
        fc.download = curl_download(fc)
    qs = read_json(a.queries)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    man_path, rej_path = os.path.join(out, "manifest.json"), os.path.join(out, "rejected.json")
    rejected = read_json(rej_path, default=[])
    for k in [x.strip() for x in a.reject.split(",") if x.strip()]:
        if k not in {r["key"] for r in rejected}:
            rejected.append({"key": k, "reason": a.reason, "at": now_kst()})
    write_json(rej_path, rejected)
    rej = {r["key"] for r in rejected}
    rows = [r for r in read_json(man_path, default=[]) if r["key"] not in rej]
    seen_keys = {r["key"] for r in rows} | rej
    seen_sha = {r["sha256"] for r in rows}
    for m in a.exclude:
        for r in read_json(m, default=[]):
            seen_keys.add(r["key"])
            seen_sha.add(r["sha256"])
    pace = fc.Pace()
    only = {x for x in a.only.split(",") if x}
    for g in qs["groups"]:
        if only and g["cat"] not in only:
            continue
        need = g["n"] - sum(1 for r in rows if r["cat"] == g["cat"])
        for prov, q in g["queries"]:
            if need <= 0:
                break
            try:
                if prov == "pick":  # q = one key (commons:PAGEID or openverse:UUID) picked by eye
                    cands = fc.resolve_picks([(q, "")], a.width, pace)
                elif prov == "commons":
                    cands = fc.commons_search(q, a.width, pace)
                else:
                    cands = fc.openverse_search(q, pace)
            except Exception as ex:  # noqa: BLE001
                print("  %s %s '%s' search failed: %s" % (g["cat"], prov, q, ex), file=sys.stderr)
                continue
            for c in cands:
                if need <= 0:
                    break
                if not c["license"] or c["key"] in seen_keys or not c["file_url"]:
                    continue
                if c["mime"] and c["mime"] != "image/jpeg":
                    continue
                seen_keys.add(c["key"])
                taken = {r["file"] for r in rows}
                idx = 1
                while "%s-%d.jpg" % (g["cat"], idx) in taken:
                    idx += 1
                fname = "%s-%d.jpg" % (g["cat"], idx)
                dest = os.path.join(out, fname)
                try:
                    nbytes, digest = fc.download(c["file_url"], dest, pace, int(a.max_mb * 1024 * 1024))
                except Exception as ex:  # noqa: BLE001
                    print("  %s download failed: %s" % (c["key"], ex), file=sys.stderr)
                    continue
                if digest in seen_sha:
                    os.remove(dest)
                    continue
                seen_sha.add(digest)
                rows.append({
                    "id": fname[:-4], "file": fname, "cat": g["cat"], "key": c["key"],
                    "label": {"item": g["item"], "status": g["status"], "ko": g["ko"],
                              "by": "질의 범주 힌트(fielddata.py fetch-more). Claude 육안 라벨은 review.json"},
                    "title": c["title"], "author": c["author"], "license": c["license"],
                    "license_raw": c["license_raw"], "license_url": c["license_url"],
                    "source_url": c["source_url"], "file_url": c["file_url"], "original_url": c["original_url"],
                    "provider": c["provider"], "orig_width": c["orig_width"], "orig_height": c["orig_height"],
                    "bytes": nbytes, "sha256": digest, "query": "%s: %s" % (prov, q),
                    "fetched": now_kst(),
                })
                print("  %s <- %s [%s] %s" % (fname, c["key"], c["license"], (c["title"] or "")[:60]), file=sys.stderr)
                need -= 1
        if need > 0:
            print("  %s: %d short" % (g["cat"], need), file=sys.stderr)
        write_json(man_path, rows)
    print(json.dumps({"manifest": man_path, "rows": len(rows),
                      "by_cat": {g["cat"]: sum(1 for r in rows if r["cat"] == g["cat"]) for g in qs["groups"]}},
                     ensure_ascii=False))


def cmd_finalize_public(a):
    d = os.path.abspath(a.dir)
    fetched = []
    for sub in a.candidates.split(","):
        for c in read_json(os.path.join(d, sub, "manifest.json")):
            fetched.append(dict(c, _dir=os.path.join(d, sub)))
    ids = [c["id"] for c in fetched]
    if len(ids) != len(set(ids)):
        die("candidate ids repeat across %s" % a.candidates)
    review = read_json(os.path.join(d, "review.json"))["rows"]
    risk_map = read_json(a.risk)
    code_to_ko = {v: k for k, v in ITEMS.items()}
    missing = [c["id"] for c in fetched if c["id"] not in review]
    if missing:
        die("review.json has no decision for %d candidates: %s" % (len(missing), missing[:10]))
    extra = [i for i in review if i not in set(ids)]
    if extra:
        die("review.json names ids that are not candidates: %s" % extra[:10])
    img_dir = os.path.join(d, "images")
    os.makedirs(img_dir, exist_ok=True)
    manifest, labels, edits, dropped, seen_sha = [], [], [], [], {}
    for c in fetched:
        rv = review[c["id"]]
        if not rv.get("keep", True):
            dropped.append({"id": c["id"], "key": c["key"], "reason": rv.get("note", "")})
            continue
        item, status = rv["item"], rv["status"]
        check_label(item, status, c["id"])
        bad = [k for k in rv.get("privacy", []) if k not in PRIVACY_KINDS]
        if bad:
            die("bad privacy kind %s for %s" % (bad, c["id"]))
        src = os.path.join(c["_dir"], c["file"])
        if sha256(src) != c["sha256"]:
            die("candidate %s changed since fetch (sha256)" % c["id"])
        if c["sha256"] in seen_sha:
            die("%s is the same file as %s; drop one in review.json" % (c["id"], seen_sha[c["sha256"]]))
        seen_sha[c["sha256"]] = c["id"]
        dst = os.path.join(img_dir, c["id"] + ".jpg")
        to_clean_jpeg(src, dst, max_px=a.max_px)
        with open(dst, "rb") as f:
            w, h = jpeg_size(f.read())
        manifest.append({
            "id": c["id"], "file": "images/" + c["id"] + ".jpg", "sha256": sha256(dst),
            "bytes": os.path.getsize(dst), "width": w, "height": h,
            "license": c["license"], "license_raw": c["license_raw"], "license_url": c["license_url"],
            "author": c["author"], "title": c["title"], "source_url": c["source_url"],
            "provider": c["provider"], "source_key": c["key"], "file_url": c["file_url"],
            "fetched": c["fetched"], "fetched_sha256": c["sha256"], "query": c["query"],
        })
        q = c.get("label") or {}
        q_label = {"item": code_to_ko.get(q.get("item"), q.get("item")),
                   "status": FETCH_STATUS.get(q.get("status"), q.get("status"))}
        if (q_label["item"], q_label["status"]) != (item, status):
            edits.append({"id": c["id"], "from": dict(q_label, by="질의 범주(fetch-cc.py)"),
                          "to": {"item": item, "status": status, "by": "Claude 육안"},
                          "reason": rv.get("note", "")})
        labels.append({
            "id": c["id"], "card_row": None, "item": item, "item_code": ITEMS.get(item, "normal"),
            "status": status, "risk": risk_for(item, status, risk_map),
            "staged": bool(rv.get("staged", False)), "walk": False,
            "label_source": "우리 라벨(Claude 육안, 독립 2인 라벨 아님)",
            "query_label": q_label, "license": c["license"], "license_raw": c["license_raw"],
            "author": c["author"], "source_url": c["source_url"],
            "privacy": rv.get("privacy", []), "note": rv.get("note", ""),
        })
    keep_files = {m["id"] + ".jpg" for m in manifest}
    for f in os.listdir(img_dir):
        if f.endswith(".jpg") and f not in keep_files:
            os.remove(os.path.join(img_dir, f))
    gen = now_kst()
    ds = getattr(a, "dataset", "") or os.path.basename(d)
    write_json(os.path.join(d, "manifest.json"), {
        "dataset": ds, "generated": gen,
        "note": "공개 CC 예비 묶음. 이미지 파일은 git에 넣지 않는다(images/, candidates/ 무시). "
                "라이선스 cc0·pdm·by·by-sa만, NC·ND 제외. 최대 %dpx JPEG로 다시 인코딩했고 EXIF·XMP를 지웠다. "
                "by·by-sa는 다시 쓸 때 작성자·라이선스·출처 표기가 필요하다(행마다 원문)" % a.max_px,
        "fetcher": "spike/l0/fetch-cc.py (Wikimedia Commons API, Openverse API, 키 없음)",
        "rows": manifest})
    write_json(os.path.join(d, "labels.json"), {
        "dataset": ds, "generated": gen,
        "truth": "우리 라벨. Claude가 이미지를 한 장씩 보고 붙였다. 실촬영 묶음의 정답(카드 줄 = 촬영자 의도)과 다르고 독립 2인 라벨이 없다",
        "risk_basis": os.path.relpath(os.path.abspath(a.risk), os.path.dirname(d)),
        "items": list(ITEMS) + [NORMAL], "rows": labels})
    write_json(os.path.join(d, "label-edits.json"), {
        "dataset": ds, "generated": gen,
        "note": "질의 범주(fetch-cc.py가 붙인 기본 라벨)와 Claude 육안 라벨이 다른 행. labels.json은 Claude 라벨",
        "dropped": dropped, "rows": edits})
    print("kept %d of %d candidates, label edits %d, dropped %d" % (
        len(manifest), len(fetched), len(edits), len(dropped)))


# ---------------------------------------------------------------- real photos

def norm_taken(t, off):
    if not t:
        return None
    try:
        x = dt.datetime.strptime(t, "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None
    s = x.strftime("%Y-%m-%dT%H:%M:%S")
    return s + (off if off and re.match(r"^[+-]\d\d:\d\d$", off) else "")


def cmd_ingest(a):
    raw = os.path.abspath(a.raw)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    mpath = os.path.abspath(a.manifest)
    rows = []
    stems = {}
    for name in sorted(os.listdir(raw)):
        p = os.path.join(raw, name)
        stem, ext = os.path.splitext(name)
        if not os.path.isfile(p) or ext.lower() not in IMG_EXT:
            continue
        if stem in stems:
            die("two files share the stem %s (%s, %s); file names are never changed, resolve by hand" % (stem, stems[stem], name))
        stems[stem] = name
        dst = os.path.join(out, stem + ".jpg")
        before = to_clean_jpeg(p, dst)
        after = exif_summary(dst)
        with open(dst, "rb") as f:
            w, h = jpeg_size(f.read())
        rows.append({
            "id": stem, "file": os.path.relpath(dst, os.path.dirname(mpath)), "source_file": name,
            "sha256": sha256(dst), "bytes": os.path.getsize(dst), "width": w, "height": h,
            "taken_at": norm_taken(before.get("taken_at"), before.get("offset")),
            "had_gps": bool(before.get("gps") or before.get("xmp_gps")),
            "had_device_info": bool(before.get("make") or before.get("model")),
            "orientation_applied": before.get("orientation") or 1,
            "gps_after": bool(after["gps"] or after["xmp_gps"]),
            "device_after": bool(after["make"] or after["model"]),
            "role": "photo",
        })
    write_json(mpath, {"dataset": "field-real", "generated": now_kst(),
                       "note": "원본 사진은 git에 넣지 않는다. 위치·기기 정보는 지웠고 촬영 시각만 manifest에 남겼다(카드 줄 짝짓기용). 파일 이름(stem)은 바꾸지 않았다",
                       "rows": rows})
    print("ingested %d -> %s (gps before %d, after %d)" % (
        len(rows), out, sum(r["had_gps"] for r in rows), sum(r["gps_after"] for r in rows)))


CARD_ALIASES = {
    "row": ["row", "줄", "줄 번호", "줄번호", "line"],
    "item": ["item", "항목"],
    "kind": ["kind", "status", "결함/정상", "결함·정상", "상태"],
    "min_n": ["min_n", "최소 n", "최소n", "최소"],
    "staged": ["staged", "연출"],
}


def read_card(path):
    import csv
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        cols = {}
        for key, names in CARD_ALIASES.items():
            for c in rd.fieldnames or []:
                if c.strip() in names:
                    cols[key] = c
        for need in ("row", "item", "kind"):
            if need not in cols:
                die("card csv lacks column for %s (have %s)" % (need, rd.fieldnames))
        card = {}
        for r in rd:
            rid = str(r[cols["row"]]).strip()
            kind = r[cols["kind"]].strip()
            status = "문제" if kind in ("결함", "문제", "defect", "problem") else "정상"
            st = str(r.get(cols.get("staged", ""), "") or "").strip().lower()
            mn = str(r[cols["min_n"]]).strip() if cols.get("min_n") else ""
            card[rid] = {"item": r[cols["item"]].strip(), "status": status,
                         "min_n": int(mn) if mn.isdigit() else None,
                         "staged": st in ("1", "y", "yes", "true", "staged", "예", "연출", "o")}
    return card


def cmd_pair(a):
    d = os.path.abspath(a.dir)
    man = read_json(os.path.join(d, "manifest.json"))
    mk = read_json(os.path.join(d, "markers.json"))
    card = read_card(a.card)
    risk_map = read_json(a.risk)
    marker_row = {m["id"]: str(m["row"]) for m in mk.get("markers", [])}
    statusbar = set(mk.get("statusbar", []))
    exclude = {e["id"]: e.get("reason", "") for e in mk.get("exclude", [])}
    privacy = {}
    for p in mk.get("privacy", []):
        if p["kind"] not in PRIVACY_KINDS:
            die("bad privacy kind %r" % p["kind"])
        privacy.setdefault(p["id"], []).append(p["kind"])
    mismatch = {m["id"]: m for m in mk.get("mismatch", [])}
    ids = {r["id"] for r in man["rows"]}
    manual = {m["id"]: str(m["row"]) for m in mk.get("assign", [])}
    unknown = [i for i in list(marker_row) + list(statusbar) + list(exclude) + list(privacy) + list(mismatch) + list(manual) if i not in ids]
    if unknown:
        die("markers.json names ids not in manifest: %s" % unknown[:10])
    bad_rows = [r for r in list(marker_row.values()) + list(manual.values()) if r not in card and r.upper() != "W"]
    if bad_rows:
        die("marker rows not in card: %s" % bad_rows)
    no_time = [r["id"] for r in man["rows"] if not r.get("taken_at")]
    order = sorted(man["rows"], key=lambda r: (r.get("taken_at") or "9999", r["id"]))
    cur = None
    labels, counts, edits = [], {}, []
    for r in order:
        rid = r["id"]
        r.pop("exclude_reason", None)
        if rid in marker_row:
            r["role"] = "marker"
            if r.get("taken_at"):
                cur = marker_row[rid]
            continue
        if rid in statusbar:
            r["role"] = "statusbar"
            continue
        if rid in exclude:
            r["role"] = "excluded"
            r["exclude_reason"] = exclude[rid]
            continue
        if not r.get("taken_at") and rid not in manual:
            r["role"] = "excluded"
            r["exclude_reason"] = "촬영 시각 없음(markers.json assign으로 줄을 직접 주면 들어간다)"
            continue
        row_here = manual.get(rid, cur)
        if row_here is None:
            r["role"] = "excluded"
            r["exclude_reason"] = "첫 줄 번호 종이보다 먼저 찍힘"
            continue
        r["role"] = "photo"
        flags = []
        if rid in manual:
            flags.append("manual_row")
        if row_here.upper() == "W":
            labels.append({"id": rid, "card_row": "W", "item": None, "item_code": None, "status": None,
                           "risk": None, "staged": False, "walk": True, "label_source": "순회 묶음(정답 없음)",
                           "privacy": privacy.get(rid, []), "flags": flags})
            continue
        c = card[row_here]
        counts[row_here] = counts.get(row_here, 0) + 1
        if c["staged"]:
            flags.append("staged")
        if rid in mismatch:
            m = mismatch[rid]
            flags.append("mismatch: " + m.get("note", ""))
            sug = m.get("suggest")
            if sug:
                check_label(sug.get("item"), sug.get("status"), rid + " suggest")
            edits.append({"id": rid, "card_row": row_here,
                          "card": {"item": c["item"], "status": c["status"]},
                          "claude": sug, "note": m.get("note", "")})
        known = c["item"] in ITEMS or c["item"] == NORMAL
        labels.append({"id": rid, "card_row": row_here, "item": c["item"],
                       "item_code": ITEMS.get(c["item"], "normal" if c["item"] == NORMAL else None),
                       "status": c["status"],
                       "risk": risk_for(c["item"], c["status"], risk_map) if known else None,
                       "staged": c["staged"], "walk": False, "label_source": "카드 줄(촬영자 의도)",
                       "taken_at": r.get("taken_at"), "privacy": privacy.get(rid, []), "flags": flags})
    short = {k: {"have": counts.get(k, 0), "min_n": v["min_n"]} for k, v in card.items()
             if v["min_n"] and counts.get(k, 0) < v["min_n"]}
    gen = now_kst()
    write_json(os.path.join(d, "manifest.json"), man)
    write_json(os.path.join(d, "labels.json"), {
        "dataset": "field-real", "generated": gen,
        "truth": "카드 줄 = 정답(촬영자 의도). Claude는 개수·staged·명백한 불일치·얼굴/번호판만 표시",
        "risk_basis": os.path.relpath(os.path.abspath(a.risk), d), "items": list(ITEMS) + [NORMAL],
        "pairing": {"method": "촬영 시각 순서 + 줄 번호 종이 사진(markers.json)", "no_taken_at": no_time,
                    "rows_short": short, "per_row": counts},
        "rows": labels})
    write_json(os.path.join(d, "label-edits.json"), {
        "dataset": "field-real", "generated": gen,
        "note": "Claude가 고치자고 본 줄만(markers.json mismatch). labels.json(카드 줄 정답)은 바꾸지 않는다",
        "rows": edits})
    print("labels %d (walk %d), short rows %d, no taken_at %d, edits %d" % (
        len(labels), sum(1 for x in labels if x["walk"]), len(short), len(no_time), len(edits)))


# ---------------------------------------------------------------- split

def cmd_split(a):
    d = os.path.abspath(a.dir)
    lab = read_json(os.path.join(d, "labels.json"))
    rows = [r for r in lab["rows"] if not r.get("walk")]
    walk = sorted(r["id"] for r in lab["rows"] if r.get("walk"))
    rng = random.Random(a.seed)
    groups = {}
    for r in rows:
        groups.setdefault(r["item"], []).append(r)
    cal, test, per = [], [], {}
    if getattr(a, "all_test", False):
        return split_all_test(a, d, lab, rows, walk, groups)
    for item in sorted(groups):
        g = sorted(groups[item], key=lambda r: r["id"])
        rng.shuffle(g)
        # calibration takes 문제 and 정상 in turn, but never more than half of either,
        # so the test half keeps at least half of each class (a lone 문제 stays in test)
        prob = [r for r in g if r["status"] == "문제"]
        norm = [r for r in g if r["status"] != "문제"]
        n = len(g)
        k = min(4 if n >= 12 else 3, n // 2)
        caps = [len(prob) // 2, len(norm) // 2]
        pools, took, chosen = [prob, norm], [0, 0], []
        turn = 0
        while len(chosen) < k and (took[0] < caps[0] or took[1] < caps[1]):
            if took[turn] < caps[turn]:
                chosen.append(pools[turn][took[turn]])
                took[turn] += 1
            turn = 1 - turn
        ids = {r["id"] for r in chosen}
        rest = [r for r in g if r["id"] not in ids]
        cal += sorted(ids)
        test += [r["id"] for r in rest]
        per[item] = {"n": n, "calibration": len(chosen), "test": len(rest), "problem": len(prob),
                     "calibration_problem": took[0], "test_problem": len(prob) - took[0]}
    cal.sort()
    test.sort()
    write_json(os.path.join(d, "split.json"), {
        "dataset": lab.get("dataset"), "generated": now_kst(), "seed": a.seed,
        "rule": "항목별로 id 정렬 뒤 random.Random(seed).shuffle. 보정 반은 문제·정상을 번갈아 k장(k = n>=12면 4, 아니면 3, 단 n//2 이하)까지 뽑되 각 상태에서 절반(내림)을 넘기지 않는다. 나머지는 시험 반",
        "sealed": "시험 반은 FB11 전까지 열지 않는다(채점에 쓰지 않는다). 라우터 임계(router/thresholds.json)는 보정 반으로만 정한다. test_sha256로 목록이 바뀌지 않았는지 확인한다",
        "test_sha256": hashlib.sha256("\n".join(test).encode()).hexdigest(),
        "counts": {"calibration": len(cal), "test": len(test), "walk": len(walk), "test_min": 30,
                   "sample_note": "" if len(test) >= 30 else "표본 부족(시험 반 %d장, 목표 30)" % len(test)},
        "per_item": per, "calibration": cal, "test": test, "walk": walk})
    print("calibration %d, test %d, walk %d%s" % (len(cal), len(test), len(walk),
                                                  "" if len(test) >= 30 else "  표본 부족"))


def split_all_test(a, d, lab, rows, walk, groups):
    """Every labelled photo goes to the test half (a held-out set measured only after rules are fixed).
    The sorted id list hash goes to split.json and to manifest.json (sealed block)."""
    test = sorted(r["id"] for r in rows)
    digest = hashlib.sha256("\n".join(test).encode()).hexdigest()
    per = {}
    for item in sorted(groups):
        g = groups[item]
        prob = sum(1 for r in g if r["status"] == "문제")
        per[item] = {"n": len(g), "calibration": 0, "test": len(g), "problem": prob,
                     "calibration_problem": 0, "test_problem": prob}
    gen = now_kst()
    rule = "보정 반 없음(--all-test). 라벨이 붙은 사진 전부가 시험 반이다"
    sealed = ("시험 반 전용 묶음. 라우터 규칙·임계는 이 묶음을 보지 않고 정한 뒤에만 이 묶음으로 잰다. "
              "test_sha256(id를 정렬해 줄바꿈으로 이은 문자열의 sha256)로 목록이 바뀌지 않았는지 확인한다")
    write_json(os.path.join(d, "split.json"), {
        "dataset": lab.get("dataset"), "generated": gen, "seed": None, "rule": rule, "sealed": sealed,
        "test_sha256": digest,
        "counts": {"calibration": 0, "test": len(test), "walk": len(walk), "test_min": 30,
                   "sample_note": "" if len(test) >= 30 else "표본 부족(시험 반 %d장, 목표 30)" % len(test)},
        "per_item": per, "calibration": [], "test": test, "walk": walk})
    man_path = os.path.join(d, "manifest.json")
    man = read_json(man_path)
    man["sealed"] = {"at": gen, "split": "split.json", "rule": rule, "test": len(test), "test_sha256": digest,
                     "how": "sha256 of sorted ids joined by \\n"}
    write_json(man_path, man)
    print("calibration 0, test %d, walk %d, test_sha256 %s" % (len(test), len(walk), digest))


# ---------------------------------------------------------------- check

def criteria_items(path):
    if path and os.path.exists(path):
        txt = open(path, encoding="utf-8").read()
        found = [k for k in ITEMS if k in txt]
        return set(found), "criteria.md (%d/8 이름 일치)" % len(found)
    return set(ITEMS), "criteria.md 없음(FB05 전), tasks.json FB05 8종 목록으로 대조"


def run_check(d, images="images", repo=None, criteria=None):
    d = os.path.abspath(d)
    res = {"dir": d, "checked_at": now_kst(), "fail": []}
    man = read_json(os.path.join(d, "manifest.json"))
    lab = read_json(os.path.join(d, "labels.json"))
    spl = read_json(os.path.join(d, "split.json"))
    img_dir = os.path.normpath(os.path.join(d, images))
    files = sorted(f for f in os.listdir(img_dir) if os.path.splitext(f)[1].lower() in IMG_EXT)
    res["photos"] = len(files)
    res["manifest_rows"] = len(man["rows"])
    if len(files) != len(man["rows"]):
        res["fail"].append("manifest 행 수 %d != 사진 수 %d" % (len(man["rows"]), len(files)))
    in_man = {os.path.basename(r["file"]) for r in man["rows"]}
    if set(files) != in_man:
        res["fail"].append("manifest 파일 목록과 폴더가 다름")
    bad_sha, gps_left, device_left = [], [], []
    for r in man["rows"]:
        p = os.path.join(d, r["file"])
        if not os.path.exists(p) or sha256(p) != r["sha256"]:
            bad_sha.append(r["id"])
        ex = exif_summary(p) if os.path.exists(p) else {}
        if ex.get("gps") or ex.get("xmp_gps"):
            gps_left.append(r["id"])
        if ex.get("make") or ex.get("model"):
            device_left.append(r["id"])
    res["sha256_mismatch"] = bad_sha
    res["gps_left"] = len(gps_left)
    res["device_info_left"] = len(device_left)
    if bad_sha:
        res["fail"].append("sha256 불일치 %d" % len(bad_sha))
    if gps_left:
        res["fail"].append("GPS 남은 사진 %d" % len(gps_left))
    if device_left:
        res["fail"].append("기기 정보 남은 사진 %d" % len(device_left))
    allowed, basis = criteria_items(criteria)
    res["items_basis"] = basis
    bad_items = [r["id"] for r in lab["rows"] if not r.get("walk") and r["item"] != NORMAL and r["item"] not in allowed]
    res["bad_items"] = bad_items
    if bad_items:
        res["fail"].append("8종·정상 밖 항목 %d" % len(bad_items))
    photo_ids = {r["id"] for r in man["rows"]}
    if {r["id"] for r in lab["rows"]} - photo_ids:
        res["fail"].append("labels에 manifest 없는 id")
    lab_ids = {r["id"] for r in lab["rows"] if not r.get("walk")}
    cal, test = set(spl["calibration"]), set(spl["test"])
    res["split"] = {"calibration": len(cal), "test": len(test), "overlap": len(cal & test),
                    "not_in_labels": len((cal | test) - lab_ids), "labels_not_in_split": len(lab_ids - (cal | test))}
    if cal & test:
        res["fail"].append("보정·시험 교집합 %d" % len(cal & test))
    if (cal | test) - lab_ids:
        res["fail"].append("split에 라벨 없는 id")
    if lab_ids - (cal | test):
        res["fail"].append("split에 빠진 라벨")
    res["test_ok"] = len(test) >= 30
    res["sample_note"] = "" if len(test) >= 30 else "표본 부족(시험 반 %d장)" % len(test)
    if hashlib.sha256("\n".join(sorted(test)).encode()).hexdigest() != spl.get("test_sha256"):
        res["fail"].append("시험 반 목록이 split.json 기록 해시와 다름")
    res["privacy_rows"] = sum(1 for r in lab["rows"] if r.get("privacy"))
    res["privacy_kinds"] = {}
    for r in lab["rows"]:
        for k in r.get("privacy", []):
            res["privacy_kinds"][k] = res["privacy_kinds"].get(k, 0) + 1
    res["label_edits_exists"] = os.path.exists(os.path.join(d, "label-edits.json"))
    if not res["label_edits_exists"]:
        res["fail"].append("label-edits.json 없음")
    else:
        res["label_edits_rows"] = len(read_json(os.path.join(d, "label-edits.json"))["rows"])
    sealed = man.get("sealed")
    if sealed and sealed.get("test_sha256") != spl.get("test_sha256"):
        res["fail"].append("manifest sealed.test_sha256 이 split.json 과 다름")
    if repo:
        rel = os.path.relpath(d, os.path.abspath(repo))
        out = subprocess.run(["git", "-C", repo, "ls-files", "field/photos", "field/public-cc/images",
                              "field/public-cc/candidates", rel + "/" + images, rel + "/candidates",
                              rel + "/candidates-q"], capture_output=True, text=True).stdout.strip()
        res["git_tracked_photos"] = out.splitlines()
        if out:
            res["fail"].append("git이 사진을 추적함")
    em = []
    for name in ("manifest.json", "labels.json", "split.json", "label-edits.json", "markers.json", "review.json"):
        p = os.path.join(d, name)
        if os.path.exists(p) and EM_DASH in open(p, encoding="utf-8").read():
            em.append(name)
    res["em_dash_files"] = em
    if em:
        res["fail"].append("em dash 있음 %s" % em)
    res["ok"] = not res["fail"]
    return res


def cmd_check(a):
    res = run_check(a.dir, a.images, a.repo, a.criteria)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    sys.exit(0 if res["ok"] else 1)


# ---------------------------------------------------------------- selftest

def _tiff_ifd(entries, base):
    """entries: [(tag, type, count, raw_bytes)] -> IFD bytes placed at offset base (big-endian)."""
    entries = sorted(entries)
    data_off = base + 2 + 12 * len(entries) + 4
    body, extra = b"", b""
    for tag, typ, count, raw in entries:
        if len(raw) <= 4:
            body += struct.pack(">HHI", tag, typ, count) + raw.ljust(4, b"\0")
        else:
            body += struct.pack(">HHII", tag, typ, count, data_off + len(extra))
            extra += raw + (b"\0" if len(raw) % 2 else b"")
    return struct.pack(">H", len(entries)) + body + struct.pack(">I", 0) + extra


def make_exif(taken_at=None, offset="+09:00", gps=True, make="Apple", model="iPhone 15", orientation=1):
    def asc(s):
        b = s.encode() + b"\0"
        return (2, len(b), b)
    ifd0 = [(0x0112, 3, 1, struct.pack(">H", orientation))]
    if make:
        ifd0.append((0x010F,) + asc(make))
    if model:
        ifd0.append((0x0110,) + asc(model))
    exif = []
    if taken_at:
        exif += [(0x9003,) + asc(taken_at), (0x9011,) + asc(offset)]
    gpsifd = [(0x0001,) + asc("N"), (0x0002, 5, 3, struct.pack(">IIIIII", 37, 1, 33, 1, 1234, 100)),
              (0x0003,) + asc("E"), (0x0004, 5, 3, struct.pack(">IIIIII", 126, 1, 58, 1, 4321, 100))] if gps else []
    ptr = struct.pack(">I", 0)
    full0 = ifd0 + ([(0x8769, 4, 1, ptr)] if exif else []) + ([(0x8825, 4, 1, ptr)] if gpsifd else [])
    exif_off = 8 + len(_tiff_ifd(full0, 8))
    gps_off = exif_off + (len(_tiff_ifd(exif, exif_off)) if exif else 0)
    final0 = ifd0 + ([(0x8769, 4, 1, struct.pack(">I", exif_off))] if exif else []) + \
        ([(0x8825, 4, 1, struct.pack(">I", gps_off))] if gpsifd else [])
    tiff = b"MM\0\x2a" + struct.pack(">I", 8) + _tiff_ifd(final0, 8)
    if exif:
        tiff += _tiff_ifd(exif, exif_off)
    if gpsifd:
        tiff += _tiff_ifd(gpsifd, gps_off)
    payload = b"Exif\0\0" + tiff
    return b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload


def with_exif(src, dst, **kw):
    with open(src, "rb") as f:
        data = strip_jpeg_bytes(f.read())
    with open(dst, "wb") as f:
        f.write(data[:2] + make_exif(**kw) + data[2:])


def cmd_selftest(a):
    base = a.base or ""
    if not base:
        pdir = os.path.join(HERE, "..", "public-cc", "images")
        pics = sorted(f for f in os.listdir(pdir) if f.endswith(".jpg")) if os.path.isdir(pdir) else []
        if not pics:
            die("selftest needs --base JPEG (field/public-cc/images is empty)")
        base = os.path.join(pdir, pics[0])
    t = tempfile.mkdtemp(prefix="fb07-selftest-")
    ok, notes = True, []

    def expect(cond, msg):
        nonlocal ok
        print(("ok   " if cond else "FAIL ") + msg)
        ok = ok and bool(cond)

    try:
        raw, field = os.path.join(t, "photos", "raw"), t
        os.makedirs(raw)
        small = os.path.join(t, "small.jpg")
        sips(["-s", "format", "jpeg", "-Z", "320", base, "--out", small])
        with open(small, "rb") as f:
            bw, bh = jpeg_size(f.read())
        shots = [  # (stem, taken_at or None, orientation, heic)
            ("IMG_0001", "2026:11:15 10:00:00", 1, False),   # marker row 1
            ("IMG_0002", "2026:11:15 10:01:00", 6, False),   # row 1, rotated, mismatch
            ("IMG_0003", "2026:11:15 10:02:00", 1, False),   # row 1, face
            ("IMG_0004", "2026:11:15 10:05:00", 1, False),   # marker row 2
            ("IMG_0005", "2026:11:15 10:06:00", 1, True),    # row 2, HEIC
            ("IMG_0006", "2026:11:15 10:07:00", 1, False),   # status bar
            ("IMG_0007", None, 1, False),                    # no capture time
            ("IMG_0008", "2026:11:15 10:10:00", 1, False),   # marker walk
            ("IMG_0009", "2026:11:15 10:11:00", 1, False),   # walk
        ]
        for stem, ta, ori, heic in shots:
            j = os.path.join(raw, stem + ".JPG")
            with_exif(small, j, taken_at=ta, orientation=ori)
            if heic:
                h = os.path.join(raw, stem + ".HEIC")
                try:
                    sips(["-s", "format", "heic", j, "--out", h])
                    os.remove(j)
                except RuntimeError as ex:
                    notes.append("sips heic 쓰기 실패, JPEG로 대신: %s" % ex)
        card = os.path.join(t, "card-rows.csv")
        with open(card, "w", encoding="utf-8") as f:
            f.write("줄 번호,항목,결함/정상,최소 n,staged\n1,균열,결함,3,\n2,열어 고정한 방화문,정상,1,연출\n")
        risk = os.path.join(HERE, "..", "risk-map.json")
        ns = argparse.Namespace
        cmd_ingest(ns(raw=raw, out=os.path.join(t, "photos", "clean"), manifest=os.path.join(field, "manifest.json")))
        man = read_json(os.path.join(field, "manifest.json"))
        by = {r["id"]: r for r in man["rows"]}
        expect(sorted(by) == [s[0] for s in shots], "stems kept, 9 rows")
        expect(all(r["had_gps"] for r in man["rows"] if r["source_file"].endswith(".JPG")), "GPS seen before strip (JPEG)")
        heic_row = by["IMG_0005"]
        notes.append("HEIC 원본: %s, GPS 읽힘 %s, 촬영 시각 %s" % (heic_row["source_file"], heic_row["had_gps"], heic_row["taken_at"]))
        expect(heic_row["taken_at"] == "2026-11-15T10:06:00+09:00", "HEIC capture time survives sips")
        expect(not any(r["gps_after"] or r["device_after"] for r in man["rows"]), "no GPS or device info after strip")
        expect((by["IMG_0002"]["width"], by["IMG_0002"]["height"]) == (bh, bw), "orientation 6 baked into pixels")
        expect(by["IMG_0007"]["taken_at"] is None, "missing capture time stays None")
        write_json(os.path.join(field, "markers.json"), {
            "markers": [{"id": "IMG_0001", "row": 1}, {"id": "IMG_0004", "row": 2}, {"id": "IMG_0008", "row": "W"}],
            "statusbar": ["IMG_0006"], "privacy": [{"id": "IMG_0003", "kind": "face"}],
            "mismatch": [{"id": "IMG_0002", "note": "카드는 균열, 사진은 누수", "suggest": {"item": "누수 얼룩", "status": "문제"}}]})
        cmd_pair(ns(dir=field, card=card, risk=risk))
        lab = {r["id"]: r for r in read_json(os.path.join(field, "labels.json"))["rows"]}
        expect(sorted(lab) == ["IMG_0002", "IMG_0003", "IMG_0005", "IMG_0009"], "labels only for photos (markers, status bar, no-time excluded)")
        expect(lab["IMG_0002"]["item"] == "균열" and lab["IMG_0002"]["risk"] == "medium", "card row stays truth despite mismatch")
        expect(lab["IMG_0005"]["staged"] and lab["IMG_0005"]["status"] == "정상" and lab["IMG_0005"]["risk"] == "none", "row 2 staged normal")
        expect(lab["IMG_0003"]["privacy"] == ["face"], "privacy flag")
        expect(lab["IMG_0009"]["walk"], "walk photo")
        edits = read_json(os.path.join(field, "label-edits.json"))["rows"]
        expect(len(edits) == 1 and edits[0]["claude"]["item"] == "누수 얼룩", "label-edits has the one suggestion")
        short = read_json(os.path.join(field, "labels.json"))["pairing"]["rows_short"]
        expect(short.get("1", {}).get("have") == 2, "row 1 short (2 of 3)")
        cmd_split(ns(dir=field, seed=20261110))
        res = run_check(field, "photos/clean", None, None)
        expect(not res["fail"], "check passes: %s" % res["fail"])
        expect(res["gps_left"] == 0 and res["device_info_left"] == 0, "check sees no GPS or device info")
        expect(res["split"]["overlap"] == 0, "split disjoint")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    for n in notes:
        print("note " + n)
    print("selftest " + ("ok" if ok else "FAILED"))
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("strip")
    p.add_argument("files", nargs="+")
    p = sp.add_parser("exif")
    p.add_argument("files", nargs="+")
    p = sp.add_parser("fetch-more")
    p.add_argument("--queries", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--fetcher", default=os.path.join(HERE, "..", "..", "spike", "l0", "fetch-cc.py"))
    p.add_argument("--exclude", nargs="*", default=[], help="other fetch manifests whose keys/files to skip")
    p.add_argument("--only", default="", help="comma list of group cats")
    p.add_argument("--reject", default="", help="comma list of keys to drop and refill")
    p.add_argument("--reason", default="Claude 육안: 항목과 무관하거나 판정 근거가 안 보임")
    p.add_argument("--width", type=int, default=1600)
    p.add_argument("--max-mb", type=float, default=8.0)
    p.add_argument("--ua", default="", help="User-Agent for API calls and downloads (default: the fetcher's)")
    p.add_argument("--curl", action="store_true", help="download image files with curl over HTTP/2 (upload.wikimedia.org 429s HTTP/1.1)")
    p = sp.add_parser("finalize-public")
    p.add_argument("--dir", required=True)
    p.add_argument("--risk", required=True)
    p.add_argument("--candidates", default="candidates,candidates-q", help="comma list of candidate dirs")
    p.add_argument("--max-px", type=int, default=1024)
    p.add_argument("--dataset", default="", help="dataset name (default: the dir name)")
    p = sp.add_parser("ingest")
    p.add_argument("--raw", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--manifest", required=True)
    p = sp.add_parser("pair")
    p.add_argument("--dir", required=True)
    p.add_argument("--card", required=True)
    p.add_argument("--risk", required=True)
    p = sp.add_parser("split")
    p.add_argument("--dir", required=True)
    p.add_argument("--seed", type=int, default=20261110)
    p.add_argument("--all-test", action="store_true", help="no calibration half: every photo is test (sealed held-out set)")
    p = sp.add_parser("check")
    p.add_argument("--dir", required=True)
    p.add_argument("--images", default="images")
    p.add_argument("--repo")
    p.add_argument("--criteria")
    p = sp.add_parser("selftest")
    p.add_argument("--base", help="any JPEG to build fake shots from (default: first field/public-cc/images file)")
    a = ap.parse_args()
    if a.cmd == "strip":
        for f in a.files:
            strip_file(f)
    elif a.cmd == "exif":
        for f in a.files:
            print(f, json.dumps(exif_summary(f), ensure_ascii=False))
    else:
        {"fetch-more": cmd_fetch_more, "finalize-public": cmd_finalize_public, "ingest": cmd_ingest, "pair": cmd_pair,
         "split": cmd_split, "check": cmd_check, "selftest": cmd_selftest}[a.cmd](a)


if __name__ == "__main__":
    main()
