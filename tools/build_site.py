#!/usr/bin/env python3
"""בונה את תיקיית הפרסום מתוך רשימת קבצים מותרים בלבד – כל מה שלא ברשימה לא מתפרסם.
שימוש:  python tools/build_site.py _site        (בונה ובודק)
         python tools/build_site.py --verify _site   (רק בודק תיקייה קיימת)
הסקריפט קורא מהתיקייה הנוכחית וכותב רק ל-<יעד>. אם היעד קיים הוא נעצר.
קובץ שלא ברשימה המותרת וגם לא ברשימת הפנימיים עוצר את הבנייה (כדי שלא ייעלם בשקט)."""
import os, re, shutil, sys

ALLOW = [
    r'^(index\.html|accessibility\.html|pageflip\.js|banner\.jpg|logo\.png)$',
    r'^logos/[^/]+\.(png|jpe?g)$',
    r'^luach/luach\.jpg$',
    r'^mishnayot/index\.html$',
    r'^p/\d{4}/p-\d{2}\.jpg$',
]
# קבצים פנימיים שבכוונה לא מתפרסמים
INTERNAL = [r'^CLAUDE\.md$', r'^tools/', r'^\.github/', r'^\.nojekyll$', r'^\.gitignore$']
# רשת ביטחון נוספת: גם אם מישהו הרחיב את הרשימה בטעות, אלה לא יתפרסמו לעולם
NEVER = re.compile(r'(^|/)(CLAUDE\.md|tools|\.github|\.git|_site)(/|$)|\.(md|py|yml|yaml|zip|pdf|rar|7z|env)$', re.I)

def allowed(p): return any(re.match(a, p) for a in ALLOW)

def walk(root):
    for d, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in ('.git', 'node_modules', '__pycache__', '_site')]
        for f in fs: yield os.path.relpath(os.path.join(d, f), root).replace(os.sep, '/')

def verify(out):
    bad = []
    for p in walk(out):
        if not allowed(p): bad.append(f'לא ברשימה המותרת: {p}')
        if NEVER.search(p): bad.append(f'נתיב אסור לפרסום: {p}')
    return bad

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    out = os.path.abspath(args[0] if args else '_site')
    if '--verify' in sys.argv:
        bad = verify(out)
        for b in bad: print('שגיאה', b)
        print('נכשל' if bad else 'עבר', f'({len(bad)} בעיות)'); sys.exit(1 if bad else 0)
    root = os.getcwd()
    if os.path.exists(out): sys.exit(f'שגיאה: היעד כבר קיים: {out}')
    inc, exc = [], []
    for p in sorted(walk(root)):
        (inc if allowed(p) and not NEVER.search(p) else exc).append(p)
    unk = [p for p in exc if not any(re.match(i, p) for i in INTERNAL)]
    if unk:
        for p in unk[:30]: print('שגיאה: קובץ לא מסווג (לא ברשימה המותרת ולא ברשימת הפנימיים):', p)
        print(f'נכשל: {len(unk)} קבצים לא מסווגים'); sys.exit(1)
    for p in inc:
        dst = os.path.join(out, p); os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(os.path.join(root, p), dst)
    bad = verify(out)
    folders = sorted({p.split('/')[1] for p in inc if p.startswith('p/')})
    print(f'מתפרסמים {len(inc)} קבצים; לא מתפרסמים {len(exc)}.')
    print('בשורש:', ', '.join(p for p in inc if '/' not in p))
    print(f'logos: {sum(p.startswith("logos/") for p in inc)}, luach: {sum(p.startswith("luach/") for p in inc)}, mishnayot: {sum(p.startswith("mishnayot/") for p in inc)}, גיליונות: {len(folders)} ({", ".join(folders)})')
    print('לא מתפרסמים:', ', '.join(exc) or 'אין')
    for b in bad: print('שגיאה', b)
    sys.exit(1 if bad else 0)

main()
