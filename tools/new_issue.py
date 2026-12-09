#!/usr/bin/env python3
"""הוספת גיליון חדש לאתר.
שימוש: python3 tools/new_issue.py <PDF> <מספר> <תאריך לועזי dd.mm.yy> "<תאריך עברי>"
דוגמה: python3 tools/new_issue.py 1082.pdf 1082 11.12.26 'א׳ בטבת'
הסקריפט: מייצר תמונות עמודים ב-p/<מספר>/, מוסיף את הגיליון לראש רשימת ISS,
ומעדכן את השערים בראש האתר, התווית, ומספר הגיליונות. את הכתבות (ART) ואת המודעות (ADS)
צריך לעדכן ידנית אחרי קריאת הגיליון."""
import re, subprocess, sys, os, glob
pdf, n, d, h = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(root, 'p', n); os.makedirs(out, exist_ok=True)
subprocess.run(['pdftoppm','-jpeg','-jpegopt','quality=68','-scale-to-x','820','-scale-to-y','-1',pdf,os.path.join(out,'p')],check=True)
pages = len(glob.glob(os.path.join(out,'p-*.jpg')))
# pdftoppm pads to 2 digits only when needed; normalise to p-01.jpg style
for f in glob.glob(os.path.join(out,'p-*.jpg')):
    k=int(re.findall(r'p-(\d+)\.jpg',f)[0]); g=os.path.join(out,f'p-{k:02d}.jpg')
    if f!=g: os.rename(f,g)
ix = os.path.join(root,'index.html'); s = open(ix,encoding='utf-8').read()
old = re.search(r"const ISS=\[\n \{n:(\d+),",s).group(1)
assert old!=n, 'הגיליון כבר קיים'
hj = h.replace("'","\\'")
s = s.replace("const ISS=[\n", f"const ISS=[\n {{n:{n},p:{pages},d:'{d}',h:'{hj}'}},\n",1)
s = s.replace(f'data-open="{old}"', f'data-open="{n}"')
prev = re.findall(r"\{n:(\d+),p:", s)[:3]  # newest three
c1,c2,c3 = prev[0],prev[1],prev[2]
s = re.sub(r'<button class="c3".*?</button>\n\s*<button class="c2".*?</button>\n\s*<button class="c1".*?</button>',
  f'<button class="c3" data-open="{c3}" aria-label="גיליון {c3}"><img src="p/{c3}/p-01.jpg" alt="שער גיליון {c3}"></button>\n      '
  f'<button class="c2" data-open="{c2}" aria-label="גיליון {c2}"><img src="p/{c2}/p-01.jpg" alt="שער גיליון {c2}"></button>\n      '
  f'<button class="c1" data-open="{c1}" aria-label="גיליון {c1}"><img src="p/{c1}/p-01.jpg" alt="שער גיליון {c1}"></button>', s, flags=re.S)
s = re.sub(r'<span class="tag">גיליון \d+ · [^<]*</span>', f'<span class="tag">גיליון {n} · {h}</span>', s)
s = s.replace(f'<li><strong>{old}</strong><span>גיליונות עד היום</span></li>', f'<li><strong>{n}</strong><span>גיליונות עד היום</span></li>')
s = s.replace(f'<strong>{old} גיליונות</strong>', f'<strong>{n} גיליונות</strong>')
s = s.replace(f'מתוך גיליון {old}.', f'מתוך גיליון {n}.')
open(ix,'w',encoding='utf-8').write(s)
print(f'גיליון {n}: {pages} עמודים נוספו. עכשיו לעדכן ART ו-ADS ב-index.html.')
