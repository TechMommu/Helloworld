"""Pick & Bites 9:16 beat-synced promo. usage: render_reel.py WORKDIR AUDIO OUT [frame,list]"""
import sys, math, subprocess, numpy as np
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter, ImageFont

D, AUDIO, OUT = sys.argv[1:4]
W, H = 1080, 1920
FPS = 30
DUR = 20.1
NF = int(DUR * FPS)

BEATS = [3.09, 3.95, 4.81, 5.67, 6.55, 7.45, 8.31, 9.22, 10.1, 11.01, 11.91,
         12.7, 13.65, 14.56, 15.44, 16.32, 17.23, 18.11, 19.04]
DROP, OUTRO = 5.67, 18.11
SLOTS = [(0, 5.67, 7.45, 'punch'), (1, 7.45, 8.31, 'swingR'), (2, 8.31, 9.22, 'flip'),
         (3, 9.22, 10.1, 'drop'), (4, 10.1, 11.01, 'spin'), (5, 11.01, 11.91, 'swingL'),
         (6, 11.91, 13.65, 'punch'), (7, 13.65, 15.44, 'rise'), (8, 15.44, 16.32, 'rise'),
         (9, 16.32, 18.11, 'rise')]
NAMES = ['PRAWNS PICKLE', 'MEAT PICKLE', 'FISH PICKLE', 'LEMON & DATES PICKLE', 'BILIMBI & DATES PICKLE',
         'RED MANGO PICKLE', 'BITTER GOURD PICKLE', 'RED LEMON PICKLE', 'YELLOW LEMON PICKLE', 'GARLIC PICKLE']
FOCUS_A, FOCUS_B = (0.26, 0.42), (0.68, 0.55)

CARD = 940
CARD_CY = 905
HEADER_CY = 196
GREEN = (28, 58, 30); MAROON = (140, 22, 26); GOLD = (226, 178, 72); CREAMC = (255, 236, 196)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def ei(x): x = clamp(x); return x ** 3
def eio(x): x = clamp(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eback(x, c1=1.70158):
    x = clamp(x); c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

FONT = '/usr/share/fonts/opentype/inter/'
A = {}

def rounded_mask(sz, r):
    m = Image.new('L', (sz, sz), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, sz - 1, sz - 1], r, fill=255)
    return m

def load():
    if A: return
    A['p'] = [Image.open(f'{D}/p{i}.png').convert('RGB').resize((1500, 1500), Image.LANCZOS) for i in range(10)]
    A['thumb'] = [p.resize((300, 300), Image.LANCZOS) for p in A['p']]
    A['logo'] = Image.open(f'{D}/logo.png').convert('RGBA')
    A['rib'] = [Image.open(f'{D}/rib{i}.png').convert('RGBA') for i in range(10)]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    A['xx'], A['yy'] = xx, yy
    r = np.sqrt((xx - W / 2) ** 2 + (yy - CARD_CY) ** 2)
    g = np.clip(r / (H * 0.62), 0, 1)[..., None]
    A['bg'] = np.array([252, 242, 222], np.float32) * (1 - g) + np.array([214, 172, 118], np.float32) * g
    A['theta'] = np.arctan2(yy - CARD_CY, xx - W / 2)
    A['rfall'] = np.clip(r / 900, 0, 1) ** 0.7
    vr = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2)
    A['vig'] = np.clip(1 - 0.6 * vr ** 2.2, 0, 1)[..., None]
    A['mask'] = rounded_mask(CARD, 38)
    sh = Image.new('L', (CARD + 120, CARD + 120), 0)
    ImageDraw.Draw(sh).rounded_rectangle([60, 60, 60 + CARD, 60 + CARD], 40, fill=170)
    A['shadow'] = sh.filter(ImageFilter.GaussianBlur(26))
    A['fB'] = lambda s: ImageFont.truetype(FONT + 'Inter-ExtraBold.otf', s)
    A['fS'] = lambda s: ImageFont.truetype(FONT + 'Inter-SemiBold.otf', s)
    A['fD'] = lambda s: ImageFont.truetype(FONT + 'InterDisplay-Bold.otf', s)
    # whatsapp icon from poster footer
    wa = Image.open(f'{D}/p9.png').convert('RGB').crop((112, 1826, 196, 1910)).resize((84, 84), Image.LANCZOS)
    wm = Image.new('L', (84, 84), 0); ImageDraw.Draw(wm).ellipse([1, 1, 82, 82], fill=255)
    wa = wa.convert('RGBA'); wa.putalpha(wm); A['wa'] = wa
    A['footer'] = make_footer()
    rng = np.random.default_rng(11)
    A['parts'] = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(3, 9), rng.uniform(25, 80),
                   rng.uniform(0, 6.28), rng.uniform(0.3, 0.9)) for _ in range(80)]
    rng = np.random.default_rng(3)
    A['grid_from'] = [(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-40, 40)) for _ in range(10)]
    A['grid_rot'] = [rng.uniform(-5, 5) for _ in range(10)]

def make_footer():
    fh = 250
    im = Image.new('RGBA', (W, fh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(5)
    pts = [(0, fh)] + [(x, 26 + rng.uniform(-14, 14)) for x in range(0, W + 30, 30)] + [(W, fh)]
    d.polygon(pts, fill=(24, 52, 26, 255))
    d.line([(60, 40), (W - 60, 40)], fill=GOLD + (120,), width=2)
    im.alpha_composite(A['wa'], (150, 70))
    d.text((254, 62), '+91 62352 51819', font=A['fB'](76), fill=(255, 246, 228, 255))
    t = '@pick.n.bites   •   www.picknbites.in'
    f = A['fS'](34)
    d.text((W / 2 - f.getlength(t) / 2, 172), t, font=f, fill=GOLD + (255,))
    return im

# ---------- helpers ----------
def view(img, s, f, out=CARD):
    Ws = img.size[0]
    cx = 0.5 + (f[0] - 0.5) * (1 - 1 / s); cy = 0.5 + (f[1] - 0.5) * (1 - 1 / s)
    a = Ws / (out * s)
    return img.transform((out, out), Image.AFFINE, (a, 0, (cx - 0.5 / s) * Ws, 0, a, (cy - 0.5 / s) * Ws),
                         resample=Image.BICUBIC)

def over(base, im, x, y, alpha=1.0):
    if alpha <= 0.003: return base
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]; x, y = int(round(x)), int(round(y))
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return base
    sub = a[y0 - y:y1 - y, x0 - x:x1 - x]
    al = sub[..., 3:4] / 255 * alpha
    base[y0:y1, x0:x1] = base[y0:y1, x0:x1] * (1 - al) + sub[..., :3] * al
    return base

def over_c(base, im, cx, cy, alpha=1.0):
    return over(base, im, cx - im.size[0] / 2, cy - im.size[1] / 2, alpha)

def beat_pulse(t, amp=0.035, tau=0.13):
    v = 0.0
    for b in BEATS:
        if b <= t < b + 0.6: v += amp * math.exp(-(t - b) / tau)
    return v

def text_im(txt, font, color, spacing=0, stroke=0, stroke_fill=None):
    w = sum(font.getlength(ch) for ch in txt) + spacing * (len(txt) - 1) + 24 + 2 * stroke
    h = int(font.size * 1.35) + 2 * stroke
    im = Image.new('RGBA', (int(w), h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = 12 + stroke
    for ch in txt:
        d.text((x, stroke), ch, font=font, fill=color, stroke_width=stroke, stroke_fill=stroke_fill)
        x += font.getlength(ch) + spacing
    return im

def scaled(im, s, angle=0.0, sx=1.0):
    w = max(2, int(im.size[0] * s * sx)); h = max(2, int(im.size[1] * s))
    out = im.resize((w, h), Image.BICUBIC) if (w, h) != im.size else im
    if abs(angle) > 0.05: out = out.rotate(angle, resample=Image.BICUBIC, expand=True)
    return out

def background(t, beat_amp=1.0):
    bg = A['bg'].copy()
    rays = (0.5 + 0.5 * np.cos(14 * (A['theta'] - 0.12 * t))) ** 6 * A['rfall']
    k = 0.10 + 0.10 * beat_pulse(t, 1.0, 0.18) * beat_amp
    bg += rays[..., None] * k * np.array([255, 190, 110], np.float32)
    return bg

def particles(base, t, color=(255, 196, 110), strength=1.0):
    lay = Image.new('L', (W // 2, H // 2), 0); d = ImageDraw.Draw(lay)
    for (x, y, r, sp, ph, br) in A['parts']:
        yy = (y - sp * t) % H; xx = (x + 22 * math.sin(t * 0.8 + ph)) % W
        tw = 0.55 + 0.45 * math.sin(t * 2.4 + ph * 3)
        d.ellipse([xx / 2 - r / 2, yy / 2 - r / 2, xx / 2 + r / 2, yy / 2 + r / 2], fill=int(255 * br * tw))
    lay = lay.filter(ImageFilter.GaussianBlur(1.8)).resize((W, H), Image.BILINEAR)
    m = np.asarray(lay).astype(np.float32)[..., None] / 255 * 0.5 * strength
    return base + m * np.array(color, np.float32)

def logo_im(width, shine=None, parts=1.0):
    lg = A['logo']
    s = width / lg.size[0]
    im = lg.resize((int(lg.size[0] * s), int(lg.size[1] * s)), Image.LANCZOS)
    if shine is not None and 0 < shine < 1:
        a = np.asarray(im).astype(np.float32)
        h, w = a.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        pos = -0.3 * w + shine * 1.6 * w
        band = np.exp(-((xx + yy * 0.6 - pos) / (w * 0.05)) ** 2)[..., None]
        a[..., :3] = a[..., :3] + (255 - a[..., :3]) * band * 0.75
        im = Image.fromarray(a.astype(np.uint8))
    return im

def card_im(i, s, f):
    c = view(A['p'][i], s, f).convert('RGBA')
    c.putalpha(A['mask'])
    d = ImageDraw.Draw(c)
    d.rounded_rectangle([1, 1, CARD - 2, CARD - 2], 38, outline=(255, 250, 238, 255), width=6)
    return c

def place_card(base, cimg, cx, cy, s=1.0, ang=0.0, sx=1.0, alpha=1.0):
    sh = A['shadow']
    shi = Image.new('RGBA', sh.size, (40, 20, 5, 255)); shi.putalpha(sh)
    base = over_c(base, scaled(shi, s, ang, sx), cx + 8, cy + 26 * s, alpha)
    return over_c(base, scaled(cimg, s, ang, sx), cx, cy, alpha)

# ---------- poster section ----------
def card_content(k, t):
    i, t0, t1, _ = SLOTS[k]
    u = clamp((t - t0) / (t1 - t0))
    fa, fb = (FOCUS_A, FOCUS_B) if i % 2 == 0 else (FOCUS_B, FOCUS_A)
    mids = [b for b in BEATS if t0 + 0.05 < b < t1 - 0.05]
    s = 1.02 + 0.07 * u; f = fa
    if mids and t >= mids[0]:
        q = eo((t - mids[0]) / 0.35)
        f = (fa[0] + (fb[0] - fa[0]) * q, fa[1] + (fb[1] - fa[1]) * q); s += 0.10 * q
    return card_im(i, s, f)

def sway(t):
    return 1.4 * math.sin(2 * math.pi * t / 3.6) if t < 13.65 else 0.8 * math.sin(2 * math.pi * t / 5)

def draw_cards(base, t):
    k = next(j for j, sl in enumerate(SLOTS) if sl[1] <= t < sl[2])
    i, t0, t1, tr = SLOTS[k]
    dt = t - t0
    pulse = 1 + beat_pulse(t, 0.035 if t < 13.6 else 0.015)
    ang = sway(t)
    cx, cy = W / 2, CARD_CY
    prev = SLOTS[k - 1] if k > 0 else None
    nxt = SLOTS[k + 1] if k + 1 < len(SLOTS) else None
    flash = 0.0
    # outgoing flip squash happens before the cut
    if nxt and nxt[3] == 'flip' and t > t1 - 0.14:
        q = ei((t - (t1 - 0.14)) / 0.14)
        return place_card(base, card_content(k, t), cx, cy, pulse * (1 + 0.05 * q), ang, max(0.02, 1 - q)), 0
    cur = card_content(k, t)
    if tr == 'punch':
        q = eo(dt / 0.32)
        base = place_card(base, cur, cx, cy, pulse * (1.45 - 0.45 * q), ang * q)
        flash = math.exp(-dt / 0.09) * (1.0 if k == 0 else 0.55)
    elif tr in ('swingR', 'swingL'):
        sg = 1 if tr == 'swingR' else -1
        if prev and dt < 0.3:
            q = ei(dt / 0.3)
            base = place_card(base, card_content(k - 1, t), cx - sg * 1250 * q, cy + 80 * q, 1 - 0.15 * q, sg * 25 * q)
        q = eback(dt / 0.42, 1.2)
        base = place_card(base, cur, cx + sg * 1250 * (1 - q), cy, pulse, ang - sg * 22 * (1 - q))
    elif tr == 'flip':
        q = eback(dt / 0.2, 1.0)
        base = place_card(base, cur, cx, cy, pulse * (1.05 - 0.05 * clamp(q)), ang, max(0.02, q))
    elif tr == 'drop':
        if prev and dt < 0.32:
            q = ei(dt / 0.32)
            base = place_card(base, card_content(k - 1, t), cx, cy + 1500 * q, 1, -18 * q)
        q = eback(dt / 0.45, 1.6)
        base = place_card(base, cur, cx, cy - 1500 * (1 - q), pulse, ang + 10 * (1 - clamp(q)))
    elif tr == 'spin':
        if prev and dt < 0.2:
            q = ei(dt / 0.2)
            base = place_card(base, card_content(k - 1, t), cx, cy, 1 - 0.95 * q, 90 * q, alpha=1 - q)
        q = eo(dt / 0.45)
        base = place_card(base, cur, cx, cy, pulse * (0.15 + 0.85 * q), ang - 200 * (1 - q))
    elif tr == 'rise':
        if prev and dt < 0.5:
            q = eio(dt / 0.5)
            base = place_card(base, card_content(k - 1, t), cx, cy - 70 * q, 1 - 0.06 * q, sway(t), alpha=1 - q)
            base = place_card(base, cur, cx, cy + 90 * (1 - q), pulse * (0.94 + 0.06 * q), ang, alpha=q)
        else:
            base = place_card(base, cur, cx, cy, pulse, ang)
    return base, flash

def draw_caption(base, t, k):
    i, t0, t1, tr = SLOTS[k]
    dt = t - t0
    rib = A['rib'][i]
    s = 98 / rib.size[1]
    rw = rib.size[0] * s
    if rw > 900: s *= 900 / rw
    q = eback((dt - 0.05) / 0.4, 1.3)
    ri = scaled(rib, s * (1 + beat_pulse(t, 0.04)), -2 * (1 - clamp(q)))
    base = over_c(base, ri, W / 2 - 1300 * (1 - q), 1460, alpha=clamp(dt / 0.1))
    name = NAMES[i]
    f = A['fD'](72 if len(name) < 16 else 58)
    ti = text_im(name, f, GREEN + (255,), spacing=2)
    q2 = eback((dt - 0.12) / 0.35)
    if q2 > 0:
        base = over_c(base, scaled(ti, max(0.05, 0.6 + 0.4 * q2)), W / 2, 1572, alpha=clamp((dt - 0.12) / 0.12))
    # counter pill
    cnt = text_im(f'{i + 1:02d} / 10', A['fB'](30), (255, 246, 228, 255), spacing=1)
    pill = Image.new('RGBA', (cnt.size[0] + 24, 54), (0, 0, 0, 0))
    ImageDraw.Draw(pill).rounded_rectangle([0, 0, pill.size[0] - 1, 53], 27, fill=MAROON + (235,))
    pill.alpha_composite(cnt, (12, 7))
    base = over(base, pill, W - pill.size[0] - 70, CARD_CY - CARD / 2 + 26)
    return base

def chroma(img, k):
    k = int(round(k))
    if k <= 0: return img
    out = img.copy(); out[:, k:, 0] = img[:, :-k, 0]; out[:, :-k, 2] = img[:, k:, 2]
    return out

def header(base, t, width=740, cy=HEADER_CY, alpha=1.0):
    # shine sweep every 2 beats
    shine = None
    for b in BEATS[3::2]:
        if b <= t < b + 0.7: shine = (t - b) / 0.7
    lg = logo_im(width * (1 + beat_pulse(t, 0.025)), shine)
    return over_c(base, lg, W / 2, cy, alpha)

def footer(base, t, start=3.09):
    q = eback((t - start) / 0.5, 1.1)
    if q <= 0: return base
    return over(base, A['footer'], 0, H - A['footer'].size[1] + 300 * (1 - q))

def scene_posters(t):
    base = background(t)
    base = particles(base, t, strength=0.6)
    k = next(j for j, sl in enumerate(SLOTS) if sl[1] <= t < sl[2])
    base, flash = draw_cards(base, t)
    base = draw_caption(base, t, k)
    base = header(base, t)
    base = footer(base, t)
    dt = t - SLOTS[k][1]
    if SLOTS[k][3] == 'punch': base = chroma(base, 10 * math.exp(-dt / 0.1))
    base = base * (0.9 + 0.1 * A['vig'])
    if flash > 0.01: base = base * (1 - flash) + 255 * flash
    return base

# ---------- intro ----------
def scene_intro(t):
    base = background(t, 0.6)
    base = particles(base, t, color=(200, 130, 50), strength=0.8)
    # logo assembly: three colour parts flying in
    move = eio((t - 2.75) / 0.55)
    big_w = 980
    w = big_w + (740 - big_w) * move
    cy = 700 + (HEADER_CY - 700) * move
    lg = logo_im(w, shine=(t - 1.9) / 0.8 if 1.9 < t < 2.7 else None)
    a = np.asarray(lg).astype(np.float32)
    h, wl = a.shape[:2]
    red = (a[..., 0] > a[..., 1] + 60) | ((a[..., :3].max(axis=2) < 60) & (np.arange(wl)[None, :] > wl * 0.9))
    yy = np.arange(h)[:, None]
    tag = (~red) & (yy > h * 0.735)
    top = (~red) & (~tag)
    x0 = W / 2 - wl / 2; y0 = cy - h / 2
    def part(mask):
        b = a.copy(); b[..., 3] *= mask; return Image.fromarray(b.astype(np.uint8))
    q1 = eback((t - 0.15) / 0.7, 1.4)
    base = over(base, part(top), x0 - 900 * (1 - q1), y0, alpha=clamp((t - 0.15) / 0.2))
    q2 = eback((t - 0.55) / 0.7, 1.4)
    base = over(base, part(red), x0 + 900 * (1 - q2), y0 - 60 * (1 - q2), alpha=clamp((t - 0.55) / 0.2))
    # tagline handwriting wipe
    rv = eio((t - 1.15) / 1.1)
    if rv > 0:
        tg = part(tag); ta = np.asarray(tg).astype(np.float32)
        edge = rv * (wl + 80) - 40
        ta[..., 3] *= np.clip((edge - np.arange(wl)[None, :]) / 40, 0, 1)
        base = over(base, Image.fromarray(ta.astype(np.uint8)), x0, y0)
    # text lines on beats
    if t >= 3.09:
        q = eback((t - 3.09) / 0.4)
        ti = text_im('PREMIUM  KERALA  PICKLES', A['fB'](58), MAROON + (255,), spacing=5)
        base = over_c(base, scaled(ti, 0.5 + 0.5 * q), W / 2, 780, alpha=clamp((t - 3.09) / 0.12))
        ww = int(520 * eo((t - 3.15) / 0.5))
        base[834:839, W // 2 - ww // 2:W // 2 + ww // 2] = np.array(GOLD, np.float32)
    if t >= 3.95:
        q = eback((t - 3.95) / 0.4)
        ti = text_im('10 Bold Homemade Flavours', A['fS'](50), GREEN + (255,), spacing=1)
        base = over_c(base, ti, W / 2, 900 + 60 * (1 - q), alpha=clamp((t - 3.95) / 0.12))
    # fan of cards during the silent gap
    if t >= 4.25:
        spread = eback((t - 4.25) / 0.6, 1.2)
        tens = eio((t - 4.81) / (DROP - 4.81))
        for j, idx in enumerate([7, 3, 9, 1, 0]):
            off = j - 2
            qa = clamp(spread)
            th = A['thumb'][idx].convert('RGBA')
            m = rounded_mask(300, 22); th.putalpha(m)
            ImageDraw.Draw(th).rounded_rectangle([1, 1, 298, 298], 22, outline=(255, 250, 238, 255), width=5)
            ang = -off * 13 * spread
            sc = 1.25 + 0.15 * tens - 0.08 * abs(off)
            x = W / 2 + off * 175 * spread
            y = 1290 + abs(off) * 36 * spread + 500 * (1 - qa)
            base = place_small(base, th, x, y, sc, ang)
    # tension zoom
    if t > 4.81:
        tens = eio((t - 4.81) / (DROP - 4.81))
        z = 1 + 0.1 * tens ** 2
        im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
        nw, nh = int(W * z), int(H * z)
        im = im.resize((nw, nh), Image.BILINEAR).crop(((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))
        base = np.asarray(im).astype(np.float32)
        base *= 1 - 0.4 * tens * (1 - A['vig'])
    base = footer(base, t)
    base = base * (0.9 + 0.1 * A['vig'])
    return base * clamp(t / 0.3)

def place_small(base, im, cx, cy, s, ang, alpha=1.0):
    shd = Image.new('RGBA', im.size, (40, 20, 5, 0))
    sa = Image.new('L', im.size, 0)
    ImageDraw.Draw(sa).rounded_rectangle([8, 8, im.size[0] - 8, im.size[1] - 8], 22, fill=150)
    shd.putalpha(sa.filter(ImageFilter.GaussianBlur(10)))
    base = over_c(base, scaled(shd, s * 1.04, ang), cx + 6, cy + 14, alpha)
    return over_c(base, scaled(im, s, ang), cx, cy, alpha)

# ---------- outro ----------
def scene_outro(t):
    dt = t - OUTRO
    base = background(t)
    base = particles(base, t, strength=0.7)
    # logo grows from header to center
    q = eio(dt / 0.6)
    w = 740 + 240 * q
    cy = HEADER_CY + (430 - HEADER_CY) * q
    base = header(base, t, width=w, cy=cy)
    # 10 cards fly into a 5x2 scrapbook grid
    for j in range(10):
        r, c = divmod(j, 5)
        gx = W / 2 + (c - 2) * 200; gy = 860 + r * 225
        fx, fy, fr = A['grid_from'][j]
        qq = eback((dt - 0.04 * j) / 0.5, 1.3)
        if qq <= 0: continue
        x = gx + fx * 900 * (1 - qq); y = gy + (fy * 600 + 900) * (1 - qq)
        th = A['thumb'][j].resize((190, 190), Image.LANCZOS).convert('RGBA')
        th.putalpha(rounded_mask(190, 16))
        ImageDraw.Draw(th).rounded_rectangle([1, 1, 188, 188], 16, outline=(255, 250, 238, 255), width=4)
        base = place_small(base, th, x, y, 1 + beat_pulse(t, 0.05), A['grid_rot'][j] + fr * (1 - clamp(qq)))
    if t >= 19.04:
        qb = eback((t - 19.04) / 0.4, 2.0)
        pulse = 1 + 0.04 * math.sin((t - 19.04) * 12) * math.exp(-(t - 19.04) * 1.5)
        txt = text_im('ORDER NOW', A['fB'](64), (255, 248, 230, 255), spacing=4)
        pw, ph = txt.size[0] + 90, 118
        pill = Image.new('RGBA', (pw, ph), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle([0, 0, pw - 1, ph - 1], 59, fill=MAROON + (255,), outline=GOLD + (255,), width=5)
        pill.alpha_composite(txt, (45, 22))
        base = over_c(base, scaled(pill, max(0.05, qb * pulse)), W / 2, 1400)
        tl = text_im('Make Every Meal Special!', A['fS'](44), GREEN + (255,), spacing=1)
        q3 = eo((t - 19.2) / 0.35)
        base = over_c(base, tl, W / 2, 1528 + 40 * (1 - q3), alpha=clamp((t - 19.2) / 0.2))
    base = footer(base, t)
    base = base * (0.9 + 0.1 * A['vig'])
    return base * (1 - clamp((t - 19.85) / 0.25))

def frame(n):
    load()
    t = n / FPS
    img = scene_intro(t) if t < DROP else scene_posters(t) if t < OUTRO else scene_outro(t)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()

if __name__ == '__main__':
    if len(sys.argv) > 4:
        for n in map(int, sys.argv[4].split(',')):
            Image.frombytes('RGB', (W, H), frame(n)).save(f'{D}/r{n:04d}.png')
        sys.exit()
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-i', AUDIO, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264',
                           '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-shortest', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for k, buf in enumerate(pool.imap(frame, range(NF), chunksize=2)):
            ff.stdin.write(buf)
    ff.stdin.close(); ff.wait()
