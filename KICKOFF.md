# 11/10 착수 체크리스트 — #BuildHybridAI 2026

**개발 허용 시작: KST 11/10(화) 01:00 (Devpost data-iso-date). 확인 메일은 '09:00 PT'(=02:00 KST)라 02:00 이후 착수가 안전.** 이전엔 코드·앱·프로젝트 생성 모두 하지 않는다.

## 11/10 02:00 직후 (Claude, 순서대로 15분)
1. `bash ~/work/firebase-2026/tools/recheck.sh` → Rules·Requirements·상금·심사 배점·영상 길이·저장소 의무·제외 국가·팀 상한을 RULES.md '미공개' 칸에 원문 인용으로 채움.
2. 규정에 '하이브리드 필수'·'공개 저장소'·'영상 N분'이 있으면 PROGRESS 제출 패키지 절 갱신, 마감 KST 12/1 07:00 재확인.
3. 이 맥 Chrome 콘솔 `await LanguageModel.availability()` (결과 available/downloadable/unavailable) — RAM 8GB라 모델 다운로드는 사용자 승인 뒤 한 번만. 불가면 RULES.md 대체 경로(다른 데스크톱 Chrome에서 온디바이스 컷 촬영).
4. G0 후보 재채점(배점이 나왔으면 반영) → 기본값 ① 유지 여부.
5. 갤러리(https://firebasehybridaihackathon.devpost.com/project-gallery)에서 경쟁작 겹침 확인.

## 사용자 몫 (Firebase 계정, 대신 못 함)
- 한 번 클릭 줄은 USER-QUEUE.md 에 있음. 요약: ① https://console.firebase.google.com/ → 프로젝트 추가(이름 예: buildhybrid-inspector, Analytics 끔) ② 콘솔 AI Services > AI Logic > Get started → 제공자 'Gemini Developer API'(무료) ③ 웹 앱 등록 → firebaseConfig 값을 Claude에 전달 ④ 터미널 `firebase login` 승인(Claude가 `firebase login --no-localhost` 안내) ⑤ App Check 탭: AI Logic 강제(자동) + 디버그 토큰 등록(Claude가 콘솔에 뜬 토큰을 알려 줌) — 약 20분. 배포용 운영 증명 제공자는 원문 확인 뒤 별도.

## 구현 순서(기본값 ① 기준, 11/10 02:00~)
1. Vite 웹 앱 골격 + Firebase 초기화 + 상태 배지(기기 안/클라우드/오프라인).
2. PREFER_ON_DEVICE 점검 한 건(사진+메모 → JSON 스키마) + 네트워크 끊김 시험.
3. 승급: 온라인 복귀 시 PREFER_IN_CLOUD 로 같은 입력 재실행, 결과 비교 화면, 로컬 큐(IndexedDB).
4. Firebase Hosting 배포(사용자 로그인 뒤), 데모 영상 스토리보드(첫 30초 = 오프라인 점검 → 연결 → 승급).
5. 무거운 반복(영상 렌더·ffmpeg)은 oci-devbase 에서(이 맥은 8GB).
