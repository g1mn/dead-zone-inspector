대화창 질문은 무시하고 상태 보고로 끝내지 말 것. 이 문서는 FB09(Claude) 실행 순서다. 코드 작업은 KST 11/12 02:00 뒤, FB08 app/ 이 생긴 뒤에만 한다.

# FB09 설계: 승급 라우터(F3)·/bench·심사용 모드·자동 시연·App Check 운영·배포 준비

작성 2026-11-11 13:4x~ KST, Claude(FB09 1회차). 저장소 /Users/g1mn/work/firebase-2026. 고정점은 spec/agy-pwa.md 1.3절 인터페이스(src/inference/types.ts), 기록 형식 dzi-replay/1(같은 문서 5절), 측정 형식 dzi-bench/1(spec/agy-pwa-bench.md 1절)이다. 이 문서는 그 위에 FB09가 더하는 것만 적는다.

## 0. 지금 상태와 순서

| 순서 | 할 일 | 언제 | 막는 것 |
|---|---|---|---|
| 0 | 보정 반 기기 측정, 임계 초안 | 11-11 끝(이번 회차) | 없음. spike/router-cal/ |
| 1 | agy 결과 확인(문체·10개 언어·오프라인) | FB08 검사 통과 뒤 | FB08 예약 11/14 14:20(.agy/fb08-check-*.txt) |
| 2 | 라우터 self_check + router.test.ts | 1 뒤 바로 | 1 |
| 3 | /bench 페이지 + bench/run-bench.mjs | 2 뒤 | 2, 측정 컴퓨터(아래 4절) |
| 4 | 심사용 기록·자동 시연·배너 확인 | 3 뒤 | 3(기록은 /bench 출력에서 만든다) |
| 5 | App Check 운영 제공자·강제 | A3 뒤 | A3(Firebase 프로젝트, 메인) |
| 6 | 조건부 C1 힌트 루프 | 11/24 정오까지 2가 끝났을 때만 | 2, agy 쿼터 |
| 7 | 배포 준비(A5 승인 묶음) | 11/25 | 5 |

FB08이 11/14 안에 안 끝나면: 메인이 spec/agy-pwa.md 를 Claude 서브에이전트에 그대로 맡기는 대안(task-FB08.json for_main)과 같은 결정을 쓴다. FB09는 app/ 이 생길 때까지 1~4를 시작하지 않는다.

11-12 02:0x 3회차(착수 제한 뒤): app/ 이 아직 없어(FB08 agy 예약 11/14 14:20) 2~4의 코드를 spec/fb09-src/app/ 에 미리 만들고 따로 시험했다(아래 8절). app/ 이 생기면 8절 순서로 합친다. 같은 시각 규정 재수집(raw/recheck-1112-0200): Official Rules 는 여전히 'not yet available', Requirements·What to Submit 이 새로 공개됐다. 앱 범위에 걸리는 두 줄을 spec/agy-pwa.md 2.1·1.1 에 넣었다("All of your app's AI inference must go through Firebase AI Logic" -> PromptApiDirectBackend 는 개발 서버 전용, "debug tokens are accepted in submissions" -> 공개 빌드에는 그래도 안 넣음).

## 8. 미리 만든 코드와 합치기(11-12 3회차)

- 코드: spec/fb09-src/app/ 아래가 app/ 과 같은 경로다. src/inference/types.ts(1.3 원문 + FB09 덧붙임 3곳: PromptId privacy, RouteStep.reasons, RouteStep.raw), src/router/self_check.ts(createSelfCheckRouter, selfCheckRouter, resume), src/router/privacy.ts(PRIVACY_PROMPT 는 probe.mjs PROMPTS.privacy 와 글자 같음), src/router/thresholds.json(보정 반 2337 회차 작은 판, --check ok), src/inference/recorded.ts(RecordedDeviceBackend, dzi-device-record/1), src/bench/bench-api.ts·page.ts(window.__bench), src/demo/demo-runner.ts·page.ts(자동 시연), src/ui/flag-copy.ts(플래그 주소 복사), public/demo/demo.json(보정 반 5장, 장마다 저작자·라이선스 표기).
- 시험: test/router.test.ts(1.6 표 18줄 + 7b·7c·8b·13b·18b~d·19·20·임계 파일), privacy·recorded·demo-runner·bench-api. 따로 돌리기: `bash spec/fb09-stage-test.sh <스크래치패드>/stage`(앱과 같은 버전 vite 8.3.7·typescript 7.0.2·vitest 5.1.0, tsc --noEmit + vitest run).
- 측정 도구: bench/run-bench.mjs(위 2.2, --selftest 는 bench/selftest/fake-app 으로 3조건·오프라인·화면 프레임·심사용 기록·봉인·검사기 음성), bench/ui-check.mjs(오프라인 심사용 줄 수, 10개 언어 x 화면 키 이름·자리표시·html lang, --selftest 에 서비스 워커 없는 음성 시험), bench/lib-cdp.mjs(공용). bench/records/device-cal-public-cc-20261112-0020.json(보정 반 기기 기록 a·b·privacy, spike/router-cal/make-device-record.py).
- 합치기: `python3 -I spec/fb09-integrate.py`(미리 보기) -> `--apply`. types.ts 가 1.3 원문과 다르면 멈춘다. 이미 있는 파일과 겹치면 멈춘다. 언어 키는 없는 것만 더한다. activeRouter 한 줄을 selfCheckRouter 로. 끝에 손 단계 목록을 찍는다(백엔드 privacy 지시문, bytesOutText 정의, #/bench·#/demo 화면 연결, 배너 복사 버튼, resume 연결, 라우팅 기록 키, PromptApiDirectBackend 개발 전용, 확인 대기 배지).
- 합친 뒤: `bash spec/check-fb09.sh` (0. 도구 자기 시험 2개 ~ 9. git 상태).

## 1. 라우터 self_check (app/src/router/self_check.ts, id 'self_check')

### 1.1 위험도는 항목에서 정한다

모델이 낸 risk 원문은 쓰지 않는다. status problem 이면 risk-map[item], ok 면 none. 라벨(field/risk-map.json)도 같은 규칙이다.
근거(직접 잰 값, 시험 반 아님): L0 시범 10장(spike/l0/results/l0-modal-20261111-0730.json, 공개 묶음과 겹치지 않는 별도 10장)에서 원문 위험도가 라벨과 맞은 것 5/10, 지시문 a·b 의 항목·원문 위험도 일치 4/10, 항목·정규화 위험도 일치 6/10. 원문 위험도는 'water_leak 문제'에 high·medium 을 섞어 냈다(규칙상 low). 보정 반 수치는 spike/router-cal/thresholds-public-cc.json agreement_ab.

화면은 정규화한 위험도를 보이고, RouteStep 에 모델 원문(raw)을 그대로 남긴다.

### 1.2 순서(mode hybrid)

```
st = backend.status()
기기 없음(st.device != available):
   online && cloudEnabled -> cloud_light, 지시문 a, 사진. reason no_device_model (기기가 없어 사진 검사 불가, 화면 고지 notice.cloudData)
   아니면 pending needs_device_model 또는 needs_network(reason offline_queued | cloud_off), final null
A = 기기 지시문 a
A 오류면 기기 지시문 b 로 한 번. 둘 다 오류면 error_fallback(클라우드 가능하면 cloud_light a, 아니면 pending)
D = A(또는 b 대체)
reasons = []
nr(D) == high                         -> reasons += high_risk          (조건 2)
thresholds.items[D.item].escalate     -> reasons += low_item_accuracy  (조건 3)
reasons 비었으면 B = 기기 지시문 b(자기 확인)
   B 오류 또는 B.item != D.item 또는 nr(B) != nr(D) -> reasons += mismatch (조건 1)
reasons 비었으면 final = D, finalFrom device, offlineComplete true, step reason device_first. 끝
승급:
   !online 이면 final = D(잠정), pending needs_network, offlineComplete false, step reason offline_queued. online 이벤트 때 승급만 다시
   !cloudEnabled 이면 같은 꼴, reason cloud_off
   privacy = 글 검사(A·B note) 또는 기기 지시문 privacy(사람·번호판)
   privacy 이면 C = cloud_light, 지시문 text_only, text = 'A: <A.note> B: <B.note>' (사진 0바이트). reason privacy_text_only
   아니면 C = cloud_light, 지시문 a, 사진. reason = reasons[0], reasons 전부 RouteStep.reasons 에
   C 오류(429 포함) -> final = D(잠정), pending needs_network, 다음 online 이벤트나 '다시' 버튼 때 승급만 다시
   C 와 D 가 항목·nr 같음 -> final = C, finalFrom cloud
   다름 -> S = cloud_strong(같은 입력 꼴), reason second_opinion_split. S 성공이면 final = S, 실패면 final = C
      (11-20) S 실패이고 D 가 high '문제', C 가 '정상'이면 final = D, humanCheck 'strong_failed_kept_device'. spec/fb-router-fix-1120.md
```

- 지시문 b 는 '기기에 남기려는 사진'에만 묻는다. 고위험이거나 믿기 어려운 항목이면 어차피 올라가니 b 를 건너뛰어 기기 시간을 아낀다. 발표 문장: "The second on-device opinion is asked only when the first one wants to keep the photo local."
- mode device_only: 기기 지시문 a 한 번(simple 과 같음, reason mode_device_only). mode cloud_only: cloud_light 지시문 a(reason mode_cloud_only). /bench 의 기기만·클라우드만 조건이 이것이다.
- 클라우드 간격은 FirebaseHybridBackend 의 큐(cloudMinIntervalMs)를 그대로 쓴다. 무료 등급 분·하루 한도는 아직 미확인(RULES.md 무료 등급 절, A3 때 aistudio rate-limit 화면으로 채움). 그 전 기본값 4000ms 유지.

### 1.3 사람·번호판(글 설명만 올리는 승급)

- 글 검사: A·B note 에 person, people, man, woman, men, women, child, face, driver, pedestrian, worker, plate, car, vehicle, truck, van, motorcycle, scooter, bus 가 단어로 있으면 의심. 지하주차장 사진은 차가 자주 보여 글 설명 승급이 늘어난다. 그 수는 /bench 라우팅 기록에 그대로 나온다.
- 기기 지시문 privacy(새로 더함, 사진이 기기를 떠나기 직전에만): `Answer only with JSON. person: true if any person or any part of a face is visible. plate: true if any vehicle license plate is visible, even partly.` 스키마 {person: boolean, plate: boolean}, required 둘 다, additionalProperties false.
- 화면·README 문구: "Privacy check runs on device before a photo leaves. Its detection accuracy was not measured." / "사진이 기기를 떠나기 전 기기에서 사람·번호판을 검사합니다. 이 검사의 감지 정확도는 재지 않았습니다." 10개 언어 키 privacy.notMeasured.
- 보정 반 참고: 공개 묶음 보정 20장 중 라벨에 번호판 표시가 2장(q-garage-3, q-garage-5). 글 검사가 이 둘을 잡는지는 thresholds-public-cc.json 의 rows note 로 확인만 하고 정확도라고 부르지 않는다.

### 1.4 types.ts 에 더하는 것(뒤 호환, FB08 코드는 그대로 돈다)

- `PromptId` 에 `'privacy'` 추가. privacy 응답은 verdict null, raw 에 JSON. 백엔드 응답 검증은 prompt 가 privacy 면 Verdict 검사를 건너뛴다.
- `RouteStep` 에 `reasons?: RouteReason[]`(승급 이유 전부), `provisional?: boolean`(잠정 판정 표시).
- `RoutedResult.final` 은 잠정이어도 채운다. 잠정 여부는 `pending !== 'none'` 으로 화면이 '확인 대기' 배지를 단다(키 badge.provisional).
- bytesOutImage 는 보낸 JPEG 바이트, bytesOutText 는 사진에서 나온 글(설명) 바이트만 센다. 고정 지시문 글은 세지 않는다(사용자 자료가 아니라서). 이 정의를 bench/SCHEMA.md 와 README 한계 절에 한 줄로.

### 1.5 임계 파일 app/src/router/thresholds.json

- 만드는 명령(보정 반만 쓴다, 시험 반이 섞이면 멈춤):
  `python3 -I spike/router-cal/thresholds.py --result <보정 측정 결과> --cal-set spike/router-cal/sets/<묶음>/cal-set.json --split field/<묶음>/split.json --risk-map field/risk-map.json --out app/src/router/thresholds.json`
- 확인: `python3 -I spike/router-cal/thresholds.py --check app/src/router/thresholds.json --split field/<묶음>/split.json` 이 ok true(근거 id 전부 보정 반 안, 시험 반 교집합 0). done_check 의 thresholds 항목이 이것이다.
- 정의는 thresholds.py 머리 주석(11-11 13:5x 사전에 정함): 기기 지시문 a 가 낸 항목 기준, 항목과 상태 둘 다 맞아야 정답, n < 2 이면 근거 부족으로 승급, 정확도 < 0.75 이면 승급.
- 실촬영 사진이 오면(FB07 next_real) field/split.json 보정 반으로 같은 명령을 다시 돌려 교체한다. 그 전에는 공개 묶음 판(thresholds-public-cc.json)을 쓴다. 측정 기기 모델 차이(Modal CPU nano_v3_cpu 와 맥 GPU 모델)는 파일 source_run 에 적혀 있다.
- 라우터는 파일의 items[code].escalate 만 읽는다. 파일이 없거나 항목이 없으면 escalate true(보수적).
- 11-11 23:48 보정 회차(FB09 2회차, Modal C08 ap-south, firebase 쓰임, 지시문 a·b, 20/20 응답): spike/router-cal/runs/l0-modal-20261111-2337.json → spike/router-cal/thresholds-public-cc.json(--check ok, 근거 20장 모두 보정 반, 시험 반 0). 기기 유지 항목은 water_leak 3/3·crack 3/3 둘뿐, 나머지 6개는 승급(passage 2/3, drain 2/3, gauge 1/2, exit_sign 1/4, extinguisher_access 0/2, fire_door 예측 0). a·b 항목·정규화 위험도 일치 15/20(원문 위험도 12/20). 보정 반 안에서 라우터 규칙을 그대로 세면 기기 유지 6·승급 14, 유지 6장은 모두 라벨과 맞음(임계를 같은 사진으로 정했으니 낙관적, 시험 반 숫자 아님). 1회차(14:0x, 19장에서 끊김)와 같은 지시문 a 를 다시 물으면 항목·상태 일치 17/19, 지시문 b 15/19(회차마다 다른 컨테이너·지역). 자기 확인 불일치의 일부는 표본 추출 흔들림이다.
- 11-12 00:20 보정 3회차(FB09 3회차, Modal C08 us-east, firebase 쓰임, 지시문 a·b·privacy, 20/20·20/20·20/20 응답, 첫 시도 20/20): spike/router-cal/runs/l0-modal-20261112-0020.json. 같은 규칙으로 임계를 따로 만들면(스크래치패드, 앱 파일은 2337 판 그대로) 항목 8개의 escalate 값이 2337 회차와 8/8 같다(extinguisher_access 0/2→1/2, exit_sign 1/4→2/4, drain 2/3→2/4, gauge 1/2→1/1 처럼 숫자는 흔들려도 판정은 그대로). 보정 반 모의 기기 유지 6·틀림 0 도 같다. 2337 대비 같은 지시문 a 의 항목·상태가 같은 사진 15/20, b 18/20. privacy 지시문은 20/20 이 스키마대로 답했고 지연 5,103~5,405ms(이 사양). 라벨에 번호판 표시가 있는 2장 중 기기 privacy 가 plate true 를 낸 것 1장(q-garage-5), 글 검사(1.3 단어 + 복수형)는 q-garage-3 의 a 소견 'parked vehicles' 로 잡힌다. 라벨 표시가 없는 q-passage-1 은 기기가 person·plate true(오토바이 사진). 감지 정확도가 아니라 동작 확인이다.

### 1.6 router.test.ts (vitest, 가짜 백엔드, 고정 입력)

가짜 백엔드는 (prompt, target, photoId) 표로 응답을 돌려준다. 시험마다 cloudCalls·bytesOutImage·bytesOutText·offlineComplete·finalFrom·pending·steps 의 reason 순서를 본다. 임계는 시험 안에서 만든 고정 객체를 주입한다(thresholds.json 에 기대지 않음).

| # | 입력 | 기대 |
|---|---|---|
| 1 | A drain ok, B drain ok, drain 믿음 | final 기기, steps [device_first], cloudCalls 0, offlineComplete true, b 호출 1 |
| 2 조건1 | A drain ok, B crack problem | reasons [mismatch], cloud_light a, bytesOutImage = 사진 길이 |
| 3 조건2 | A passage problem(high) | b 호출 0, reasons [high_risk], 클라우드 1 |
| 4 조건3 | A water_leak problem, water_leak escalate | b 호출 0, reasons [low_item_accuracy] |
| 5 조건2+3 | A exit_sign problem, exit_sign escalate | reasons [high_risk, low_item_accuracy] 둘 다 기록 |
| 6 글 설명 | 4 와 같고 A.note 'a car parked by the wall' | 지시문 text_only, bytesOutImage 0, bytesOutText = 설명 UTF-8 길이, reason privacy_text_only |
| 7 글 설명(기기 검사) | note 에 단어 없음, privacy {plate: true} | 6 과 같음, privacy 기기 호출 1 |
| 8 의견 갈림 | 3 에서 C crack problem | cloud_strong 호출, reason second_opinion_split, final = S, cloudCalls 2 |
| 9 클라우드 확인 | 3 에서 C passage problem | final = C, finalFrom cloud, cloudCalls 1 |
| 10 오프라인 | 3 에서 online false | final = D 잠정, pending needs_network, offlineComplete false, cloudCalls 0 |
| 11 클라우드 꺼짐 | 3 에서 cloudEnabled false | 10 과 같고 reason cloud_off |
| 12 클라우드 오류 | 3 에서 C error 429 | final = D 잠정, pending needs_network, cloudCalls 1(나간 바이트는 셈) |
| 13 기기 없음 | device unavailable, online | cloud_light a, reason no_device_model |
| 14 기기 오류 | A error, b 성공 | D = b, 이후 같은 규칙 |
| 15 둘 다 오류 | A·b error, online | error_fallback, cloud_light a |
| 16 임계 없음 | thresholds 에 항목 없음 | low_item_accuracy 로 승급 |
| 17 위험도 정규화 | A water_leak problem risk 원문 high | final.risk low, high_risk 아님 |
| 18 device_only·cloud_only | 모드 두 개 | simple 과 같은 결과(reason mode_*) |

done_check 기록: 1·2·3·4(승급 3조건)·6·7(글 설명 승급) 통과 수와 전체 통과 수.

## 2. /bench (app #/bench) 와 bench/run-bench.mjs

### 2.1 페이지

- #/bench 는 탐색줄에 안 보인다. `window.__bench = { ready, status(), runOne(cfg) }` 만 내놓는다. 화면에는 진행 줄과 마지막 행만.
- runOne({ condition, photoId, url, online }): url 의 사진을 fetch → app 의 prepare(긴 변 1024, JPEG 0.85) → 조건별 라우터(device_only·cloud_only 는 mode, router 는 self_check hybrid) → RoutedResult 와 벽시계 지연을 돌려준다. 정답은 페이지에 주지 않는다(run-bench.mjs 가 파일을 쓸 때 붙인다).
- 클라우드 간격은 앱 설정 cloudMinIntervalMs 를 bench 명령 인자로 덮어쓴다(무료 등급 한도가 확인되면 그 값, 429 면 run-bench 가 60초 기다렸다 같은 사진을 다시, 최대 3번, 횟수 기록).

### 2.2 run-bench.mjs (spike/l0/probe.mjs 에서 CDP·Chrome 띄우기 코드를 가져온다)

- 외부 패키지 0. CDP 9341, --user-data-dir /Users/g1mn/work/firebase-2026/.chrome-bench(리눅스 컨테이너는 /work/.chrome-bench), 9334·9222 금지, 띄운 Chrome만 끈다. 맥은 heavy.sh 안에서.
- 정적 서버 하나(127.0.0.1, 빈 포트): `/` = app/dist, `/bench-data/<id>.jpg` = 사진(field/<묶음>/images 또는 field/photos/clean). 사진은 dist 에 넣지 않는다.
- 인자: `--split test|calibration --dataset field|public-cc --conditions device,cloud,router --reps N --walk --limit K --interval-ms M --record <심사용 기록 파일> --screencast <폴더>`.
- 행 쓰기: dzi-bench/1 그대로. truth 는 labels.json 에서(risk 는 risk-map 규칙), pred 는 final(잠정이어도 pred 로 쓰고 offline_complete false), ran_on 은 steps 의 ranOn 이 device 만이면 device, cloud 만이면 cloud, 둘 다면 mixed, final 없으면 none. cloud_calls·image_bytes_out·text_bytes_out 는 RoutedResult 합, latency_ms 는 runOne 벽시계, reasons 는 steps 의 reason 과 reasons 합집합.
- 첫 회차는 Page.startScreencast(jpeg, 품질 70, everyNthFrame 2)로 프레임을 `--screencast` 폴더에(FB11은 video/inputs/device-run/). 끝나면 stopScreencast.
- 출력: bench/results/<condition>-<split>-r<회차>-<KST 시각>.json, 끝에 `python3 -I bench/aggregate.py --check` 를 스스로 돌려 종료 코드를 같이 적는다.
- offline 조건: `--offline` 이면 Network.emulateNetworkConditions offline true 로 router 를 돌려 승급이 대기로 남는 것을 잰다(맥 네트워크는 안 끊음).

### 2.3 측정 컴퓨터(FB03 디스크 막힘, FB04 Modal 통과)

- 가 안(이 맥 통과 시): 맥에서 세 조건 모두 실시간. App Check 는 개발 서버가 아니라 dist 를 쓰므로 bench 빌드에만 디버그 공급자를 켜는 `VITE_BENCH=1` 빌드(토큰은 맥 ~/.config 에서, dist-bench/ 는 배포하지 않고 git 무시, 끝나면 지움). 배포 빌드에는 토큰 0(done_check).
- 나 안(맥 막힘, 기본): 두 단계. ① Modal C08 리눅스 Chrome 에서 기기 쪽만: router 조건이 쓸 수 있는 기기 응답(a, b, privacy)을 사진마다 전부 기록(device-record.json, 사진 sha256·지연·원문). 비밀값 0(클라우드 끔). ② 맥에서 같은 dist 를 RecordedDeviceBackend(기기 요청은 기록에서, 클라우드 요청은 실제 호출)로 router·cloud_only 조건 실행. 지연 = 기록된 기기 지연 + 실제 클라우드 지연. README 에 "device steps measured on <Modal 사양>, cloud steps measured from a Mac in Seoul" 를 적는다. App Check 디버그 토큰을 Modal 에 보내지 않는 것이 이 안의 이유다.
- 두 안 모두 기기만 조건은 기기 응답을 실제로 돈 곳에서 잰 값만 쓴다.

## 3. 심사용 모드·자동 시연·배너

- 심사용 기록 만들기: run-bench.mjs --record app/public/replay/run-<묶음>.json 이 router 조건 행을 dzi-replay/1 로 쓴다(sample false, recorded_at, machine, router 'self_check', 사진마다 license·author·source_url). 사진은 긴 변 640px 사본을 app/public/replay/photos/ 에(EXIF 없음). 공개 묶음 by-sa 사진은 표기 줄을 화면에 같이 보인다. 시험 반 기록은 FB11 뒤에만 공개 빌드에 넣는다(그 전에는 보정 반 기록).
- 첫 화면 버튼 ① 심사용 모드가 이 기록을 연다(샘플 파일은 기록이 있으면 숨김). 클라우드 결과도 기록 재생이라 무료 등급을 쓰지 않는다.
- 오프라인 확인: 서비스 워커 사전 캐시 목록에 replay/*.json 과 replay/photos/* 를 넣는다(vite 플러그인 목록 함수). 확인은 CDP Network.emulateNetworkConditions offline 뒤 #/judge 를 다시 열어 결과 줄 수 = 기록 행 수.
- 자동 시연(#/demo, 탐색줄에 안 보임): 정해진 사진 목록(app/public/demo/demo.json: 사진·순서·장마다 머무는 초) → '시작' 한 번 → 타이머로 사진을 차례로 라우터에 넣고 결과 줄과 RouteStep 이 생기는 것을 크게 보여 준다. 기기 모델이 없으면 같은 순서를 기록 재생으로(배지 '기록'). 오프라인이면 승급 건이 '확인 대기'로 남고, online 이벤트 때 이어진다(현장 녹화의 마지막 장면). 키보드 Space 로 멈춤·이어가기.
- 배너: FB08 banner.noApi 문구에 chrome://flags/#prompt-api-for-gemini-nano-multimodal-input 이 들어 있는지, 그 주소를 복사 버튼으로 줄 수 있는지 확인(chrome:// 링크는 웹 페이지에서 열 수 없어 복사로 준다).
- 새 화면 문자열 키(10개 언어 전부): bench.title, demo.start, demo.pause, demo.resume, demo.done, badge.provisional, privacy.notMeasured, reason.* 13개 중 FB08 에 없던 것, replay.recordedOn({machine}), banner.copyFlag.

## 4. App Check 운영

- app/appcheck-config.json(공개 사이트 키 하나, A3 때 메인이 reCAPTCHA Enterprise 키를 만들고 tools/f0-config.sh 가 쓴다. 추적 여부는 firebase-config.json 과 같게 메인이 정함).
- 배포 빌드: initializeAppCheck(app, { provider: new ReCaptchaEnterpriseProvider(key), isTokenAutoRefreshEnabled: true }), getAI(app, { backend: new GoogleAIBackend(), useLimitedUseAppCheckTokens: true }). d.ts 에 있는 이름만(FB08 1.1).
- 강제: Firebase 콘솔 App Check > APIs > Firebase AI Logic(Gemini Developer API) > Enforce. 메인이 A3 때 조사 브라우저로(읽고 누르기만, 사용자 손 0). 강제 뒤 디버그 토큰 없는 로컬 빌드에서 클라우드 호출이 거부되는 것(403 또는 App Check 오류 문구)을 한 번 보고 기록.
- reCAPTCHA Enterprise Spark 점수 단계는 0.1·0.3·0.7·0.9(RULES.md 무료 등급 절). 심사위원 브라우저를 막지 않게 임계는 0.3 으로 시작(FB05 rule_impact_map '제출 양식' 줄의 걱정). 심사용 모드는 클라우드를 부르지 않으니 임계와 무관.
- 디버그 토큰 0 확인: 값은 ~/.config/firebase-2026/appcheck.env 에서 읽어 grep -c 로 수만 세고 출력하지 않는다. dist·src·bench 결과 파일 모두 0.

## 5. 조건부 C1 힌트 루프

11/24 12:00 KST 까지 1.6 시험이 통과했고 agy 쿼터가 있으면 spec/agy-hint.md 를 agy 에 맡긴다(초안 있음). 아니면 C1 은 접고 task-FB09.json 에 이유를 적는다. 효과는 FB11 에서 router+hint 조건으로만 재고, 시험 반에서 나아지지 않으면 발표·README 에서 뺀다.

## 6. 배포 준비(11/25) 와 A5 뒤 확인

- firebase.json 은 tools/f0-config.sh 가 만든 것(hosting public app/dist, SPA rewrite, sw.js no-cache). FB09는 헤더만 확인: sw.js·index.html no-cache, 나머지 해시 파일 1년 캐시.
- 배포 전 점검 묶음(메인이 A5 승인 요청에 붙임): build 종료 0, test 종료 0, dist 크기, rg 'AIza' 1곳(firebaseConfig), 디버그 토큰 0, sample 기록 숨김, 10개 언어 빈 키 0, 오프라인 심사용 모드, FB10 pwa-check installabilityErrors 0.
- A5 뒤(메인): `npx firebase-tools@15.35.0 deploy --only hosting --project <ID>`. 확인은 로그인 없는 새 Chrome 프로필(9341 전용 프로필도 아닌 빈 임시 프로필, 9334 금지): 첫 화면, 플래그 없는 상태의 배너, 심사용 모드, 클라우드 스위치를 켜고 공개 사진 1장(사람·번호판 없는 것)으로 클라우드 경로 1회. `curl -sI https://<ID>.web.app` 200.

## 7. done_check 명령(그대로 돌린다)

```
/Users/g1mn/aidd-log/tools/workers/heavy.sh npm --prefix /Users/g1mn/work/firebase-2026/app test
/Users/g1mn/aidd-log/tools/workers/heavy.sh npm --prefix /Users/g1mn/work/firebase-2026/app run build
python3 -I /Users/g1mn/work/firebase-2026/spike/router-cal/thresholds.py --check /Users/g1mn/work/firebase-2026/app/src/router/thresholds.json --split /Users/g1mn/work/firebase-2026/field/public-cc/split.json
/Users/g1mn/aidd-log/tools/workers/heavy.sh node /Users/g1mn/work/firebase-2026/bench/run-bench.mjs --split test --limit 3 --conditions device,cloud,router --reps 1
python3 -I /Users/g1mn/work/firebase-2026/bench/aggregate.py --check /Users/g1mn/work/firebase-2026/bench/results/<위 3개>
node /Users/g1mn/work/firebase-2026/bench/ui-check.mjs --offline-judge --locales   (CDP 9341, 심사용 모드 오프라인 줄 수, 10개 언어 순회 빈 키·[키 이름] 그대로 보이는 곳 0)
python3 -I 로 app/dist 에서 디버그 토큰 값 수 0, 'AIza' 1곳
python3 -I 로 app/src·bench·spec U+2014 0
curl -sI https://<ID>.web.app   (A5 뒤)
git -C /Users/g1mn/work/firebase-2026 status --short   (커밋은 대회 끝 단계에서 한 번에, 워크플로 지시)
```

시험 반 3장 짧은 회차는 시험 반을 여는 것이다. split.json sealed 규칙(FB11 전 채점 금지)과 부딪히지 않게: 3장 회차 결과 파일은 스키마 검사만 하고 정확도 집계(aggregate.py 지표)는 돌리지 않는다. 결과 파일 이름에 smoke 를 넣고 FB11 집계 입력에서 뺀다.
