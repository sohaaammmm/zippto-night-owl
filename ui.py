"""Look and feel for the dashboard: colours, page styles and the small SVG drawings. No numbers are decided here."""
import base64, functools, io, math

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
[data-testid=stPlotlyChart]{{border:1px solid {LINE};border-radius:2px;background:{PANEL}}}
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
.bar{{margin:0 0 12px;font-size:14px}}.bar p{{display:flex;justify-content:space-between;gap:12px;margin:0 0 5px}}.bar p span:last-child{{white-space:nowrap}}.bar i{{display:block;height:10px;background:#22252a}}.bar i u{{display:block;height:100%}}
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
@media(prefers-reduced-motion:reduce){{.orb *{{animation:none!important}}}}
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
    return img(f'<svg viewBox="0 0 {W} {H}">{grid}<path d="{d}" fill="none" stroke="#c9ced5" stroke-width="1.4"/>'
            f'<line x1="{x}" x2="{x}" y1="{y}" y2="106" stroke="{DAY}"/><rect x="{x - 3}" y="{y - 3}" width="6" height="6" fill="{DAY}"/><text x="{x + 24}" y="{y - 5}" font-size="12" font-family="Inter,Segoe UI,Arial,sans-serif" fill="{DAY}">+{vals[b]:.0f}%</text>{lab}</svg>', "Extra night orders from free delivery: " + ", ".join(f"week {k} {v:.0f}%" for k, v in zip(weeks, vals)))


def do(title, why):
    """The business decision that follows from the evidence above it."""
    return f'<div class="no"><div class="do"><b>Decision: {title}</b>{why}</div></div>'


def bars(rows):
    """Labelled bars: (label, value shown, share of full width 0-100, colour)."""
    return "".join(f'<div class="bar"><p><span>{n}</span><span>{v}</span></p><i><u style="width:{w:.1f}%;background:{k}"></u></i></div>' for n, v, w, k in rows)
