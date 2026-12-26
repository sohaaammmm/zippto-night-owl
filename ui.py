"""Look and feel for the dashboard: colours, page styles and the small SVG drawings. No numbers are decided here."""
import base64, functools, io, math, random, textwrap

import plotly.graph_objects as go
from PIL import Image, ImageDraw

NIGHT, DAY, BAD, GOOD, GREY = "#2fc8d6", "#cfdc4e", "#f0623f", "#2fc8d6", "#6b727c"
LINE, PANEL, MUTED = "#2a2d32", "#141619", "#9aa1ab"

LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 28" width="150" height="28"><path d="M20 4a10 10 0 1 0 4 15A9 9 0 0 1 20 4z" fill="#2fc8d6"/><circle cx="22" cy="9" r="1.6" fill="#cfdc4e"/>
<text x="34" y="20" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="16" font-weight="600" fill="#e6e9ed">night owl</text></svg>"""

CSS = f"""<style>
.block-container{{max-width:1360px;padding-top:5rem}}
[data-testid=stHeader]{{background:#101113;border-bottom:1px solid {LINE}}}
[data-testid=stMetric]{{border:1px solid {LINE};border-radius:2px;background:{PANEL};padding:14px 16px}}
[data-testid=stMetricLabel] p,.lab{{font-family:'JetBrains Mono',monospace;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:{MUTED}}}
[data-testid=stMetricLabel] *,[data-testid=stMetricValue] *{{white-space:normal!important;overflow:visible!important;text-overflow:clip!important}}
[data-testid=stPlotlyChart]{{border:1px solid {LINE};border-radius:2px;background:radial-gradient(120% 70% at 50% 108%,rgba(29,127,137,.34),transparent 70%),{PANEL}}}
.stElementContainer:has(.stHtml script){{position:absolute}}[data-testid=stPlotlyChart],[data-testid=stPlotlyChart] *{{scrollbar-width:none}}.starmove{{position:absolute;left:0;top:0;pointer-events:none;will-change:transform}}.starlight{{position:absolute;left:0;top:0;pointer-events:none;will-change:opacity;animation:startwinkle 1.7s ease-in-out infinite alternate}}.starlight.s2{{animation-duration:2.3s;animation-delay:-1.1s}}.starlight.s3{{animation-duration:3.1s;animation-delay:-2s}}@keyframes startwinkle{{from{{opacity:0}}to{{opacity:1}}}}
[data-testid=stTable] thead th{{font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:400;color:{MUTED}}}
[data-testid=stAlertContainer]{{background:{PANEL};border:1px solid {LINE};border-left:2px solid {DAY};color:#e6e9ed}}
.no{{color:#e6e9ed;font-size:15px;line-height:1.5}}.no *{{box-sizing:border-box}}
.pan{{position:relative;border:1px solid {LINE};border-radius:2px;background:{PANEL};margin-bottom:16px}}
.pan.hot{{border-color:#1d7f89;background:linear-gradient(180deg,{PANEL} 45%,#0d3f46 100%)}}
.tag{{position:absolute;left:-1px;top:-1px;z-index:1;font:500 12px/1 'JetBrains Mono',monospace;letter-spacing:.06em;padding:6px 9px;background:#22252a;color:#c9ced5}}
.tag.bad{{background:#4a1d13;color:#ff9a80}}.tag.good{{background:{NIGHT};color:#06262a}}
.hero>div:first-child{{flex:1 1 230px;max-width:330px;margin:0 auto}}.hero>div:last-child{{flex:1.6 1 400px;min-width:0}}.hero{{display:flex;flex-wrap:wrap;gap:26px;align-items:center;padding:22px 28px 18px 22px}}
.big{{font-size:41px;font-weight:300;letter-spacing:-.02em;line-height:1.1}}.duo{{display:grid;grid-template-columns:repeat(auto-fit,minmax(195px,1fr));gap:16px 14px;margin:18px 0}}.big,.nw{{white-space:nowrap}}
.mut{{color:{MUTED};font-size:14px}}.neg{{color:{BAD}}}.pos{{color:{NIGHT}}}.neg,.pos{{white-space:nowrap}}
.foot{{border-top:1px solid #1d7f89;padding:11px 28px;font-size:14px;color:#b9d9dc}}
.pair{{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:16px}}
.half{{display:grid;grid-template-columns:160px 1fr;align-items:center}}.half>div:nth-child(2){{padding:32px 8px 10px 12px}}.half>div:last-child{{padding:26px 16px 18px;border-left:1px solid {LINE};align-self:stretch;display:flex;flex-direction:column;justify-content:center}}
.half b,.rail b{{font-weight:500}}
.sec{{font-size:20px;font-weight:300;margin:14px 0 10px}}
.scroll{{overflow-x:auto}}.ht{{width:100%;border-collapse:collapse;min-width:520px}}.ht th{{text-align:left;font:400 12px 'JetBrains Mono',monospace;letter-spacing:.06em;color:{MUTED};padding:12px 14px}}.ht td{{border-top:1px solid {LINE};padding:8px 14px;vertical-align:middle}}
.act{{display:inline-block;border:1px solid {LINE};background:#1d2024;padding:3px 10px;font-size:13px}}
.rail{{padding:16px 18px}}.rail h3{{font-size:16px;font-weight:400;margin:0 0 12px;padding:0}}
.tri{{display:grid;grid-template-columns:repeat(3,1fr);margin-top:12px;text-align:center}}.tri div+div{{border-left:1px solid {LINE}}}.tri span{{display:block;font-size:18px;font-weight:300}}
.tr{{display:grid;grid-template-columns:26px 1fr;gap:12px;position:relative;padding:7px 0}}.tr i{{font:400 13px 'JetBrains Mono',monospace;color:{MUTED};padding-top:4px}}.tr p{{margin:0;padding:3px 10px;font-size:14px;border-left:1px solid #3a3e44}}
.tr.bad p{{color:#ff8a6b;border-color:{BAD}}}.tr.win p{{background:#2b2f12;color:#e3ee7d;border-color:{DAY}}}
.opt{{display:flex;justify-content:space-between;gap:14px;padding:10px 0;border-top:1px solid {LINE};font-size:14px}}.opt:first-of-type{{border-top:0}}.opt span:last-child{{white-space:nowrap}}.opt.win{{color:#e3ee7d}}
.glance{{display:grid;grid-template-columns:repeat(5,1fr);border:1px solid {LINE};border-radius:2px;background:{PANEL};margin-bottom:22px}}.glance>div{{padding:13px 16px}}.glance>div+div{{border-left:1px solid {LINE}}}
.glance span{{display:block;color:{MUTED};font-size:13px}}.glance b{{display:block;font-size:17px;font-weight:500;line-height:1.35;margin-top:2px}}
.qh{{font-size:22px;font-weight:300;line-height:1.3;margin:0 0 2px}}.ans{{font-size:15px;margin:0 0 14px;color:#c9ced5}}.ans b{{font-weight:500;color:#e6e9ed}}
.do{{border-left:2px solid {DAY};background:#22260f;padding:11px 16px;font-size:15px;line-height:1.5}}.do b{{display:block;font-weight:500;color:#e3ee7d}}
.bar{{margin:0 0 12px;font-size:14px}}.bar p{{display:flex;justify-content:space-between;gap:12px;margin:0 0 5px}}.bar p span:last-child{{white-space:nowrap}}.bar i{{display:block;height:8px;background:#1b1e22;border-radius:4px;margin-right:6px}}.bar i u{{display:block;height:100%;position:relative;border-radius:4px;background:linear-gradient(90deg,transparent,var(--c))}}.bar s{{position:absolute;inset:0;overflow:hidden;border-radius:4px}}.bar s::before,.bar s::after{{content:'';position:absolute;top:0;bottom:0;right:0;left:-296px;background:radial-gradient(circle at 143px 4px,#fff 0 1.1px,rgba(255,255,255,.3) 1.6px,transparent 2.6px) 0 0/148px 8px,linear-gradient(90deg,transparent 55%,rgba(255,255,255,.5) 96%,transparent 97%) 0 3.5px/148px 1px repeat-x;animation:stream 9s linear infinite}}.bar s::after{{background:radial-gradient(circle at 20px 6px,rgba(255,255,255,.8) 0 .7px,transparent 1.2px) 0 0/74px 8px,radial-gradient(circle at 53px 2px,rgba(255,255,255,.6) 0 .6px,transparent 1.1px) 0 0/74px 8px;animation-duration:15s}}@keyframes stream{{to{{transform:translateX(296px)}}}}.bar u::after{{content:'';position:absolute;right:-6px;top:-2px;width:12px;height:12px;border-radius:50%;background:radial-gradient(circle,#fff 0 22%,var(--c) 40%);box-shadow:0 0 12px 3px var(--c);animation:glow 3s ease-in-out infinite alternate}}@keyframes glow{{from{{opacity:.6}}to{{opacity:1}}}}
.three{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}}.three p{{margin:6px 0 2px}}.pan.pick{{border-color:{DAY}}}
.chk{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}}.chk .pan{{margin:0;padding:12px 14px;display:grid;grid-template-columns:62px 1fr;gap:0 12px;align-items:center}}.chk .act{{grid-row:span 2;text-align:center;padding:3px 0}}.chk b{{font-weight:500}}.act.pass{{color:{NIGHT};border-color:#1d7f89}}.act.watch{{color:#e3ee7d;border-color:{DAY}}}
.card{{display:flex;flex-direction:column;gap:14px}}.card .qh{{font-size:20px}}
@media(max-width:1000px){{.glance{{grid-template-columns:1fr}}.glance>div{{display:flex;justify-content:space-between;align-items:baseline;gap:16px;padding:10px 16px}}.glance>div+div{{border-left:0;border-top:1px solid {LINE}}}.glance b{{font-size:15px;text-align:right;margin:0}}}}
@media(max-width:700px){{.hero{{padding:38px 18px 16px}}.hero>div:last-child{{flex-basis:100%}}.foot{{padding:11px 18px}}.half{{grid-template-columns:104px 1fr}}.big{{font-size:36px}}}}
.orb{{position:relative;width:100%;aspect-ratio:1;border-radius:50%;overflow:hidden}}.orb img,.spin{{position:absolute;inset:0}}
.spin{{animation:turn 70s linear infinite;will-change:transform}}.spin+.spin{{animation-duration:110s}}.spin.back{{animation:turn 90s linear infinite reverse}}
.spin img+img{{will-change:opacity;animation:twinkle 3.2s ease-in-out infinite alternate}}.spin+.spin img+img{{animation-delay:-1.7s;animation-duration:4.1s}}
.orb>b{{position:absolute;inset:26%;border-radius:50%;background:radial-gradient(circle,rgba(120,240,250,.34),rgba(47,200,214,.12) 45%,transparent 70%);animation:breathe 4s ease-in-out infinite alternate}}
.orb i{{position:absolute;inset:4%;border:1px solid {NIGHT};border-radius:50%;opacity:0;animation:pulse 5s ease-out infinite}}.orb i+i{{animation-delay:2.5s}}
@keyframes turn{{to{{transform:rotate(360deg)}}}}
@keyframes twinkle{{from{{opacity:.05}}to{{opacity:1}}}}
@keyframes breathe{{from{{opacity:.45;transform:scale(.8)}}to{{opacity:1;transform:scale(1.15)}}}}
@keyframes pulse{{0%{{transform:scale(.05);opacity:.7}}100%{{transform:scale(1);opacity:0}}}}
@media(prefers-reduced-motion:reduce){{.orb *,.starlight,.bar u::after,.bar s::before,.bar s::after{{animation:none!important}}}}
</style>"""


def img(svg, alt, style="width:100%"):
    """Streamlit strips inline SVG from HTML, so each drawing goes in as an image with alt text."""
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    return f'<img alt="{alt}" style="display:block;{style}" src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}">'


def layer(px, draw_on, alt=""):
    """Draw at double size, shrink for smooth edges, and return a small picture. Browsers can spin a ready-made
    picture smoothly, but would redraw hundreds of vector dots for every frame."""
    im = Image.new("RGBA", (px * 2, px * 2), (47, 200, 214, 0)); draw_on(ImageDraw.Draw(im), px / 100)
    buf = io.BytesIO(); im.resize((px, px), Image.LANCZOS).save(buf, "WEBP", quality=82, method=4)
    return f'<img alt="{alt}" style="display:block;width:100%" src="data:image/webp;base64,{base64.b64encode(buf.getvalue()).decode()}">'


@functools.lru_cache(maxsize=16)
def burst(nights, need, label, px=640):
    """One dot per store per night, joined to the centre by a curved thread. Distance from the centre is that
    night's orders; the dashed ring is break-even. Two halves turn at different speeds and some dots twinkle,
    but nothing changes a dot's distance from the centre."""
    n, k, halves, big = len(nights), 92 / max(66, max(nights)), [], 1 if px > 400 else 1.35
    pts = [(2 * math.pi * i / n - math.pi / 2, k * v, v >= need) for i, v in enumerate(nights)]
    at = lambda a, r, s: ((100 + r * math.cos(a)) * s, (100 + r * math.sin(a)) * s)
    def dot(d, x, y, r, col): d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    for part in (0, 1):
        mine = pts[part::2]
        def base(d, s):
            for a, r, win in mine:
                (x0, y0), (cx, cy), (x1, y1) = (100 * s, 100 * s), at(a - .55, r * .55, s), at(a, r, s); last = (x0, y0)
                for m in range(1, 15):
                    u = m / 14; now = ((1 - u) ** 2 * x0 + 2 * u * (1 - u) * cx + u * u * x1, (1 - u) ** 2 * y0 + 2 * u * (1 - u) * cy + u * u * y1); f = min(1, u * r / 40)
                    d.line((*last, *now), fill=(int(190 - 143 * f), int(245 - 45 * f), int(250 - 36 * f), int(150 - 95 * f)), width=max(1, round(.3 * s * big))); last = now
            for a, r, win in mine: dot(d, *at(a, r, s), (1.35 if win else 1) * s * big, (47, 200, 214, 255) if win else (233, 237, 241, 205))
        def stars(d, s):
            chosen = [p for i, p in enumerate(mine) if i % 4 == 0]
            for size, alpha in ((3.6, 28), (2.7, 60)):
                for a, r, win in chosen: dot(d, *at(a, r, s), size * s * big, (47, 200, 214, alpha))
            for a, r, win in chosen: dot(d, *at(a, r, s), 1.6 * s * big, (168, 246, 255, 255) if win else (255, 255, 255, 255))
        halves.append(f'<div class="spin">{layer(px, base, "" if part else label)}{layer(px, stars)}</div>')
    def ring(d, s):
        r = k * need
        for g in range(72): d.arc((*((100 - r) * s,) * 2, *((100 + r) * s,) * 2), g * 5, g * 5 + 2.6, fill=(207, 220, 78, 255), width=round(.9 * s * big))
    return f'<div class="orb"><b></b>{"".join(halves)}<div class="spin back">{layer(px, ring)}</div><i></i><i></i></div>'


VERSION = 3  # raise this with every change here: app.py uses it to notice an old copy still in the server's memory

# Moves the stars in every chart. Animating a chart's own dots makes the browser redraw the whole chart (about 2 frames a
# second), so this draws them on see-through pictures above it (but below titles and the box of numbers that opens on a tap). Small stars and their trails circle inside their bar, sparks
# run along lines, and the bright stars that mark the values only glow: they never move. Without it, charts show in full, still.
TWINKLE = """<script>
if (!window.nightOwlStars && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const scenes = new Set(), size = c => { const r = c.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight; };
  const layer = (box, main, cls) => {
    const pic = document.createElement('canvas'), k = innerWidth < 768 ? 1.25 : Math.min(window.devicePixelRatio || 1, 2), w = main.clientWidth, h = main.clientHeight;
    pic.className = cls; pic.width = w * k; pic.height = h * k; pic.style.width = w + 'px'; pic.style.height = h + 'px'; pic.setAttribute('aria-hidden', 'true');
    box.insertBefore(pic, box.querySelectorAll('.main-svg')[1] || null); const p = pic.getContext('2d'); p.setTransform(k, 0, 0, k, 0, 0); return [pic, p, w, h, k];
  };
  const dot = (p, x, y, r) => { p.beginPath(); p.arc(x, y, r, 0, 7); p.fill(); };
  const setUp = (box, main, dots) => {
    const m = main.querySelector('.scatterlayer').getCTM(), at = d => { const q = d.transform.baseVal.consolidate().matrix; return [q.e + m.e, q.f + m.f]; };
    [1, 2, 3].forEach(n => {
      const mine = dots.filter(d => d.style.opacity === '0.9' + n); if (!mine.length) return;
      const [, p, , , k] = layer(box, main, 'starlight s' + n);
      mine.forEach(d => { const look = getComputedStyle(d); p.globalAlpha = look.fillOpacity; p.fillStyle = p.shadowColor = look.fill; p.shadowBlur = 7 * k; dot(p, ...at(d), d.getBBox().width / 2); });
    });
    const lines = [...main.querySelectorAll('.scatterlayer path.js-line')], trails = lines.filter(l => parseFloat(l.style.strokeWidth) === 0.6), ends = [];
    trails.forEach(l => { const v = (l.getAttribute('d').match(/-?[0-9.]+/g) || []).map(Number); for (let i = 0; i + 3 < v.length; i += 4) ends.push([v[i] + m.e, v[i + 1] + m.f, v[i + 2] + m.e, v[i + 3] + m.f]); });
    const dust = dots.filter(d => d.style.opacity === '0.8'), wide = {};
    const stars = dust.map((d, i) => {
      const [x, y] = at(d); let e = null, best = 2; for (const s of ends) { const far = Math.abs(s[2] - x) + Math.abs(s[3] - y); if (far < best) { best = far; e = s; } }
      return e && { cx: e[0], cy: e[1], x, y, r: d.getBBox().width / 2, fill: getComputedStyle(d).fill, i };
    }).filter(Boolean);
    stars.forEach(s => { const key = s.cx.toFixed(0); wide[key] = Math.max(wide[key] || 0, Math.abs(s.x - s.cx)); });
    stars.forEach(s => {  // each star circles the middle of its bar, never wider than the bar's own stars
      const out = wide[s.cx.toFixed(0)], own = Math.abs(s.x - s.cx); s.R = Math.max(own, out * (.35 + .65 * ((s.i * 37 % 100) / 100))) || 1;
      s.a = Math.acos(Math.max(-1, Math.min(1, (s.x - s.cx) / s.R))) * (s.i % 2 ? 1 : -1); s.v = .38 + (s.i * 13 % 10) / 60;
    });
    const tint = {}; trails.forEach(l => { const v = (l.getAttribute('d').match(/-?[0-9.]+/g) || []).map(Number); for (let i = 0; i + 3 < v.length; i += 4) tint[(v[i + 2] + m.e).toFixed(0) + ',' + (v[i + 3] + m.f).toFixed(0)] = l.style.stroke; });
    stars.forEach(s => s.line = tint[s.x.toFixed(0) + ',' + s.y.toFixed(0)] || s.fill);
    const runs = lines.filter(l => parseFloat(l.style.strokeWidth) === 1.6).map((l, i) => {
      const len = l.getTotalLength(), pts = []; for (let n = 0; n <= 240; n++) { const q = l.getPointAtLength(len * n / 240); pts.push([q.x + m.e, q.y + m.f]); } return { pts, i };
    });
    if (!stars.length && !runs.length) return;
    const hide = trails.map(l => l.closest('g.trace')).concat(dust.map(d => d.closest('g.trace'))); hide.forEach(g => { g.style.visibility = 'hidden'; g.dataset.owl = 1; });
    const [pic, p, w, h] = layer(box, main, 'starmove'); scenes.add({ pic, p, w, h, stars, runs });
  };
  let last = 0, before = 0, slow = 0, thin = 1;
  const draw = now => {
    requestAnimationFrame(draw); const gap = now - before; before = now;
    if (gap < 500) slow = Math.max(0, slow + (gap > 40 ? 1 : -1)); if (slow > 25 && thin < 4) { thin++; slow = 0; }  // a device that can't keep up gets fewer small stars
    if (now - last < (innerWidth < 768 ? 30 : 14)) return; last = now;  // about 30 pictures a second on phones, 60 elsewhere
    const t = now / 1000;
    scenes.forEach(s => {
      if (!s.pic.isConnected) return scenes.delete(s); if (!size(s.pic)) return;
      const p = s.p; p.clearRect(0, 0, s.w, s.h); p.lineWidth = .7;
      s.stars.forEach(o => { const a = o.a + t * o.v; o.nx = o.cx + o.R * Math.cos(a); o.near = (1 + Math.sin(a)) / 2; });
      // drawing many stars in one go, by colour and nearness, keeps phones smooth
      const lots = {}; s.stars.forEach((o, i) => { if (i % thin) return; const near = Math.min(3, Math.floor(o.near * 4)); if (thin > 1 || i % 2 || innerWidth >= 768) (lots['l' + near + o.line] ||= [near, o.line, 1, []])[3].push(o); (lots['s' + near + o.fill] ||= [near, o.fill, 0, []])[3].push(o); });
      Object.values(lots).sort((a, b) => b[2] - a[2] || a[0] - b[0]).forEach(([near, paint, trail, these]) => {
        p.beginPath();
        if (trail) { p.globalAlpha = .14 + .1 * near; p.strokeStyle = paint; these.forEach(o => { p.moveTo(o.cx, o.cy); p.lineTo(o.nx, o.y); }); p.stroke(); }
        else { p.globalAlpha = .4 + .2 * near; p.fillStyle = paint; these.forEach(o => { const r = o.r * (.75 + .5 * o.near); p.moveTo(o.nx + r, o.y); p.arc(o.nx, o.y, r, 0, 7); }); p.fill(); }
      });
      p.fillStyle = '#ffffff';
      s.runs.forEach(l => { for (let n = 0; n < 4; n++) { const at = ((t * .07 + n / 4 + l.i * .11) % 1) * 240; for (let b = 0; b < 7; b++) { const i = Math.floor(at - b * 1.2); if (i < 0) break; p.globalAlpha = .95 * (1 - b / 7) * Math.min(1, (240 - at) / 12); dot(p, l.pts[i][0], l.pts[i][1], 2.1 - b * .22); } } });
    });
  };
  requestAnimationFrame(draw);
  window.nightOwlStars = setInterval(() => document.querySelectorAll('.js-plotly-plot .svg-container').forEach(box => {
    const main = box.querySelector('.main-svg'), dots = main ? [...main.querySelectorAll('.scatterlayer path.point')] : [];
    const seen = main ? main.getAttribute('width') + '|' + main.getAttribute('height') + dots.map(d => d.getAttribute('transform')).join() : '';
    if (box.nightOwlSeen === seen) return;
    box.nightOwlSeen = seen; box.querySelectorAll('.starlight,.starmove').forEach(s => s.remove()); box.querySelectorAll('[data-owl]').forEach(g => { g.style.visibility = ''; delete g.dataset.owl; });
    if (dots.length) setUp(box, main, dots);
  }), 400);
}
</script>"""


def rgba(c, a):
    return f"rgba({int(c[1:3], 16)},{int(c[3:5], 16)},{int(c[5:7], 16)},{a})"


def constellation(fig):
    """Redraw a chart in the style of the Decision page circle. Values never change: a bar still ends, and a point still
    sits, exactly where the data puts it. The small stars inside a bar are decoration, and the chart says so."""
    glow = lambda v: "#aab2bd" if v == GREY else v  # plain grey is too dim for a star
    rnd, new = random.Random(7), go.Figure(layout=fig.layout); bars = [t for t in fig.data if t.type in ("bar", "waterfall")]; twinkle = 0
    def add(tr, **k): new.add_trace(tr, **k)
    def star(x, y, col, size, **k):
        """A real data point: soft halo, coloured body, white core. Only the halo and core twinkle.
        Opacities .91, .92 and .93 look alike; TWINKLE uses them to pick out three groups that glow in turn (.8 marks the small stars)."""
        nonlocal twinkle; twinkle += 1; label = {n: k.pop(n) for n in ("text", "textposition", "textfont", "cliponaxis") if n in k}
        add(go.Scatter(x=x, y=y, mode="markers", marker=dict(size=size * 2.7, color=rgba(col, .3), line_width=0, opacity=.91 + twinkle % 3 / 100), hoverinfo="skip", showlegend=False))
        add(go.Scatter(**{**dict(x=x, y=y, mode="markers", marker=dict(size=size, color=col, line_width=0), showlegend=False), **k}))
        add(go.Scatter(x=x, y=y, mode="markers", marker=dict(size=size * .45, color="#fff", line_width=0, opacity=.91 + (twinkle + 1) % 3 / 100), hoverinfo="skip", showlegend=False))
        if label: add(go.Scatter(x=x, y=y, mode="markers+text", marker=dict(size=size * 2.4, color="rgba(0,0,0,0)"), hoverinfo="skip", showlegend=False, **label))  # an invisible, wider point keeps the number clear of the glow

    if bars:
        xs = list(dict.fromkeys(x for t in bars for x in t.x)); words = isinstance(xs[0], str); at = {x: i for i, x in enumerate(xs)} if words else {x: x for x in xs}
        side = fig.layout.barmode == "group"; k = len(bars) if side else 1; w = .8 / k; tops = {}; lim = fig.layout.yaxis.range; floor = lim[0] if lim else None
        xt, yt = fig.layout.xaxis.title.text, fig.layout.yaxis.title.text; cap = []
        for i, t in enumerate(bars):
            col = glow(t.marker.color) if t.type == "bar" else None; pos = [at[x] + (i - (k - 1) / 2) * w if side else at[x] for x in t.x]; lo, hi, cols, run = [], [], [], 0
            for n, (x, y) in enumerate(zip(t.x, t.y)):
                y = float(y)
                if t.type == "waterfall":
                    m = t.measure[n]; a, b = (run, run + y) if m == "relative" else (0, y if m == "absolute" else run); run = b
                    cols.append((t.totals.marker.color if m != "relative" else (t.increasing if y >= 0 else t.decreasing).marker.color) or NIGHT); cols[-1] = glow(cols[-1])
                else:
                    a = 0 if side else tops.get((x, y < 0), 0); b = a + y; tops[(x, y < 0)] = b; cols.append(col)
                lo.append(a); hi.append(b)
            name = t.name or ""; txt = list(t.text) if t.text is not None else None
            hover = [f"{name + '<br>' if name else ''}{(xt + ': ') if xt else ''}{x}<br>{(yt + ': ') if yt else ''}{txt[n] if txt else f'{float(t.y[n]):,.2f}'}" for n, x in enumerate(t.x)]
            add(go.Bar(x=pos, y=[b - a for a, b in zip(lo, hi)], base=lo, width=w * .9, name=name, showlegend=bool(name) and len(bars) > 1, legendgroup=name, hovertext=hover, hovertemplate="%{hovertext}<extra></extra>",
                marker=dict(color=[rgba(v, .16) for v in cols], line=dict(color=[rgba(v, .5) for v in cols], width=1), cornerradius=2)))
            dust = []; tx, ty = {}, {}  # small stars crowd towards the end of the bar, on fine trails from its base
            for p, a, b, v in zip(pos, lo, hi, cols):
                if floor is not None: a, b = max(a, floor), max(b, floor)
                for n in range(max(9, round(300 / len(pos) / len(bars) ** .5)) if len(pos) < 10 else 12):
                    y = a + (b - a) * rnd.random() ** .5 * .97; x = p + (rnd.random() - .5) * w * .8; dust.append((x, y, v))
                    tx.setdefault(v, []).extend((p, x, None)); ty.setdefault(v, []).extend((a, y, None))
            for v in tx: add(go.Scatter(x=tx[v], y=ty[v], mode="lines", line=dict(color=rgba(v, .5), width=.6, simplify=False), hoverinfo="skip", showlegend=False))
            add(go.Scatter(x=[d[0] for d in dust], y=[d[1] for d in dust], mode="markers", marker=dict(size=[rnd.choice((2, 2.5, 3, 4)) for _ in dust], color=[rnd.choice(("#ffffff", d[2], d[2])) for d in dust], line_width=0, opacity=.8), hoverinfo="skip", showlegend=False))
            cap.append((t, pos, hi, lo, cols, txt))
        for t, pos, hi, lo, cols, txt in cap:
            for v in dict.fromkeys(cols):
                g = [n for n, u in enumerate(cols) if u == v]; pick = lambda s: [s[n] for n in g]; more = {}
                if txt: more = dict(text=pick(txt), textposition=["top center" if hi[n] >= lo[n] else "bottom center" for n in g], textfont=dict(color="#e6e9ed", size=10 if t.type == "waterfall" else 12), cliponaxis=False)
                if t.type == "bar" and t.error_y.array is not None: more["error_y"] = dict(array=pick(list(t.error_y.array)), arrayminus=pick(list(t.error_y.arrayminus)), color="#c9ced5", thickness=1, width=4)
                star(pick(pos), pick(hi), v, 6 if side or len(pos) < 10 else 5, hoverinfo="skip", **more)
        if words: new.update_xaxes(type="linear", tickmode="array", tickvals=list(range(len(xs))), ticktext=["<br>".join(textwrap.wrap(x, 13)) for x in xs], range=[-.55, len(xs) - .45], showgrid=False)
        if any(c[5] for c in cap) and not lim:
            top, low = max(0, *(max(c[2] + c[3]) for c in cap)), min(0, *(min(c[2] + c[3]) for c in cap)); new.update_yaxes(range=[low - (top - low) * .14 if low < 0 else 0, top + (top - low) * .16])
        new.update_layout(barmode="overlay")
    for t in fig.data:
        if t.type != "scatter": continue
        col = t.line.color if "lines" in (t.mode or "lines") else t.marker.color; col = glow(col) if col else col
        if t.fill or t.line.width == 0: add(t); continue
        if "lines" in (t.mode or "lines"):
            add(go.Scatter(x=t.x, y=t.y, mode="lines", line=dict(color=rgba(col, .14), width=10), hoverinfo="skip", showlegend=False)); body = go.Scatter(t); body.mode = "lines"; body.line.width = 1.6; body.line.color = col
            body.hovertemplate = t.hovertemplate; add(body)
            if len(t.x) > 1 and len(set(t.y)) > 1: star(t.x, t.y, col, 7 if len(t.x) < 30 else 4, hoverinfo="skip")
        else:
            err = t.error_x.to_plotly_json() if t.error_x.array is not None else {}
            star(t.x, t.y, col, 7, name=t.name, showlegend=True, hovertemplate=t.hovertemplate, error_x={**err, "color": rgba(col, .8), "thickness": 1.4, "width": 5} if err else None)
    # A finger dragged across a chart used to zoom it on phones, which hid the real values.
    new.update_xaxes(fixedrange=True, gridcolor="rgba(154,161,171,.10)", zerolinecolor="#3a3e44"); new.update_yaxes(fixedrange=True, gridcolor="rgba(154,161,171,.10)", zerolinecolor="#3a3e44")
    return new.update_layout(dragmode=False, hoverlabel=dict(bgcolor="#17191c", bordercolor=LINE, font_color="#e6e9ed"), legend_itemclick=False, legend_itemdoubleclick=False)


def dial(p):
    """Ring of 28 ticks, filled up to p percent."""
    t = "".join(f'<line x1="24" y1="3" x2="24" y2="8" stroke="{(NIGHT if p >= 75 else BAD) if i < round(p / 100 * 28) else "#3a3e44"}" stroke-width="1.7" transform="rotate({i * 360 / 28:.1f} 24 24)"/>' for i in range(28))
    return img(f'<svg width="50" height="50" viewBox="0 0 48 48">{t}<text x="24" y="28" text-anchor="middle" font-size="11" font-family="Inter,Segoe UI,Arial,sans-serif" fill="#e6e9ed">{p:.0f}%</text></svg>', f"{p:.0f}% of break-even orders", "width:50px")


def steps(weeks, vals):
    """Stepped line of weekly lift, with the best week marked."""
    W, H, hi, lo = 320, 130, max(vals) * 1.25, min(0, *vals); w = W / len(vals); Y = lambda v: 104 - (v - lo) / (hi - lo) * 92; b = vals.index(max(vals))
    d = f"M0 {Y(vals[0]):.1f}" + "".join(f"V{Y(v):.1f}H{(i + 1) * w:.1f}" for i, v in enumerate(vals)); x, y = (b + .5) * w, Y(vals[b])
    grid = "".join(f'<line x1="{i * w:.1f}" x2="{i * w:.1f}" y1="6" y2="106" stroke="#202327"/>' for i in range(len(vals) + 1)) + f'<line x1="0" x2="{W}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="#3a3e44"/>'
    lab = "".join(f'<text x="{(i + .5) * w:.1f}" y="124" text-anchor="middle" font-size="11.5" font-family="JetBrains Mono,monospace" fill="{DAY if i == b else MUTED}">{k:02d}</text>' for i, k in enumerate(weeks))
    stars = "".join(f'<circle cx="{(i + .5) * w:.1f}" cy="{Y(v):.1f}" r="6" fill="{NIGHT}" fill-opacity=".25"/><circle cx="{(i + .5) * w:.1f}" cy="{Y(v):.1f}" r="2.4" fill="#d9fbff"/>' for i, v in enumerate(vals) if i != b)
    return img(f'<svg viewBox="0 0 {W} {H}">{grid}<path d="{d}" fill="none" stroke="{NIGHT}" stroke-opacity=".18" stroke-width="6"/><path d="{d}" fill="none" stroke="#c9ced5" stroke-width="1.2"/>{stars}'
            f'<line x1="{x}" x2="{x}" y1="{y}" y2="106" stroke="{DAY}"/><rect x="{x - 3}" y="{y - 3}" width="6" height="6" fill="{DAY}"/><text x="{x + 24}" y="{y - 5}" font-size="12" font-family="Inter,Segoe UI,Arial,sans-serif" fill="{DAY}">+{vals[b]:.0f}%</text>{lab}</svg>', "Extra night orders from free delivery: " + ", ".join(f"week {k} {v:.0f}%" for k, v in zip(weeks, vals)))


def do(title, why):
    """The business decision that follows from the evidence above it."""
    return f'<div class="no"><div class="do"><b>Decision: {title}</b>{why}</div></div>'


def bars(rows):
    """Labelled bars: (label, value shown, share of full width 0-100, colour)."""
    return "".join(f'<div class="bar"><p><span>{n}</span><span>{v}</span></p><i><u style="width:{w:.1f}%;--c:{k}"><s></s></u></i></div>' for n, v, w, k in rows)
