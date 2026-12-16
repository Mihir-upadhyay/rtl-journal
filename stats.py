#!/usr/bin/env python3
"""Reads log.csv and renders the practice card (light + dark) and PROBLEMS.md."""
import csv, os, datetime as dt
from collections import defaultdict
from xml.dom import minidom
from font_data import FONT

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo('Asia/Kolkata')          # streaks roll over at midnight IST
except Exception:
    TZ = dt.timezone(dt.timedelta(hours=5, minutes=30))

ROOT = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(ROOT, 'log.csv')
GOALS = {'hdlbits': 100, 'logicode': 50}    # edit freely: only drives the progress squares
NAMES = {'hdlbits': 'HDLBits', 'logicode': 'Logicode'}
WEEKS = 30
PERIOD = 12

THEMES = {
    'light': dict(card='#FBF3EC', border='#EAD3CC', text='#1E0B0C', sub='#7A5E5A', sq=['#F1E2DD', '#F7C6BF', '#F08A80', '#E1141A', '#9A0B10']),
    'dark': dict(card='#140A0B', border='#2E1A1C', text='#FBF3EC', sub='#A98F8B', sq=['#24100F', '#5A0D12', '#9A1218', '#E1141A', '#FF5A5E']),
}
FROM = {'pop': 'opacity:0;transform:scale(0)', 'rise': 'opacity:0;transform:translateY(10px)'}
TO = {'pop': 'opacity:1;transform:scale(1)', 'rise': 'opacity:1;transform:translateY(0)'}


def esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def load():
    rows = []
    if os.path.exists(LOG):
        with open(LOG, newline='', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                try:
                    r['d'] = dt.date.fromisoformat(r['date'].strip())
                except Exception:
                    continue
                r['platform'] = r['platform'].strip().lower()
                rows.append(r)
    return rows


def streak_info(days, today):
    """Returns ((len, start, end) current, (len, start, end) longest)."""
    best = (0, None, None)
    run, start, prev = 0, None, None
    for d in sorted(days):
        if prev and (d - prev).days == 1:
            run += 1
        else:
            run, start = 1, d
        if run > best[0]:
            best = (run, start, d)
        prev = d
    end = today if today in days else today - dt.timedelta(days=1)   # a streak stays alive until the day ends
    d, n = end, 0
    while d in days:
        n += 1
        d -= dt.timedelta(days=1)
    cur = (n, d + dt.timedelta(days=1), end) if n else (0, None, None)
    return cur, best


def streaks(days, today):
    cur, best = streak_info(days, today)
    return cur[0], best[0]


def fmt(d):
    return f'{d.strftime("%b")} {d.day}'


def span(a, b):
    return f'{fmt(a)} - {fmt(b)}, {b.year}' if a.year == b.year else f'{fmt(a)}, {a.year} - {fmt(b)}, {b.year}'


class Card:
    def __init__(self, w, h, theme, label):
        self.w, self.h, self.t, self.label = w, h, THEMES[theme], label
        self.body, self.kf = [], {}

    def anim(self, kind, d=0.0, dur=0.6):
        d = min(max(d, 0), PERIOD * 0.6)
        q = round(d * 20)
        key = f'k{kind}{q}_{round(dur * 10)}'
        self.kf.setdefault(key, (kind, q / 20, dur))
        return f'an {key}'

    def rect(self, x, y, w, h, cls='', rx=0, anim='', extra=''):
        r = f' rx="{rx}"' if rx else ''
        self.body.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}"{r} class="{(cls + " " + anim).strip()}"{extra}/>')

    def text(self, x, y, s, size=14, weight=400, cls='t', anchor='start', anim=''):
        self.body.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" class="{(cls + " " + anim).strip()}">{esc(s)}</text>')

    def svg(self):
        t = self.t
        faces = ''.join(f"@font-face{{font-family:'JBM';font-weight:{w};src:url(data:font/woff2;base64,{b64}) format('woff2')}}" for w, b64 in FONT.items())
        base = (f"text{{font-family:'JBM',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}}"
                f".bg{{fill:{t['card']};stroke:{t['border']};stroke-width:2}}.t{{fill:{t['text']}}}.s{{fill:{t['sub']}}}.a{{fill:{t['sq'][3]}}}"
                + ''.join(f'.q{i}{{fill:{v}}}' for i, v in enumerate(t['sq']))
                + '.an{transform-box:fill-box;transform-origin:50% 50%}')
        kfs = ''
        for key, (kind, d, dur) in self.kf.items():
            s = d / PERIOD * 100
            e = min(s + dur / PERIOD * 100, 86)
            mid = f'{s + (e - s) * 0.6:.2f}%{{opacity:1;transform:scale(1.25)}}' if kind == 'pop' else ''
            kfs += (f'@keyframes {key}{{0%,{s:.2f}%{{{FROM[kind]}}}{mid}{e:.2f}%,88%{{{TO[kind]}}}94%,100%{{{FROM[kind]}}}}}'
                    f'.{key}{{animation-name:{key}}}')
        motion = (f'@media (prefers-reduced-motion:no-preference){{.an{{animation-duration:{PERIOD}s;'
                  f'animation-iteration-count:infinite;animation-timing-function:ease-out}}{kfs}}}')
        out = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{esc(self.label)}">'
               f'<title>{esc(self.label)}</title><style>{faces}{base}{motion}</style>'
               f'<rect class="bg" x="1" y="1" width="{self.w - 2}" height="{self.h - 2}" rx="4"/>' + ''.join(self.body) + '</svg>')
        minidom.parseString(out)
        return out


def build(rows, today, theme):
    per_day = defaultdict(int)
    for r in rows:
        per_day[r['d']] += 1
    uniq = {(r['platform'], r['problem'].strip().lower()) for r in rows}
    by_plat = defaultdict(int)
    for p, _ in uniq:
        by_plat[p] += 1
    cur, best = streak_info(set(per_day), today)
    W, H = 1280, 284
    c = Card(W, H, theme, f'RTL practice log: {len(uniq)} problems solved, current streak {cur[0]} days, best streak {best[0]} days.')

    c.text(32, 44, 'rtl practice', 22, 700)
    c.text(32, 66, 'HDLBits + Logicode, one problem at a time', 12, cls='s')

    split = ', '.join(f'{by_plat.get(p, 0)} {NAMES[p]}' for p in GOALS)
    blocks = [('solved', str(len(uniq)), split),
              ('current streak', str(cur[0]), span(cur[1], cur[2]) if cur[0] else 'no active streak'),
              ('best streak', str(best[0]), span(best[1], best[2]) if best[0] else '')]
    for i, (lab, num, sub) in enumerate(blocks):
        y, d = 96 + i * 52, 0.3 + i * 0.25
        c.text(32, y, lab, 12, cls='s', anim=c.anim('rise', d))
        c.text(32, y + 26, num, 26, 700, 'a', anim=c.anim('rise', d + 0.1))
        c.text(32 + len(num) * 15.6 + 14, y + 26, sub, 11, cls='s', anim=c.anim('rise', d + 0.15))

    c.text(420, 100, 'by platform', 12, cls='s')
    for i, p in enumerate(GOALS):
        y = 132 + i * 56
        n = by_plat.get(p, 0)
        filled = 0 if n == 0 else max(1, round(16 * min(1, n / GOALS[p])))
        c.text(420, y, NAMES[p], 14, anim=c.anim('rise', 0.5 + i * 0.3))
        c.text(756, y, f'{n}/{GOALS[p]}', 12, cls='s', anchor='end', anim=c.anim('rise', 0.5 + i * 0.3))
        for k in range(16):
            cls = ('q3' if i == 0 else 'q4') if k < filled else 'q0'
            c.rect(420 + k * 21, y + 10, 17, 17, cls, 2, c.anim('pop', 0.7 + i * 0.3 + k * 0.05, 0.4))

    x0, y0, pitch = W - 32 - WEEKS * 15, 96, 15
    start = today - dt.timedelta(days=today.weekday()) - dt.timedelta(weeks=WEEKS - 1)
    last_month, last_label = None, -9
    for col in range(WEEKS):
        mon = start + dt.timedelta(weeks=col)
        if mon.month != last_month:
            if col - last_label >= 3:   # skip a label that would sit on top of the previous one
                c.text(x0 + col * pitch, y0 - 10, mon.strftime('%b'), 10, cls='s')
                last_label = col
            last_month = mon.month
        for row in range(7):
            d = mon + dt.timedelta(days=row)
            if d > today:
                continue
            ex = f' stroke="{c.t["text"]}" stroke-width="1.5"' if d == today else ''
            c.rect(x0 + col * pitch, y0 + row * pitch, 12, 12, f'q{min(4, per_day.get(d, 0))}', 2, c.anim('pop', col * 0.03, 0.4), ex)
    for row, lab in ((0, 'Mon'), (2, 'Wed'), (4, 'Fri')):
        c.text(x0 - 8, y0 + row * pitch + 10, lab, 10, cls='s', anchor='end')
    ly = y0 + 7 * pitch + 20
    c.text(x0, ly + 10, 'less', 10, cls='s')
    for q in range(5):
        c.rect(x0 + 34 + q * 15, ly, 12, 12, f'q{q}', 2)
    c.text(x0 + 34 + 5 * 15 + 4, ly + 10, 'more', 10, cls='s')

    c.rect(32, 250, 12, 12, 'q4', 2, c.anim('pop', 1.4, 0.4))
    if rows:
        last = max(rows, key=lambda r: r['d'])
        c.text(54, 261, 'latest', 13, 700, 'a', anim=c.anim('rise', 1.5))
        c.text(116, 261, f'{last["problem"][:70]} ({NAMES.get(last["platform"], last["platform"])}) on {last["d"].isoformat()}', 13, anim=c.anim('rise', 1.6))
    else:
        c.text(54, 261, 'no entries yet: run add.py to log your first problem', 13, cls='s')
    return c.svg()


def problems_md(rows, today):
    uniq = {(r['platform'], r['problem'].strip().lower()) for r in rows}
    cur, best = streaks({r['d'] for r in rows}, today)
    out = ['# Solved problems', '', f'**{len(uniq)}** unique problems | current streak **{cur}** | best streak **{best}**', '']
    for p in GOALS:
        mine = sorted((r for r in rows if r['platform'] == p), key=lambda r: r['d'], reverse=True)
        out += [f'## {NAMES[p]} ({len({r["problem"].strip().lower() for r in mine})})', '']
        if not mine:
            out += ['Nothing logged yet.', '']
            continue
        out += ['| Date | Problem | Category | Solution |', '| :-- | :-- | :-- | :-- |']
        for r in mine:
            link = f'[code]({r["path"]})' if r.get('path') else ''
            out.append(f'| {r["date"]} | {r["problem"]} | {r.get("category", "")} | {link} |')
        out.append('')
    return '\n'.join(out)


def main():
    rows = load()
    today = dt.datetime.now(TZ).date()
    os.makedirs(os.path.join(ROOT, 'stats'), exist_ok=True)
    light, dark = build(rows, today, 'light'), build(rows, today, 'dark')
    for name, svg in (('progress-light.svg', light), ('progress-dark.svg', dark), ('progress.svg', dark)):   # progress.svg kept for old links
        with open(os.path.join(ROOT, 'stats', name), 'w', encoding='utf-8') as f:
            f.write(svg)
    with open(os.path.join(ROOT, 'PROBLEMS.md'), 'w', encoding='utf-8') as f:
        f.write(problems_md(rows, today))
    print(f'stats refreshed: {len({(r["platform"], r["problem"].strip().lower()) for r in rows})} unique problems logged')


if __name__ == '__main__':
    main()
