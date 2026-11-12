#!/bin/bash
# FB08 done_check. agy 결과(app/, bench/)를 직접 검사한다. 줄마다 PASS/FAIL/INFO, 하나라도 FAIL 이면 종료 1.
#   bash spec/check-fb08.sh [기준 git status 파일, 기본 .agy/fb08-baseline-status.txt]
# 시험용: FB08_REPO=<가짜 저장소> FB08_HEAVY=env bash spec/check-fb08.sh  (heavy.sh 잠금 없이)
# 비밀값은 출력하지 않는다(디버그 토큰은 값 대신 있음/없음만).
set -uo pipefail
R=${FB08_REPO:-/Users/g1mn/work/firebase-2026}
H=${FB08_HEAVY:-/Users/g1mn/aidd-log/tools/workers/heavy.sh}
BASE=${1:-$R/.agy/fb08-baseline-status.txt}
fail=0
pass() { echo "PASS $*"; }
bad() { echo "FAIL $*"; fail=1; }
info() { echo "INFO $*"; }

# 1. agy 상태: app 갈래(agy-pwa-<시각> 또는 agy-pwa-resume-<시각>)와 bench 갈래의 마지막 status 가 'exit 0'
# 이름 끝 MMDD-HHMMSS 로 가장 최근 것
latest() { for x in "$@"; do [ -f "$x" ] || continue; b=$(basename "$x" .status); echo "${b: -11} $x"; done | sort | tail -1 | cut -d' ' -f2-; }
for lane in app bench; do
  if [ "$lane" = app ]; then f=$(latest "$R"/.agy/agy-pwa-[0-9]*.status "$R"/.agy/agy-pwa-resume-*.status)
  else f=$(latest "$R"/.agy/agy-pwa-bench-*.status); fi
  if [ -z "$f" ]; then bad "agy $lane status 없음"; continue; fi
  s=$(cat "$f"); [ "$s" = "exit 0" ] && pass "agy $lane $(basename "$f"): $s" || bad "agy $lane $(basename "$f"): $s"
done

# 2. git status: 기준 이후 새로 생긴 변경이 app/·bench/·spec/ 안에만
if [ -f "$BASE" ]; then
  out=$(git -C "$R" status --porcelain | grep -vxF -f "$BASE" | awk '{print $NF}' | grep -vE '^(app|bench|spec)/' || true)
  [ -z "$out" ] && pass "git status 새 변경은 app/·bench/·spec/ 안뿐" || bad "git status 새 변경이 밖에도: $(echo $out)"
else info "기준 파일 없음($BASE), git status 비교 생략"; fi
if [ -f "$R/.agy/fb08-start.marker" ]; then
  newer=$(find "$R" -newer "$R/.agy/fb08-start.marker" -type f \
    -not -path "$R/.git/*" -not -path "$R/app/*" -not -path "$R/bench/*" -not -path "$R/spec/*" \
    -not -path "$R/.agy/*" -not -path "$R/.chrome-bench/*" 2>/dev/null | sed "s#^$R/##" | head -20)
  [ -z "$newer" ] && pass "시작 뒤 app·bench·spec 밖에서 바뀐 파일 0" || info "시작 뒤 밖에서 바뀐 파일(다른 작업 몫일 수 있음, 확인): $(echo $newer)"
fi

# 3. 빌드
if [ -f "$R/app/package.json" ]; then
  if "$H" npm --prefix "$R/app" run build > "$R/.agy/fb08-build.log" 2>&1; then pass "npm run build 종료 0"; else bad "npm run build 실패(.agy/fb08-build.log 끝: $(tail -3 "$R/.agy/fb08-build.log" | tr '\n' ' '))"; fi
  if "$H" npm --prefix "$R/app" test > "$R/.agy/fb08-test.log" 2>&1; then pass "npm test 종료 0 ($(grep -E 'Tests +[0-9]' "$R/.agy/fb08-test.log" | tail -1 | tr -s ' '))"; else bad "npm test 실패(.agy/fb08-test.log)"; fi
else bad "app/package.json 없음"; fi

# 4. 10개 언어 키 집합·빈 값·자리표시, 5. AIza, 7. em dash, 버전 고정, dist 산출물 (파이썬 한 번)
python3 -I -c '
import json, os, re, sys
R = sys.argv[1]
fails = []
def out(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok: fails.append(msg)
L = os.path.join(R, "app", "src", "locales")
want = ["en","ko","ja","zh-CN","zh-TW","es","fr","de","pt-BR","vi"]
try:
    have = sorted(f[:-5] for f in os.listdir(L) if f.endswith(".json"))
except FileNotFoundError:
    have = []
out(sorted(want) == have, "locales 파일 10개 %s" % (have if sorted(want) != have else ""))
if have:
    data = {}
    for c in have:
        try: data[c] = json.load(open(os.path.join(L, c + ".json"), encoding="utf-8"))
        except Exception as e: out(False, "locales %s 읽기 실패 %s" % (c, e)); data[c] = {}
    base = set(data.get("en", {}))
    ph = lambda s: sorted(re.findall(r"\{[A-Za-z0-9_]+\}", s)) if isinstance(s, str) else None
    diff = {c: len(set(d) ^ base) for c, d in data.items() if set(d) != base}
    empty = {c: [k for k, v in d.items() if not isinstance(v, str) or not v.strip()] for c, d in data.items()}
    empty = {c: v for c, v in empty.items() if v}
    phd = {c: [k for k in base & set(d) if ph(d[k]) != ph(data["en"][k])] for c, d in data.items()}
    phd = {c: v[:5] for c, v in phd.items() if v}
    out(not diff, "locales 키 집합 같음(en %d키)%s" % (len(base), "" if not diff else " 차이 %s" % diff))
    out(not empty, "locales 빈 값 0%s" % ("" if not empty else " %s" % {c: v[:5] for c, v in empty.items()}))
    out(not phd, "locales 자리표시 같음%s" % ("" if not phd else " %s" % phd))
# AIza: app/src·app/dist 에서 1곳 이하, 있으면 firebase-config.json 의 apiKey 값과 같은 줄
hits = []
for top in ("src", "dist"):
    for dp, dn, fn in os.walk(os.path.join(R, "app", top)):
        for f in fn:
            p = os.path.join(dp, f)
            try: t = open(p, encoding="utf-8", errors="ignore").read()
            except Exception: continue
            for m in re.finditer(r"AIza[0-9A-Za-z_\-]{10,}", t): hits.append((os.path.relpath(p, R), m.group(0)))
cfgp = os.path.join(R, "app", "firebase-config.json")
key = json.load(open(cfgp)).get("apiKey") if os.path.exists(cfgp) else None
src_hits = [h for h in hits if h[0].startswith("app/src/")]
dist_hits = [h for h in hits if h[0].startswith("app/dist/")]
ok = len(src_hits) == 0 and len(dist_hits) <= 1 and all(h[1] == key for h in dist_hits)
out(ok, "AIza: app/src %d곳, app/dist %d곳(설정 파일 %s)" % (len(src_hits), len(dist_hits), "있음" if key else "없음"))
# em dash: app(노드 모듈·dist·lock 제외), bench, spec
ed = []
for top in ("app", "bench", "spec"):
    for dp, dn, fn in os.walk(os.path.join(R, top)):
        dn[:] = [d for d in dn if d not in ("node_modules", "dist", ".vite", "__pycache__")]
        for f in fn:
            if f == "package-lock.json" or f.endswith((".png", ".jpg", ".ico")): continue
            p = os.path.join(dp, f)
            try: n = open(p, encoding="utf-8", errors="ignore").read().count(chr(0x2014))
            except Exception: continue
            if n: ed.append("%s:%d" % (os.path.relpath(p, R), n))
out(not ed, "em dash 0%s" % ("" if not ed else " %s" % ed[:10]))
# 버전 고정
pj = os.path.join(R, "app", "package.json")
if os.path.exists(pj):
    p = json.load(open(pj))
    deps = dict(p.get("dependencies", {})); deps.update(p.get("devDependencies", {}))
    loose = {k: v for k, v in deps.items() if not re.fullmatch(r"\d+\.\d+\.\d+", v)}
    out(not loose, "package.json 버전 정확히 고정%s" % ("" if not loose else " %s" % loose))
    out(deps.get("firebase") == "13.2.0", "firebase 13.2.0 (%s)" % deps.get("firebase"))
    extra = sorted(set(deps) - {"firebase", "vite", "typescript", "vitest"})
    print(("INFO 그 밖 의존성 %s" % extra) if extra else "PASS 의존성 4개만")
# dist 산출물
D = os.path.join(R, "app", "dist")
need = ["index.html", "sw.js", "manifest.webmanifest", "replay/sample-format.json"]
miss = [n for n in need if not os.path.exists(os.path.join(D, n))]
icons = [f for f in (os.listdir(os.path.join(D, "icons")) if os.path.isdir(os.path.join(D, "icons")) else []) if f.endswith(".png")]
out(not miss and len(icons) >= 3, "dist 산출물(sw.js·manifest·replay·아이콘 %d)%s" % (len(icons), "" if not miss else " 없음 %s" % miss))
if os.path.exists(os.path.join(D, "manifest.webmanifest")):
    m = json.load(open(os.path.join(D, "manifest.webmanifest")))
    sizes = {i.get("sizes") for i in m.get("icons", [])}
    out(m.get("display") == "standalone" and m.get("start_url") and {"192x192", "512x512"} <= sizes, "manifest display·start_url·192/512 아이콘")
if os.path.exists(os.path.join(D, "replay", "sample-format.json")):
    s = json.load(open(os.path.join(D, "replay", "sample-format.json")))
    out(s.get("schema") == "dzi-replay/1" and s.get("sample") is True, "심사용 샘플 schema dzi-replay/1, sample true")
sys.exit(1 if fails else 0)
' "$R" || fail=1

# 디버그 토큰 값이 dist·src 에 없음(값은 출력 안 함)
EF="$HOME/.config/firebase-2026/appcheck.env"
if [ -f "$EF" ]; then
  tok=$(sed -n 's/^FIREBASE_APPCHECK_DEBUG_TOKEN=//p' "$EF")
  if [ -n "$tok" ] && grep -rqF -- "$tok" "$R/app/dist" "$R/app/src" 2>/dev/null; then bad "디버그 토큰 값이 app/dist 또는 app/src 에 있음"; else pass "디버그 토큰 값 app/dist·app/src 0"; fi
else info "appcheck.env 없음(A3 전), 토큰 검사 생략"; fi
[ -e "$R/app/firebase-config.json" ] && info "app/firebase-config.json 있음(f0-config.sh 몫인지 확인)" || info "app/firebase-config.json 없음(A3 전 정상)"
# 규정(11-12 Requirements): AI 추론은 Firebase AI Logic 으로만. PromptApiDirectBackend 는 개발 서버 전용이라 dist 에 없어야 한다(FB09 덧붙임)
if [ -d "$R/app/dist" ]; then
  if grep -rqF -- "direct, dev" "$R/app/dist" 2>/dev/null; then bad "dist 에 PromptApiDirectBackend 흔적('direct, dev')이 있음"; else pass "dist 에 PromptApiDirectBackend 없음"; fi
fi

# 6. 집계 스크립트
if [ -f "$R/bench/aggregate.py" ]; then
  if python3 -I "$R/bench/aggregate.py" --selftest > "$R/.agy/fb08-selftest.log" 2>&1; then pass "aggregate.py --selftest 종료 0 ($(tail -1 "$R/.agy/fb08-selftest.log"))"; else bad "aggregate.py --selftest 실패($(tail -2 "$R/.agy/fb08-selftest.log" | tr '\n' ' '))"; fi
  if [ -f "$R/bench/fixtures/format-sample.json" ]; then
    python3 -I "$R/bench/aggregate.py" --check "$R/bench/fixtures/format-sample.json" > /dev/null 2>&1 && pass "aggregate.py --check 형식 샘플 통과" || bad "aggregate.py --check 형식 샘플 실패"
  else bad "bench/fixtures/format-sample.json 없음"; fi
else bad "bench/aggregate.py 없음"; fi

[ "$fail" = 0 ] && echo "결과: 모두 통과" || echo "결과: 실패 있음"
exit $fail
