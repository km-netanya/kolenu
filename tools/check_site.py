#!/usr/bin/env python3
"""בדיקות לפני פרסום – אתר קולנו.
שימוש: python tools/check_site.py [--no-browser] [תיקייה]   (ברירת מחדל: התיקייה הנוכחית)
קוד יציאה 1 אם יש שגיאה. הסקריפט לא כותב קבצים בפרויקט."""
import functools, glob, hashlib, http.server, json, os, re, subprocess, sys, threading
from html.parser import HTMLParser
from datetime import datetime
from zoneinfo import ZoneInfo

ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
NO_BROWSER = '--no-browser' in sys.argv
ROOT = os.path.abspath(ARGS[0]) if ARGS else os.getcwd()
errors, warns = [], []
def err(g, m): errors.append(f'[{g}] {m}')
def warn(g, m): warns.append(f'[{g}] {m}')
def rel(p): return os.path.relpath(p, ROOT).replace(os.sep, '/')
def files():
    for d, ds, fs in os.walk(ROOT):
        ds[:] = [x for x in ds if x not in ('.git', 'node_modules', '__pycache__')]
        for f in fs: yield rel(os.path.join(d, f))
ALL = sorted(files())

try:
    from PIL import Image
except ImportError:
    print('שגיאה [סביבה] Pillow לא מותקן'); sys.exit(1)

JS = r'''const fs=require("fs"),vm=require("vm");const s=fs.readFileSync("index.html","utf8");
const grab=n=>{const k="const "+n+"=";const i=s.indexOf(k);if(i<0)return null;const j=s.indexOf("];",i);
return vm.runInNewContext("("+s.slice(i+k.length,j+1)+")")};
console.log(JSON.stringify({ISS:grab("ISS"),ART:grab("ART"),WK:grab("WK"),ADS:grab("ADS"),LG:grab("LG")}))'''
try:
    D = json.loads(subprocess.run(['node', '-e', JS], capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    ISS, ART, WK, ADS, LG = (D[k] or [] for k in ('ISS', 'ART', 'WK', 'ADS', 'LG'))
    N = ISS[0]['p']; LATEST = ISS[0]['n']
except Exception as e:
    print('שגיאה [נתונים] לא ניתן לקרוא את נתוני האתר מ-index.html:', str(e)[:150]); sys.exit(1)

# 3. קבצים אסורים
for f in ALL:
    ext = os.path.splitext(f)[1].lower()
    if ext in ('.zip', '.rar', '.7z') or (ext == '.pdf' and not f.startswith('downloads/')):
        err('אסור', f'קובץ לא מורשה במאגר: {f}')

# 4. תמונות יתומות (כל סוג תמונה, כולל אותיות גדולות)
IMG = re.compile(r'\.(jpe?g|png|gif|webp|svg|bmp|tiff?)$', re.I)
OK_IMG = [r'^p/\d{4}/p-\d{2}\.jpg$', r'^luach/luach\.jpg$', r'^logos/[^/]+\.(png|jpe?g)$', r'^(banner\.jpg|logo\.png)$']
IMAGES = [f for f in ALL if IMG.search(f)]
for f in IMAGES:
    if not any(re.match(p, f) for p in OK_IMG): err('יתומה', f'תמונה מחוץ למקום המורשה: {f}')
for f in ALL:
    if re.match(r'^p/\d{4}/', f) and not re.match(r'^p/\d{4}/p-\d{2}\.jpg$', f):
        err('יתומה', f'קובץ לא צפוי בתיקיית גיליון: {f}')

# 2. מספר עמודים מול תיקייה
nums = [i['n'] for i in ISS]
if nums != sorted(set(nums), reverse=True): err('גיליונות', 'ISS לא ממוין מהחדש לישן או שיש כפילות')
for i in ISS:
    got = sorted(f for f in ALL if re.match(rf'^p/{i["n"]}/p-\d{{2}}\.jpg$', f))
    want = [f'p/{i["n"]}/p-{k:02d}.jpg' for k in range(1, i['p'] + 1)]
    if got != want: err('עמודים', f'גיליון {i["n"]}: ברשימה {i["p"]} עמודים, בתיקייה {len(got)} (חסרים: {sorted(set(want)-set(got))[:3]})')
for d in glob.glob(os.path.join(ROOT, 'p', '*', '')):
    n = os.path.basename(os.path.dirname(d))
    if n.isdigit() and int(n) not in nums: err('עמודים', f'תיקיית גיליון {n} שאינה ב-ISS')

# 1. פענוח מלא של כל קובץ תמונה – בלי דילוג
checked = 0
for f in IMAGES:
    checked += 1
    path = os.path.join(ROOT, f)
    try:
        if os.path.getsize(path) == 0: err('תמונה', f'{f}: קובץ ריק'); continue
        if f.lower().endswith('.svg'): continue
        with Image.open(path) as im: fmt = im.format
        with Image.open(path) as im: im.load(); w, h = im.size
        if re.match(r'^p/\d{4}/', f):
            if fmt != 'JPEG' or w != 820 or h < 600: err('תמונה', f'{f}: {fmt} {w}x{h}')
            elif open(path, 'rb').read()[-2:] != b'\xff\xd9': err('תמונה', f'{f}: חסר סימן סיום JPEG')
    except Exception as e: err('תמונה', f'{f}: {str(e)[:70]}')
# אזהרה: שני עמודים זהים בדיוק באותו גיליון
for i in ISS:
    seen = {}
    for k in range(1, i['p'] + 1):
        fp = os.path.join(ROOT, f'p/{i["n"]}/p-{k:02d}.jpg')
        if os.path.exists(fp):
            h = hashlib.sha256(open(fp, 'rb').read()).hexdigest()
            if h in seen: warn('עמודים', f'גיליון {i["n"]}: עמוד {k} זהה בדיוק לעמוד {seen[h]}')
            seen.setdefault(h, k)
if checked != len(IMAGES): err('תמונה', f'נבדקו {checked} מתוך {len(IMAGES)} תמונות')

# 5. מספרי עמודים בנתונים
for name, pages in (('ART', [a['pg'] for a in ART]), ('WK', [w['pg'] for w in WK]), ('ADS', ADS)):
    bad = [p for p in pages if not (isinstance(p, int) and 1 <= p <= N)]
    if bad: err('נתונים', f'{name}: עמודים מחוץ ל-1..{N}: {bad}')
if len(set(ADS)) != len(ADS): err('נתונים', 'ADS: עמוד כפול')
if set(ADS) & {w['pg'] for w in WK}: err('נתונים', 'ADS ו-WK חופפים')
if ART and not ART[0].get('big'): err('נתונים', 'הכתבה הראשונה ב-ART חייבת big:1')
if ADS and len(ADS) != 13: warn('נתונים', f'ADS מכיל {len(ADS)} עמודים (הנוהל: 13)')
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
vs = re.findall(r'luach/luach\.jpg(\?v=\d+)?', html)
if not vs or any(v != f'?v={LATEST}' for v in vs): err('נתונים', f'גרסת הלוח (?v=) חייבת להיות {LATEST}: נמצא {vs}')
today = datetime.now(ZoneInfo('Asia/Jerusalem')).strftime('%Y-%m-%d')
for w in WK:
    if 'end' in w and w['end'] < today: warn('נתונים', f'פריט שפג תוקפו (עד {w["end"]}): {w["t"]}')

# 6. קישורים פנימיים
class P(HTMLParser):
    def __init__(s): super().__init__(); s.refs = []; s.ids = set()
    def handle_starttag(s, t, a):
        a = dict(a)
        if a.get('id'): s.ids.add(a['id'])
        for k in ('src', 'href', 'poster'):
            if a.get(k): s.refs.append(a[k])
links = 0
for page in [f for f in ALL if f.endswith('.html')]:
    p = P(); p.feed(open(os.path.join(ROOT, page), encoding='utf-8').read())
    for r in p.refs:
        if re.match(r'^(https?:|//|mailto:|tel:|javascript:|data:)', r): continue
        links += 1; path, _, frag = r.partition('#'); path = path.split('?')[0]
        if path:
            if rel(os.path.normpath(os.path.join(ROOT, os.path.dirname(page), path))) not in ALL: err('קישור', f'{page}: {r} לא קיים')
        elif frag and frag not in p.ids: err('קישור', f'{page}: עוגן #{frag} לא קיים')
for m in re.findall(r'data-open="(\d+)"', html):
    if int(m) not in nums: err('קישור', f'data-open="{m}" לא קיים ב-ISS')
for l in LG:
    if f'logos/{l["f"]}' not in ALL: err('קישור', f'לוגו חסר: {l["f"]}')

# 7. JSON
js = [f for f in ALL if f.endswith('.json')]
for f in js:
    try: json.load(open(os.path.join(ROOT, f), encoding='utf-8'))
    except Exception as e: err('JSON', f'{f}: {str(e)[:70]}')

# 8. בדיקת עשן בדפדפן – כל כשל הוא שגיאה, אין דילוג (אלא אם ביקשו במפורש --no-browser)
opened = 0
if not NO_BROWSER:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        err('JS', 'playwright לא מותקן – בדיקת הדפדפן לא יכלה לרוץ')
    else:
        try:
            class Q(http.server.SimpleHTTPRequestHandler):
                def log_message(self, *a): pass
            srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            base = f'http://127.0.0.1:{srv.server_port}/'
            with sync_playwright() as pw:
                b = pw.chromium.launch()
                for w, h in ((1280, 900), (390, 800)):
                    ctx = b.new_context(viewport={'width': w, 'height': h}); pg = ctx.new_page()
                    ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
                    pg.on('pageerror', lambda e, w=w: err('JS', f'{w}px: {str(e)[:90]}'))
                    pg.on('console', lambda m, w=w: err('JS', f'{w}px: {m.text[:90]}') if m.type == 'error' and (m.location.get('url') or base).startswith(base) else None)
                    pg.on('response', lambda r, w=w: err('JS', f'{w}px: {r.status} {r.url}') if r.url.startswith(base) and r.status >= 400 else None)
                    try:
                        pg.goto(base, timeout=15000); pg.wait_for_timeout(800)
                        for i in ISS:
                            pg.locator(f'#issues .iss[data-n="{i["n"]}"]').click(timeout=5000); pg.wait_for_timeout(500)
                            t = pg.locator('#count').inner_text(timeout=5000)
                            if f'מתוך {i["p"]}' not in t: err('JS', f'{w}px גיליון {i["n"]}: המונה הציג "{t}"')
                            opened += 1
                    except Exception as e:
                        err('JS', f'{w}px: הדף לא נטען או לא הגיב: {str(e).splitlines()[0][:100]}')
                    ctx.close()
                b.close()
        except Exception as e:
            err('JS', f'הדפדפן לא הופעל: {str(e).splitlines()[0][:100]}')
    if opened != len(ISS) * 2: err('JS', f'נפתחו {opened} גיליונות מתוך {len(ISS) * 2} הצפויים')

summary = (f'נבדקו {checked} קבצי תמונה (כולם פוענחו), {len(ISS)} גיליונות, {links} קישורים פנימיים, {len(js)} קבצי JSON'
           + ('' if NO_BROWSER else f', {opened} פתיחות גיליון בדפדפן') + f' [{rel(ROOT) if ROOT != os.getcwd() else "."}]')
print(summary)
gh = os.environ.get('GITHUB_ACTIONS') == 'true'
for w in warns:
    print('אזהרה', w)
    if gh: print(f'::warning::{w}')
for e in errors:
    print('שגיאה', e)
    if gh: print(f'::error::{e}')
print('נכשל' if errors else 'עבר', f'({len(errors)} שגיאות, {len(warns)} אזהרות)')
sp = os.environ.get('GITHUB_STEP_SUMMARY')
if sp:
    with open(sp, 'a', encoding='utf-8') as fh:
        fh.write(f'## {"❌ נכשל" if errors else "✅ עבר"}\n\n{summary}\n\n')
        for e in errors: fh.write(f'- ❌ {e}\n')
        for w in warns: fh.write(f'- ⚠️ {w}\n')
sys.exit(1 if errors else 0)
