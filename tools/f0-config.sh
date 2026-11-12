#!/bin/bash
# FB05 (3) F0 설정 파일. 메인이 A3(Firebase 프로젝트 Spark·AI Logic Gemini Developer API·웹 앱·App Check·firebase login)을
# 끝낸 뒤에만 돌린다. 배포(deploy)는 하지 않는다(A5 승인 뒤).
#
#   bash tools/f0-config.sh --project <프로젝트 ID> [--app <웹 앱 ID>]     파일 쓰기
#   bash tools/f0-config.sh --check --project <프로젝트 ID>                  done_check(프로젝트·웹 앱 1개·토큰 유출 0)
#   bash tools/f0-config.sh --project demo --sdk-json <파일> --out-dir <폴더> 네트워크 없이 시험(firebase-tools 안 부름)
#
# 쓰는 것: .firebaserc, firebase.json(hosting app/dist, SPA rewrite), app/firebase-config.json(apps:sdkconfig의
# 공개 firebaseConfig 키 7개만), ~/.config/firebase-2026/appcheck.env(권한 600, 변수 FIREBASE_APPCHECK_DEBUG_TOKEN).
# 토큰 값은 화면과 저장소에 남기지 않는다. 메인이 파일에서 값을 읽어 Firebase 콘솔 App Check > 앱 > 디버그 토큰 관리에 등록한다.
# 있는 파일은 덮어쓰지 않는다(--force로만).
set -euo pipefail
FT_VER=15.35.0   # 11-10 npm 최신(2026-11-04 배포). 바꿀 때는 이 줄만
D="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$D"; PROJECT=""; APP=""; CHECK=0; FORCE=0; SDK_JSON=""
ENV_DIR="$HOME/.config/firebase-2026"; ENV_FILE="$ENV_DIR/appcheck.env"
while [ $# -gt 0 ]; do
  case "$1" in
    --project) PROJECT="$2"; shift 2;;
    --app) APP="$2"; shift 2;;
    --check) CHECK=1; shift;;
    --force) FORCE=1; shift;;
    --sdk-json) SDK_JSON="$2"; shift 2;;
    --out-dir) OUT="$2"; ENV_DIR="$2/.config-test"; ENV_FILE="$ENV_DIR/appcheck.env"; shift 2;;
    *) echo "모르는 인자: $1" >&2; exit 2;;
  esac
done
[ -n "$PROJECT" ] || { echo "--project 필요" >&2; exit 2; }
ft() { npx -y "firebase-tools@$FT_VER" "$@"; }

if [ "$CHECK" = 1 ]; then
  fail=0
  ft projects:list --json > "${TMPDIR:-/tmp}/f0-projects.json"
  ft apps:list WEB --project "$PROJECT" --json > "${TMPDIR:-/tmp}/f0-apps.json"
  python3 -I -c '
import json,sys
p=json.load(open(sys.argv[1])); a=json.load(open(sys.argv[2])); pid=sys.argv[3]
ids=[x.get("projectId") for x in p.get("result",[])]
apps=a.get("result",[])
print("project %s: %s" % (pid, "있음" if pid in ids else "없음"))
print("web apps: %d %s" % (len(apps), [x.get("displayName") for x in apps]))
sys.exit(0 if pid in ids and len(apps)==1 else 1)' "${TMPDIR:-/tmp}/f0-projects.json" "${TMPDIR:-/tmp}/f0-apps.json" "$PROJECT" || fail=1
  rm -f "${TMPDIR:-/tmp}/f0-projects.json" "${TMPDIR:-/tmp}/f0-apps.json"
  if git -C "$D" ls-files | grep -q 'appcheck\.env'; then echo "git ls-files에 appcheck.env 있음" >&2; fail=1; else echo "git ls-files appcheck.env: 0"; fi
  if [ -f "$ENV_FILE" ]; then
    perm=$(stat -f %Lp "$ENV_FILE"); echo "appcheck.env 권한 $perm"; [ "$perm" = 600 ] || fail=1
    tok=$(sed -n 's/^FIREBASE_APPCHECK_DEBUG_TOKEN=//p' "$ENV_FILE")
    n=$(grep -rlF --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.chrome-bench -- "$tok" "$D" 2>/dev/null | wc -l | tr -d ' ')
    echo "저장소 안 디버그 토큰 값: ${n}개 파일"; [ "$n" = 0 ] || fail=1
  else echo "appcheck.env 없음" >&2; fail=1; fi
  for f in .firebaserc firebase.json app/firebase-config.json; do
    python3 -I -m json.tool "$D/$f" >/dev/null && echo "$f json ok" || { echo "$f 없음/깨짐" >&2; fail=1; }
  done
  exit $fail
fi

w() { # w <path> : stdin -> file, 있는 파일은 --force 없이 안 덮음
  if [ -e "$1" ] && [ "$FORCE" = 0 ]; then echo "있음, 건너뜀: $1"; cat >/dev/null; return; fi
  mkdir -p "$(dirname "$1")"; cat > "$1"; echo "씀: $1"
}

printf '{\n  "projects": {\n    "default": "%s"\n  }\n}\n' "$PROJECT" | w "$OUT/.firebaserc"
printf '%s\n' '{
  "hosting": {
    "public": "app/dist",
    "ignore": ["firebase.json", "**/.*", "**/node_modules/**"],
    "rewrites": [{ "source": "**", "destination": "/index.html" }],
    "headers": [{ "source": "/sw.js", "headers": [{ "key": "Cache-Control", "value": "no-cache" }] }]
  }
}' | w "$OUT/firebase.json"

if [ -z "$SDK_JSON" ]; then
  if [ -z "$APP" ]; then
    APP=$(ft apps:list WEB --project "$PROJECT" --json | python3 -I -c '
import json,sys
a=json.load(sys.stdin).get("result",[])
if len(a)!=1: sys.exit("웹 앱이 %d개다. --app으로 고른다" % len(a))
print(a[0]["appId"])')
  fi
  SDK_JSON="${TMPDIR:-/tmp}/f0-sdk-$$.json"
  ft apps:sdkconfig WEB "$APP" --project "$PROJECT" --json > "$SDK_JSON"
  CLEAN_SDK=1
fi
python3 -I -c '
import json,re,sys
KEYS=["apiKey","authDomain","projectId","storageBucket","messagingSenderId","appId","measurementId"]
d=json.load(open(sys.argv[1]))
r=d.get("result",d)
cfg=r.get("sdkConfig")
if not cfg and "fileContents" in r:
    m=re.search(r"\{[\s\S]*\}", r["fileContents"]); cfg=json.loads(m.group(0))
if not cfg: sys.exit("sdkConfig를 못 찾음")
out={k:cfg[k] for k in KEYS if k in cfg}
if out.get("projectId")!=sys.argv[2]: sys.exit("projectId 불일치: %r" % out.get("projectId"))
print(json.dumps(out,indent=2))' "$SDK_JSON" "$PROJECT" | w "$OUT/app/firebase-config.json"
[ "${CLEAN_SDK:-0}" = 1 ] && rm -f "$SDK_JSON"

mkdir -p "$ENV_DIR"; chmod 700 "$ENV_DIR"
if [ -f "$ENV_FILE" ] && [ "$FORCE" = 0 ]; then echo "있음, 건너뜀: $ENV_FILE"
else
  umask 077; printf 'FIREBASE_APPCHECK_DEBUG_TOKEN=%s\n' "$(uuidgen | tr 'A-Z' 'a-z')" > "$ENV_FILE"; chmod 600 "$ENV_FILE"
  echo "씀: $ENV_FILE (권한 600, 값은 출력 안 함). 콘솔 App Check > 디버그 토큰 관리에 이 값을 등록한다"
fi
echo "firebase-tools $FT_VER. 다음: 메인이 디버그 토큰 등록 → bash tools/f0-config.sh --check --project $PROJECT"
