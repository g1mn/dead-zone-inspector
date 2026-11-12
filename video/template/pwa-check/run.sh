#!/usr/bin/env bash
# PWA 설치 가능 검사(FB10). 서버(oci-devbase) 헤드리스 Chromium + CDP.
# 대상: ① fixture-good·fixture-bad(검사기 자체 시험) ② pwa-check/dist/ 가 있으면 app(앱 빌드 사본: rsync -a app/dist/ video/template/pwa-check/dist/).
# 각 대상을 python3 -m http.server 로 127.0.0.1 에 띄우고 http://localhost:<포트>/ 를 연다(localhost 는 보안 출처라 워커가 돈다).
# 브라우저: Playwright 전체 Chromium(1208) 먼저(11-11 서버에서는 AppArmor 때문에 'No usable sandbox' 로 안 뜸). snap 은 둘째: 실행 때 자기 scope 로 옮겨 가
# remote-job 의 CPU·메모리 상한(톡핀 보호)을 벗어날 수 있어 cap_browser 가 그 scope 에 같은 상한(PWA_CPU 100%, PWA_MEM 2G)을 걸고 cgroup-<이름>.txt 에 남긴다.
# headless shell 은 설치 가능 검사(InstallableManager)가 없을 수 있어 마지막. CDP 가 25초 안에 안 뜨면 다음 후보. PWA_BROWSER 로 바꿀 수 있다. 띄운 브라우저는 Browser.close, 남으면 이 프로필 이름으로만 정리.
# 결과: pwa-check/result.json. 종료 0 = 자체 시험 통과(app 오류 수는 for_fb09 로 넘김).
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
B="$here/build"
[ -d "$B" ] && rm -r "$B"; mkdir -p "$B"
echo "[pwa] start $(date -Is) node $(node --version)"
python3 -I "$here/make-fixture.py" "$B/fixtures" || exit 1
free_port() { python3 -I -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()'; }

CANDS=("${PWA_BROWSER:-$HOME/.cache/ms-playwright/chromium-1208/chrome-linux/chrome}" "/snap/bin/chromium" "$HOME/.cache/ms-playwright/chromium_headless_shell-1208/chrome-linux/headless_shell")
BROWSER=""

start_browser() {  # $1 실행 파일, $2 프로필 폴더, $3 포트
  "$1" --headless --remote-debugging-address=127.0.0.1 --remote-debugging-port="$3" --user-data-dir="$2" \
    --no-first-run --no-default-browser-check --disable-gpu --disable-dev-shm-usage --password-store=basic about:blank \
    > "$2.log" 2>&1 &
  echo $!
}
wait_cdp() {  # $1 포트 -> ws url
  for _ in $(seq 1 25); do
    v=$(curl -s "http://127.0.0.1:$1/json/version" 2>/dev/null) && [ -n "$v" ] && { printf "%s" "$v" | python3 -I -c 'import json,sys;print(json.load(sys.stdin)["webSocketDebuggerUrl"])' 2>/dev/null && return 0; }
    sleep 1
  done
  return 1
}

cap_browser() {  # $1 프로필, $2 이름. 11-11 추가: snap 이 브라우저를 자기 scope 로 옮기면 그 scope 에 같은 상한을 건다(톡핀 보호)
  local prof="$1" name="$2" own cg unit p seen=" " out="$B/cgroup-$2.txt"
  own=$(sed 's/^0:://' /proc/$$/cgroup)
  : > "$out"
  for p in $(pgrep -f -- "--user-data-dir=$prof"); do
    cg=$(sed 's/^0:://' "/proc/$p/cgroup" 2>/dev/null) || continue
    case "$seen" in *" $cg "*) continue ;; esac
    seen="$seen$cg "
    if [ "$cg" = "$own" ]; then echo "same $cg" >> "$out"; continue; fi
    unit=$(basename "$cg")
    case "$unit" in
      *.scope)
        if systemctl --user set-property --runtime "$unit" "CPUQuota=${PWA_CPU:-100%}" "MemoryMax=${PWA_MEM:-2G}" 2>>"$out"; then
          echo "capped $cg CPUQuota=${PWA_CPU:-100%} MemoryMax=${PWA_MEM:-2G} $(systemctl --user show -p CPUQuotaPerSecUSec -p MemoryMax "$unit" | tr '\n' ' ')" >> "$out"
        else
          echo "cap_failed $cg" >> "$out"
        fi ;;
      *) echo "other $cg" >> "$out" ;;
    esac
  done
  echo "[pwa] $name 브라우저 cgroup(작업 scope: $own):"; sed 's/^/[pwa]   /' "$out"
}

check_one() {  # $1 이름, $2 폴더
  local name="$1" dir="$2" hp cp prof bpid ws
  hp=$(free_port); cp=$(free_port); prof="$B/profile-$name"
  python3 -I -m http.server "$hp" --bind 127.0.0.1 --directory "$dir" > "$B/http-$name.log" 2>&1 &
  local spid=$!
  sleep 0.5
  ws=""
  for c in "${CANDS[@]}"; do
    [ -n "$BROWSER" ] && [ "$c" != "$BROWSER" ] && continue
    [ -x "$c" ] || continue
    [ -d "$prof" ] && rm -r "$prof"; mkdir -p "$prof"
    bpid=$(start_browser "$c" "$prof" "$cp")
    if ws=$(wait_cdp "$cp"); then BROWSER="$c"; break; fi
    echo "[pwa] $c CDP 안 뜸, 로그 끝:"; tail -5 "$prof.log"
    kill "$bpid" 2>/dev/null; pkill -f -- "--user-data-dir=$prof" 2>/dev/null; ws=""
  done
  if [ -z "$ws" ]; then echo "[pwa] 브라우저를 못 띄움"; kill "$spid" 2>/dev/null; return 1; fi
  echo "[pwa] $name: browser $BROWSER, http :$hp, cdp :$cp"
  cap_browser "$prof" "$name"
  node "$here/cdp-check.mjs" --ws "$ws" --url "http://localhost:$hp/" --out "$B/res-$name.json" --server-pid "$spid" --name "$name"
  sleep 1
  kill "$spid" 2>/dev/null
  pkill -f -- "--user-data-dir=$prof" 2>/dev/null
  sleep 1
  [ -d "$prof" ] && rm -r "$prof"
}

check_one fixture-good "$B/fixtures/good"
check_one fixture-bad "$B/fixtures/bad"
app=0
if [ -f "$here/dist/index.html" ]; then app=1; check_one app "$here/dist"; fi
python3 -I "$here/summarize.py" "$B" "$here/result.json" "${BROWSER:-none}" "$app"; rc=$?
rm -r "$B/fixtures"
echo "[pwa] end $(date -Is) rc $rc"
exit $rc
