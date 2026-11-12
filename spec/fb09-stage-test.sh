#!/bin/bash
# FB09 미리 만든 코드(spec/fb09-src/app)를 app/ 이 생기기 전에 따로 시험한다(Claude 작성 11-12).
# 사용: bash spec/fb09-stage-test.sh <작업 폴더(스크래치패드 아래)>
#   <작업 폴더>/app      package.json(앱과 같은 버전 고정: vite 8.3.7, typescript 7.0.2, vitest 5.1.0) + 복사한 src·test
#   <작업 폴더>/spike/l0/probe.mjs  측정 도구 사본(지시문 글자 비교 시험용, 저장소와 같은 상대 경로)
# 처음 한 번 npm install(heavy.sh 안), 그 뒤로는 복사만 하고 tsc --noEmit 와 vitest run 을 돌린다.
# app/ 에 합친 뒤에는 이 스크립트가 아니라 app 의 npm test·npm run build 를 쓴다.
set -u
REPO=$(cd "$(dirname "$0")/.." && pwd)
W="${1:?작업 폴더를 주세요}"
HEAVY=/Users/g1mn/aidd-log/tools/workers/heavy.sh
mkdir -p "$W/app" "$W/spike/l0"
cp "$REPO/spike/l0/probe.mjs" "$W/spike/l0/probe.mjs"
if [ ! -f "$W/app/package.json" ]; then
  printf '%s\n' '{' '  "name": "fb09-stage",' '  "private": true,' '  "type": "module",' \
    '  "scripts": { "typecheck": "tsc --noEmit", "test": "vitest run" }' '}' > "$W/app/package.json"
  printf '%s\n' '{' '  "compilerOptions": {' '    "target": "ES2022", "module": "ESNext", "moduleResolution": "bundler",' \
    '    "lib": ["ES2022", "DOM", "DOM.Iterable"], "strict": true, "noEmit": true, "resolveJsonModule": true,' \
    '    "skipLibCheck": true, "isolatedModules": true, "types": []' '  },' '  "include": ["src", "test"]' '}' > "$W/app/tsconfig.json"
fi
if [ ! -d "$W/app/node_modules/vitest" ]; then
  "$HEAVY" npm --prefix "$W/app" install --no-audit --no-fund --save-exact -D vite@8.3.7 typescript@7.0.2 vitest@5.1.0 || exit 1
fi
[ -d "$W/app/src" ] && rm -r "$W/app/src"
[ -d "$W/app/test" ] && rm -r "$W/app/test"
[ -d "$W/app/public" ] && rm -r "$W/app/public"
cp -R "$REPO/spec/fb09-src/app/src" "$W/app/src"
cp -R "$REPO/spec/fb09-src/app/test" "$W/app/test"
cp -R "$REPO/spec/fb09-src/app/public" "$W/app/public"
echo "== tsc --noEmit"
"$HEAVY" npm --prefix "$W/app" run --silent typecheck; TC=$?
echo "tsc 종료 $TC"
echo "== vitest run"
"$HEAVY" npm --prefix "$W/app" test; VT=$?
echo "vitest 종료 $VT"
[ $TC -eq 0 ] && [ $VT -eq 0 ]
