#!/bin/bash
# 11/10 02:00 KST 이후 규정 재수집. 사용: bash tools/recheck.sh  (curl 만 사용, 가볍다)
D="$(cd "$(dirname "$0")/.." && pwd)"; T="$D/raw/recheck-$(date +%m%d-%H%M)"; mkdir -p "$T"
B=https://firebasehybridaihackathon.devpost.com
for p in "" /details/dates /rules /resources /updates /forum_topics /details/prizes /details/judges /project-gallery; do
  n=$(echo "page$p"|tr '/' '_'); curl -sL -m 30 -A "Mozilla/5.0" -o "$T/$n.html" "$B$p"
done
python3 -I - "$T" <<'P'
import re,html,sys,glob
for f in glob.glob(sys.argv[1]+'/*.html'):
    s=open(f).read(); s=re.sub(r'<(script|style)[\s\S]*?</\1>','',s); s=re.sub(r'<br\s*/?>|</(p|li|h\d|div|tr)>','\n',s)
    t=html.unescape(re.sub(r'<[^>]+>','',s)); t=re.sub(r'[ \t]+',' ',t); t=re.sub(r'\n\s*\n+','\n',t)
    open(f[:-5]+'.txt','w').write(t)
P
for n in rules main; do :; done
diff <(cat "$D/raw/text_rules.txt") "$T/page_rules.txt" >/dev/null && echo "규정: 변화 없음" || echo "규정: 바뀜 → $T/page_rules.txt"
diff "$D/raw/text_main.txt" "$T/page.txt" | head -80
echo "저장: $T"
