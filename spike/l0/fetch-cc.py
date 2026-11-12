#!/usr/bin/env python3
"""L0 시범용 공개 CC 사진 수집기 (FB01 작성). 측정 도구라 제품 코드와 폴더를 나눈다.

쓰는 곳은 두 API뿐이고 둘 다 키 없이 부른다. 검색엔진 결과 페이지는 긁지 않는다.
  - Wikimedia Commons  https://commons.wikimedia.org/w/api.php (generator=search + imageinfo)
  - Openverse API      https://api.openverse.org/v1/images/
라이선스: cc0, pdm(Public Domain Mark), by, by-sa만 받는다. NC·ND와 그 밖은 버린다.
항목(item)은 probe.mjs의 enum 8종과 같은 이름이다. 라벨은 '우리 라벨'이고 시범용이다.
증거·정답으로 쓰지 않는다(실촬영 정답은 FB07 카드 줄).

고르는 순서: PICKS(Claude가 썸네일을 보고 고른 key, 11-10 19시) → 질의 결과.
질의 결과는 범주와 다른 사진이 많다(11-10 첫 실행 10장 중 7장이 범주와 달라 KNOWN_BAD로 뺐다).
그래서 질의로 채운 행은 label.checked=false로 남기고, 쓰기 전에 사람이든 Claude든 눈으로 본다.
같은 key의 파일이 이미 있고 sha256이 맞으면 다시 내려받지 않는다.

사용:
  python3 -I fetch-cc.py --dry-run                     질의만 출력(네트워크 없음)
  python3 -I fetch-cc.py --n 10                        핵심 5범주 x 2장 -> images/public-cc/
  python3 -I fetch-cc.py --n 30 --out ../../field/public-cc   FB07 예비 묶음(10범주 x 3장, L0 시범 10장은 자동으로 뺀다)
  python3 -I fetch-cc.py --n 10 --reject commons:12345,openverse:abcd --reason "범주와 다름"
manifest.json은 행 목록(JSON 배열)이다. 행마다 작성자·라이선스 원문·출처 URL·sha256.
--reject로 버린 후보는 같은 폴더 rejected.json에 남고 다음 실행에서 다시 고르지 않는다.
내려받은 파일을 읽는 파이썬은 python3 -I로 돌린다.
"""
import argparse
import gzip
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TOOL = "FirebaseL0Pilot/0.1"
CONTACT = "https://github.com/g1mn; firebase-2026 L0 pilot set"
UA = f"{TOOL} ({CONTACT}) python-urllib/{sys.version_info.major}.{sys.version_info.minor}"
LICENSES = ("cc0", "pdm", "by", "by-sa")
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
OPENVERSE_API = "https://api.openverse.org/v1/images/"
EXT_FIELDS = "ObjectName|ImageDescription|Artist|Credit|LicenseShortName|License|LicenseUrl"
HERE = os.path.dirname(os.path.abspath(__file__))
C, O = "commons", "openverse"

# (범주 id, item enum, status, 한국어 이름, 질의 목록). 앞 5개가 핵심(--n 10 기본).
CATS = [
    ("leak", "water_leak", "problem", "누수 얼룩",
     [(C, "water stain ceiling"), (C, "water damage ceiling"), (O, "water stain ceiling"), (C, "damp stain wall")]),
    ("crack", "crack", "problem", "균열",
     [(C, "crack concrete wall"), (C, "cracked concrete wall"), (O, "concrete wall crack")]),
    ("blocked", "passage", "problem", "물건이 막은 통로",
     [(C, "blocked fire exit"), (C, "cluttered corridor"), (O, "blocked fire exit"), (O, "cluttered hallway boxes")]),
    ("propped", "fire_door", "problem", "열어 고정한 방화문",
     [(O, "fire door propped open"), (C, "fire door propped open"), (O, "fire door wedged open"), (C, "door wedge")]),
    ("ext-blocked", "extinguisher_access", "problem", "소화기 앞 적치",
     [(O, "blocked fire extinguisher"), (C, "blocked fire extinguisher"), (O, "fire extinguisher obstructed")]),
    ("exit-sign", "exit_sign", "problem", "비상구·유도 표시 가림·훼손",
     [(C, "broken exit sign"), (O, "broken exit sign"), (C, "emergency exit sign")]),
    ("drain", "drain", "problem", "배수구 막힘",
     [(C, "clogged drain"), (O, "clogged floor drain"), (C, "blocked drain")]),
    ("gauge", "extinguisher_gauge", "problem", "소화기 압력계 범위",
     [(C, "fire extinguisher pressure gauge"), (O, "fire extinguisher gauge")]),
    ("garage-ok", "passage", "ok", "정상: 비어 있는 지하주차장 통로",
     [(C, "underground parking garage"), (C, "parking garage interior"), (O, "underground parking garage")]),
    ("ext-ok", "extinguisher_access", "ok", "정상: 벽에 걸린 소화기",
     [(C, "fire extinguisher on wall"), (O, "fire extinguisher wall")]),
]
CORE = [c[0] for c in CATS[:5]]

# Claude가 썸네일을 보고 고른 사진(11-10 19시). (key, 보이는 것). 앞에서부터 쓴다.
PICKS = {
    "leak": [("commons:54640754", "지하 콘크리트 천장에 물 샌 자국(주차장 같은 공간)"),
             ("commons:67025365", "천장 텍스 한 장에 큰 누수 얼룩"),
             ("commons:125644341", "천장과 벽 경계 물 얼룩, 도배 들뜸")],
    "crack": [("commons:15567671", "콘크리트 패널 벽 여러 곳 균열·떨어짐"),
              ("commons:15567672", "철근 부식으로 갈라진 콘크리트 벽")],
    "blocked": [("commons:185646976", "비상구 문 앞을 상자 더미·카트가 막음"),
                ("openverse:76d7e400-5838-433a-852b-db8559200bd6", "비상구 문 앞에 철제 선반을 세워 둠")],
    "propped": [("commons:10450841", "계단실 방화문을 끈으로 난간에 묶어 열어 둠"),
                ("commons:165883637", "소화기를 받쳐 문을 열어 둠"),
                ("commons:154697486", "빈 페트병을 끼워 철문을 열어 둠")],
    "ext-blocked": [("openverse:87f4f062-b304-4dcb-9337-8fb18438f5c9", "소화기·호스함 앞을 철제 캐비닛이 가림"),
                    ("commons:149169197", "경계 사례: 소화기 바로 옆에 반납함을 붙여 세움")],
}
# 11-10 첫 실행에서 질의로 받았으나 범주와 다른 사진(Claude 육안)
KNOWN_BAD = {
    "commons:72256930": "폐허 건물 안뜰, 누수 얼룩 아님",
    "commons:129486360": "장식 천장, 얼룩 없음",
    "commons:38777291": "'막지 마시오' 표지만 있고 막힌 물건 없음",
    "openverse:6ff17cd0-6d96-4500-bc3a-eee315ff4273": "전시 안내판, 방화문 아님",
    "openverse:f1c3e09b-2b27-48e1-8da5-228e2b1f87bf": "전시 안내판, 방화문 아님",
    "openverse:0ffec421-4ec6-4a4b-afd5-e01133b234d3": "터널 사진 모음, 소화기 없음",
    "openverse:cf4bd7b7-7541-4ff9-bf95-f05e885f8833": "화재 뒤 잔해, 소화기 없음",
}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


class Pace:
    GAPS = {"commons": 1.0, "openverse": 3.5, "download": 1.0}

    def __init__(self):
        self.last = {}

    def wait(self, group):
        t = self.last.get(group, 0.0) + self.GAPS[group] - time.monotonic()
        if t > 0:
            time.sleep(t)
        self.last[group] = time.monotonic()


def http_open(url, headers=None, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    for attempt in range(4):
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                try:
                    wait = min(max(float(e.headers.get("Retry-After")), 1.0), 120.0)
                except (TypeError, ValueError):
                    wait = 10.0 * (attempt + 1)
                log(f"  http {e.code}, wait {wait:.0f}s")
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt < 3:
                log(f"  network error ({e}), retry {attempt + 1}")
                time.sleep(5.0 * (attempt + 1))
                continue
            raise


def get_json(url, pace, group):
    pace.wait(group)
    with http_open(url, {"Accept": "application/json", "Accept-Encoding": "gzip"}) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding", "") == "gzip":
            raw = gzip.decompress(raw)
    return json.loads(raw)


def strip_html(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def norm_commons_license(code, short):
    c, s = (code or "").lower(), (short or "").lower()
    if "-nc" in c or "-nd" in c or " nc" in s or " nd" in s or "-nc" in s or "-nd" in s:
        return None
    if c.startswith("cc0") or s.startswith("cc0"):
        return "cc0"
    if c in ("pd", "pdm") or s.startswith("public domain"):
        return "pdm"
    if c.startswith("cc-by-sa") or s.startswith("cc by-sa"):
        return "by-sa"
    if c.startswith("cc-by") or s.startswith("cc by"):
        return "by"
    return None


def commons_url(query, width):
    p = {"action": "query", "format": "json", "formatversion": "2", "maxlag": "5",
         "generator": "search", "gsrnamespace": "6", "gsrsearch": f"{query} filemime:image/jpeg",
         "gsrlimit": "30", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
         "iiurlwidth": str(width), "iiextmetadatafilter": EXT_FIELDS, "iiextmetadatalanguage": "en"}
    return COMMONS_API + "?" + urllib.parse.urlencode(p)


def openverse_url(query):
    p = {"q": query, "license": ",".join(LICENSES), "page_size": "20", "mature": "false",
         "extension": "jpg"}
    return OPENVERSE_API + "?" + urllib.parse.urlencode(p)


def commons_search(query, width, pace):
    return commons_rows(get_json(commons_url(query, width), pace, "commons"))


def commons_by_ids(pageids, width, pace):
    p = {"action": "query", "format": "json", "formatversion": "2", "maxlag": "5",
         "pageids": "|".join(pageids), "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
         "iiurlwidth": str(width), "iiextmetadatafilter": EXT_FIELDS, "iiextmetadatalanguage": "en"}
    return commons_rows(get_json(COMMONS_API + "?" + urllib.parse.urlencode(p), pace, "commons"))


def openverse_by_id(oid, pace):
    data = get_json(OPENVERSE_API + urllib.parse.quote(oid) + "/", pace, "openverse")
    return openverse_rows({"results": [data]})


def resolve_picks(picks, width, pace):
    """PICKS key 목록 -> 후보 행(순서 유지). 못 찾은 key는 로그만 남긴다."""
    found = {}
    cm = [k.split(":", 1)[1] for k, _ in picks if k.startswith("commons:")]
    if cm:
        try:
            for c in commons_by_ids(cm, width, pace):
                found[c["key"]] = c
        except Exception as e:  # noqa: BLE001
            log(f"  PICKS commons 조회 실패: {e}")
    for k, _ in picks:
        if k.startswith("openverse:"):
            try:
                for c in openverse_by_id(k.split(":", 1)[1], pace):
                    found[c["key"]] = c
            except Exception as e:  # noqa: BLE001
                log(f"  PICKS {k} 조회 실패: {e}")
    out = []
    for k, seen in picks:
        if k in found:
            out.append({**found[k], "pick_note": seen})
        else:
            log(f"  PICKS {k}: 찾지 못함")
    return out


def commons_rows(data):
    if "error" in data:
        raise RuntimeError(f"commons error: {data['error']}")
    out = []
    for p in (data.get("query") or {}).get("pages", []):
        ii = (p.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata") or {}

        def g(k):
            return str((em.get(k) or {}).get("value", ""))
        code, short = g("License"), g("LicenseShortName")
        out.append({
            "provider": "commons", "key": f"commons:{p.get('pageid', '')}", "rank": int(p.get("index", 999)),
            "title": strip_html(g("ObjectName")) or p.get("title", "").removeprefix("File:"),
            "author": strip_html(g("Artist")) or strip_html(g("Credit")),
            "license": norm_commons_license(code, short), "license_raw": short or code,
            "license_url": g("LicenseUrl"), "source_url": ii.get("descriptionurl", ""),
            "original_url": ii.get("url", ""), "file_url": ii.get("thumburl") or ii.get("url", ""),
            "mime": ii.get("mime", ""), "orig_width": ii.get("width"), "orig_height": ii.get("height"),
        })
    out.sort(key=lambda c: c["rank"])
    return out


def openverse_search(query, pace):
    return openverse_rows(get_json(openverse_url(query), pace, "openverse"))


def openverse_rows(data):
    out = []
    for i, r in enumerate(data.get("results", [])):
        lic = (r.get("license") or "").lower()
        ver = r.get("license_version") or ""
        out.append({
            "provider": f"openverse:{r.get('source') or r.get('provider') or ''}",
            "key": f"openverse:{r.get('id', '')}", "rank": i + 1,
            "title": r.get("title") or "", "author": r.get("creator") or "",
            "license": lic if lic in LICENSES else None, "license_raw": f"CC {lic.upper()} {ver}".strip()
            if lic not in ("cc0", "pdm") else f"{lic.upper()} {ver}".strip(),
            "license_url": r.get("license_url") or "", "source_url": r.get("foreign_landing_url") or "",
            "original_url": r.get("url") or "", "file_url": r.get("url") or "",
            "mime": "image/jpeg", "orig_width": r.get("width"), "orig_height": r.get("height"),
        })
    return out


def download(url, dest, pace, max_bytes):
    pace.wait("download")
    tmp = dest + ".part"
    h, n = hashlib.sha256(), 0
    try:
        with http_open(url, timeout=120) as r, open(tmp, "wb") as f:
            cl = r.headers.get("Content-Length")
            if cl and cl.isdigit() and int(cl) > max_bytes:
                raise ValueError(f"too big {cl}")
            while True:
                b = r.read(1 << 16)
                if not b:
                    break
                n += len(b)
                if n > max_bytes:
                    raise ValueError(f"too big >{max_bytes}")
                h.update(b)
                f.write(b)
        with open(tmp, "rb") as f:
            head = f.read(3)
        if head != b"\xff\xd8\xff":
            raise ValueError("not a JPEG")
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return n, h.hexdigest()


def plan(n, cats):
    chosen = [c for c in CATS if c[0] in cats]
    per = {c[0]: 0 for c in chosen}
    for i in range(n):
        per[chosen[i % len(chosen)][0]] += 1
    return chosen, per


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--out", default=os.path.join(HERE, "images", "public-cc"))
    ap.add_argument("--cats", default="", help="쉼표 목록. 비우면 n<=10은 핵심 5범주, 그보다 크면 10범주 전부")
    ap.add_argument("--width", type=int, default=1600, help="Commons 썸네일 폭(원본이 더 크면)")
    ap.add_argument("--max-mb", type=float, default=8.0)
    ap.add_argument("--reject", default="", help="버릴 후보 key 쉼표 목록(commons:<pageid>, openverse:<id>)")
    ap.add_argument("--reason", default="범주와 다른 사진(Claude 육안)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    known = [c[0] for c in CATS]
    cats = [x.strip() for x in a.cats.split(",") if x.strip()] or (CORE if a.n <= 10 else known)
    bad = [x for x in cats if x not in known]
    if bad:
        sys.exit(f"알 수 없는 범주: {bad} (가능: {known})")
    chosen, per = plan(a.n, cats)

    if a.dry_run:
        print(json.dumps({"dry_run": True, "n": a.n, "out": os.path.abspath(a.out), "licenses": LICENSES,
                          "plan": [{"cat": c[0], "item": c[1], "status": c[2], "ko": c[3], "count": per[c[0]],
                                    "picks": [k for k, _ in PICKS.get(c[0], [])],
                                    "queries": [f"{p}: {q}" for p, q in c[4]]} for c in chosen]},
                         ensure_ascii=False, indent=1))
        return 0

    os.makedirs(a.out, exist_ok=True)
    now = time.strftime("%Y-%m-%d %H:%M %Z")
    rej_path = os.path.join(a.out, "rejected.json")
    rejected = json.load(open(rej_path)) if os.path.exists(rej_path) else []
    adds = [(k, why) for k, why in KNOWN_BAD.items()]
    adds += [(x.strip(), a.reason) for x in a.reject.split(",") if x.strip()]
    for k, why in adds:
        if k not in {r["key"] for r in rejected}:
            rejected.append({"key": k, "reason": why, "at": now})
    rejected_keys = {r["key"] for r in rejected}
    # L0 시범 10장과 다른 묶음(FB07 예비 묶음 등)을 만들 때는 시범 사진을 빼서 겹치지 않게 한다
    l0_man = os.path.join(HERE, "images", "public-cc", "manifest.json")
    exclude_keys = set()
    if os.path.abspath(a.out) != os.path.abspath(os.path.dirname(l0_man)) and os.path.exists(l0_man):
        exclude_keys = {r["key"] for r in json.load(open(l0_man))}
        log(f"  L0 시범 {len(exclude_keys)}장은 이 묶음에서 뺀다")
    with open(rej_path, "w") as f:
        json.dump(rejected, f, ensure_ascii=False, indent=1)

    man_path = os.path.join(a.out, "manifest.json")
    old = json.load(open(man_path)) if os.path.exists(man_path) else []
    old_by_key = {r["key"]: r for r in old}
    pace = Pace()
    picked, used_keys, used_sha = [], set(), set()
    max_bytes = int(a.max_mb * 1024 * 1024)

    def take(c, cid, item, status, ko, src_label, checked):
        """c 하나를 고른다. 같은 key의 파일이 있고 해시가 맞으면 내려받지 않는다."""
        o = old_by_key.get(c["key"])
        if o:
            p = os.path.join(a.out, o["file"])
            if os.path.exists(p) and hashlib.sha256(open(p, "rb").read()).hexdigest() == o["sha256"]:
                if o["sha256"] in used_sha:
                    return False
                stage = os.path.join(a.out, f".stage-{len(picked)}.jpg")
                os.replace(p, stage)
                nbytes, sha, fetched = o["bytes"], o["sha256"], o.get("fetched", now)
                log(f"  {cid} <- {c['key']} (있는 파일 사용)")
            else:
                o = None
        if not o:
            stage = os.path.join(a.out, f".stage-{len(picked)}.jpg")
            try:
                nbytes, sha = download(c["file_url"], stage, pace, max_bytes)
            except Exception as e:  # noqa: BLE001
                log(f"  {c['key']} 내려받기 실패: {e}")
                return False
            if sha in used_sha:
                os.remove(stage)
                return False
            fetched = now
            log(f"  {cid} <- {c['key']} [{c['license']}] {c['title'][:60]}")
        used_keys.add(c["key"])
        used_sha.add(sha)
        label = {"item": item, "status": status, "ko": ko, "checked": checked,
                 "by": ("우리 라벨(Claude가 썸네일을 보고 고름, 11-10 19시). 시범용, 증거 아님" if checked
                        else "우리 라벨(질의 범주만, 육안 확인 전). 쓰기 전에 볼 것. 시범용, 증거 아님")}
        if c.get("pick_note"):
            label["seen"] = c["pick_note"]
        picked.append({"stage": stage, "row": {
            "cat": cid, "key": c["key"], "label": label,
            "title": c["title"], "author": c["author"],
            "license": c["license"], "license_raw": c["license_raw"], "license_url": c["license_url"],
            "source_url": c["source_url"], "file_url": c["file_url"], "original_url": c["original_url"],
            "provider": c["provider"], "orig_width": c["orig_width"], "orig_height": c["orig_height"],
            "bytes": nbytes, "sha256": sha, "query": src_label, "fetched": fetched}})
        return True

    def usable(c):
        return (c["license"] in LICENSES and c["key"] not in rejected_keys and c["key"] not in used_keys
                and c["key"] not in exclude_keys
                and c["file_url"] and (not c["mime"] or c["mime"] == "image/jpeg"))

    for cid, item, status, ko, queries in chosen:
        need = per[cid]
        picks = PICKS.get(cid, [])
        if picks and need:
            for c in resolve_picks(picks, a.width, pace):
                if need == 0:
                    break
                if usable(c) and take(c, cid, item, status, ko, "PICKS", True):
                    need -= 1
        for prov, q in queries:
            if need == 0:
                break
            try:
                cands = commons_search(q, a.width, pace) if prov == C else openverse_search(q, pace)
            except Exception as e:  # noqa: BLE001
                log(f"  {cid} {prov} '{q}' 검색 실패: {e}")
                continue
            for c in cands:
                if need == 0:
                    break
                if usable(c) and take(c, cid, item, status, ko, f"{prov}: {q}", False):
                    need -= 1
        if need:
            log(f"  {cid}: {need}장 모자람(PICKS·질의 결과 부족)")

    # 이름 정하기: 범주 순서대로 <범주>-<번호>.jpg. 이 도구가 전에 만든 파일 중 이번에 안 쓴 것은 지운다
    counts = {}
    rows = []
    for x in sorted(picked, key=lambda x: known.index(x["row"]["cat"])):
        cid = x["row"]["cat"]
        counts[cid] = counts.get(cid, 0) + 1
        fname = f"{cid}-{counts[cid]}.jpg"
        os.replace(x["stage"], os.path.join(a.out, fname))
        rows.append({"id": fname[:-4], "file": fname, **x["row"]})
    keep = {r["file"] for r in rows}
    for r in old:
        p = os.path.join(a.out, r["file"])
        if r["file"] not in keep and os.path.exists(p):
            os.remove(p)
    with open(man_path, "w") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print(json.dumps({"manifest": man_path, "rows": len(rows), "want": a.n,
                      "unchecked": sum(1 for r in rows if not r["label"]["checked"]),
                      "by_cat": {c[0]: sum(1 for r in rows if r["cat"] == c[0]) for c in chosen}},
                     ensure_ascii=False))
    return 0 if len(rows) == a.n else 3

if __name__ == "__main__":
    sys.exit(main())
