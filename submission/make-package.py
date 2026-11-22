"""FB14 제출 묶음(승인함) 만들기. Devpost 칸 문구(영어)·파일 sha256·점검표를 한 JSON 으로.
  python3 -I submission/make-package.py <repo> <출력 json> <점검 결과 json>
숫자는 이 스크립트가 적지 않는다: 문구는 submission/description-en.md 에서 [[k: ...]]·[[src: ...]] 주석과 HTML 주석만 빼서 옮기고,
길이·해상도·음량은 video/final/render.json(ffprobe·ebur128 실측), sha256 은 파일에서 직접 잰다. 점검표 판정은 <점검 결과 json> 에서 받는다.
배포 주소·저장소·YouTube 는 승인(A5·A6) 뒤 메인이 채울 자리로 둔다.
11-17: 배포 주소는 FB-A5(11-16, aidd-log deployed-1116.json) 값을 넣는다. 영상은 v1(out/final.mp4, render.json)을 기본 칸에 두고,
v2(out-v2/final-v2.mp4, out-v2/render.json)가 있으면 video_candidates 에 함께 적는다(고르기는 사용자, FB-A6a).
기간 중 작업·기존 작업 칸은 description-en.md 'Built during the submission period' 절에서 옮긴다.
11-17 밤: router 36장 완료. v2 폴더는 FB_V2_DIR(기본 video/final/out-v2)로 바꿀 수 있다. 승인 해시에 묶인 out-v2/final-v2.mp4 를 덮지 않고
새 폴더에 다시 렌더한 판을 묶음에 넣을 때 쓴다(job-v2.sh 세 번째 인자와 같은 폴더).
11-18: s06 숫자 줄을 36장 판으로 다시 렌더한 video/final/out-v2b 를 기본값으로 바꿨다(옛 out-v2 a247dc8a 는 23장 숫자라 묶음에 넣지 않는다).
11-18 새벽: v2b 앞에 서비스 소개 s00_intro(RULES 6)를 넣은 video/final/out-v2c 를 기본값으로(v2b 5759699a 는 첫 장면 설명이 없어 묶음에 넣지 않는다).
v2 칸 설명·상태 문구는 v2 폴더가 out-v2c 일 때 소개 장면을 적는다.
11-18: README 첫 그림 docs/img/hybrid-flow.png 를 36장 3조건 판으로 다시 뽑았다(원본 .archify/explainer-fb-hybrid-20261118-1, 내보내기 docs/img/export-png.mjs).
그림 파일도 묶음 files 에 넣고, README·그림 원본 HTML 에 '측정 전' 낡은 문구(STALE)가 있으면 묶음을 쓰지 않는다.
11-22: 라우터 고치기(11-20 채택) 반영. 머리 숫자는 새 35장(bench/summary-cc2.json), 옛 36장은 둘째 표. 영상 기본 v2 폴더를 out-v2d
(s06 새 35장 심사용 재생·숫자 줄, 브랜드 제목 줄·끝 카드)로, 배포 후보를 app/dist-raise1122 로. 설명문 숫자 검사(submission/check-numbers.py)가
FAIL 이면 묶음을 쓰지 않는다. 옛 규칙 문장(STALE_1120: 'did not change the router after seeing', 'It is not in these numbers')도 막는다.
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
V2_DIR = os.environ.get("FB_V2_DIR", "video/final/out-v2d")
V2C = V2_DIR.rstrip("/").endswith(("out-v2c", "out-v2d"))
V2D = V2_DIR.rstrip("/").endswith("out-v2d")
V2 = f"{V2_DIR}/final-v2.mp4"
has_v2 = os.path.exists(os.path.join(repo, V2))
files = []
for rel, what in (("video/final/out/final.mp4", "demo video candidate v1 (YouTube upload, A6; v1/v2 user choice FB-A6a)"),
                  *(((V2, "demo video candidate v2 (" + ("v2d: brand title and end card, s06 replays the Nov 20 router run on 35 new photos; " if V2D else "") + ("opens with a 12 s service intro and flow; " if V2C else "") + "s06 judge-mode replay with the recorded cloud steps; YouTube upload, A6; v1/v2 user choice FB-A6a)"),) if has_v2 else ()),
                  ("video/final/out/preview.png", "thumbnail 3:2 (Devpost image gallery first)"),
                  ("README.md", "repository README (GitHub top page, A6)"),
                  ("bench/summary-cc2.json", "numbers source for the 35-photo set (Nov 20, current router)"),
                  ("bench/summary.json", "numbers source for the earlier 36-photo set"),
                  ("docs/img/hybrid-flow.png", "README first image (archify explainer docs/img/hybrid-flow.html, exported by docs/img/export-png.mjs)"),
                  ("submission/description-en.md", "About the project source (notes stripped below)"), ("submission/script-en.md", "video script, narration source"),
                  ("video/final/out/v0.mp4", "v0 comparison only, not for upload")):
    p = os.path.join(repo, rel)
    files.append({"path": rel, "abs": p, "bytes": os.path.getsize(p), "sha256": sha(p), "what": what})


def measured(render_rel, video_rel):
    r = json.load(open(os.path.join(repo, render_rel), encoding="utf-8"))
    f = r["measured"]["ffprobe"]
    v = next(s for s in f["streams"] if s["codec_type"] == "video")
    p = os.path.join(repo, video_rel)
    return {"file": video_rel, "bytes": os.path.getsize(p), "sha256": sha(p),
            "duration_s": float(f["format"]["duration"]), "width": v["width"], "height": v["height"], "fps": v["r_frame_rate"],
            "integrated_lufs": r["measured"]["ebur128_integrated_lufs"], "true_peak_dbfs": r["measured"]["ebur128_true_peak_dbfs"],
            "source": f"{render_rel} (ffprobe, ebur128)"}


video_candidates = {"v1": measured("video/final/render.json", "video/final/out/final.mp4")}
if has_v2:
    video_candidates["v2"] = measured(f"{V2_DIR}/render.json", V2)
# 기간 중 작업 절: 첫 문단은 기존 작업 공개, 글머리 줄은 기간 중 만든 것(주석은 위 strip_notes 로 이미 빠짐)
m = re.search(r"^## Built during the submission period\n(.*?)(?=^## |\Z)", desc, flags=re.S | re.M)
period = m.group(1).strip() if m else ""
period_intro = period.split("\n\n", 1)[0].strip() if period else ""
period_list = "\n".join(l for l in period.splitlines() if l.startswith("- ")) if period else ""

fields = {
    "project_name": "Dead-Zone Inspector",
    "elevator_pitch": "Safety checklists for basements with no signal: Gemini Nano in Chrome answers first, and the cloud checks only the photos the router sends.",
    "about_the_project_md": body,
    "built_with": ["firebase-ai-logic", "gemini-nano", "gemini", "chrome-prompt-api", "firebase-app-check", "firebase-hosting", "typescript", "vite", "pwa"],
    "platforms": ["Web (Chrome)"],
    "try_it_out_url": "https://dead-zone-inspector.web.app",
    "video_url": "<A6 뒤 채움: YouTube 공개 주소>",
    "repository_url": "<A6 뒤 채움: GitHub 공개 저장소 주소>",
    "testing_instructions": (
        "No login. Open the app URL in desktop Chrome.\n"
        "Fastest check, no model needed: open Judge mode (/#/judge) and press Play. It replays a recorded router run on held-out photos, cloud steps included. No photo leaves the browser and no model is called.\n"
        "Live on-device check: desktop Chrome with chrome://flags/#prompt-api-for-gemini-nano-multimodal-input set to Enabled, then Settings > Prepare on-device model. "
        "Chrome downloads the model once (about 22 GB free disk needed). Then Inspect > Pick photos. Turn the network off in DevTools to see the offline queue.\n"
        "Cloud path: switch on 'Use cloud model' on the Inspect page. Calls go through Firebase AI Logic with App Check.\n"
        "Routing log shows where each photo ran, why it moved and how many bytes left the device. The interface language is in the header."
    ),
    "submission_period_summary": period_list or "<description-en.md 에 'Built during the submission period' 절이 없음>",
    "preexisting_work_disclosure": period_intro or "<description-en.md 에 'Built during the submission period' 절이 없음>",
}
checks = json.load(open(checks_path, encoding="utf-8"))
# 11-22: 설명문 숫자 검사(summary.json + summary-cc2.json 키). FAIL 이면 묶음을 쓰지 않는다
import subprocess
_cn = subprocess.run([sys.executable, "-I", os.path.join(repo, "submission/check-numbers.py"), os.path.join(repo, "bench/summary.json"),
                      os.path.join(repo, "submission/description-en.md"), os.path.join(repo, "submission/script-en.md")], capture_output=True, text=True)
numbers_check = _cn.stdout.strip().splitlines()[-1] if _cn.stdout.strip() else _cn.stderr[-300:]
if _cn.returncode != 0:
    raise SystemExit("check-numbers failed:\n" + _cn.stdout[-2000:])
# README 와 첫 그림 원본(HTML)에 남은 측정 전 문구. 11-14 그림의 'not measured yet'·'no numbers yet' 이 11-18 까지 남았던 일 재발 방지
STALE = re.compile(r"not measured yet|no numbers yet|not yet measured|have no numbers|wait for the Firebase cloud setup"
                   # 11-22: 라우터 규칙을 바꾼 뒤 사실이 아니게 된 문장
                   r"|did not change the router after seeing|It is not in these numbers|All 3 high-risk problems the router missed came from (?:those|that)", re.I)
stale = {rel: len(STALE.findall(open(os.path.join(repo, rel), encoding="utf-8").read()))
         for rel in ("README.md", "docs/img/hybrid-flow.html", "submission/description-en.md")}
if any(stale.values()):
    raise SystemExit(f"stale measurement phrases: {stale}")
texts = json.dumps(fields, ensure_ascii=False)
pkg = {
    "file": "docs/hackathons/raw/prep-2026-11-10/firebase-buildhybridai-2026/submission-package.json",
    "contest": "firebase-buildhybridai-2026",
    "task": "FB14",
    "status": ("draft(11-22): 라우터 고치기(11-20 채택, 강한 모델 무응답 때 기기 고위험 문제 유지·Person checks) 반영. 머리 숫자는 새 35장(summary-cc2.json: router 항목 33/35·고위험 놓침 1/10·오경보 3/18, cloud_only 31/35·3/10·1/18), "
               "옛 36장(summary.json)은 README 둘째 표·설명문 Earlier set. README·첫 그림·설명문·대본·영상 s06 숫자와 심사용 재생(새 35장 기록) 갱신, 브랜드 키트(mark-1b) 적용. "
               f"영상 v2 후보는 {V2_DIR}/final-v2.mp4" + ("(11-22 v2d: s06 새 35장 재생·숫자 줄, 브랜드 제목 줄·끝 카드, 맨 앞 서비스 소개 유지). out-v2c 39a0b39d 는 옛 36장 s06 이라 쓰지 않는다" if V2D else "") + ". "
               "공개 주소는 FB-A5 판이라 설명문의 새 규칙·Judge mode 35장 재생·브랜드는 FB-A5b 재배포(dist-raise1122) 뒤에야 공개 주소와 같다. 저장소·YouTube 는 A6 전"),
    "made_at": time.strftime("%Y-%m-%d %H:%M:%S KST", time.localtime()),
    "deadline": "Devpost 2026-11-30 2:00 PM PT = 2026-12-01 07:00 KST. 내부 승인함 11/29 12:00, 12/1 01:00 까지 글 수정만",
    "devpost_fields": fields,
    "files": files,
    "video_measured": {
        "duration_s": float(pr["format"]["duration"]), "width": vs["width"], "height": vs["height"], "fps": vs["r_frame_rate"],
        "integrated_lufs": render["measured"]["ebur128_integrated_lufs"], "true_peak_dbfs": render["measured"]["ebur128_true_peak_dbfs"],
        "source": "video/final/render.json (ffprobe, ebur128)",
    },
    "video_candidates": video_candidates,
    "deploy": {"url": fields["try_it_out_url"],
               "deployed": "FB-A5 2026-11-16 21:47 KST, app/dist(파일 목록 해시 0dda13d9fd4a3c3b). 기록 aidd-log deployed-1116.json",
               "next": os.environ.get("FB_DEPLOY_NEXT", "FB-A5b(승인 뒤): app/dist-raise1122(새 35장 재생·브랜드·11-20 규칙, 목록 해시는 aidd-log router-apply-1122.json)을 같은 명령(firebase deploy --only hosting --project dead-zone-inspector)으로, 뒤에 공개 주소 파일 대조·#/judge 35줄·PWA 검사. dist-raise1117(cf5f3667fb6b1c2f, 옛 36장 재생·옛 규칙)·dist-raise1116 은 쓰지 않는다")},
    "checklist": checks["checklist"],
    "text_checks": {
        "em_dash": texts.count(EM),
        "banned_words": {w: len(re.findall(w, texts, re.I)) for w in BANNED},
        "elevator_pitch_chars": len(fields["elevator_pitch"]),
        "stale_measure_phrases": stale,
        "check_numbers": numbers_check,
    },
    "after_approval_main": [
        "FB-A6a(사용자): 영상 v1/v2 고르기. v2 는 s06 이 심사용 재생(클라우드 단계 기록), v1 은 코드 카드와 측정 빌드 알림 줄. v2 를 고르면 FB-A5b 재배포가 먼저(규정 :126)" + (". v2(v2c)는 맨 앞 서비스 소개가 있고 v1 은 없다(RULES 6 미충족)" if V2C else ""),
        "FB-A5b(승인 뒤): 재배포, 공개 주소 파일 대조·#/judge 재생·PWA 설치 가능(video/template/pwa-check/cdp-check.mjs) 다시 확인",
        "A6: YouTube 공개 업로드(고른 영상, 제목 'Dead-Zone Inspector: on-device safety checks with Firebase AI Logic'), 저장소 공개(LICENSE, app/firebase-config.json·app/appcheck-config.json 제외 여부), video_url·repository_url 채움, Devpost 칸 입력·제출·확인 화면 캡처",
    ],
    "user_minutes": "영상 v1/v2 고르기(FB-A6a)와 승인 한마디(약 2분). 촬영·기기 조작 없음",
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
    g = subprocess.run([sys.executable, "-I", guard, tp, os.path.join(repo, "README.md"), os.path.join(repo, "submission/description-en.md"), os.path.join(repo, "submission/script-en.md")])
    if g.returncode != 0:
        raise SystemExit("ai-tone-check failed")
json.dump(pkg, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"[package] {out}: files {len(files)}, checklist {len(pkg['checklist'])}, em dash {pkg['text_checks']['em_dash']}")
