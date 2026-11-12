"""규정 재수집본에서 RULES.md 미공개 칸에 들어갈 원문 줄을 뽑는다(FB05 (1), 11/12 02:00 뒤).
사용: python3 -I tools/rules-fields.py raw/recheck-1112-XXXX
      (폴더 안 page_rules.txt·page.txt·page_details_prizes.txt 를 읽는다. 원문 줄과 줄 번호만 출력, 해석은 사람이)
미공개 문구가 그대로면 첫 줄에 '여전히 미공개'를 찍고 종료 코드 3."""
import os
import re
import sys

FIELDS = [
    ("배점", r"\bweight|\bpercent\b|\d+\s?%|\bpoints?\b|\bscor(e|ed|ing)\b"),
    ("영상 길이", r"\bvideos?\b|\bminutes?\b|\byoutube\b|\bvimeo\b|\bdemo(nstrat\w*)?\b"),
    ("저장소 의무", r"\brepositor\w*|\bgithub\b|\bsource code\b|\bopen source\b|\bpublic(ly)?\b|\blicen[cs]e\b"),
    ("팀 인원", r"\bteams?\b|\bmembers?\b|\bindividuals?\b|\bup to \w+\b"),
    ("제3자 자료", r"\bthird[- ]part\w*|\bconsent\b|\breleases?\b|\bphotograph\w*|\blikeness\b|\bintellectual property\b"),
    ("보너스 과제", r"\bbonus\b"),
    ("제외 국가", r"\bexclud\w*|\bembargo\w*|\bsanction\w*|\bQuebec\b|\bCuba\b|\bIran\b|\bCrimea\b|\bresidents?\b"),
    ("하이브리드 의무", r"\bhybrid\b|\bon-device\b|\bAI Logic\b|\bFirebase\b"),
    ("제출 양식", r"\bsubmission requirements?\b|\bsubmit\w*|\btext description\b|\bURL\b|\btesting\b"),
    ("개발 기간", r"\bcreated\b|\bbuilt\b|\bnew projects?\b|\bexisting\b|\bprior to\b"),
]
NOT_YET = "not yet available"


def main():
    d = sys.argv[1]
    files = [f for f in ("page_rules.txt", "page.txt", "page_details_prizes.txt") if os.path.exists(os.path.join(d, f))]
    rules = open(os.path.join(d, "page_rules.txt"), encoding="utf-8").read() if "page_rules.txt" in files else ""
    if NOT_YET in rules:
        print("여전히 미공개: page_rules.txt에 '%s' 그대로 (%s)" % (NOT_YET, d))
        sys.exit(3)
    for f in files:
        lines = open(os.path.join(d, f), encoding="utf-8").read().splitlines()
        for name, pat in FIELDS:
            hits = [(i + 1, ln.strip()) for i, ln in enumerate(lines) if re.search(pat, ln, re.I) and len(ln.strip()) > 20]
            if hits:
                print("== %s / %s (%d줄)" % (f, name, len(hits)))
                for n, ln in hits[:12]:
                    print("  %5d: %s" % (n, ln[:300]))


if __name__ == "__main__":
    main()
