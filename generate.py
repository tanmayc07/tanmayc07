"""Run python3 generate.py with an authenticated gh CLI."""
import json
import subprocess
from datetime import date
from html import escape
from pathlib import Path
from xml.etree import ElementTree

QUERY = """
{ user(login:"tanmayc07") {
  contributionsCollection { contributionCalendar {
    weeks { contributionDays { weekday contributionCount } }
  } }
  repositories(first:50, privacy:PUBLIC, isFork:false, ownerAffiliations:[OWNER],
    orderBy:{field:CREATED_AT,direction:DESC}) {
    nodes { name url description updatedAt
      languages(first:3, orderBy:{field:SIZE,direction:DESC}) { nodes { name } }
    }
  }
} }
"""

# Each stroke lights only its own pixels. The snake crosses gaps without writing.
LETTERS = [
    [[(0,0),(4,0),(2,0),(2,6)]],
    [[(0,6),(0,1),(1,0),(3,0),(4,1),(4,6)],[(0,3),(4,3)]],
    [[(0,6),(0,0),(0,1),(4,5),(4,0),(4,6)]],
    [[(0,6),(0,0),(3,3),(6,0),(6,6)]],
    None,
    [[(0,0),(0,1),(2,3),(2,6)],[(2,3),(4,1),(4,0)]],
]
LETTERS[4] = LETTERS[1]


def route():
    trail, ink = [(0,3)], set()
    for offset, strokes in zip([5,12,19,26,35,42], LETTERS):
        for stroke in strokes:
            for i, (x,y) in enumerate(stroke):
                x += offset
                a,b = trail[-1]
                while (a,b) != (x,y):
                    a += (x>a)-(x<a)
                    b += (y>b)-(y<b)
                    trail.append((a,b))
                    if i:
                        ink.add((a,b))
                ink.add((x,y))
    return trail, ink


def banner(weeks, dark):
    trail, ink = route()
    base, text, head = ('#8996a6','#d8dfe8','#ffffff') if dark else ('#647184','#303944','#080f18')
    counts = {(x,d['weekday']):d['contributionCount']
              for x,w in enumerate(weeks[-53:]) for d in w['contributionDays']}
    assert counts and len(weeks)>=52
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 848 152">',
           '<title>TANMAY on a year of GitHub contributions</title>',
           '<style>@media(prefers-reduced-motion:reduce){.motion{display:none}.still{display:inline}}</style>']
    def square(p, attrs):
        x,y = p
        return f'<rect x="{16*x+2}" y="{16*y+22}" width="12" height="12" rx="2.6" {attrs}/>'
    for x in range(53):
        for y in range(7):
            level = min(4,counts.get((x,y),0).bit_length())
            alpha = (.115+.075*level)*min(1,(min(x,52-x)+.35)/5)
            svg.append(square((x,y),f'fill="{base}" opacity="{alpha:.3f}"'))
    svg.append(f'<g class="still" display="none" fill="{text}">')
    svg.extend(square(p,'') for p in sorted(ink))
    svg.append('</g><g class="motion">')
    times = [1+i/5 if i<5 else 2+5*(i-5)/(len(trail)-6) for i in range(len(trail))]
    def animate(attr, values, seconds, mode='linear'):
        keys = ';'.join(f'{s/13:.6f}' for s in seconds)
        vals = ';'.join(map(str,values))
        assert len(values)==len(seconds) and all(a<b for a,b in zip(seconds,seconds[1:]))
        return f'<animate attributeName="{attr}" values="{vals}" keyTimes="{keys}" calcMode="{mode}" dur="13s" repeatCount="indefinite"/>'
    for p in sorted(ink):
        t = times[trail.index(p)]
        svg.append(square(p,f'fill="{text}" opacity="1"')[:-2]+'>'+
                   animate('opacity',[0,0,1,1,0,0],[0,t,t+.04,11,12.85,13])+'</rect>')
    for k in reversed(range(6)):
        delay = k*.042
        svg.append(f'<rect width="12" height="12" rx="2.6" opacity="0" fill="{head}">')
        for j,attr in enumerate(('x','y')):
            coords = [16*p[j]+(2,22)[j] for p in trail]
            svg.append(animate(attr,[coords[0],*coords,coords[-1]],[0,*[t+delay for t in times],13],'discrete'))
        svg.append(animate('opacity',[0,0,round(.72**k,3),round(.72**k,3),0,0],
                           [0,1+delay,1.15+delay,7+delay,7.4+delay,13])+'</rect>')
    svg.append('</g></svg>')
    result = '\n'.join(svg)
    ElementTree.fromstring(result)
    return result


def profile(repos):
    rows = ['''<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/dark.svg">
    <img src="assets/light.svg" width="100%" alt="Tanmay drawn across my GitHub contribution graph">
  </picture>
</p>
<p align="center">Building software that thinks, reasons, and acts.</p>

<h3>Currently building</h3>

<p><strong>Finloop</strong> · <sub>Private</sub><br>
A multi-turn agent for accounts receivable that matches incoming payments to invoices.</p>

<h3>Recent projects</h3>''']
    for r in repos:
        desc = r['description'] or ('Competitive programming solutions for AtCoder, Codeforces and CodeChef.' if r['name']=='cplib' else '')
        langs = [l['name'] for l in r['languages']['nodes']]
        updated = date.fromisoformat(r['updatedAt'][:10]).strftime('%b %d, %Y')
        meta = ' · '.join(langs+['Updated '+updated])
        rows.append(f'''<p><a href="{escape(r['url'])}"><strong>{escape(r['name'])} ↗</strong></a> &nbsp; {escape(desc)}<br>
<sub>{escape(meta)}</sub></p>''')
    rows.append('''<hr>
<p align="center"><a href="https://techtracer.pages.dev">Website</a> &nbsp; · &nbsp; <a href="https://www.linkedin.com/in/hctanmay">LinkedIn</a> &nbsp; · &nbsp; <a href="mailto:hctanmay@gmail.com">Email</a></p>
''')
    return '\n\n'.join(rows)


def preview(body, assets):
    # Inline the same SVGs so the local controls can restart their timelines.
    start = body.index('<picture>')
    end = body.index('</picture>') + len('</picture>')
    banners = ''.join(f'<span class="{name}-banner">{assets[f"assets/{name}.svg"]}</span>'
                      for name in ('light', 'dark'))
    return Path('preview.template.html').read_text().replace(
        '<!--PROFILE-->', body[:start] + banners + body[end:])


if __name__ == '__main__':
    user = json.loads(subprocess.check_output(['gh','api','graphql','-f','query='+QUERY]))['data']['user']
    weeks = user['contributionsCollection']['contributionCalendar']['weeks']
    repos = [r for r in user['repositories']['nodes'] if r['name'].lower() not in ('tanmayc07','finloop')][:3]
    assert len(repos)==3
    body = profile(repos)
    outputs = {'README.md':body}
    for theme in ('light','dark'):
        outputs[f'assets/{theme}.svg'] = banner(weeks,theme=='dark')
    outputs['preview.html'] = preview(body, outputs)
    for path,content in outputs.items():
        Path(path).write_text(content)
    print(len(weeks),'weeks,',len(route()[1]),'letter pixels')
