"""Pick & Bites 9:16 'Dark Luxe' beat-synced promo. usage: render_luxe.py WORKDIR AUDIO OUT [frame,list]
WORKDIR needs p0..p9.png (posters, 2000px), logo.png (transparent logo), rib0..rib9.png (Malayalam ribbons)."""
import sys, math, subprocess, numpy as np
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter, ImageFont

D, AUDIO, OUT = sys.argv[1:4]
W, H = 1080, 1920
FPS = 30

BEATS = [0.21, 0.74, 1.25, 1.81, 2.35, 2.88, 3.46, 4.09, 4.67, 5.22, 5.78, 6.32, 6.85, 7.41, 8.01, 8.59, 9.15,
         9.75, 10.31, 10.89, 11.45, 12.0, 12.52, 13.03, 13.61, 14.14, 14.65, 15.26, 15.7, 16.25, 16.83, 17.39,
         17.95, 18.53, 19.09, 19.64, 20.22, 20.78, 21.36, 21.92, 22.48, 23.06, 23.55, 24.1, 24.75, 25.31, 25.87,
         26.42, 27.0, 27.59, 28.14, 28.58, 29.12, 29.7, 30.33, 30.93, 31.53, 32.09, 32.62, 33.2, 33.81, 34.37,
         34.93, 35.49, 36.05, 36.61, 37.17]
DUR = 37.85
NF = int(DUR * FPS)
DROP = BEATS[7]
TYPES = ['drop', 'slash', 'coin', 'zoom', 'slash', 'coin', 'zoom', 'slash', 'coin', 'drop']
SLOTS = [(j, BEATS[7 + 4 * j], BEATS[11 + 4 * j], TYPES[j]) for j in range(10)]
RAPID = [(j, BEATS[47 + j], BEATS[48 + j], 'rapid') for j in range(10)]
SLOTS = SLOTS + RAPID
OUTRO = BEATS[57]
TAGS = ['Fresh prawns  •  Kerala spices', 'Tender meat  •  Bold spices', 'Fresh fish  •  Traditional taste',
        'Tangy lemons  •  Sweet dates', 'Bilimbi  •  Sweet dates', 'Farm-fresh red mangoes',
        'Fresh bitter gourd  •  Kerala taste', 'Tangy red lemons  •  Aromatic spices',
        'Tangy yellow lemons  •  Aromatic spices', 'Bold & aromatic garlic']
SEALS = [('100%', 'NATURAL'), ('NO', 'PRESERVATIVES'), ('NO ADDED', 'COLORS'), ('MADE WITH', 'LOVE')]
L1 = ['PRAWNS', 'MEAT', 'FISH', 'LEMON & DATES', 'BILIMBI & DATES', 'RED MANGO', 'BITTER GOURD',
      'RED LEMON', 'YELLOW LEMON', 'GARLIC']
ACCENT = [(232, 186, 80), (226, 72, 60), (232, 186, 80), (246, 214, 90), (170, 210, 90), (236, 90, 60),
          (150, 200, 90), (236, 84, 64), (248, 214, 70), (240, 226, 200)]
# product focus (jar + bowl) per poster
FOC = [(0.63, 0.55), (0.66, 0.58), (0.64, 0.58), (0.62, 0.58), (0.62, 0.58), (0.64, 0.56),
       (0.62, 0.56), (0.62, 0.56), (0.62, 0.56), (0.62, 0.56)]

CX, CY, R = W // 2, 1175, 390           # product spotlight circle
HEAD_H = 290
GOLD = (226, 182, 82); GOLD2 = (255, 222, 140); MAROON = (128, 18, 24); CREAM = (250, 238, 214)
DARK1 = np.array([16, 40, 22], np.float32); DARK2 = np.array([4, 12, 7], np.float32)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def ei(x): x = clamp(x); return x ** 3
def eio(x): x = clamp(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eback(x, c1=1.70158):
    x = clamp(x); c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

FD = '/usr/share/fonts/opentype/inter/'
def F(name, size): return ImageFont.truetype(FD + name, int(size))
A = {}

def load():
    if A: return
    A['p'] = [Image.open(f'{D}/p{i}.png').convert('RGB').resize((1500, 1500), Image.LANCZOS) for i in range(10)]
    A['logo'] = Image.open(f'{D}/logo.png').convert('RGBA')
    A['rib'] = [Image.open(f'{D}/rib{i}.png').convert('RGBA') for i in range(10)]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    A['xx'], A['yy'] = xx, yy
    r = np.sqrt((xx - CX) ** 2 + (yy - CY) ** 2)
    A['r'] = r
    g = np.clip(r / 1300, 0, 1)[..., None]
    A['bg'] = DARK1 * (1 - g) + DARK2 * g
    A['glow'] = np.exp(-((r - R) / 140).clip(0) ** 2 * 1.0)[..., None] * (r > R * 0.9)[..., None]
    A['theta'] = np.arctan2(yy - CY, xx - CX)
    A['diag'] = (xx + yy * 0.55)          # coordinate along slash direction
    A['stripe'] = xx - yy * 0.45
    cm = Image.new('L', (2 * R, 2 * R), 0); ImageDraw.Draw(cm).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
    A['cmask'] = cm
    A['header'] = make_header()
    A['footer'] = make_footer()
    rng = np.random.default_rng(21)
    A['parts'] = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(2, 8), rng.uniform(30, 110),
                   rng.uniform(0, 6.28), rng.uniform(0.3, 1.0)) for _ in range(110)]
    A['ring'] = make_ring()

def make_header():
    im = Image.new('RGBA', (W, HEAD_H + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    rng = np.random.default_rng(8)
    pts = [(0, 0), (W, 0)] + [(x, HEAD_H + rng.uniform(-12, 12) + 10 * math.sin(x / 60)) for x in range(W, -1, -24)]
    d.polygon(pts, fill=CREAM + (255,))
    d.line([(0, HEAD_H - 34), (W, HEAD_H - 34)], fill=GOLD + (200,), width=3)
    lg = A['logo']; s = 660 / lg.size[0]
    lg = lg.resize((int(lg.size[0] * s), int(lg.size[1] * s)), Image.LANCZOS)
    im.alpha_composite(lg, (W // 2 - lg.size[0] // 2, 128 - lg.size[1] // 2 + 6))
    return im

def make_footer():
    fh = 210
    im = Image.new('RGBA', (W, fh), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, fh], fill=(6, 16, 9, 235))
    d.line([(0, 2), (W, 2)], fill=GOLD + (255,), width=4)
    wa = Image.open(f'{D}/p9.png').convert('RGB').crop((112, 1826, 196, 1910)).resize((78, 78), Image.LANCZOS).convert('RGBA')
    wm = Image.new('L', (78, 78), 0); ImageDraw.Draw(wm).ellipse([1, 1, 76, 76], fill=255); wa.putalpha(wm)
    f = F('InterDisplay-Black.otf', 72)
    t = '+91 62352 51819'; tw = f.getlength(t)
    x0 = W / 2 - (tw + 96) / 2
    im.alpha_composite(wa, (int(x0), 34))
    d.text((x0 + 96, 30), t, font=f, fill=GOLD2 + (255,))
    f2 = F('Inter-SemiBold.otf', 32); t2 = 'ORDER ON WHATSAPP  •  @pick.n.bites  •  picknbites.in'
    d.text((W / 2 - f2.getlength(t2) / 2, 136), t2, font=f2, fill=CREAM + (220,))
    return im

def make_ring():
    S = 2 * R + 140
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2
    d.ellipse([c - R - 10, c - R - 10, c + R + 10, c + R + 10], outline=GOLD + (255,), width=8)
    for k in range(72):  # tick ring
        a = k / 72 * 2 * math.pi; l = 26 if k % 6 == 0 else 12
        r0 = R + 30; r1 = r0 + l
        d.line([(c + r0 * math.cos(a), c + r0 * math.sin(a)), (c + r1 * math.cos(a), c + r1 * math.sin(a))],
               fill=GOLD2 + (230 if k % 6 == 0 else 140,), width=4 if k % 6 == 0 else 2)
    for k in range(8):  # dashed arcs
        a0 = k * 45 + 8
        d.arc([c - R - 22, c - R - 22, c + R + 22, c + R + 22], a0, a0 + 25, fill=CREAM + (200,), width=4)
    return im

# ---------- helpers ----------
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

def over_c(base, im, cx, cy, alpha=1.0): return over(base, im, cx - im.size[0] / 2, cy - im.size[1] / 2, alpha)

def tf(im, s=1.0, ang=0.0, sx=1.0, shear=0.0):
    w = max(2, int(im.size[0] * s * sx)); h = max(2, int(im.size[1] * s))
    out = im.resize((w, h), Image.BICUBIC) if (w, h) != im.size else im
    if abs(shear) > 0.005:
        ext = int(abs(shear) * h)
        out = out.transform((w + ext, h), Image.AFFINE, (1, shear, -ext if shear > 0 else 0, 0, 1, 0), Image.BICUBIC)
    if abs(ang) > 0.05: out = out.rotate(ang, resample=Image.BICUBIC, expand=True)
    return out

def bp(t, amp=0.035, tau=0.13):
    v = 0.0
    for b in BEATS:
        if b <= t < b + 0.6: v += amp * math.exp(-(t - b) / tau)
    return v

def text_im(txt, font, fill, spacing=0, outline=False, sw=4, shadow=False):
    w = sum(font.getlength(ch) for ch in txt) + spacing * max(0, len(txt) - 1) + 40
    h = int(font.size * 1.3) + 20
    im = Image.new('RGBA', (int(w), h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = 20
    for ch in txt:
        if outline:
            d.text((x, 6), ch, font=font, fill=fill, stroke_width=sw, stroke_fill=fill)
        else:
            d.text((x, 6), ch, font=font, fill=fill)
        x += font.getlength(ch) + spacing
    if outline:   # knock out the fill to leave only the outline
        m = Image.new('L', im.size, 0); dm = ImageDraw.Draw(m); x = 20
        for ch in txt:
            dm.text((x, 6), ch, font=font, fill=255); x += font.getlength(ch) + spacing
        a = np.asarray(im).copy(); a[..., 3] = np.clip(a[..., 3].astype(int) - np.asarray(m), 0, 255).astype(np.uint8)
        im = Image.fromarray(a)
    if shadow:
        sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); sh.putalpha(im.getchannel('A').filter(ImageFilter.GaussianBlur(8)).point(lambda v: v * 0.7))
        base = Image.new('RGBA', (im.size[0] + 10, im.size[1] + 14), (0, 0, 0, 0))
        base.alpha_composite(sh, (8, 12)); base.alpha_composite(im, (0, 0)); im = base
    return im

def fit_font(txt, name, maxw, maxs, spacing=0):
    s = maxs
    while s > 16:
        f = F(name, s)
        if sum(f.getlength(c) for c in txt) + spacing * (len(txt) - 1) <= maxw: return f
        s -= 4
    return F(name, 16)

def background(t, energy=1.0):
    bg = A['bg'].copy()
    # moving diagonal stripes
    st = (0.5 + 0.5 * np.sin((A['stripe'] + 90 * t) / 26)) ** 16
    bg += st[..., None] * np.array([40, 60, 30], np.float32) * 0.25 * energy
    # rotating light rays from the spotlight
    rays = (0.5 + 0.5 * np.cos(10 * (A['theta'] + 0.18 * t))) ** 8
    fall = np.exp(-(A['r'] / 900) ** 2)
    k = 0.10 + 0.25 * bp(t, 1.0, 0.2) * energy
    bg += (rays * fall)[..., None] * k * np.array([255, 190, 90], np.float32)
    return bg

def particles(base, t, strength=1.0, speed=1.0):
    lay = Image.new('L', (W // 2, H // 2), 0); d = ImageDraw.Draw(lay)
    for (x, y, r, sp, ph, br) in A['parts']:
        yy = (y - sp * t * speed) % H; xx = (x + 25 * math.sin(t * 0.9 + ph)) % W
        tw = 0.5 + 0.5 * math.sin(t * 3 + ph * 3)
        d.ellipse([xx / 2 - r / 2, yy / 2 - r / 2, xx / 2 + r / 2, yy / 2 + r / 2], fill=int(255 * br * tw))
    lay = lay.filter(ImageFilter.GaussianBlur(1.5)).resize((W, H), Image.BILINEAR)
    return base + np.asarray(lay).astype(np.float32)[..., None] / 255 * 0.6 * strength * np.array(GOLD2, np.float32)

def giant_word(base, t, word, alpha=0.10):
    f = F('InterDisplay-Black.otf', 300)
    ti = text_im(word + '  ' + word + '  ', f, CREAM + (255,), spacing=6, outline=True, sw=3)
    off = -((t * 140) % (ti.size[0] / 2))
    for k in range(3):
        base = over(base, ti, off + k * ti.size[0] / 2, CY - 210, alpha)
    return base

def spot_circle(i, s, f, ang=0.0):
    Ws = A['p'][i].size[0]; d = 2 * R
    cx = clamp(f[0], 0.5 / s, 1 - 0.5 / s); cy = clamp(f[1], 0.5 / s, 1 - 0.5 / s)
    a = Ws / (d * s)
    im = A['p'][i].transform((d, d), Image.AFFINE, (a, 0, (cx - 0.5 / s) * Ws, 0, a, (cy - 0.5 / s) * Ws), Image.BICUBIC)
    im = im.convert('RGBA'); im.putalpha(A['cmask'])
    return im.rotate(ang, Image.BICUBIC) if abs(ang) > 0.05 else im

def draw_spot(base, i, t, t0, t1, scale=1.0, sx=1.0, alpha=1.0, extra_zoom=0.0, ang=0.0):
    u = clamp((t - t0) / max(0.01, t1 - t0))
    s = 1.5 + 0.18 * u + extra_zoom
    f = (FOC[i][0] + 0.03 * math.sin(t * 0.9), FOC[i][1] + 0.02 * math.cos(t * 0.7))
    c = spot_circle(i, s, f, ang)
    return over_c(base, tf(c, scale, 0, sx), CX, CY, alpha)

def draw_ring(base, t, scale=1.0, spin=0.0):
    ang = -t * 25 - spin
    return over_c(base, tf(A['ring'], scale, ang), CX, CY)

def glow(base, t, strength=1.0):
    g = (0.35 + 0.65 * bp(t, 1.0, 0.18)) * strength
    return base + A['glow'] * g * 0.5 * np.array([255, 190, 90], np.float32)

def slash(base, p, colors=(MAROON, GOLD, CREAM)):
    """three diagonal bands sweeping across; p in 0..1"""
    span = W + H * 0.55
    for j, col in enumerate(colors):
        q = eio(clamp((p - j * 0.08) / 0.84))
        centre = -500 + (span + 1000) * q
        wdt = [460, 130, 40][j]
        m = np.clip((wdt - np.abs(A['diag'] - centre)) / 6, 0, 1)[..., None]
        base = base * (1 - m) + np.array(col, np.float32) * m
    return base

def chroma(img, k):
    k = int(round(k))
    if k <= 0: return img
    out = img.copy(); out[:, k:, 0] = img[:, :-k, 0]; out[:, :-k, 2] = img[:, k:, 2]
    return out

def shake(img, amt, t):
    if amt < 0.5: return img
    dx = int(amt * math.sin(t * 91)); dy = int(amt * math.cos(t * 77))
    return np.roll(np.roll(img, dx, axis=1), dy, axis=0)

def draw_title(base, t, i, t0):
    dt = t - t0
    w1 = L1[i]
    f1 = fit_font(w1, 'InterDisplay-Black.otf', 980, 190, 4)
    a1 = text_im(w1, f1, ACCENT[i] + (255,), spacing=4, shadow=True)
    q = eo(dt / 0.28)
    base = over_c(base, tf(a1, 1 + bp(t, 0.04), 0, 1, shear=-0.35 * (1 - q)), W / 2 - 1200 * (1 - q), 455,
                  alpha=clamp(dt / 0.08))
    f2 = F('InterDisplay-Black.otf', 120)
    a2 = text_im('PICKLE', f2, CREAM + (255,), spacing=26, outline=True, sw=4)
    q2 = eo((dt - 0.08) / 0.28)
    if q2 > 0:
        base = over_c(base, tf(a2, 1, 0, 1, shear=0.35 * (1 - q2)), W / 2 + 1200 * (1 - q2), 598,
                      alpha=clamp((dt - 0.08) / 0.08))
    # underline bar
    bw = int(300 * eo((dt - 0.15) / 0.35))
    if bw > 2: base[672:680, W // 2 - bw // 2:W // 2 + bw // 2] = np.array(ACCENT[i], np.float32)
    return base

def draw_tag(base, t, i, tb):
    if t < tb: return base
    q = eo((t - tb) / 0.35)
    ti = text_im(TAGS[i], F('Inter-SemiBold.otf', 38), CREAM + (255,), spacing=2)
    return over_c(base, ti, W / 2, 706 + 30 * (1 - q), alpha=q)

def draw_seal(base, t, k, tb):
    if t < tb: return base
    q = eback((t - tb) / 0.35, 2.2)
    a, b = SEALS[k % 4]
    S = 230
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse([4, 4, S - 5, S - 5], fill=MAROON + (255,), outline=GOLD2 + (255,), width=6)
    d.ellipse([18, 18, S - 19, S - 19], outline=GOLD + (200,), width=2)
    f1 = F('InterDisplay-Black.otf', 40); f2 = fit_font(b, 'Inter-ExtraBold.otf', 170, 34)
    d.text((S / 2 - f1.getlength(a) / 2, 62), a, font=f1, fill=GOLD2 + (255,))
    d.text((S / 2 - f2.getlength(b) / 2, 118), b, font=f2, fill=CREAM + (255,))
    ang = 14 - 30 * (1 - clamp(q))
    return over_c(base, tf(im, max(0.05, (2.2 - 1.2 * q)) * (1 + bp(t, 0.05)), ang), CX + R - 30, CY - R + 120,
                  alpha=clamp((t - tb) / 0.1))

def draw_ribbon(base, t, i, t0):
    dt = t - t0
    rib = A['rib'][i]; s = 104 / rib.size[1]
    if rib.size[0] * s > 860: s = 860 / rib.size[0]
    q = eback((dt - 0.1) / 0.45, 1.6)
    if q <= 0: return base
    im = tf(rib, s * max(0.05, q) * (1 + bp(t, 0.05)), -4)
    return over_c(base, im, CX, CY + R + 40, alpha=clamp((dt - 0.1) / 0.1))

def chrome(base, t, head_y=0.0, foot=True):
    base = over(base, A['header'], 0, head_y)
    if foot: base = over(base, A['footer'], 0, H - A['footer'].size[1])
    return base

def vignette(base):
    v = np.clip(1 - 0.55 * ((A['xx'] - W / 2) ** 2 / W ** 2 + (A['yy'] - H / 2) ** 2 / H ** 2) * 2.2, 0.3, 1)
    return base * v[..., None]

# ---------- poster section ----------
def scene_posters(t):
    k = next(j for j, sl in enumerate(SLOTS) if sl[1] <= t < sl[2])
    i, t0, t1, tr = SLOTS[k]
    dt = t - t0
    prev = SLOTS[k - 1] if k else None
    calm = False
    base = background(t, 0.5 if calm else 1.0)
    base = giant_word(base, t, L1[i].split(' ')[0], 0.09)
    base = glow(base, t, 0.6 if calm else 1.0)
    pulse = 1 + bp(t, 0.012 if calm else 0.03)
    mids = [b for b in BEATS if t0 + 0.05 < b < t1 - 0.05]
    ez = sum(0.12 * eo((t - m) / 0.3) for m in mids if t >= m)
    flash = 0; ab = 0; sh = 0
    if tr == 'drop':
        q = eo(dt / 0.35)
        base = draw_spot(base, i, t, t0, t1, pulse * (0.4 + 0.6 * q), extra_zoom=ez)
        flash = math.exp(-dt / 0.1); ab = 14 * math.exp(-dt / 0.12); sh = 22 * math.exp(-dt / 0.12)
    elif tr == 'coin':
        if dt < 0.14 and prev:
            q = ei(dt / 0.14)
            base = draw_spot(base, prev[0], t, prev[1], prev[2], 1, sx=max(0.02, 1 - q))
        else:
            q = eback((dt - 0.14) / 0.25, 1.2)
            base = draw_spot(base, i, t, t0, t1, pulse, sx=max(0.02, q), extra_zoom=ez)
    elif tr == 'zoom':
        if dt < 0.25 and prev:
            q = ei(dt / 0.25)
            base = draw_spot(base, prev[0], t, prev[1], prev[2], 1 + 1.2 * q, alpha=1 - q)
        q = eo(dt / 0.35)
        base = draw_spot(base, i, t, t0, t1, pulse * (0.2 + 0.8 * q), alpha=clamp(dt / 0.15), extra_zoom=ez,
                         ang=-90 * (1 - q))
        flash = 0.4 * math.exp(-dt / 0.08)
    elif tr == 'soft':
        if dt < 0.5 and prev:
            q = eio(dt / 0.5)
            base = draw_spot(base, prev[0], t, prev[1], prev[2], 1 + 0.05 * q, alpha=1 - q)
            base = draw_spot(base, i, t, t0, t1, 0.94 + 0.06 * q, alpha=q)
        else:
            base = draw_spot(base, i, t, t0, t1, pulse, extra_zoom=ez * 0.5)
    elif tr == 'rapid':
        q = eo(dt / 0.25)
        base = draw_spot(base, i, t, t0, t1, pulse * (1.2 - 0.2 * q), extra_zoom=0.1)
        flash = 0.35 * math.exp(-dt / 0.07); ab = 8 * math.exp(-dt / 0.1)
    else:  # slash
        base = draw_spot(base, i, t, t0, t1, pulse, extra_zoom=ez)
    base = draw_ring(base, t, pulse, spin=(200 * eo(dt / 0.5) if tr in ('slash', 'coin', 'drop') else 0))
    base = draw_ribbon(base, t, i, t0)
    base = draw_title(base, t, i, t0)
    if tr != 'rapid' and len(mids) >= 2:
        base = draw_tag(base, t, i, mids[0])
        base = draw_seal(base, t, k, mids[1])
    base = particles(base, t, 0.8 if not calm else 0.5)
    if tr == 'slash' and dt < 0.4:
        base = slash(base, 0.5 + dt / 0.4 * 0.5)
    nxt = SLOTS[k + 1] if k + 1 < len(SLOTS) else None
    if nxt and nxt[3] == 'slash' and t > t1 - 0.4:
        base = slash(base, (t - (t1 - 0.4)) / 0.4 * 0.5)
    base = chrome(base, t)
    base = vignette(base)
    base = shake(chroma(base, ab), sh, t)
    if flash > 0.01: base = base * (1 - flash) + 255 * flash
    return base

# ---------- intro ----------
def logo_parts(width):
    lg = A['logo']; s = width / lg.size[0]
    lg = lg.resize((int(lg.size[0] * s), int(lg.size[1] * s)), Image.LANCZOS)
    a = np.asarray(lg).astype(np.float32); h, wl = a.shape[:2]
    red = (a[..., 0] > a[..., 1] + 60) | ((a[..., :3].max(axis=2) < 60) & (np.arange(wl)[None, :] > wl * 0.9))
    tag = (~red) & (np.arange(h)[:, None] > h * 0.735)
    top = (~red) & (~tag)
    def part(m):
        b = a.copy(); b[..., 3] *= m; return b
    return part(top), part(red), part(tag)

def scene_intro(t):
    base = background(t, 0.7)
    base = particles(base, t, 0.9, 0.6)
    # cream badge circle grows, logo builds inside
    move = eio((t - 1.95) / 0.4)                      # badge flies away / header drops in
    bq = eback((t - 0.05) / 0.6, 1.3)
    bR = 500 * bq * (1 - move) + 1 * move
    cyb = 960
    if bR > 4:
        rr = np.sqrt((A['xx'] - W / 2) ** 2 + (A['yy'] - cyb) ** 2)[..., None]
        m = np.clip((bR - rr) / 3, 0, 1)
        base = base * (1 - m) + np.array(CREAM, np.float32) * m
        ringm = np.clip(1 - np.abs(rr - bR - 16) / 4, 0, 1)
        base = base * (1 - ringm) + np.array(GOLD, np.float32) * ringm
        base = over_c(base, tf(A['ring'], bR / R * 1.02, -t * 40), W / 2, cyb, alpha=0.6 * (1 - move))
    if move < 1:
        top, red, tag = logo_parts(900)
        h, wl = top.shape[:2]
        x0 = W / 2 - wl / 2; y0 = cyb - h / 2
        sc = 1 - move
        q1 = eback((t - 0.25) / 0.5, 1.5)
        q2 = eback((t - 0.5) / 0.5, 1.5)
        rv = eio((t - 0.85) / 0.9)
        tg = tag.copy(); edge = rv * (wl + 80) - 40
        tg[..., 3] *= np.clip((edge - np.arange(wl)[None, :]) / 40, 0, 1)
        layer = np.zeros_like(top)
        def comp(dst, src, dx, dy):
            dx, dy = int(dx), int(dy); sh = np.zeros_like(src); hh, ww = src.shape[:2]
            if abs(dx) < ww and abs(dy) < hh:
                sh[max(0, dy):hh + min(0, dy), max(0, dx):ww + min(0, dx)] = src[max(0, -dy):hh - max(0, dy), max(0, -dx):ww - max(0, dx)]
            src = sh
            al = src[..., 3:4] / 255
            dst[..., :3] = dst[..., :3] * (1 - al) + src[..., :3] * al
            dst[..., 3:4] = np.maximum(dst[..., 3:4], src[..., 3:4])
            return dst
        if q1 > 0: layer = comp(layer, top * np.array([1, 1, 1, clamp((t - 0.25) / 0.15)]), -700 * (1 - q1), 0)
        if q2 > 0: layer = comp(layer, red * np.array([1, 1, 1, clamp((t - 0.5) / 0.15)]), 700 * (1 - q2), 0)
        layer = comp(layer, tg, 0, 0)
        li = Image.fromarray(np.clip(layer, 0, 255).astype(np.uint8))
        base = over_c(base, tf(li, max(0.05, sc)), W / 2, cyb - 600 * move, alpha=1 - move)
    # header drops in
    hq = eback((t - 2.0) / 0.45, 1.2)
    if hq > 0: base = chrome(base, t, head_y=-(HEAD_H + 40) * (1 - hq), foot=False)
    # kinetic words on beats
    words = [(2.35, 'PREMIUM', GOLD2, 160, 700), (2.88, 'KERALA', CREAM, 200, 920), (3.46, 'PICKLES', (236, 84, 64), 220, 1150)]
    tens = eio((t - 3.7) / (DROP - 3.7)) if t > 3.7 else 0
    for j, (tb, wd, col, sz, y) in enumerate(words):
        if t < tb: continue
        q = eback((t - tb) / 0.3, 2.0)
        ti = text_im(wd, F('InterDisplay-Black.otf', sz), col + (255,), spacing=6, shadow=True,
                     outline=(j == 1))
        side = -1 if j % 2 == 0 else 1
        base = over_c(base, tf(ti, max(0.05, (1.6 - 0.6 * q)) * (1 + 0.15 * tens), 0, 1, shear=0.3 * side * (1 - clamp(q))),
                      W / 2 + side * 60 * (1 - clamp(q)), y + (y - 920) * 0.25 * tens, alpha=clamp((t - tb) / 0.08))
    if t >= 3.6:
        q = eo((t - 3.6) / 0.3)
        ti = text_im('10 BOLD HOMEMADE FLAVOURS', F('Inter-ExtraBold.otf', 44), GOLD + (255,), spacing=6)
        base = over_c(base, ti, W / 2, 1390 + 40 * (1 - q), alpha=q)
        bw = int(560 * q); base[1440:1444, W // 2 - bw // 2:W // 2 + bw // 2] = np.array(GOLD, np.float32)
    if tens > 0:   # silence: tighten, darken, shake slightly
        base = shake(base, 6 * tens, t)
        base = base * (1 - 0.35 * tens) + 0
    fq = eback((t - 2.35) / 0.5, 1.1)
    if fq > 0: base = over(base, A['footer'], 0, H - A['footer'].size[1] + 260 * (1 - fq))
    base = vignette(base)
    return base * clamp(t / 0.25)

# ---------- outro ----------
def scene_outro(t):
    dt = t - OUTRO
    base = background(t)
    base = glow(base, t, 0.8)
    # badge in centre with logo, 10 orbiting product bubbles
    q = eback(dt / 0.55, 1.3)
    bR = 330 * q
    rr = np.sqrt((A['xx'] - CX) ** 2 + (A['yy'] - CY) ** 2)[..., None]
    if bR > 3:
        m = np.clip((bR - rr) / 3, 0, 1)
        base = base * (1 - m) + np.array(CREAM, np.float32) * m
        base = over_c(base, tf(A['ring'], bR / R * 1.0, -t * 30), CX, CY)
        lg = A['logo']; s = 560 / lg.size[0] * q
        base = over_c(base, lg.resize((max(2, int(lg.size[0] * s)), max(2, int(lg.size[1] * s))), Image.LANCZOS), CX, CY)
    orbit = 470 * eo(dt / 0.7)
    for j in range(10):
        a = j / 10 * 2 * math.pi + t * 0.9
        x = CX + orbit * math.cos(a); y = CY + orbit * 0.95 * math.sin(a)
        qj = eback((dt - 0.04 * j) / 0.4, 1.5)
        if qj <= 0: continue
        th = spot_circle(j, 1.5, FOC[j]).resize((150, 150), Image.LANCZOS)
        d = ImageDraw.Draw(th); d.ellipse([1, 1, 148, 148], outline=GOLD + (255,), width=5)
        base = over_c(base, tf(th, qj * (1 + bp(t, 0.08))), x, y)
    # headline
    if dt > 0.1:
        qq = eo((dt - 0.1) / 0.35)
        ti = text_im('10 FLAVOURS', F('InterDisplay-Black.otf', 150), GOLD2 + (255,), spacing=4, shadow=True)
        base = over_c(base, tf(ti, 1, 0, 1, -0.3 * (1 - qq)), W / 2 - 900 * (1 - qq), 470)
        ti2 = text_im('ONE TRADITION', F('InterDisplay-Black.otf', 96), CREAM + (255,), spacing=16, outline=True, sw=3)
        q2 = eo((dt - 0.2) / 0.35)
        base = over_c(base, tf(ti2, 1, 0, 1, 0.3 * (1 - q2)), W / 2 + 900 * (1 - q2), 610)
    if t >= 33.2:
        qb = eback((t - 33.2) / 0.4, 2.2)
        pulse = 1 + 0.06 * bp(t, 1.0, 0.15)
        txt = text_im('ORDER NOW', F('InterDisplay-Black.otf', 70), (40, 14, 6, 255), spacing=6)
        pw, ph = txt.size[0] + 100, 130
        pill = Image.new('RGBA', (pw, ph), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle([0, 0, pw - 1, ph - 1], 65, fill=GOLD2 + (255,), outline=CREAM + (255,), width=5)
        pill.alpha_composite(txt, (50, 14))
        base = over_c(base, tf(pill, max(0.05, qb * pulse)), W / 2, 1640)
    base = particles(base, t, 1.0)
    base = chrome(base, t)
    base = vignette(base)
    if dt < 0.12: base = base * (1 - (1 - dt / 0.12) * 0.6) + 255 * (1 - dt / 0.12) * 0.6
    if t >= 34.93:
        q = eo((t - 34.93) / 0.4)
        ti = text_im('Homemade Goodness in Every Bite', F('Inter-SemiBold.otf', 44), CREAM + (255,), spacing=2)
        base = over_c(base, ti, W / 2, 735 + 30 * (1 - q), alpha=q)
    return base * (1 - clamp((t - 37.3) / 0.5))

def frame(n):
    load()
    t = n / FPS
    img = scene_intro(t) if t < DROP else scene_posters(t) if t < OUTRO else scene_outro(t)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()

if __name__ == '__main__':
    if len(sys.argv) > 4:
        for n in map(int, sys.argv[4].split(',')):
            Image.frombytes('RGB', (W, H), frame(n)).save(f'{D}/l{n:04d}.png')
        sys.exit()
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-i', AUDIO, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264',
                           '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-shortest', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for buf in pool.imap(frame, range(NF), chunksize=2):
            ff.stdin.write(buf)
    ff.stdin.close(); ff.wait()
