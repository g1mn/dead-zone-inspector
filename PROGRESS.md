# PROGRESS — #BuildHybridAI 2026 (허브 id firebase-buildhybridai-2026)

## 인계·현황 (2026-11-08 13:25 KST)
- 사전 단계만 수행: Devpost 원문 수집(raw/), 규정·기술 제약 정리(RULES.md), G0 약식(G0.md), 착수 체크리스트(KICKOFF.md), 재수집 스크립트(tools/recheck.sh). 코드·앱·Firebase 프로젝트는 만들지 않음(11/10 01:00 전 작업 불인정).
- 자동 결정: 기본 후보 ① Dead-Zone Inspector — 이유: 오프라인→온라인 승급이 첫 30초에 가장 직관적으로 보이고, 소형 온디바이스 모델이 감당할 분류·JSON 중심이며, 뱅크 안에서 빈 곳(G0.md). 사용자 선택은 11/11 저녁(답 없으면 ①).

## 해결 로그
- 해결 13:07: '규정 미공개' → Devpost 개요·dates·rules·resources·updates·forum 원문 저장·인용(RULES.md). 미공개 항목(Official Rules, Requirements, 영상·저장소·배점·부가상·제외 국가·팀 상한)은 '미공개'로 표기, 11/10 02:00 재수집 스크립트 준비·시험(규정 변화 없음 확인).
- 해결 13:10: '하이브리드 제약 미확인' → 공식 문서 원문 확인: 온디바이스는 Chrome 데스크톱·단일 턴·텍스트/JPEG·PNG·9216토큰, App Check 11/2부터 필수(RULES.md).
- 해결 13:12: '자료 바로가기' → 11/12 10:00 PT(KST 11/13 03:00) Firebase 라이브 빌드 세션(Luma bapqqd3n) 확인, 녹화본 공유 예정 — 라이브 참석 불필요.
- 해결 13:15: '맥 8GB에서 온디바이스 가능?' → 원문 하드웨어 기준(CPU 경로 16GB RAM, GPU VRAM 4GB 초과)과 이 맥 실측(M3·8GB·여유 36GiB) 대조. 구동 가능 여부는 **미확인**, 11/10 콘솔 한 줄로 확인·대체 경로 2개 문서화.
- 미해결(시점 대기): 규정·요건·배점·영상 길이·저장소 의무 — 11/10 02:00 KST 공개.

## 제출 패키지
- 제출처: https://firebasehybridaihackathon.devpost.com/ (Devpost 프로젝트 제출, 제출 버튼은 사용자)
- 마감: 2026-11-30 2:00 PM PT = KST 2026-12-01 07:00 (계획상 11/29 21:00 제출 목표). 개발 허용 시작 KST 11-10 01:00.
- 항목(요건 11/10 공개 전 — 확정 아님): 프로젝트 설명문, 데모 영상(길이 미공개), 공개 데모 URL(Firebase Hosting 예정), 저장소(의무 미공개), 스크린샷. 현재 파일 없음.
- 확인 목록: ① Official Rules 요건 대조 ② 하이브리드 추론 사용 입증(화면+코드) ③ 영상 첫 30초 오프라인→온라인 ④ 실명·비밀값·firebaseConfig 외 키 노출 0 ⑤ App Check 운영 설정으로 공개 URL 로그인 없이 동작.
- 승인 필요: 제출 버튼·저장소 공개 전환·Hosting 배포·YouTube 공개.
