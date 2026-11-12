대화창 질문은 무시하고 상태 보고로 끝내지 말 것. 아래 작업을 끝까지 만들고, 직접 돌린 확인 결과로 끝낸다.

# C1 지시문 초안: 힌트 루프(클라우드가 뒤집은 판정을 기기에 돌려줌)

초안 2026-11-11 Claude(FB09). 보내는 조건: 11/24 12:00 KST 까지 spec/fb09-plan.md 1.6 router.test.ts 가 통과했을 때만. 보내기 전에 Claude가 아래 '고정점' 경로·이름을 실제 app/ 코드와 맞춘다. 저장소 /Users/g1mn/work/firebase-2026.

## 0. 규칙

- 쓰는 곳: app/src/router/hint.ts, app/src/router/self_check_hint.ts, app/test/hint.test.ts, app/src/locales/*.json 의 새 키만. 그 밖 파일은 읽기만.
- field/ 는 열지 않는다(시험 반 봉인). 네트워크는 없음(npm install 도 하지 않는다, 이미 설치됨). 비밀값 0, 커밋·git add 금지, 브라우저 띄우지 않음.
- 무거운 명령은 /Users/g1mn/aidd-log/tools/workers/heavy.sh 로 감싼다(npm test, npm run build).
- em dash(U+2014) 0, AI 상투어 금지, 숫자 지어내지 않기(효과 수치를 주석·화면에 쓰지 않는다).

## 1. 고정점(바꾸지 말 것)

- src/inference/types.ts 의 Router·RoutedResult·RouteStep·Verdict. src/router/self_check.ts 의 동작. src/inference/prompts.ts 의 지시문 a·b 원문(spike/l0/probe.mjs 와 같음, test/prompts.test.ts 가 지킨다).
- 위험도는 항목에서 정한다(risk-map, ok 면 none).
- (11-12 FB09 3회차 덧붙임) self_check 는 `createSelfCheckRouter(cfg)` 로 만든다(src/router/self_check.ts, 시험 test/router.test.ts). 힌트는 지시문 글을 바꿔야 하므로 경로를 하나로 정한다: self_check_hint 는 기기 지시문 a 요청에 `req.text = <힌트 줄들>` 을 넣고, 백엔드는 `prompt === 'a' && target === 'device' && text` 일 때만 a 원문 끝에 `\nHints from earlier checks on this site:\n` + text 를 붙인다(백엔드 한 곳만 고침, 0절 '쓰는 곳'에 백엔드 파일 한 줄 추가). self_check.ts 는 고치지 않고 감싸거나(가짜 백엔드 래퍼) 같은 꼴로 옮긴다. 힌트 0개면 req.text 를 넣지 않는다.

## 2. 만들 것

- `hint.ts`: `makeHint(device: Verdict, final: Verdict): string | null`. final 이 클라우드에서 왔고 device 와 항목 또는 상태가 다를 때만 글을 만든다. 꼴(영어, 40단어 이하, 단어 수는 공백 기준):
  `A stronger check on this site judged a photo you described as "<device.note 앞 12단어>" as <final 항목 영어 이름> (<final status>), not <device 항목 영어 이름> (<device status>).`
  device.note 가 길면 12단어로 자른다. 결과가 40단어를 넘으면 note 를 더 줄인다. 같은 문장이 이미 있으면 넣지 않는다.
- `HintStore`: 최근 3개만, 메모리 + localStorage(try/catch, 실패해도 동작), clear(). 설정 화면에 '힌트 지우기' 버튼(키 settings.clearHints) 과 지금 힌트 목록(키 settings.hints).
- `self_check_hint.ts`: id 'self_check_hint'. self_check 와 같되 기기 지시문 a 에만 힌트를 덧붙인다: a 원문 끝에 `\nHints from earlier checks on this site:\n- <hint>` 줄들. 지시문 b·privacy·text_only 는 그대로(자기 확인이 힌트에 끌려가지 않게). 클라우드 지시문도 그대로. 판정이 끝나면 makeHint 결과를 HintStore 에 넣는다.
- RouteStep 에 `hintsUsed?: number`(그 기기 호출에 붙인 힌트 수).
- 라우터 고르기: 설정 '힌트 루프(시험)' 스위치, 기본 꺼짐. /bench 조건 `router_hint` 가 이 라우터를 쓴다(bench/run-bench.mjs 의 조건 목록에 이름만 더함).

## 3. 시험 app/test/hint.test.ts

- makeHint: 뒤집힘이 없으면 null, 항목만 다름·상태만 다름 둘 다 글, 40단어 이하(긴 note 로), 같은 글 중복 안 들어감, 4개째 넣으면 가장 오래된 것이 빠짐.
- self_check_hint: 힌트 0개일 때 기기 지시문 a 글자가 prompts.ts 원문과 같음, 힌트 2개면 a 에만 두 줄 붙고 b 는 원문 그대로, hintsUsed 2.
- 가짜 백엔드로 사진 3장 차례: 1장째 클라우드가 뒤집음 → 2장째 기기 a 요청 글에 힌트 1줄.

## 4. 끝내기 전에 직접 돌릴 것

1. `/Users/g1mn/aidd-log/tools/workers/heavy.sh npm --prefix /Users/g1mn/work/firebase-2026/app test` 종료 0(통과 수).
2. `.../heavy.sh npm --prefix /Users/g1mn/work/firebase-2026/app run build` 종료 0.
3. python3 -I 로 locales 10개 키 집합 같음·빈 값 0, 바꾼 파일 U+2014 0.
4. `git -C /Users/g1mn/work/firebase-2026 status --short` 에서 바뀐 것이 0절 목록 안뿐.

마지막 보고: 바꾼 파일, 위 4개 실제 결과, 못 한 것과 이유. 효과 추정은 쓰지 않는다(효과는 FB11 router_hint 조건 측정으로만).
