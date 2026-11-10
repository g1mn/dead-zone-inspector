> ⛔ 11-10 14:07: 제출·규정 공개가 11/11(PT)로 밀렸다. 코드 작성·Firebase 프로젝트 생성은 KST 11/12 02:00 뒤에만(그전엔 조사·설계·대본).

# BuildHybridAI 2026 — 규정·요건 원문 정리 (수집 2026-11-08 13:06 KST, curl)

원문 저장: raw/page_*.html + raw/text_*.txt (Devpost https://firebasehybridaihackathon.devpost.com/ 의 개요·details/dates·rules·resources·updates·forum_topics). 공식 문서 raw/docs_hybrid*.html, raw/chrome_prompt_api.html, raw/luma.html.
**11/10 02:00 KST 공개 뒤 재수집:** `bash tools/recheck.sh` (curl 9회, 가볍다) → raw/recheck-<시각>/ 와 diff.

## 이미 공개된 것 (원문 인용)
| 항목 | 원문 | 출처 |
|---|---|---|
| 기간 | "Nov 9 – 30, 2026" / Submissions "November 09 at 8:00am PST" ~ "November 30 at 2:00pm PST" (data-iso-date 2026-11-09T11:00-05:00 = KST 11/10 01:00, 마감 2026-11-30T17:00-05:00 = KST 12/1 07:00) | page_main, page_details_dates |
| 심사·발표 | Judging "December 09 at 6:00am PST" ~ "December 16 at 2:00pm PST", Winners "December 21 at 2:00pm PST" | page_details_dates |
| 개발 시작 | 11-02 확인 메일(허브 원장 인용): "Don't start building yet. Anything you build before November 9 won't count" — 메일은 '11/9 09:00 PT'라 Devpost 표기(8:00am PST)와 1시간 다름 → KST 11/10 02:00 뒤 착수가 안전 | hackathons.json phase |
| 상금 | "$30,000 in prizes / Grand Prize: $30,000 in cash / 1 winner" | page_main |
| 자격 | "Above legal age of majority in country of residence" / "All countries/territories, excluding standard exceptions" (제외 국가 목록은 Rules 공개 뒤) | page_main |
| 팀 | "You can enter solo or as a team" (인원 상한 미공개) | page_main |
| 주제 | "Build AI apps that run on-device and in the cloud with Firebase AI Logic." 태그 Machine Learning/AI·Mobile·Web, Online·Public, Managed by Devpost | page_main |
| 심사 기준(4개, 배점 미공개) | ① Technological Implementation: "How well is the project built, and how effectively does it use Firebase AI Logic hybrid inference as part of the solution?" ② Design: "Does the project deliver a complete, coherent product experience, not just a technical proof of concept?" ③ Potential Impact: "Does the project make a credible, specific case for solving a real problem for a real audience, and does the solution address it based on what's demonstrated?" ④ Quality of the Idea: "Is this a creative, non-obvious use of Firebase AI Logic, and does the team show genuine understanding of the problem space?" | page_main |
| 심사위원 | Ankita Saxena 1명 표기(11-08 기준) | page_main |
| 참가자 | 976명 (11-08 13:06) | page_main |
| 자원 | Build Session: Thursday, November 12 at 10:00 AM PT / 1:00 PM ET (Luma start_at 2026-11-12T18:00Z = KST 11/13 03:00) — Firebase 팀 Cynthia Jiang 라이브 빌드 약 30분+Q&A 15분, "The recording will be shared afterward." https://luma.com/bapqqd3n | page_resources, luma |
| 하이브리드 | https://firebase.google.com/docs/ai-logic/hybrid (Last updated 2026-11-05 UTC) | docs_hybrid |

## 미공개 (Devpost 원문: "released on day November 9, 2026 when submissions formally open")
- Official Rules — "The Official Rules for the Hackathon are not yet available."
- Requirements(제출 요건) — 현재 칸 내용이 "This is a test."
- **영상 길이·형식, 저장소 공개 의무, Firebase AI Logic 하이브리드 필수 여부(문서화된 의무), 배점, 부가 상(prizes), bonus challenges, 제외 국가 목록, 팀 인원 상한** — 전부 미공개.
- Updates·Discussions — 비어 있음.
- 11-10 14:07 KST 재확인(raw/recheck-1110-1407): ⛔ 일정이 이틀 밀렸다. 원문 "Submissions open Monday, November 11, 2026 and close Monday, November 30, 2026 at 2:00 PM PT", "Full rules, submission requirements, judging criteria, prizes and bonus challenges go live on November 11", 기간 표기 "Nov 11 – 30, 2026"(11/11은 수요일인데 원문은 Monday라 적음). 마감은 그대로(KST 12/1 07:00). /rules 는 아직 미공개, 참가자 1,169 → 1,261. 개발 시작 제한이 11/11로 따라 밀렸을 수 있으니, 코드 작성·Firebase 프로젝트 생성은 KST 11/12 02:00(11/11 09:00 PT) 뒤로 미룬다(그전엔 조사·설계·대본만). 다음 확인 11/12 08:07.
- 11-10 02:07 KST 재확인(raw/recheck-1110-0207): /rules 는 여전히 "The Official Rules for the Hackathon are not yet available." 바뀐 것은 마감 표기("Deadline: Nov 30, 2026 @ 2:00pm PST", KST 12/1 07:00 그대로)와 참가자 976 → 1169뿐. 미공개 칸 그대로, G0 재채점 보류.
- 추정(확정 아님): 심사 기준 ①이 "hybrid inference as part of the solution"을 묻는 만큼 하이브리드를 핵심 흐름에 쓰는 것이 사실상 필수.

## 기술 제약 (공식 문서 원문 — 아이디어 선택에 직접 영향)
출처 raw/text_docs_hybrid_web.txt (https://firebase.google.com/docs/ai-logic/hybrid/web/get-started), raw/text_chrome_prompt_api.txt (https://developer.chrome.com/docs/ai/prompt-api)
- "on-device inference is supported for web apps running on Chrome on Desktop." (Chrome v139+, 플래그 chrome://flags/#prompt-api-for-gemini-nano-multimodal-input)
- "On-device inference only supports single-turn text generation (not chat)" — 텍스트 입력, 텍스트+이미지(JPEG·PNG), 구조화 출력(JSON·enum) 가능.
- "For on-device inference, the maximum token limit is 9216 tokens."
- 모드 4종: PREFER_ON_DEVICE / ONLY_ON_DEVICE / PREFER_IN_CLOUD / ONLY_IN_CLOUD. 기본 클라우드 모델 gemini-3.5-flash-lite(바꿀 수 있음). 제공자: Gemini Developer API(무료 시작 권장) 또는 Agent Platform Gemini API(결제 필요).
- `initializeDeviceModel()`은 사용자 클릭 뒤 호출해야 함(user activation). 모델 다운로드는 수 분 걸릴 수 있어 사전 다운로드 권장(`LanguageModel.availability()` / `LanguageModel.create()`).
- 문서 상단 공지: "Starting November 2, 2026, Firebase App Check enforcement will be required to use Firebase AI Logic." → 로컬은 App Check debug token 등록, 배포는 운영 증명 제공자 등록 필요("register your app with a production App Check attestation provider").
- Chrome 하드웨어: 저장공간 22GB 이상 여유, "GPU: Strictly more than 4 GB of VRAM", "CPU: 16 GB of RAM or more and 4 CPU cores or more", macOS 13+. 최초 다운로드만 무제한·비종량 네트워크 필요, 이후 오프라인 사용 가능.
- **이 맥 실측(11-08):** M3, RAM 8GB(sysctl 8589934592), 여유 디스크 36GiB. 문서 기준 CPU 경로(16GB RAM)는 미달, 통합 메모리 GPU가 'VRAM 4GB 초과'로 인정되는지 **미확인** → 11/10 01:00 뒤 Chrome 콘솔 `await LanguageModel.availability()` 한 줄로 확인(지금은 RAM 부담·사전 작업 불인정 우려로 안 함). 안 되면 대체: ① 사용자 집 Windows PC/다른 데스크톱 Chrome에서 녹화(Luma 질의 때 하드웨어 문의도 가능), ② 개발은 클라우드 폴백 경로로 하되 온디바이스 컷만 해당 기기에서 촬영. oci-devbase(Linux, 여유 RAM 약 15GB, GPU 없음)는 'CPU 16GB RAM' 기준에 미달 가능성이 커서 후순위.
