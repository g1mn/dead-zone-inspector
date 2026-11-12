"""FB14 제출 묶음(승인함) 만들기. Devpost 칸 문구(영어)·파일 sha256·점검표를 한 JSON 으로.
  python3 -I submission/make-package.py <repo> <출력 json> <점검 결과 json>
숫자는 이 스크립트가 적지 않는다: 문구는 submission/description-en.md 에서 [[k: ...]]·[[src: ...]] 주석과 HTML 주석만 빼서 옮기고,
길이·해상도·음량은 video/final/render.json(ffprobe·ebur128 실측), sha256 은 파일에서 직접 잰다. 점검표 판정은 <점검 결과 json> 에서 받는다.
배포 주소·저장소·YouTube 는 승인(A5·A6) 뒤 메인이 채울 자리로 둔다.
"""
import hashlib
import json
import os
import re
import sys
import time

repo, out, checks_path = sys.argv[1:4]
EM = chr(0x2014)  # em dash 검사용(파일에 글자를 직접 두지 않음)
BANNED = ["seamless", "leverage", "cutting-edge", "revolutionize", "game-changer", "delve", "unlock"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def strip_notes(t):
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"\s*\[\[(k|src):[^\]]*\]\]", "", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip() + "\n"


desc = strip_notes(open(os.path.join(repo, "submission/description-en.md"), encoding="utf-8").read())
body = desc.split("\n", 1)[1].strip() + "\n"  # 첫 줄 '# Dead-Zone Inspector' 제목은 Devpost 이름 칸으로
render = json.load(open(os.path.join(repo, "video/final/render.json"), encoding="utf-8"))
pr = render["measured"]["ffprobe"]
vs = next(s for s in pr["streams"] if s["codec_type"] == "video")
files = []
for rel, what in (("video/final/out/final.mp4", "demo video (YouTube upload, A6)"), ("video/final/out/preview.png", "thumbnail 3:2 (Devpost image gallery first)"),
                  ("submission/description-en.md", "About the project source (notes stripped below)"), ("submission/script-en.md", "video script, narration source"),
                  ("video/final/out/v0.mp4", "v0 comparison only, not for upload")):
    p = os.path.join(repo, rel)
    files.append({"path": rel, "abs": p, "bytes": os.path.getsize(p), "sha256": sha(p), "what": what})

fields = {
    "project_name": "Dead-Zone Inspector",
    "elevator_pitch": "Safety checklists for basements with no signal: Gemini Nano in Chrome answers first, and the cloud checks only the photos the router sends.",
    "about_the_project_md": body,
    "built_with": ["firebase-ai-logic", "gemini-nano", "gemini", "chrome-prompt-api", "firebase-app-check", "firebase-hosting", "typescript", "vite", "pwa"],
    "platforms": ["Web (Chrome)"],
    "try_it_out_url": "<A5 뒤 채움: https://<project-id>.web.app>",
    "video_url": "<A6 뒤 채움: YouTube 공개 주소>",
    "repository_url": "<A6 뒤 채움: GitHub 공개 저장소 주소>",
    "testing_instructions": (
        "No login. Open the app URL in desktop Chrome.\n"
        "Fastest check, no model needed: open Judge mode (/#/judge) and press Play. It replays a recorded on-device run; no photo leaves the browser.\n"
        "Live on-device check: desktop Chrome with chrome://flags/#prompt-api-for-gemini-nano-multimodal-input set to Enabled, then Settings > Prepare on-device model. "
        "Chrome downloads the model once (about 22 GB free disk needed). Then Inspect > Pick photos. Turn the network off in DevTools to see the offline queue.\n"
        "Cloud path: switch on 'Use cloud model' on the Inspect page. Calls go through Firebase AI Logic with App Check.\n"
        "Routing log shows where each photo ran, why it moved and how many bytes left the device. The interface language is in the header."
    ),
    "submission_period_summary": "<A6 전 메인이 채움: 11/12 06:30 KST(Nov 11 1:30 PM PT) 뒤에 만든 것. 지금까지 확인된 것: bench/run-bench.mjs, 기기 측정 3회와 집계(bench/aggregate.py, README 표), 데모 영상 파이프라인 video/final/, LICENSE. app/ 코드 변경은 아직 없음>",
    "preexisting_work_disclosure": "<A6 전 메인이 채움: RULES.md '코드 시작 시점 점검' 목록(app/ 02:36~03:09 KST 생성 등)을 영어로>",
}
checks = json.load(open(checks_path, encoding="utf-8"))
texts = json.dumps(fields, ensure_ascii=False)
pkg = {
    "file": "docs/hackathons/raw/prep-2026-11-10/firebase-buildhybridai-2026/submission-package.json",
    "contest": "firebase-buildhybridai-2026",
    "task": "FB14",
    "status": "draft: 클라우드·라우터 실측(A3)·배포(A5) 전. 영상은 지금 있는 실측으로 만든 v1, A3 뒤 s06 클라우드 장면·숫자를 넣어 다시 렌더",
    "made_at": time.strftime("%Y-%m-%d %H:%M:%S KST", time.localtime()),
    "deadline": "Devpost 2026-11-30 2:00 PM PT = 2026-12-01 07:00 KST. 내부 승인함 11/29 12:00, 12/1 01:00 까지 글 수정만",
    "devpost_fields": fields,
    "files": files,
    "video_measured": {
        "duration_s": float(pr["format"]["duration"]), "width": vs["width"], "height": vs["height"], "fps": vs["r_frame_rate"],
        "integrated_lufs": render["measured"]["ebur128_integrated_lufs"], "true_peak_dbfs": render["measured"]["ebur128_true_peak_dbfs"],
        "source": "video/final/render.json (ffprobe, ebur128)",
    },
    "deploy": {"url": None, "after": "A5(메인): npx firebase-tools deploy --only hosting, 배포 뒤 curl -sI 200·새 프로필로 열기"},
    "checklist": checks["checklist"],
    "text_checks": {
        "em_dash": texts.count(EM),
        "banned_words": {w: len(re.findall(w, texts, re.I)) for w in BANNED},
        "elevator_pitch_chars": len(fields["elevator_pitch"]),
    },
    "after_approval_main": [
        "A3 뒤: bench/fb11-mac.sh -> aggregate -> description Results PENDING 채움 -> 영상 s06 을 실제 클라우드 장면으로 바꿔 재렌더(video/final, Modal render 한 번 약 10분)",
        "A5 뒤: try_it_out_url 채움, 배포 빌드 PWA 설치 가능 재확인(video/final/out/pwa-result.json 과 같은 검사)",
        "A6: YouTube 공개 업로드(final.mp4, 제목 'Dead-Zone Inspector: on-device safety checks with Firebase AI Logic'), 저장소 공개(LICENSE 확인), Devpost 칸 입력·제출·확인 화면 캡처",
    ],
    "user_minutes": "승인 한마디(약 2분). 촬영·기기 조작 없음",
}
if EM in json.dumps(pkg, ensure_ascii=False):
    raise SystemExit("em dash")
# 제출 문구 말투 검사(tools/guard/ai-tone-check.py, 종료 1이면 묶음을 쓰지 않는다). 경로는 AI_TONE_CHECK 로 바꿀 수 있다.
import subprocess, tempfile
guard = os.environ.get("AI_TONE_CHECK", os.path.expanduser("~/aidd-log/tools/guard/ai-tone-check.py"))
if not os.path.exists(guard):
    raise SystemExit(f"ai-tone-check not found: {guard}")
with tempfile.TemporaryDirectory() as td:
    tp = os.path.join(td, "devpost-fields.txt")
    with open(tp, "w", encoding="utf-8") as f:
        f.write("\n\n".join(v if isinstance(v, str) else "\n".join(v) for v in fields.values()))
    g = subprocess.run([sys.executable, "-I", guard, tp, os.path.join(repo, "submission/description-en.md"), os.path.join(repo, "submission/script-en.md")])
    if g.returncode != 0:
        raise SystemExit("ai-tone-check failed")
json.dump(pkg, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"[package] {out}: files {len(files)}, checklist {len(pkg['checklist'])}, em dash {pkg['text_checks']['em_dash']}")
