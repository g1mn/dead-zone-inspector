# 라우터 고치기 사전 등록(11-20): 강한 모델이 답하지 않을 때

작성 2026-11-20 03:0x KST, Claude(Hack Prep 하위 에이전트). 새 시험 사진으로 재기 전에 쓰고, 규칙 코드·단위 시험과 같은 커밋에 넣는다. 측정 뒤에는 1~5절을 고치지 않는다. 바꿀 일이 생기면 6절 '변경 기록'에 시각과 이유를 붙여 덧붙인다.

## 0. 왜

- aidd-log `docs/hackathons/raw/prep-2026-11-10/firebase-buildhybridai-2026/k108-1119.json` fixes.items[1](고칠 것 2). 시험 반 36장에서 router 가 cloud_only 보다 낫지 않았다(bench/summary.md: router 항목 29/36·고위험 놓침 3/5·오경보 3/21·호출 48, cloud_only 31/36·3/5·1/21·36). 측정 커밋 7e9ae45 기록으로 강한 모델 17건 중 응답 6건(503 8, 시간 초과 2, 500 1). 같은 채점 기록은 놓친 고위험 3건이 모두 '가벼운 모델과 기기가 갈려 강한 모델을 불렀는데 강한 모델이 답하지 않아 가벼운 모델 판정이 남은' 경로라고 적었다.
- 이 경로를 손본다는 결정 자체는 시험 반에서 나왔다. 그래서 세부(어떤 조건에서 기기 판정을 남길지)는 보정 반 20장만 보고 정했고, 시험 반 36장 결과 파일(bench/results/fb11/*test*, fb11-preview, 그 밖의 *test* 결과)은 이번 작업에서 열지 않았다. 효과는 이미 본 36장이 아니라 새 사진으로 잰다(3절).
- 이번 작업 중 본 시험 반 정보: labels.json 구조를 보다가 첫 줄(leak-1, 정상) 하나가 화면에 찍혔고, 결과 폴더 파일 이름과 심사용 재생 사진 파일 이름 목록을 봤다. 결과 값은 보지 않았다.

## 1. 규칙(한 문장)

**가벼운 모델(C)과 기기(D)가 갈려 부른 강한 모델(S)이 판정을 내지 못하면(503·시간 초과·500·429·던짐·형식 오류), D 가 고위험(위험도 high) '문제'이고 C 가 '정상'일 때만 D 를 최종 판정으로 남기고 '사람 확인' 표시를 단다. 그 밖에는 지금처럼 C 다.**

- 코드: `app/src/router/self_check.ts` 의 `keepDeviceOnStrongFail(d, c)` 와 `escalate()` 끝. d·c 는 normalize 뒤 값이라 위험도는 항목에서 나온다(high 항목: passage, fire_door, extinguisher_access, exit_sign, extinguisher_gauge).
- 결과 모양: final = D, finalFrom 'device', pending 'none', offlineComplete false, `humanCheck: 'strong_failed_kept_device'`(types.ts RoutedResult 새 선택 칸, 뒤 호환). 강한 모델 단계는 steps 에 오류 그대로 남는다. 다시 묻지 않는다.
- 화면: 결과 줄(result-row.ts)과 자동 시연(demo/page.ts)에 '사람 확인' 배지. 기존 키 `inspect.human` 을 다시 써서 10개 언어 새 키는 없다.
- 같은 escalate() 를 쓰므로 글 설명 승급(text_only)과 재연결(resume)에도 같다. S 가 답하면 그 답(지금과 같음). C 가 실패하면 지금처럼 D 잠정·대기.
- RouteReason 과 측정 행 형식(dzi-bench/1)은 그대로다. 규칙이 걸렸는지는 detail 파일의 `result.humanCheck` 로 센다.
- 단위 시험: `app/test/router.test.ts` 21~29(S 실패 6종, 항목이 다른 경우, medium 이면 C, D 정상·C 문제면 C, S 가 답하면 S, text_only, resume, C 실패, 판정 함수 표), 8b 에 humanCheck 없음 확인.

## 2. 보정 반 근거(20장, 시험 반 0장)

계산: `python3 -I spike/router-cal/strong-fail-cal.py .` (sha256 앞 16자리는 이 문서 작성 시각 값)

| 읽은 파일 | sha256 앞 16 |
|---|---|
| bench/records/device-cal-public-cc-20261112-0020.json(기기 지시문 a·b·privacy, Modal CPU) | 43de29084fb3a30d |
| bench/results/fb11-cloud-smoke/cloud_only-calibration-r1-20261116-1534.json(가벼운 모델 5장) | 74aa4935dc8372ed |
| bench/results/router-calibration-r1-20261112-0255.json(클라우드 꺼짐 router, 승급 이유 대조만) | 72f6e1b4861a6fc0 |
| field/public-cc/labels.json(보정 반 20 id 줄만) | 77b95cd7dd2db30a |
| field/public-cc/split.json(calibration 목록만) | bd55419db1b15568 |
| app/src/router/thresholds.json | 7cdcbf72a0aa61f4 |

보정 반에 강한 모델 기록은 없다. 클라우드를 실제로 부른 router 기록도 없다(0255 회차는 클라우드 꺼짐). 가벼운 모델 기록은 앞 5장뿐이다.

| 보정 반 묶음 | 장 | 라벨 문제 | 라벨 정상(오경보) | 라벨 고위험 문제 | 기기 항목 맞음 |
|---|---|---|---|---|---|
| 승급된 장 중 기기 '문제' high | 5 | 2 | 3 | 2 | 5 |
| 승급된 장 중 기기 '문제' medium | 4 | 2 | 2 | 0 | 3 |
| 승급된 장 중 기기 '문제' low | 0 | 0 | 0 | 0 | 0 |

- 승급 14장, 기기에 남음 6장(0255 회차 승급 이유와 같음). 기기 항목 정답 18/20.
- 라벨 고위험 문제 2장(exit-sign-1, q-passage-1)은 둘 다 기기가 high '문제'·항목 맞음으로 냈고 둘 다 승급됐다.
- 가벼운 모델 5장: 항목 5/5, 상태 5/5. 그중 승급되고 C·D 가 갈린 장은 exit-sign-5 하나(D exit_sign 문제 high, C 정상, 라벨 정상).

세부를 이렇게 정한 이유:

1. **C 가 '정상'일 때만.** 고위험 놓침(bench/aggregate.py)은 라벨 고위험 문제 중 최종 상태가 'problem' 이 아닌 장만 센다. C 가 '문제'면 놓침이 아니다. 둘 다 '문제'인데 항목이 다르면 C 를 둔다(보정 반 항목 C 5/5, D 18/20).
2. **D 위험도 high 일 때만.** high 로 좁혀도 보정 반 라벨 고위험 문제 2/2 를 덮는다. medium '문제' 4장은 고위험 놓침과 무관하고 오경보 2장이며, 그중 q-gauge-3 은 항목도 틀렸다(D drain, 라벨 extinguisher_access). 남기면 항목 정답을 깎을 수 있다. high '문제' 5장은 항목 5/5 맞음.
3. **치르는 값.** 보정 반에서 D high '문제'가 실제 문제인 비율은 2/5 다. C 기록이 있는 유일한 갈림(exit-sign-5)은 라벨 정상이라, 그 사진에서 S 가 실패하면 이 규칙은 오경보 1장을 만든다. 오경보가 늘 수 있다는 것을 미리 적는다. 놓침을 줄이려고 오경보를 받아들이는 보수적 선택이고, '사람 확인' 배지로 현장 확인에 넘긴다.
4. **다시 묻지 않음(pending none).** 대기로 두면 재연결 때마다 C·S 를 다시 불러 호출이 는다. 판정은 남기고 사람 확인으로 끝낸다.

## 3. 새 시험 사진(측정 전에 고정)

- 쓸 수 있는 사진: 지금까지 내려받거나 본 사진(field/public-cc 56장, field/public-cc/candidates·candidates-q 의 manifest, spike/l0 시범 사진)과 같은 파일(sha256)도 같은 원본 주소도 아닌 것. FB-S3 현장 사진이 먼저 오면 그것을 쓴다(k108 고칠 것 3과 순서 맞춤). 아니면 field/ 절차 그대로: tools/public-queries.json 질의, `fielddata.py fetch-more --exclude <기존 manifest 전부>`, Claude 가 한 장씩 보고 review.json 방식으로 라벨, finalize-public·check. 항목은 criteria.md 8종, 위험도는 risk-map.json.
- 라벨은 어떤 모델도 돌리기 전에 끝낸다. 목록·라벨 파일 sha256 을 측정 전에 기록해 봉인한다. 새 묶음은 전부 시험으로 쓴다(보정 반 없음, thresholds.json 은 지금 판 그대로).
- 크기 목표: 30장 이상, 그중 라벨 고위험 '문제' 8장 이상. 못 채우면 모인 만큼 재고 장 수를 그대로 적는다.

## 4. 측정 방법

- 조건: router(이 커밋 빌드)와 cloud_only. 같은 새 사진, 같은 측정 빌드(VITE_BENCH), 같은 bench/run-bench.mjs, 같은 Chrome(서버 vipart-dev, 7e9ae45 와 같은 방식), 각 1회, 같은 날 잇달아. device_only 는 하면 적되 판정에 쓰지 않는다.
- 기기 단계는 지금처럼 기기 기록 재생(dzi-device-record/1). 새 사진의 기록은 router 측정 전에 만들고, 만든 기계를 결과에 적는다.
- 무료 한도 안에서(Spark, 결제 연결 없음). 한 조건이 중간에 끊기면 남은 장만 같은 빌드로 이어 돌리고 그 사실을 적는다(7e9ae45 방식). 판정 없는 장은 aggregate.py 정의대로 틀림·놓침으로 센다.
- 판정에 쓰는 것은 각 조건의 첫 완주 회차뿐이다. 다시 잰 회차는 참고로만 적는다.
- 집계는 bench/aggregate.py 그대로.

## 5. 지표와 판정 기준(고정)

지표(aggregate.py metrics 정의 그대로):

1. 항목 정답 `item_acc.k`(예측 항목 = 라벨 항목)
2. 고위험 놓침 `high_risk_missed.k / n`(라벨 고위험 문제 중 예측 상태가 'problem' 이 아닌 장)
3. 오경보 `false_alarm.k / n`(라벨 정상 중 예측 'problem')
4. 클라우드 호출 `cloud_calls.sum`
5. 오프라인 완료 `offline_complete.k`

판정에 쓰지 않고 함께 적는 것: 규칙이 걸린 장 수(`result.humanCheck`)와 그 장들의 라벨(고위험 문제·그 밖 문제·정상), 강한 모델 호출·응답·실패 종류별 수, 걸린 장만 옛 규칙(final = C, 그 장의 C 단계 판정)으로 바꿔 다시 센 router 지표 1~3(같은 기록에서 계산, 규칙만의 몫).

판정:

- **채택**: router 고위험 놓침 k ≤ cloud_only 고위험 놓침 k, 그리고 router 항목 정답 k ≥ cloud_only 항목 정답 k. 둘 다 같은 새 사진 전체에서 센다.
- **불채택**: 위 둘 중 하나라도 어기면 규칙 코드를 이 커밋 전 동작(final = C)으로 되돌리고, 숫자는 그대로 적는다.
- **판정 불가**: 새 사진에 라벨 고위험 문제가 0장이면 판정 불가로 적고 불채택과 같이 되돌린다.
- 규칙이 한 번도 걸리지 않으면(humanCheck 0장) 기준대로 판정하되 '이번 측정에서 규칙이 걸린 장 0'을 같이 적고, 채택이어도 규칙 덕이라고 쓰지 않는다.
- 오경보·호출·오프라인 완료는 판정에 쓰지 않는다. router 오경보가 cloud_only 보다 많으면 그 차이를 README 한계 절에 적는다.
- 숫자를 본 뒤 기준·지표·사진 묶음을 바꾸지 않는다.

## 6. 변경 기록

- 2026-11-20 07시대 KST 덧붙임(1~5절은 고치지 않음, 반박 검증 지적): 3절은 'tools/public-queries.json 질의 -> fetch-more --exclude -> Claude 라벨' 순서였지만, 실제 새 35장은 규칙 커밋(03:00) 뒤 03:07 부터 Claude 가 검색 미리보기를 보고 항목·상태 힌트를 정해 직접 고른 표본이다(manifest query 'pick' 35/35, 최종 라벨 33/35 가 고를 때 힌트와 같음, 애매한 3장과 근거 없는 1장 제외). 고른 에이전트는 규칙을 알았지만 결과 파일은 보지 않았다. 질의 순서를 따르지 않은 이유는 Wikimedia 이미지 서버가 HTTP/1.1 요청에 429 를 돌려 질의 결과 받기가 12장에서 멈췄기 때문이다(fielddata.py --curl 추가). 측정(05:53 기기, 06:21 집계) 전에 일어난 일이고 봉인 해시(6a27d028)는 측정 전 값 그대로다. 그래서 이 묶음은 무작위 표본이 아니고, 결과 문장과 README 한계 절에 '선별 표본'이라고 적는다.
