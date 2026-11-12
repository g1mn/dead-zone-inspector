# 점검 항목 8종과 공개 기준 대조 (FB05, 2026-11-10 22:2x KST)

라벨·위험도·사진 판정 범위를 공개된 점검 기준 문구에 맞춘 표다. 법정 점검이나 하자 판정을 대신하지 않는다. 앱 결과 화면과 README 한계 절은 이 표의 '사람 확인' 칸을 그대로 따른다.

- 원문: `raw/criteria-1110/` (국가법령정보센터 본문을 curl로 받아 글자만 뽑은 .txt, eCFR API 원문, 자체점검 고시 별지 제6호서식 HWP에서 뽑은 `selfcheck_annex6_visual_checklist.txt`). html·HWP 원본은 무시 목록.
- 해외 기준은 OSHA(29 CFR 1910, eCFR API 2026-11-01판)만 인용했다. NFPA 10·80·101은 공식 페이지가 스크립트로만 열리고 본문이 로그인 열람이라 인용하지 않고 주소만 둔다.
- 사진 한 장으로 판정하는 범위: 보이는 상태(물건이 막고 있음, 고정물로 열어 둠, 바늘 위치 등). 길이·시간·작동·원인처럼 사진에 없는 정보는 '사람 확인'으로 내보내고 위험도를 매기지 않는다.
- 위험도는 `field/risk-map.json` 기본값 그대로 둔다. 피난·소방 설비를 막거나 못 쓰게 하는 항목(법 제12조③·제16조① 금지 행위)은 high, 시설 상태 항목(하자 판정기준)은 medium·low. 아래 원문과 어긋나는 곳이 없어 risk-map은 고치지 않았다.

## 요약

| 항목 | 코드 | 국내 기준(원문 요지) | 해외(OSHA) | 사진 판정 | 사람 확인 | 위험도 |
|---|---|---|---|---|---|---|
| 누수 얼룩 | water_leak | 공동주택 하자판정기준 제48조 "육안조사 및 감촉조사를 원칙", https://www.law.go.kr/행정규칙/공동주택하자의조사,보수비용산정및하자판정기준 | 1910.22(a)(3) "free of hazards such as ... leaks", https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-D/section-1910.22 | 천장·벽·바닥의 물 얼룩, 물 흐른 자국, 젖은 면 | 지금 새는지(감촉), 원인(방수·배관) | low |
| 균열 | crack | 같은 고시 제7조 "균열 폭이 0.3mm 이상인 경우 시공하자", 0.3mm 미만도 "누수를 동반하는 균열" 등은 하자, https://www.law.go.kr/행정규칙/공동주택하자의조사,보수비용산정및하자판정기준 | 1910.22(d)(3) 구조 관련 보수는 "a qualified person", https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-D/section-1910.22 | 벽·기둥·천장·바닥의 선 모양 균열, 균열을 따라 물 자국 | 폭 0.3mm 이상인지, 관통·철근 방향·진행 여부 | medium |
| 통로 적치 | passage | 소방시설법 제16조①2 "피난시설, 방화구획 및 방화시설의 주위에 물건을 쌓아두거나 장애물을 설치하는 행위" 금지, https://www.law.go.kr/법령/소방시설설치및관리에관한법률 | 1910.37(a)(3) "Exit routes must be free and unobstructed.", https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-E/section-1910.37 | 비상구·계단 출입구·피난 통로 위나 앞의 물건 | 그 자리가 법상 피난시설인지, 남은 통로 폭 | high |
| 열어 고정한 방화문 | fire_door | 건축물방화구조규칙 제14조②1 방화문은 "언제나 닫힌 상태를 유지하거나 화재로 인한 연기 또는 불꽃을 감지하여 자동적으로 닫히는 구조", https://www.law.go.kr/법령/건축물의피난ㆍ방화구조등의기준에관한규칙 | 1910.37(a)(4) "fire doors ... must be in proper working order at all times", https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-E/section-1910.37 | 쐐기·고임목·끈·물건으로 열어 둔 방화문 | 고정물 없이 열린 문(감지기 연동 자동폐쇄 장치일 수 있음), 도어클로저 작동 | high |
| 소화기 접근 막힘 | extinguisher_access | NFTC 101 2.1.1.6 "거주자 등이 손쉽게 사용할 수 있는 장소에 바닥으로부터 높이 1.5 m 이하의 곳에 비치", https://www.law.go.kr/행정규칙/소화기구및자동소화장치의화재안전기술기준%28NFTC101%29 | 1910.157(c)(1) "readily accessible to employees", https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-L/section-1910.157 | 소화기·소화기함 앞 물건, 잠긴 함, 빈 거치대 | 설치 개수·보행거리 기준 충족 여부 | high |
| 비상구·유도 표시 가림·훼손 | exit_sign | NFTC 303 2.3.1.5 "주위에 이와 유사한 등화광고물·게시물 등을 설치하지 않을 것", 외관점검표 "장애물 등으로 인한 시각장애 여부", https://www.law.go.kr/행정규칙/유도등및유도표지의화재안전기술기준%28NFTC303%29 | 1910.37(b)(4) "the line-of-sight to an exit sign must clearly be visible at all times", https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-E/section-1910.37 | 유도등·유도표지를 가린 물건·게시물, 깨짐·떨어짐 | 불이 꺼진 유도등(3선식은 평소 꺼져 있을 수 있음), 비상 점등 | high |
| 배수구 막힘 | drain | 공동주택 하자판정기준 제20조① 지하주차장 바닥에 "물이 장시간 고이거나 역물매가 형성되어 배수가 원활하지 아니한 경우", 제19조③ 트렌치, https://www.law.go.kr/행정규칙/공동주택하자의조사,보수비용산정및하자판정기준 | 1910.22(a)(2) "drainage must be maintained", https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-D/section-1910.22 | 트렌치·배수구 덮개 위 흙·쓰레기·낙엽, 배수구 둘레 고인 물 | '장시간' 고임인지, 역물매, 관 속 막힘 | medium |
| 소화기 압력계 범위 | extinguisher_gauge | 자체점검 고시 별지 제6호 외관점검표 "지시압력계(녹색범위)의 적정 여부", 형식승인 기술기준 제28조 "사용압력범위를 녹색으로 구분하여 표시", https://www.law.go.kr/행정규칙/소방시설자체점검사항등에관한고시 | 1910.157(c)(4) "maintained in a fully charged and operable condition", https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-L/section-1910.157 | 바늘이 녹색 밖(빨강·노랑 칸) | 바늘이 안 읽히는 사진, 압력계 없는 소화기(이산화탄소 등), 내용연수(10년) | high |

## 항목별 원문

### 누수 얼룩
- 「공동주택 하자의 조사, 보수비용 산정 및 하자판정기준」(국토교통부고시 제2026-360호, 시행 2026. 7. 8.) 제48조① "제10조에 따른 누수는 육안조사 및 감촉조사를 원칙으로 하되, 필요한 경우 장비로 조사할 수 있다." 제7조②1 "누수를 동반하는 균열"은 폭과 상관없이 시공하자. 원문 `raw/criteria-1110/apt_defect_criteria.txt`.
- OSHA 29 CFR 1910.22(a)(3) "Walking-working surfaces are maintained free of hazards such as sharp or protruding objects, loose boards, corrosion, leaks, spills, snow, and ice." 원문 `raw/criteria-1110/ecfr_1910.22.txt`.
- 사진 판정: 얼룩·흐른 자국이 보이면 문제. 마른 옛 얼룩과 지금 새는 곳은 사진으로 못 가른다(기준이 감촉조사를 요구) → 결과에 '지금 새는지 사람 확인'.
- 하자판정기준은 시공하자 분쟁용 기준이다. 유지관리 점검 기준으로 가장 가까운 공개 문구라 쓴다.

### 균열
- 같은 고시 제7조① "콘크리트에 발생한 균열은 균열 폭이 0.3mm 이상인 경우 시공하자로 본다." ② "다음 각 호의 어느 하나에 해당하는 균열 폭 0.3mm 미만의 콘크리트의 균열은 시공하자로 본다." "1. 누수를 동반하는 균열" "2. 철근이 배근된 위치에 철근길이 방향으로 발생한 균열" "3. 관통균열".
- OSHA 1910.22(d)(3) "When any correction or repair involves the structural integrity of the walking-working surface, a qualified person performs or supervises the correction or repair."
- 사진 판정: 균열이 보이면 문제(위험도 medium). 폭은 자나 균열 게이지 없이 사진으로 못 잰다 → '0.3mm 이상인지 사람 확인'. 균열을 따라 물 자국이 보이면 소견에 '누수 동반 의심'을 붙인다.

### 통로 적치
- 「소방시설 설치 및 관리에 관한 법률」(법률 제18522호, 시행 2024. 12. 1.) 제16조① "특정소방대상물의 관계인은 「건축법」 제49조에 따른 피난시설, 방화구획 및 방화시설에 대하여 정당한 사유가 없는 한 다음 각 호의 행위를 하여서는 아니 된다." "1. 피난시설, 방화구획 및 방화시설을 폐쇄하거나 훼손하는 등의 행위" "2. 피난시설, 방화구획 및 방화시설의 주위에 물건을 쌓아두거나 장애물을 설치하는 행위". 원문 `raw/criteria-1110/law_fire_facilities_body.txt`.
- 「소방시설 자체점검사항 등에 관한 고시」 별지 제6호서식 소방시설등 외관점검표, 피난·방화시설 칸 "비상구 및 피난통로 확보 적정여부" "(피난·방화시설 주변 장애물 적치 포함)". 원문 `raw/criteria-1110/selfcheck_annex6_visual_checklist.txt`, 서식 내려받기 https://www.law.go.kr/LSW/flDownload.do?flSeq=122165973&bylClsCd=200203
- OSHA 1910.37(a)(3) "Exit routes must be free and unobstructed. No materials or equipment may be placed, either permanently or temporarily, within the exit route."
- 참고(인용 안 함): NFPA 101 Life Safety Code https://www.nfpa.org/codes-and-standards/nfpa-101-standard-development/101
- 사진 판정: 비상구·계단 출입구·표시된 피난 통로 위나 바로 앞의 물건이면 문제. 주차 구획 안 물건, 피난시설이 아닌 벽 앞 물건은 정상. 그 자리가 피난시설인지 사진으로 애매하면 '사람 확인'.

### 열어 고정한 방화문
- 「건축물의 피난·방화구조 등의 기준에 관한 규칙」(국토교통부령 제1631호, 시행 2026. 10. 6.) 제14조②1 "영 제46조에 따른 방화구획으로 사용하는 60분+ 방화문 또는 60분 방화문은 언제나 닫힌 상태를 유지하거나 화재로 인한 연기 또는 불꽃을 감지하여 자동적으로 닫히는 구조로 할 것." 원문 `raw/criteria-1110/law_building_fire_rule.txt`.
- 소방시설법 제16조①3 "피난시설, 방화구획 및 방화시설의 용도에 장애를 주거나 「소방기본법」 제16조에 따른 소방활동에 지장을 주는 행위". 외관점검표 "방화문 및 방화셔터의 관리 상태(폐쇄·훼손· 변경) 및 정상 기능 적정 여부".
- OSHA 1910.37(a)(4) "Safeguards designed to protect employees during an emergency (e.g., sprinkler systems, alarm systems, fire doors, exit lighting) must be in proper working order at all times."
- 참고(인용 안 함): NFPA 80 https://www.nfpa.org/codes-and-standards/nfpa-80-standard-development/80
- 사진 판정: 쐐기·고임목·끈·소화기·물건 등 고정물로 열어 둔 방화문은 문제. 닫힌 방화문은 정상. 고정물 없이 열려 있으면 감지기 연동 자동폐쇄 장치(규칙이 허용하는 구조)일 수 있어 '사람 확인'.

### 소화기 접근 막힘
- 「소화기구 및 자동소화장치의 화재안전기술기준(NFTC 101)」(국립소방연구원공고 제2024-48호, 시행 2024. 7. 25.) 2.1.1.6 "소화기구(자동확산소화기를 제외한다)는 거주자 등이 손쉽게 사용할 수 있는 장소에 바닥으로부터 높이 1.5 m 이하의 곳에 비치하고" 같은 항 끝 "주차장의 경우 표지를 바닥으로부터 1.5 m 이상의 높이에 설치할 것". 원문 `raw/criteria-1110/nftc101_extinguisher.txt`.
- 소방시설법 제12조③ "특정소방대상물의 관계인은 제1항에 따라 소방시설을 설치ㆍ관리하는 경우 화재 시 소방시설의 기능과 성능에 지장을 줄 수 있는 폐쇄(잠금을 포함한다. 이하 같다)ㆍ차단 등의 행위를 하여서는 아니 된다."
- 외관점검표 소화기 칸 "거주자 등이 손쉽게 사용할 수 있는" "장소에 설치되어 있는지 여부", "소화기 표지 설치 여부".
- OSHA 1910.157(c)(1) "The employer shall provide portable fire extinguishers and shall mount, locate and identify them so that they are readily accessible to employees without subjecting the employees to possible injury." (c)(4) "kept in their designated places at all times except during use."
- 사진 판정: 소화기나 소화기함 앞을 물건이 막음, 함이 잠김, 거치대·함이 비어 있음은 문제. 소화기 표지가 없으면 소견에 적는다. 층 전체 설치 개수·보행거리는 사진 한 장으로 못 본다 → '사람 확인'.

### 비상구·유도 표시 가림·훼손
- 「유도등 및 유도표지의 화재안전기술기준(NFTC 303)」(국립소방연구원공고 제2024-38호, 시행 2024. 7. 1.) 2.3.1.5 "주위에 이와 유사한 등화광고물·게시물 등을 설치하지 않을 것", 2.5.1.3 "주위에는 이와 유사한 등화·광고물·게시물 등을 설치하지 않을 것", 2.5.1.4 "유도표지는 부착판 등을 사용하여 쉽게 떨어지지 않도록 설치할 것". 원문 `raw/criteria-1110/nftc303_exit_sign.txt`.
- 외관점검표 유도등 칸 "유도등 상시(3선식의 경우 점검스위치 작동 시) 점등 여부", "유도등의 변형 및 손상 여부", "장애물 등으로 인한 시각장애 여부", 유도표지 칸 "유도표지의 변형 및 손상 여부", "설치 상태(쉽게 떨어지지 않는 방식, 장애물 등으로 시각장애 유무) 적정 여부".
- OSHA 1910.37(b)(3) "Each exit route door must be free of decorations or signs that obscure the visibility of the exit route door." (b)(4) "the line-of-sight to an exit sign must clearly be visible at all times."
- 사진 판정: 유도등·유도표지를 물건·게시물이 가리거나, 깨지거나 떨어진 것은 문제. 불 꺼진 유도등은 3선식이면 평소 꺼져 있는 게 정상일 수 있어(점검표가 '점검스위치 작동 시'를 따로 적음) '사람 확인'.

### 배수구 막힘
- 「공동주택 하자의 조사, 보수비용 산정 및 하자판정기준」 제20조① "옥내에 설치된 지하주차장 등의 바닥 일정 부위에 물이 장시간 고이거나 역물매가 형성되어 배수가 원활하지 아니한 경우에는 시공하자로 본다." 제19조③ "설계도면대로 시공하였으나 트렌치의 바닥에 물이 장시간 고이거나 배수가 원활하지 아니한 경우에는 이를 시공하자로 본다." 제58조① 조사 방법 "물이 고여 있는 흔적을 확인하거나, 소방호스로 물을 뿌리는 등의 방법으로 물이 고여 있는 상태를 조사한다."
- OSHA 1910.22(a)(2) "When wet processes are used, drainage must be maintained and, to the extent feasible, dry standing places, such as false floors, platforms, and mats must be provided."
- 사진 판정: 트렌치·배수구 덮개 위나 속에 흙·쓰레기·낙엽이 쌓였거나 배수구 둘레에 물이 고였으면 문제. 기준의 '장시간'은 사진 한 장에 시간 정보가 없어 '사람 확인'. 관 속 막힘·역물매도 사진으로 못 본다.
- 이 항목도 시공하자 분쟁 기준을 가장 가까운 공개 문구로 쓴다.

### 소화기 압력계 범위
- 외관점검표 소화기 칸 "지시압력계(녹색범위)의 적정 여부", "수동식 분말소화기 내용연수(10년)" "적정 여부".
- 「소화기의 형식승인 및 제품검사의 기술기준」(소방청고시 제2025-23호, 시행 2025. 12. 1.) 제3조4 "축압식 소화기는 지시압력계를 설치하여야 한다. 다만 이산화탄소 및 할론1301 등 자체 증기압으로 방사되는 구조의 소화기는 제외할 수 있다." 제28조1가 "지시압력계에는 0값(대기압 상태의 압력), 20 ℃에서의 충전압력값 및 최대표시압력값(충전압력값의 (150 ∼ 250) % 범위에서 최대사용압력의 120 %이상일 것)을 눈금과 함께 압력단위를 포함한 숫자로 표시하고 사용압력범위를 녹색으로 구분하여 표시하여야 한다." 원문 `raw/criteria-1110/extinguisher_type_approval.txt`.
- OSHA 1910.157(c)(4) "The employer shall assure that portable fire extinguishers are maintained in a fully charged and operable condition and kept in their designated places at all times except during use." (e)(2) "Portable extinguishers or hose used in lieu thereof under paragraph (d)(3) of this section shall be visually inspected monthly."
- 참고(인용 안 함): NFPA 10 https://www.nfpa.org/codes-and-standards/nfpa-10-standard-development/10
- 사진 판정: 바늘이 녹색 칸 밖이면 문제, 안이면 정상. 바늘·눈금이 안 읽히는 사진, 압력계가 없는 소화기는 '사람 확인'(판정하지 않음). 내용연수는 제조연월 표시를 사람이 확인.

## 출처

| 자료 | 주소 | 받은 원문 |
|---|---|---|
| 소방시설 설치 및 관리에 관한 법률 제12조·제16조 | https://www.law.go.kr/법령/소방시설설치및관리에관한법률 | raw/criteria-1110/law_fire_facilities_body.txt |
| 건축물의 피난·방화구조 등의 기준에 관한 규칙 제14조 | https://www.law.go.kr/법령/건축물의피난ㆍ방화구조등의기준에관한규칙 | raw/criteria-1110/law_building_fire_rule.txt |
| 소화기구 및 자동소화장치의 화재안전기술기준(NFTC 101) | https://www.law.go.kr/행정규칙/소화기구및자동소화장치의화재안전기술기준%28NFTC101%29 | raw/criteria-1110/nftc101_extinguisher.txt |
| 유도등 및 유도표지의 화재안전기술기준(NFTC 303) | https://www.law.go.kr/행정규칙/유도등및유도표지의화재안전기술기준%28NFTC303%29 | raw/criteria-1110/nftc303_exit_sign.txt |
| 소방시설 자체점검사항 등에 관한 고시, 별지 제6호서식 외관점검표 | https://www.law.go.kr/행정규칙/소방시설자체점검사항등에관한고시 , 서식 https://www.law.go.kr/LSW/flDownload.do?flSeq=122165973&bylClsCd=200203 | raw/criteria-1110/selfcheck_notice.txt, selfcheck_annex6_visual_checklist.txt(hwp5html로 표까지 추출) |
| 소화기의 형식승인 및 제품검사의 기술기준 제3조·제28조 | https://www.law.go.kr/행정규칙/소화기의형식승인및제품검사의기술기준 | raw/criteria-1110/extinguisher_type_approval.txt |
| 공동주택 하자의 조사, 보수비용 산정 및 하자판정기준 제7·10·19·20·48·58조 | https://www.law.go.kr/행정규칙/공동주택하자의조사,보수비용산정및하자판정기준 | raw/criteria-1110/apt_defect_criteria.txt |
| OSHA 29 CFR 1910.22, 1910.37, 1910.157 | https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910 (받은 곳: https://www.ecfr.gov/api/versioner/v1/full/2026-11-01/title-29.xml?part=1910&section=1910.37 등) | raw/criteria-1110/ecfr_1910.22.txt, ecfr_1910.37.txt, ecfr_1910.157.txt |
| NFPA 10·80·101(주소만) | https://www.nfpa.org/codes-and-standards/nfpa-10-standard-development/10 등 | 페이지 제목만 받힘(nfpa_*.txt) |

osha.gov 표준 페이지는 curl에 403을 돌려줘 같은 조문을 eCFR API로 받았다.
