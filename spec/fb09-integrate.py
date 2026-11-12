"""FB09 미리 만든 코드를 agy(FB08) 의 app/ 에 합치는 기계적 단계(Claude 작성 11-12).

기본은 미리 보기(아무것도 안 씀). --apply 일 때만 쓴다. 손으로 할 단계는 끝에 목록으로 찍는다(spec/fb09-plan.md 8절).
  python3 -I spec/fb09-integrate.py [--repo /Users/g1mn/work/firebase-2026] [--apply] [--force-types]

하는 일
  1. app/src/inference/types.ts 가 spec/agy-pwa.md 1.3 원문과 같은지(공백 정규화) 본다. 다르면 멈춘다(--force-types 로 덮어쓰기).
  2. spec/fb09-src/app 의 파일을 app/ 에 복사한다. types.ts 말고 이미 있는 파일이 내용이 다르면 멈춘다.
  3. spec/fb09-strings.json 의 키를 app/src/locales/<10개>.json 에 없는 것만 더한다. 이미 있고 값이 다르면 목록만 찍는다.
  4. app/src/router/index.ts 의 activeRouter 한 줄을 selfCheckRouter 로 바꾼다(줄을 못 찾으면 손 단계로).
"""

import argparse
import json
import os
import re
import sys

LOCALES = ["en", "ko", "ja", "zh-CN", "zh-TW", "es", "fr", "de", "pt-BR", "vi"]


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def norm(s):
    s = re.sub(r"//[^\n]*", "", s)
    return re.sub(r"\s+", " ", s).strip()


def spec_types(repo):
    s = read(os.path.join(repo, "spec", "agy-pwa.md"))
    m = re.search(r"### 1\.3 [^\n]*\n\n```ts\n(.*?)```", s, re.S)
    if not m:
        raise SystemExit("spec/agy-pwa.md 1.3 코드 블록을 못 찾음")
    return m.group(1)


def plan(repo, force_types):
    app = os.path.join(repo, "app")
    stage = os.path.join(repo, "spec", "fb09-src", "app")
    acts, stops, manual, notes = [], [], [], []
    if not os.path.isdir(os.path.join(app, "src")):
        return acts, ["app/src 없음(FB08 결과 전)"], manual, notes
    tpath = os.path.join(app, "src", "inference", "types.ts")
    staged_types = os.path.join(stage, "src", "inference", "types.ts")
    types_done = os.path.exists(tpath) and read(tpath) == read(staged_types)
    if not os.path.exists(tpath):
        stops.append("app/src/inference/types.ts 없음")
    elif types_done:
        notes.append("types.ts 는 이미 FB09 판")
    elif norm(read(tpath)) != norm(spec_types(repo)) and not force_types:
        stops.append("app/src/inference/types.ts 가 spec 1.3 과 다름(agy 가 바꿨다). 차이를 읽고 --force-types 또는 손으로")
    for root, _, files in os.walk(stage):
        for f in files:
            src = os.path.join(root, f)
            rel = os.path.relpath(src, stage)
            dst = os.path.join(app, rel)
            if rel == os.path.join("src", "inference", "types.ts"):
                if not types_done:
                    acts.append(("copy", src, dst))
            elif os.path.exists(dst):
                if read(dst) != read(src):
                    stops.append(f"app/{rel} 가 이미 있고 내용이 다름(agy 파일과 겹침)")
            else:
                acts.append(("copy", src, dst))
    strings = json.load(open(os.path.join(repo, "spec", "fb09-strings.json"), encoding="utf-8"))["keys"]
    for loc in LOCALES:
        lp = os.path.join(app, "src", "locales", f"{loc}.json")
        if not os.path.exists(lp):
            stops.append(f"app/src/locales/{loc}.json 없음")
            continue
        cur = json.load(open(lp, encoding="utf-8"))
        add = {k: v[loc] for k, v in strings.items() if k not in cur}
        for k, v in strings.items():
            if k in cur and cur[k] != v[loc]:
                notes.append(f"{loc}.json {k}: 이미 있음(그대로 둠)")
        if add:
            acts.append(("locale", lp, add))
    ip = os.path.join(app, "src", "router", "index.ts")
    if os.path.exists(ip):
        s = read(ip)
        m = re.search(r"^export const activeRouter\s*:\s*Router\s*=\s*[^;\n]+;?\s*$", s, re.M)
        if m:
            acts.append(("router", ip, m.group(0)))
        else:
            manual.append("app/src/router/index.ts 에서 activeRouter 줄을 못 찾음: selfCheckRouter 로 손으로 바꾼다")
    else:
        manual.append("app/src/router/index.ts 없음: activeRouter 를 어디서 고르는지 agy 코드에서 찾는다")
    manual += [
        "백엔드에 privacy 지시문: prompts.ts 표에 'privacy' = src/router/privacy.ts PRIVACY_PROMPT(text, schema), 응답 검증은 privacy 면 Verdict 검사를 건너뛰고 verdict null·raw 그대로",
        "백엔드 bytesOutText 정의 확인: 사진에서 나온 글(text_only 의 text)만 센다. 고정 지시문 글은 세지 않는다(bench/SCHEMA.md·README 한 줄)",
        "#/bench 화면: mountBench(root, { backend, router: selfCheckRouter, prepare, setCloud }, t)",
        "#/demo 화면(탐색줄에 안 보임): public/demo/demo.json(dzi-demo/1) + mountDemo(root, { plan, judgeOne, recorded }, t). 기기 모델이 없으면 judgeOne 은 심사용 기록 재생",
        "배너 banner.noApi 옆에 flagCopyButton(document, t)",
        "점검 화면의 대기(needs_network) 건: online 이벤트 때 selfCheckRouter.resume(prev, photo, backend, opts)",
        "라우팅 기록 화면: RouteStep.reasons(키 log.reasons)·prompt privacy(키 route.privacyCheck)·b(키 route.selfCheck), text_only 건에 privacy.textOnly, 결과 화면에 privacy.notMeasured 한 줄",
        "규정 11-12 02:00 원문: 'All of your app's AI inference must go through Firebase AI Logic' -> PromptApiDirectBackend 는 개발 서버 전용으로 막고 배포 빌드에서 빼기(import.meta.env.DEV 분기)",
        "결과 화면 배지: pending 이 none 이 아니면 badge.provisional",
    ]
    return acts, stops, manual, notes


def apply(acts):
    for kind, a, b in acts:
        if kind == "copy":
            os.makedirs(os.path.dirname(b), exist_ok=True)
            with open(a, "rb") as f:
                data = f.read()
            with open(b, "wb") as f:
                f.write(data)
        elif kind == "locale":
            cur = json.load(open(a, encoding="utf-8"))
            cur.update(b)
            with open(a, "w", encoding="utf-8") as f:
                f.write(json.dumps(cur, ensure_ascii=False, indent=2) + "\n")
        elif kind == "router":
            s = read(a)
            new = "export const activeRouter: Router = selfCheckRouter;"
            s = s.replace(b, new, 1)
            if "from './self_check'" not in s:
                s = "import { selfCheckRouter } from './self_check';\n" + s
            with open(a, "w", encoding="utf-8") as f:
                f.write(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--force-types", action="store_true")
    a = ap.parse_args()
    acts, stops, manual, notes = plan(a.repo, a.force_types)
    for kind, x, y in acts:
        if kind == "copy":
            print(f"복사 {os.path.relpath(y, a.repo)}")
        elif kind == "locale":
            print(f"언어 {os.path.relpath(x, a.repo)} 키 {len(y)}개 더함")
        else:
            print(f"라우터 {os.path.relpath(x, a.repo)}: '{y.strip()}' -> selfCheckRouter")
    for n in notes:
        print(f"참고 {n}")
    if stops:
        for s in stops:
            print(f"멈춤 {s}")
        return 3
    if a.apply:
        apply(acts)
        print(f"적용 {len(acts)}건")
    else:
        print("미리 보기(--apply 로 적용)")
    print("손 단계:")
    for m in manual:
        print(f"- {m}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
