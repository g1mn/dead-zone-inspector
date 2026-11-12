대화창 질문은 무시하고 상태 보고로 끝내지 말 것. 아래 작업을 끝까지 만들고, 직접 돌린 확인 결과로 끝낸다.

# FB08 지시문 (나눔 2/2): 측정 집계 스크립트 bench/aggregate.py 초안

작성 2026-11-11 01:xx KST, Claude(FB08). 저장소 /Users/g1mn/work/firebase-2026. 이 지시문은 bench/ 만 맡는다. app/ 은 다른 지시문(spec/agy-pwa.md)이 같은 시각에 만들고 있으니 열지도 고치지도 않는다.

## 0. 규칙

- 쓰는 곳은 /Users/g1mn/work/firebase-2026/bench/ 아래뿐: `bench/aggregate.py`, `bench/SCHEMA.md`, `bench/fixtures/format-sample.json`. 그 밖 파일은 고치지 않는다.
- field/ 는 열지 않는다(시험 반 봉인). 자기 시험은 스크립트 안에서 만든 가짜 자료와 임시 폴더(tempfile)만 쓴다.
- 파이썬 표준 라이브러리만, 파일 하나, `python3 -I` 로 돈다(같은 폴더 모듈 import 금지). 맥 python3 3.15 에서 확인하되 3.9 문법 안에서 쓴다.
- 네트워크 0, 비밀값 0, 커밋·git add 금지.
- 모든 파일과 출력에 em dash(U+2014) 0개. AI 상투어 금지.
- 숫자를 지어내지 않는다. 출력 숫자는 전부 입력 파일에서 계산한 값이다. format-sample.json 은 `"sample": true` 이고 집계 기본값은 샘플 파일을 거부한다.

## 1. 입력 스키마 `dzi-bench/1` (측정 페이지 /bench 가 조건마다 파일 1개를 쓴다)

```json
{
  "schema": "dzi-bench/1",
  "sample": false,
  "run_id": "string",
  "started": "ISO 8601",
  "condition": "device_only | cloud_only | router",
  "dataset": "field | public-cc",
  "machine": { "cpu": "string", "ram_gb": 8, "os": "string", "chrome": "string" },
  "models": { "device": "string", "cloud_light": "string", "cloud_strong": "string" },
  "rows": [
    {
      "photo_id": "string",
      "walk": false,
      "truth": { "item": "ItemCode", "status": "ok | problem", "risk": "high | medium | low | none" },
      "pred":  { "item": "ItemCode | null", "status": "ok | problem | null", "risk": "high | medium | low | none | null" },
      "ran_on": "device | cloud | mixed | none",
      "cloud_calls": 0,
      "image_bytes_out": 0,
      "text_bytes_out": 0,
      "latency_ms": 0,
      "offline_complete": true,
      "reasons": ["RouteReason"],
      "error": null
    }
  ]
}
```

- ItemCode: `water_leak, crack, passage, fire_door, extinguisher_access, exit_sign, drain, extinguisher_gauge`.
- RouteReason: `device_first, mismatch, high_risk, low_item_accuracy, privacy_text_only, no_device_model, offline_queued, cloud_off, mode_cloud_only, mode_device_only, second_opinion_split, replay, error_fallback`.
- `pred` 칸은 판정이 없으면 셋 다 null. `latency_ms` 는 null 가능. truth 가 ok 면 risk 는 none 이어야 한다.
- 검증 실패(모르는 키 값, 빠진 키, 타입, truth ok 인데 risk 가 none 아님, 같은 condition 안 photo_id 중복, 음수 바이트)는 줄 번호와 이유를 stderr 에 쓰고 종료 코드 2.

## 2. 지표 (condition × 묶음, 묶음은 test = walk false, walk = walk true. 줄이 0인 묶음은 빼고 '없음')

분모 n 은 그 묶음의 모든 줄(판정 없음·오류 줄 포함, 틀린 것으로 센다).

- `item_acc`, `status_acc`, `risk_acc`, `full_match`(셋 다 맞음): k, n, 비율, Wilson 95% 구간(z = 1.959964, 소수 넷째 자리).
- `high_risk_missed`: truth.status problem 이고 truth.risk high 인데 pred.status 가 problem 아님(null 포함). k 와 분모(truth high problem 수).
- `problem_as_ok`: truth problem 인데 pred.status ok. 분모 truth problem 수.
- `false_alarm`: truth ok 인데 pred.status problem. 분모 truth ok 수.
- `no_verdict`: pred.item null 또는 error 있음.
- `cloud_calls`: 합, 클라우드를 한 번이라도 부른 사진 수.
- `image_bytes_out`: 합, 사진당 중앙값. `text_bytes_out`: 합.
- `latency_ms`: null 아닌 줄 수, 중앙값(statistics.median), p90(가장 가까운 순위: 정렬 뒤 ceil(0.9·m) 번째).
- `offline_complete`: k/n.
- `ran_on`: 값별 개수.
- `per_item`: truth.item 별 n, item 맞음 k, status 맞음 k.

## 3. 명령

```
python3 -I bench/aggregate.py RESULT.json [RESULT.json ...] --out bench/out/summary.json --md bench/out/summary.md [--split field/split.json] [--allow-sample]
python3 -I bench/aggregate.py --check RESULT.json [...]     # 스키마 검사만, 통과하면 0
python3 -I bench/aggregate.py --selftest
```

- `--split`: split.json 의 `calibration`·`test`·`walk` id 목록(문자열 배열)과 맞춘다. walk false 줄은 test 안, walk true 줄은 walk 안, calibration 안 id 가 나오면 위반. 위반이면 종료 코드 3. condition 마다 빠진 test id 수와 목록을 summary 에 적는다.
- 같은 condition 이 여러 파일에 나오면 합치되 photo_id 가 겹치면 종료 코드 2.
- summary.json(`dzi-bench-summary/1`): 입력 파일마다 경로·sha256·run_id·started·machine·models·sample, condition 별 지표, 파일 사이 machine 이 다르면 `warnings` 에 적음, 만든 시각.
- summary.md: 영어. 표 하나(행 = condition·묶음): Condition, Set, Photos, Item accuracy(`k/n (x.x%)`), 95% CI, Status accuracy, High-risk missed(`k/m`), Problem called OK, False alarm, Cloud calls, Image bytes out, Median latency (ms), Offline complete. 표 아래 machine·models 줄과 "All numbers are computed from the input files listed in summary.json." 한 줄. 비율 분모가 0이면 'n/a'.
- 출력 폴더가 없으면 만든다. 입력 파일은 고치지 않는다.

## 4. 자기 시험 `--selftest`

- 스크립트 안의 가짜 자료: 3 condition, 각 4~6줄, walk 줄 1개 이상, pred null 줄 1개, error 줄 1개, latency null 줄 1개, truth high problem 줄 2개 이상.
- 손으로 계산한 기댓값을 시험 코드에 숫자로 적고(예: device_only test item_acc k=3 n=5) 계산 결과와 같은지 assert. Wilson 구간 1개는 공식으로 손계산한 값과 소수 넷째 자리까지 비교.
- 거부 시험: enum 밖 값 → 2, truth ok 인데 risk high → 2, 중복 photo_id → 2, split 위반(calibration id) → 3, sample 파일을 --allow-sample 없이 → 2.
- tempfile 폴더에 파일을 써서 실제 명령 경로(main 함수)를 돌리고 summary.md 에 U+2014 0, summary.json 이 json.loads 됨을 확인.
- 다 통과하면 `selftest ok (<검사 수> checks)` 를 찍고 0, 하나라도 틀리면 무엇이 틀렸는지 찍고 1.

## 5. 함께 둘 것

- `bench/SCHEMA.md`(영어, 짧게): 1절 스키마, 2절 지표 정의, 3절 명령. 공개 저장소 README 가 여기를 가리킨다.
- `bench/fixtures/format-sample.json`: `"sample": true`, condition device_only, 3줄(맞음 1, 틀림 1, 판정 없음 1), latency_ms null, 바이트 0. `--check` 는 통과하고 집계는 --allow-sample 없이 거부해야 한다.

## 6. 끝내기 전에 직접 돌릴 것 (결과를 그대로 적는다)

1. `python3 -I /Users/g1mn/work/firebase-2026/bench/aggregate.py --selftest` 종료 0, 출력 줄.
2. `python3 -I bench/aggregate.py --check bench/fixtures/format-sample.json` 종료 0.
3. `python3 -I bench/aggregate.py bench/fixtures/format-sample.json --out <tempdir>/s.json --md <tempdir>/s.md` 종료 2, 같은 명령에 --allow-sample 이면 0. tempdir 은 /tmp 아래 새 폴더, 끝나면 그 폴더만 지운다.
4. python3 -I 로 bench/ 파일 U+2014 0.
5. `git -C /Users/g1mn/work/firebase-2026 status --short` 에서 이 작업이 바꾼 것이 bench/ 안뿐.

마지막 보고: 바꾼 파일 목록, 위 5개를 실제로 돌린 명령과 결과, 못 한 것과 이유. 추정·자기평가 점수는 쓰지 않는다.
