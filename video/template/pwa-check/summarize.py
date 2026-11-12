"""cdp-check 결과들을 result.json 하나로(FB10). 표준 라이브러리만.
  python3 -I summarize.py <build 폴더> <result.json> <browser 경로> <app dist 있음 0|1>
자체 시험 통과 조건: fixture-good 은 설치 가능 오류 0·워커 등록·서버 끈 뒤 다시 열림, fixture-bad 는 설치 가능 오류 1개 이상.
종료 0 = 자체 시험 통과(그리고 app 이 있으면 app 검사가 끝까지 돎). app 의 오류 수는 종료 코드에 넣지 않고 for_fb09 로 넘긴다.
"""
import json, os, sys, time

build, out, browser, app_present = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] == "1"
res = {}
for n in ("fixture-good", "fixture-bad", "app"):
    p = os.path.join(build, f"res-{n}.json")
    if os.path.exists(p):
        res[n] = json.load(open(p))
cgroups = {}
for n in ("fixture-good", "fixture-bad", "app"):
    p = os.path.join(build, f"cgroup-{n}.txt")
    if os.path.exists(p):
        cgroups[n] = [x for x in open(p).read().splitlines() if x.strip()]
g, b, a = res.get("fixture-good", {}), res.get("fixture-bad", {}), res.get("app")
selftest = {
    "good_ran": bool(g.get("ok")),
    "good_installable": g.get("installability_error_count") == 0,
    "good_sw_registered": bool(g.get("service_worker", {}).get("registered")),
    "good_offline_reload": bool(g.get("offline_reload", {}).get("ok")),
    "bad_ran": bool(b.get("ok")),
    "bad_detected": (b.get("installability_error_count") or 0) > 0,
}
selftest["pass"] = all(selftest.values())
for_fb09 = []
if a:
    if a.get("installability_error_count"):
        for_fb09.append({"what": "installabilityErrors", "items": a.get("installabilityErrors")})
    if not a.get("service_worker", {}).get("registered"):
        for_fb09.append({"what": "service worker not registered", "detail": a.get("service_worker")})
    if a.get("offline_reload") and not a["offline_reload"].get("ok"):
        for_fb09.append({"what": "reload after server stop failed", "detail": a.get("offline_reload")})
    if a.get("page_errors"):
        for_fb09.append({"what": "page errors", "items": a.get("page_errors")})
    if not a.get("ok"):
        for_fb09.append({"what": "check did not finish", "detail": a.get("error")})
summary = {
    "schema": "dzi-pwa-check/1",
    "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "host": os.uname().nodename,
    "browser_path": browser,
    "browser": (g or b or a or {}).get("browser"),
    "app_dist": {
        "present": app_present,
        "note": "pwa-check/dist/ 에 app/dist 사본을 넣고 다시 돌린다(FB09·FB14)" if not app_present else "pwa-check/dist/ 검사함",
    },
    "app": None if not a else {
        "installability_error_count": a.get("installability_error_count"),
        "installabilityErrors": a.get("installabilityErrors"),
        "service_worker_registered": a.get("service_worker", {}).get("registered"),
        "offline_reload_ok": a.get("offline_reload", {}).get("ok"),
        "manifest": a.get("manifest"),
    },
    "selftest": selftest,
    "browser_cgroups": cgroups,
    "browser_cgroups_note": "same = remote-job 작업 scope 안(상한 적용), capped = snap 이 옮긴 scope 에 같은 상한을 걸었음, cap_failed·other = 상한 밖",
    "for_fb09": for_fb09,
    "targets": res,
}
with open(out, "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=1)
print(f"[pwa] selftest pass={selftest['pass']} {selftest}")
if a:
    print(f"[pwa] app installabilityErrors={summary['app']['installability_error_count']} sw={summary['app']['service_worker_registered']} offline={summary['app']['offline_reload_ok']}")
else:
    print("[pwa] app dist 없음: 자체 시험만 함")
ok = selftest["pass"] and (not app_present or (a is not None and a.get("ok")))
sys.exit(0 if ok else 1)
