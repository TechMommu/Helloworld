import sys, math, subprocess, numpy as np
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter, ImageFont

D = sys.argv[1]            # work dir with p0..p9.png
AUDIO = sys.argv[2]
OUT = sys.argv[3]
N = 1080
FPS = 30
DUR = 20.1
NF = int(DUR * FPS)

BEATS = [3.09, 3.95, 4.81, 5.67, 6.55, 7.45, 8.31, 9.22, 10.1, 11.01, 11.91,
         12.7, 13.65, 14.56, 15.44, 16.32, 17.23, 18.11, 19.04]
DROP = 5.67
# (poster index, start, end, transition-in type)
SLOTS = [(0, 5.67, 7.45, 'punch'), (1, 7.45, 8.31, 'whip'), (2, 8.31, 9.22, 'iris'),
         (3, 9.22, 10.1, 'slice'), (4, 10.1, 11.01, 'punch'), (5, 11.01, 11.91, 'whipv'),
         (6, 11.91, 13.65, 'iris'), (7, 13.65, 15.44, 'fade'), (8, 15.44, 16.32, 'fade'),
         (9, 16.32, 18.11, 'fade')]
OUTRO = 18.11
# focus points (headline side / product side) per poster, normalized
FOCUS_A = (0.24, 0.42)
FOCUS_B = (0.68, 0.55)

CREAM = np.array([246, 233, 207], np.float32)
GREEN = (28, 58, 30)
MAROON = (140, 22, 26)
GOLD = (226, 178, 72)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def eio(x): x = clamp(x); return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eback(x):
    x = clamp(x); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

# ---------- assets (loaded per worker) ----------
A = {}
def load():
    if A: return
    A['p'] = [Image.open(f'{D}/p{i}.png').convert('RGB').resize((1600, 1600), Image.LANCZOS) for i in range(10)]
    full = Image.open(f'{D}/p2.png').convert('RGB')
    logo = full.crop((60, 30, 1000, 352))
    la = np.asarray(logo).astype(np.float32)
    lum = la @ np.array([.299, .587, .114], np.float32)
    alpha = np.clip((205 - lum) / 55, 0, 1)
    alpha[:, :6] = 0; alpha[:, -6:] = 0
    A['logo'] = logo
    A['logo_a'] = Image.fromarray((alpha * 255).astype(np.uint8))
    A['foot'] = full.crop((0, 1755, 2000, 1950))
    # mosaic wall 4x4 tiles of 1080 (index 9 / garlic at tile (1,1))
    order = [3, 1, 5, 7, 2, 9, 0, 4, 8, 6, 3, 1, 5, 0, 7, 2]
    wall = Image.new('RGB', (4 * N, 4 * N))
    small = [p.resize((N - 24, N - 24), Image.LANCZOS) for p in A['p']]
    for k, idx in enumerate(order):
        wall.paste(small[idx], ((k % 4) * N + 12, (k // 4) * N + 12))
    A['wall'] = wall.resize((2160, 2160), Image.LANCZOS)  # half-res wall; tile = 540
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    r = np.sqrt((xx - N / 2) ** 2 + (yy - N / 2) ** 2) / (N * 0.72)
    A['vig'] = np.clip(1 - 0.55 * r ** 2.2, 0, 1)[..., None]
    A['xx'], A['yy'] = xx, yy
    g = np.clip(r * 1.1, 0, 1)[..., None]
    A['introbg'] = (np.array([250, 239, 216], np.float32) * (1 - g) + np.array([205, 165, 112], np.float32) * g)
    A['f_bold'] = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf', 50)
    A['f_semi'] = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-SemiBold.otf', 40)
    A['f_big'] = ImageFont.truetype('/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf', 96)
    rng = np.random.default_rng(7)
    A['parts'] = [(rng.uniform(0, N), rng.uniform(0, N), rng.uniform(2, 7), rng.uniform(20, 70),
                   rng.uniform(0, 6.28), rng.uniform(0.25, 0.8)) for _ in range(55)]

# ---------- primitives ----------
def view(img, s, f, ox=0.0, oy=0.0, out=N):
    W = img.size[0]
    cx = 0.5 + (f[0] - 0.5) * (1 - 1 / s)
    cy = 0.5 + (f[1] - 0.5) * (1 - 1 / s)
    a = W / (out * s)
    c = (cx - (out / 2 + ox) / (out * s)) * W
    fy = (cy - (out / 2 + oy) / (out * s)) * W
    im = img.transform((out, out), Image.AFFINE, (a, 0, c, 0, a, fy), resample=Image.BICUBIC, fillcolor=(20, 14, 10))
    return np.asarray(im).astype(np.float32)

def beat_pulse(t, amp=0.035, tau=0.13):
    v = 0.0
    for b in BEATS:
        if b <= t < b + 0.6: v += amp * math.exp(-(t - b) / tau)
    return v

def text_img(txt, font, color, spacing=0):
    w = sum(font.getbbox(ch)[2] for ch in txt) + spacing * (len(txt) - 1) + 20
    h = font.size * 1.4
    im = Image.new('RGBA', (int(w), int(h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im); x = 10
    for ch in txt:
        d.text((x, 0), ch, font=font, fill=color); x += font.getbbox(ch)[2] + spacing
    return im

def over(base, rgba_img, x, y, alpha=1.0):
    """composite PIL RGBA onto float array base at x,y"""
    if alpha <= 0: return base
    a = np.asarray(rgba_img).astype(np.float32)
    h, w = a.shape[:2]
    x, y = int(x), int(y)
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(N, x + w), min(N, y + h)
    if x1 <= x0 or y1 <= y0: return base
    sub = a[y0 - y:y1 - y, x0 - x:x1 - x]
    al = sub[..., 3:4] / 255 * alpha
    base[y0:y1, x0:x1] = base[y0:y1, x0:x1] * (1 - al) + sub[..., :3] * al
    return base

def particles(base, t, color=(255, 214, 140), strength=1.0):
    lay = Image.new('L', (N // 2, N // 2), 0)
    d = ImageDraw.Draw(lay)
    for (x, y, r, sp, ph, br) in A['parts']:
        yy = (y - sp * t) % N; xx = (x + 18 * math.sin(t * 0.8 + ph)) % N
        tw = 0.55 + 0.45 * math.sin(t * 2.2 + ph * 3)
        d.ellipse([xx / 2 - r / 2, yy / 2 - r / 2, xx / 2 + r / 2, yy / 2 + r / 2], fill=int(255 * br * tw))
    lay = lay.filter(ImageFilter.GaussianBlur(1.6)).resize((N, N), Image.BILINEAR)
    m = np.asarray(lay).astype(np.float32)[..., None] / 255 * 0.55 * strength
    return base + m * np.array(color, np.float32)

def light_leak(base, t, strength=1.0):
    px = N * (0.85 + 0.25 * math.sin(t * 0.45)); py = N * (0.15 + 0.2 * math.cos(t * 0.37))
    d2 = ((A['xx'] - px) ** 2 + (A['yy'] - py) ** 2) / (N * 0.55) ** 2
    m = np.exp(-d2)[..., None] * 0.22 * strength
    return base + m * np.array([255, 150, 60], np.float32)

def chroma(img, k):
    k = int(round(k))
    if k <= 0: return img
    out = img.copy()
    out[:, k:, 0] = img[:, :-k, 0]; out[:, :-k, 2] = img[:, k:, 2]
    return out

# ---------- scenes ----------
def poster_frame(i, t, t0, t1):
    """single poster at time t inside its slot, with Ken Burns + beat pulses"""
    u = (t - t0) / (t1 - t0)
    fa, fb = (FOCUS_A, FOCUS_B) if i % 2 == 0 else (FOCUS_B, FOCUS_A)
    mids = [b for b in BEATS if t0 + 0.05 < b < t1 - 0.05]
    s = 1.03 + 0.07 * u
    f = fa
    if mids and t >= mids[0]:   # mid-slot beat: punch toward other focus
        k = eo((t - mids[0]) / 0.35)
        f = (fa[0] + (fb[0] - fa[0]) * k, fa[1] + (fb[1] - fa[1]) * k)
        s += 0.08 * k
    s *= 1 + beat_pulse(t, 0.03 if t < 13.6 else 0.012)
    return view(A['p'][i], s, f)

def slot_at(t):
    for k, sl in enumerate(SLOTS):
        if sl[1] <= t < sl[2]: return k
    return None

def scene_posters(t):
    k = slot_at(t)
    i, t0, t1, tr = SLOTS[k]
    cur = poster_frame(i, t, t0, t1)
    dt = t - t0
    flash = 0.0; ab = 0
    prev = SLOTS[k - 1] if k > 0 else None
    if tr == 'punch':
        s_in = 1 + 0.22 * (1 - eo(dt / 0.32))
        if dt < 0.32:
            cur = view(A['p'][i], (1.03) * s_in, FOCUS_A if i % 2 == 0 else FOCUS_B)
        flash = math.exp(-dt / 0.09) * (1.0 if k == 0 else 0.6)
        ab = 10 * math.exp(-dt / 0.1)
    elif tr in ('whip', 'whipv') and prev and dt < 0.22:
        p = eo(dt / 0.22)
        old = poster_frame(prev[0], t, prev[1], prev[2])
        o = N * (1 - p)
        if tr == 'whip':
            nw = view(A['p'][i], 1.05, (0.5, 0.5), ox=o); od = view(A['p'][prev[0]], 1.08, (0.5, 0.5), ox=o - N)
            m = (A['xx'][..., None] >= o).astype(np.float32)
        else:
            nw = view(A['p'][i], 1.05, (0.5, 0.5), oy=o); od = view(A['p'][prev[0]], 1.08, (0.5, 0.5), oy=o - N)
            m = (A['yy'][..., None] >= o).astype(np.float32)
        cur = nw * m + od * (1 - m)
        speed = N * 3 / 0.22 * (1 - dt / 0.22) ** 2      # px/s from easeOutCubic derivative
        L = int(clamp(speed / FPS * 0.6, 1, 260))
        if L > 1:
            ax = 1 if tr == 'whip' else 0
            pad = [(0, 0)] * 3; pad[ax] = (L // 2 + 1, L - L // 2)
            c = np.cumsum(np.pad(cur, pad, mode='edge'), axis=ax, dtype=np.float64)
            if ax == 1: cur = ((c[:, L:L + N] - c[:, 0:N]) / L).astype(np.float32)
            else: cur = ((c[L:L + N] - c[0:N]) / L).astype(np.float32)
        ab = 6 * (1 - p)
    elif tr == 'iris' and prev and dt < 0.35:
        p = eo(dt / 0.35)
        old = poster_frame(prev[0], t, prev[1], prev[2])
        R = p * N * 0.75
        r = np.sqrt((A['xx'] - N / 2) ** 2 + (A['yy'] - N / 2) ** 2)[..., None]
        m = np.clip((R - r) / 6, 0, 1)
        ring = np.clip(1 - np.abs(r - R) / 9, 0, 1) * (1 - p)
        cur = cur * m + old * (1 - m)
        cur = cur * (1 - ring) + np.array(GOLD, np.float32) * ring
    elif tr == 'slice' and prev and dt < 0.4:
        old = poster_frame(prev[0], t, prev[1], prev[2])
        m = np.zeros((N, N, 1), np.float32)
        for b in range(4):
            p = eo((dt - b * 0.05) / 0.25)
            x0, x1 = b * N // 4, (b + 1) * N // 4
            h = int(p * N)
            if b % 2 == 0: m[:h, x0:x1] = 1
            else: m[N - h:, x0:x1] = 1
        cur = cur * m + old * (1 - m)
    elif tr == 'fade' and prev and dt < 0.45:
        p = eio(dt / 0.45)
        old = poster_frame(prev[0], t, prev[1], prev[2])
        cur = cur * p + old * (1 - p)
    if ab: cur = chroma(cur, ab)
    cur = light_leak(cur, t, 0.8)
    cur = particles(cur, t, strength=0.45)
    cur = cur * (0.88 + 0.12 * A['vig'])
    if flash > 0.01: cur = cur * (1 - flash) + 255 * flash
    return cur

def logo_layer(scale, reveal=1.0):
    lg, la = A['logo'], A['logo_a']
    w = int(lg.size[0] * scale); h = int(lg.size[1] * scale)
    im = lg.resize((w, h), Image.LANCZOS).convert('RGBA')
    a = np.asarray(la.resize((w, h), Image.LANCZOS)).astype(np.float32)
    if reveal < 1:
        edge = reveal * (w + 120) - 60
        a *= np.clip((edge - np.arange(w)[None, :]) / 60, 0, 1)
    im.putalpha(Image.fromarray(a.astype(np.uint8)))
    return im

def scene_intro(t):
    bg = A['introbg'].copy()
    # tension: zoom/darken during the silent gap before the drop
    tens = eio((t - 4.81) / (DROP - 4.81)) if t > 4.81 else 0
    bg = light_leak(bg, t, 0.9)
    bg = particles(bg, t, color=(190, 120, 40), strength=0.7)
    sc = 0.98 + 0.04 * (t / 4.8) + 0.25 * tens ** 2
    lg = logo_layer(sc, reveal=eo(t / 2.2) if t < 2.2 else 1.0)
    y_logo = 300 - 60 * eo((t - 2.6) / 0.5) * (1 if t > 2.6 else 0)
    bg = over(bg, lg, N / 2 - lg.size[0] / 2, y_logo - lg.size[1] / 2 + 20, alpha=clamp(t / 0.4))
    # line 1 on beat 3.09
    if t >= 3.09:
        p = eback((t - 3.09) / 0.35)
        ti = text_img('PREMIUM  KERALA  PICKLES', A['f_bold'], MAROON + (255,), spacing=4)
        bg = over(bg, ti, N / 2 - ti.size[0] / 2, 560 + 40 * (1 - p), alpha=clamp((t - 3.09) / 0.15))
        # divider
        w = int(360 * eo((t - 3.09) / 0.5))
        bg[640:644, N // 2 - w // 2:N // 2 + w // 2] = np.array(GOLD, np.float32)
    if t >= 3.95:
        p = eback((t - 3.95) / 0.35)
        ti = text_img('10 Bold Homemade Flavours', A['f_semi'], GREEN + (255,), spacing=1)
        bg = over(bg, ti, N / 2 - ti.size[0] / 2, 670 + 40 * (1 - p), alpha=clamp((t - 3.95) / 0.15))
    if t >= 4.81:  # teaser: posters fan in as thumbnails during the silent gap
        for j, idx in enumerate([0, 1, 2, 3, 4]):
            p = eback((t - 4.81 - j * 0.07) / 0.3)
            if p <= 0: continue
            th = A['p'][idx].resize((170, 170), Image.BILINEAR).convert('RGBA')
            x = 85 + j * 186 + 0
            bg = over(bg, th, x, 790 + 260 * (1 - p), alpha=clamp(p))
    # zoom-in tension
    if tens > 0:
        z = 1 + 0.12 * tens ** 2
        im = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8))
        bg = view(im, z, (0.5, 0.45))
        bg *= 1 - 0.35 * tens * (1 - A['vig'])
    bg *= 0.9 + 0.1 * A['vig']
    bg = bg * clamp(t / 0.35) + 0 * (1 - clamp(t / 0.35))
    return bg

def scene_outro(t):
    dt = t - OUTRO
    p = eio(dt / 0.8)
    # zoom out from garlic tile (1,1) to whole wall
    s = 4 * (1 - p) + 1.0 * p
    tile_c = (1.5 / 4, 1.5 / 4)
    c = (tile_c[0] + (0.5 - tile_c[0]) * p, tile_c[1] + (0.5 - tile_c[1]) * p)
    W = A['wall'].size[0]
    a = W / (N * s)
    im = A['wall'].transform((N, N), Image.AFFINE, (a, 0, (c[0] - 0.5 / s) * W, 0, a, (c[1] - 0.5 / s) * W),
                             resample=Image.BICUBIC)
    bg = np.asarray(im).astype(np.float32)
    bg *= 1 + beat_pulse(t, 0.02) * 0
    dk = eo((t - 18.85) / 0.4) if t > 18.85 else 0
    bg = bg * (1 - 0.62 * dk) + np.array([14, 26, 14], np.float32) * 0.62 * dk * 0.6
    bg = particles(bg, t, strength=0.6)
    if t >= 19.04:
        q = eback((t - 19.04) / 0.4)
        card_w, card_h = 820, 330
        card = Image.new('RGBA', (card_w + 60, card_h + 60), (0, 0, 0, 0))
        dd = ImageDraw.Draw(card)
        dd.rounded_rectangle([30, 38, 30 + card_w, 38 + card_h], 36, fill=(0, 0, 0, 120))
        card = card.filter(ImageFilter.GaussianBlur(14))
        dd = ImageDraw.Draw(card)
        dd.rounded_rectangle([30, 30, 30 + card_w, 30 + card_h], 36, fill=(247, 236, 212, 255), outline=GOLD + (255,), width=4)
        lg = logo_layer(0.8)
        card.alpha_composite(lg, (30 + card_w // 2 - lg.size[0] // 2, 30 + card_h // 2 - lg.size[1] // 2))
        sc = 0.7 + 0.3 * q
        card = card.resize((int(card.size[0] * sc), int(card.size[1] * sc)), Image.LANCZOS)
        bg = over(bg, card, N / 2 - card.size[0] / 2, 330 - card.size[1] / 2, alpha=clamp((t - 19.04) / 0.15))
        ti = text_img('ORDER NOW  •  MAKE EVERY MEAL SPECIAL', A['f_semi'].font_variant(size=34), (255, 226, 160, 255), spacing=2)
        q2 = eo((t - 19.2) / 0.35)
        bg = over(bg, ti, N / 2 - ti.size[0] / 2, 560 + 30 * (1 - q2), alpha=clamp((t - 19.2) / 0.2))
        ft = A['foot'].resize((N, int(N * A['foot'].size[1] / A['foot'].size[0])), Image.LANCZOS).convert('RGBA')
        q3 = eo((t - 19.3) / 0.35)
        bg = over(bg, ft, 0, N - ft.size[1] - 70 + 120 * (1 - q3), alpha=clamp((t - 19.3) / 0.2))
    bg *= 0.85 + 0.15 * A['vig']
    fo = clamp((t - 19.8) / 0.3)
    return bg * (1 - fo)

def frame(n):
    load()
    t = n / FPS
    if t < DROP: img = scene_intro(t)
    elif t < OUTRO: img = scene_posters(t)
    else: img = scene_outro(t)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()

if __name__ == '__main__':
    only = sys.argv[4:] and [int(x) for x in sys.argv[4].split(',')]
    if only:
        for n in only:
            Image.frombytes('RGB', (N, N), frame(n)).save(f'{D}/f{n:04d}.png')
        sys.exit()
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{N}x{N}',
                           '-r', str(FPS), '-i', '-', '-i', AUDIO, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264',
                           '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-shortest', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for k, buf in enumerate(pool.imap(frame, range(NF), chunksize=4)):
            ff.stdin.write(buf)
            if k % 60 == 0: print(k, flush=True)
    ff.stdin.close(); ff.wait()
