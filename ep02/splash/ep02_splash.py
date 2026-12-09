"""Ep.02 « Le problème avec Fortnite » (les collabs) : version PEINTE (style splash art, façon série animée), 100 % procédurale.
Moteur : splash.py (peinture en aplats, encre, hachures, Kuwahara, lumière néon, titres sur coup de pinceau).

  python ep02_splash.py --sheet          -> planche d'aperçus
  python ep02_splash.py --frame 14.2     -> une image
  python ep02_splash.py --cover          -> couverture_ep02_splash.png
  python ep02_splash.py                  -> ep02_splash_tiktok.mp4
"""
import json, math, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import splash as SP
from splash import (W, H, FPS, M, CW, CH, CACHE, HERE, EP, C, lerp, clamp, prog, out_cubic, inout, mask_from, S,
                    rrect_pts, ell_pts, Light, normals, shade, Canvas, fbm, blur, box1, sky, city, graffiti_wall, railing,
                    hero, golem, trophy, mountains, title_img, sub_img, put_title, embers, finish, init_fx, cam_layer, cape_wave,
                    smoke, tr_splat, L_, N_, emis_layer, em_layer, save_canvas, BIGBRUSH, BLOTCH, INK, T, SHIFT, TL)
from splash import _step, _flat_layer

def segstart(i): return TL["segments"][i - 1]["start"] - SHIFT
_w8 = TL["segments"][7]["words"][-1]
LOOP_START = round(_w8["t"] + _w8["d"] - SHIFT + 0.45, 3)
LOOP_MP3 = os.path.join(EP, "voix", "seg09_boucle.mp3")
_wl = json.load(open(os.path.join(EP, "voix", "seg09_boucle.json"), encoding="utf-8"))[-1]
DUR = round(LOOP_START + _wl["t"] + _wl["d"] + 0.08, 2)
CREAMT = (246, 238, 222)
F_TITLE = SP.F_TITLE

def cpath(n): return os.path.join(CACHE, n)
def have(n): return os.path.exists(cpath(n + ".png"))

def crop_save(cv, name, box, paint_r, **kw):
    if paint_r: cv.paint(paint_r, **kw)
    cv.to_rgba().crop(tuple(int(v) for v in box)).save(cpath(name + ".png"))

def sprite_layer(sp, cx, cy, rot=0.0, sc=1.0, alpha=1.0):
    """Calque canevas transparent avec un sprite centré en (cx, cy) (coordonnées canevas)."""
    im = sp
    if sc != 1.0: im = im.resize((max(2, int(im.width * sc)), max(2, int(im.height * sc))), Image.BILINEAR)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    L = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    L.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)
    return L

def to_frame(x, y, z, px=0.0, py=0.0):
    """Point du canevas -> point de l'image (même transformation que cam_layer)."""
    return (x - CW / 2 - px) * z + W / 2, (y - CH / 2 - py) * z + H / 2

def text_mask(txt, size, cx, cy, font=F_TITLE, w=CW, h=CH):
    def draw(d, s):
        f = ImageFont.truetype(font, int(size * s))
        bb = d.textbbox((0, 0), txt, font=f)
        d.text((cx * s - (bb[2] + bb[0]) / 2, cy * s - (bb[3] + bb[1]) / 2), txt, font=f, fill=255)
    return mask_from(draw, w, h)

def flat(col, m): return np.broadcast_to(C(col), m.shape + (3,))
# ======================================================================= N : la ville de nuit et le « ? » en néon
def build_N():
    img = sky((6, 8, 24), (22, 22, 54), (70, 40, 90), (660, 1500), (150, 70, 170), 1500, seed=31, clouds=0.5, rays=0.0)
    rng = np.random.default_rng(9)
    for _ in range(500):
        x, y = rng.integers(0, CW), rng.integers(0, 1100)
        img[max(0, y - 1):y + 2, max(0, x - 1):x + 2] += rng.uniform(80, 200)
    bg = Canvas(); bg.rgb = img.astype(np.float32); bg.a[:] = 1
    save_canvas(bg, "N_bg", 8, fine=0.005, big=0.02, hue=1.0)
    cty, cem, chim = city(41, -60, CW + 60, 1720, 300, 860, 80, 180, (30, 28, 46), (18, 16, 30), (90, 70, 140),
                          [(255, 80, 180), (90, 220, 255), (255, 200, 120)], 0.22, (34, 30, 56), 0.05,
                          roofs=("flat", "pitch", "tower", "spire"), banners=0.15, chim=0.3)
    save_canvas(cty, "N_city", 5, fine=0.005, big=0.02, hue=0.8)
    np.save(cpath("N_city_em.npy"), cem.astype(np.float16))
    np.save(cpath("N_chim.npy"), np.array(chim, np.float32).reshape(-1, 2))
    # panneau + néon « ? »
    light = Light((0.3, -0.5, 0.8), (120, 110, 160), (0, -1, 0), (255, 90, 190), (30, 26, 44))
    sg = Canvas()
    for px in (520, 800):
        pm = mask_from(lambda d, s: d.rectangle(((px - 12) * s, 1300 * s, (px + 12) * s, 1760 * s), fill=255))
        sg.over(shade(pm, (50, 46, 60), light, puff=10, gloss=0.6), pm, ink=4)
    bd = mask_from(lambda d, s: d.rounded_rectangle((400 * s, 640 * s, 920 * s, 1340 * s), 40 * s, fill=255))
    sg.over(shade(bd, (36, 30, 46), light, puff=40, rim_w=1.2), bd, ink=6)
    save_canvas(sg, "N_sign", 3, fine=0.0, big=0.02, hue=0.4)
    q = text_mask("?", 620, 660, 960)
    core = np.clip(q - np.asarray(Image.fromarray((q * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(25)), np.float32) / 255, 0, 1)
    np.save(cpath("N_neon.npy"), np.stack([core, blur(core, 26) * 2.0, blur(core, 80) * 1.4]).astype(np.float16))

# ======================================================================= K : l'enfant devant l'écran, puis l'usine à jeux
SCR = (250, 640, 1070, 1160)
def build_K():
    light = Light((0, -0.3, 1.0), (110, 190, 200), (0, -1, 0), (120, 230, 240), (36, 30, 54))
    Y, X = np.mgrid[0:CH, 0:CW].astype(np.float32)
    base = lerp(C((30, 26, 50)), C((14, 12, 24)), (Y / CH)[..., None])
    cx_, cy_ = (SCR[0] + SCR[2]) / 2, (SCR[1] + SCR[3]) / 2
    base += (np.exp(-(((X - cx_) / 700) ** 2 + ((Y - cy_) / 600) ** 2)) * 0.8)[..., None] * C((40, 90, 110))
    bg = Canvas(); bg.rgb = base; bg.a[:] = 1
    # étagères, posters, lit
    rng = np.random.default_rng(12)
    for (x0, y0, x1, y1, col) in ((40, 300, 200, 560, (170, 60, 110)), (1120, 260, 1280, 500, (60, 140, 160)), (60, 1240, 420, 1300, (70, 54, 60)),
                                  (900, 1240, 1270, 1300, (70, 54, 60))):
        m = mask_from(lambda d, s: d.rectangle((x0 * s, y0 * s, x1 * s, y1 * s), fill=255))
        bg.over(shade(m, col, light, puff=12, rim_w=0.6), m, ink=4)
    for k in range(6):
        bx = 70 + k * 55
        m = mask_from(lambda d, s: d.rectangle((bx * s, 1160 * s, (bx + 40) * s, 1240 * s), fill=255))
        bg.over(shade(m, tuple(int(v) for v in rng.choice([(200, 70, 90), (70, 150, 170), (220, 180, 90)])), light, puff=8), m, ink=3)
    # meuble TV + cadre de l'écran
    tv = mask_from(lambda d, s: d.rounded_rectangle(((SCR[0] - 30) * s, (SCR[1] - 30) * s, (SCR[2] + 30) * s, (SCR[3] + 30) * s), 24 * s, fill=255))
    bg.over(shade(tv, (24, 22, 30), light, puff=20, gloss=0.6, rim_w=1.4), tv, ink=6)
    sc = mask_from(lambda d, s: d.rectangle((SCR[0] * s, SCR[1] * s, SCR[2] * s, SCR[3] * s), fill=255))
    bg.over(flat((10, 12, 18), sc), sc)
    st = mask_from(lambda d, s: d.rectangle(((cx_ - 300) * s, (SCR[3] + 30) * s, (cx_ + 300) * s, 1400 * s), fill=255))
    bg.over(shade(st, (54, 40, 50), light, puff=20), st, ink=5)
    fl = mask_from(lambda d, s: d.rectangle((0, 1400 * s, CW * s, CH * s), fill=255))
    bg.over(shade(fl, (52, 40, 60), light, puff=10, bump=fbm(CW, CH, 6, 5, 30) * 5, bump_k=1), fl, ink=5)
    save_canvas(bg, "K_room", 7, fine=0.01, big=0.03, hue=1.0)
    # l'enfant, de dos (silhouette éclairée par l'écran)
    kd = Canvas()
    kx, ky = 660, 1820
    def part(pts, col, puff):
        m = mask_from(lambda d, s: d.polygon(S(pts, s), fill=255))
        kd.over(shade(m, col, light, puff=puff, rim_w=1.6), m, ink=5, ao=0.4, ao_r=14, ao_dy=6)
    for lx in (-70, 70):
        part(rrect_pts(kx + lx - 40, ky - 200, kx + lx + 40, ky, 20), (40, 40, 70), 20)
    part([(kx - 170, ky - 190), (kx - 150, ky - 520), (kx + 150, ky - 520), (kx + 170, ky - 190)], (40, 120, 130), 60)   # sweat
    part(ell_pts(kx - 175, ky - 360, 48, 150, 0.15), (40, 120, 130), 30)
    part(ell_pts(kx + 175, ky - 360, 48, 150, -0.15), (40, 120, 130), 30)
    part(ell_pts(kx, ky - 640, 130, 140), (60, 40, 36), 60)   # cheveux (vue de dos)
    part([(kx - 150, ky - 520), (kx, ky - 470), (kx + 150, ky - 520), (kx + 120, ky - 560), (kx - 120, ky - 560)], (36, 104, 112), 20)  # capuche
    crop_save(kd, "K_kid", (kx - 260, ky - 820, kx + 260, ky + 40), 3, fine=0.0, big=0.02, hue=0.4)
    # usine : mur, engrenages, tapis roulant
    lightf = Light((0.3, -0.6, 0.7), (230, 170, 120), (-0.9, -0.2, 0), (255, 110, 170), (50, 40, 60))
    base = lerp(C((60, 40, 50)), C((22, 16, 26)), (Y / CH)[..., None])
    fb = Canvas(); fb.rgb = base; fb.a[:] = 1
    for by in range(0, 1400, 70):
        for bx in range(-60 + (by // 70 % 2) * 60, CW, 120):
            m = mask_from(lambda d, s: d.rectangle(((bx + 3) * s, (by + 3) * s, (bx + 117) * s, (by + 67) * s), fill=255))
            tone = rng.uniform(0.75, 1.15)
            fb.over(flat((110 * tone, 60 * tone, 56 * tone), m), m)
    fb.rgb *= (1 - 0.5 * (Y / CH))[..., None]
    for (sx, sy) in ((200, 300), (1150, 520)):
        fb.rgb += (np.exp(-(((X - sx) / 260) ** 2 + ((Y - sy) / 260) ** 2)) * 1.0)[..., None] * C((180, 110, 60))
    save_canvas(fb, "K_fac", 7, fine=0.01, big=0.03, hue=1.0)
    gear = Canvas()
    gc = (CW // 2, CH // 2)
    def gear_pts(cx_, cy_, r, n=12):
        pts = []
        for i in range(n * 4):
            a = 2 * math.pi * i / (n * 4)
            rr = r * (1.0 if (i % 4) in (0, 1) else 0.82)
            pts.append((cx_ + rr * math.cos(a), cy_ + rr * math.sin(a)))
        return pts
    gm = mask_from(lambda d, s: d.polygon(S(gear_pts(*gc, 300), s), fill=255))
    hole = mask_from(lambda d, s: d.ellipse(((gc[0] - 90) * s, (gc[1] - 90) * s, (gc[0] + 90) * s, (gc[1] + 90) * s), fill=255))
    gm = np.clip(gm - hole, 0, 1)
    gear.over(shade(gm, (120, 90, 70), lightf, puff=30, gloss=0.8), gm, ink=5)
    crop_save(gear, "K_gear", (gc[0] - 320, gc[1] - 320, gc[0] + 320, gc[1] + 320), 2, fine=0.0, big=0.02, hue=0.3)
    belt = Canvas()
    bm = mask_from(lambda d, s: d.rounded_rectangle((-60 * s, 1440 * s, (CW + 60) * s, 1540 * s), 40 * s, fill=255))
    belt.over(shade(bm, (40, 36, 44), lightf, puff=30, gloss=0.5, rim_w=1.2), bm, ink=6)
    for rx in range(0, CW, 160):
        rm = mask_from(lambda d, s: d.ellipse(((rx - 30) * s, 1460 * s, (rx + 30) * s, 1520 * s), fill=255))
        belt.over(shade(rm, (150, 140, 150), lightf, puff=20, gloss=1.0), rm, ink=3)
    lg = mask_from(lambda d, s: d.rectangle((0, 1540 * s, CW * s, CH * s), fill=255))
    belt.over(shade(lg, (34, 28, 36), lightf, puff=10), lg, ink=5)
    save_canvas(belt, "K_belt", 3, fine=0.005, big=0.02, hue=0.4)
    # boîtes de jeux génériques (6 couleurs)
    cols = [(220, 60, 70), (60, 120, 220), (240, 190, 60), (90, 190, 120), (170, 80, 200), (240, 130, 60)]
    for i, col in enumerate(cols):
        cv = Canvas()
        x0, y0 = 300, 600
        body = mask_from(lambda d, s: d.rounded_rectangle((x0 * s, y0 * s, (x0 + 200) * s, (y0 + 270) * s), 18 * s, fill=255))
        cv.over(shade(body, col, lightf, puff=20, gloss=0.6), body, ink=5)
        band = mask_from(lambda d, s: d.rectangle(((x0 + 8) * s, (y0 + 8) * s, (x0 + 192) * s, (y0 + 54) * s), fill=255))
        cv.over(flat((240, 236, 226), band), band)
        shp = mask_from(lambda d, s: (d.ellipse(((x0 + 50) * s, (y0 + 100) * s, (x0 + 150) * s, (y0 + 200) * s), fill=255) if i % 2 == 0 else
                                      d.polygon(S([(x0 + 100, y0 + 90), (x0 + 160, y0 + 210), (x0 + 40, y0 + 210)], s), fill=255)))
        cv.over(flat((250, 246, 230), shp), shp * 0.85, ink=3)
        crop_save(cv, f"K_box{i}", (x0 - 20, y0 - 20, x0 + 220, y0 + 290), 2, fine=0.0, big=0.01, hue=0.3)

# ======================================================================= v2 : peinture vivante, personnages articulés
LABEL = None
_BOIL = None
def boil(arr, t):
    """Peinture « vivante » : les contours ondulent de ~2 px, 8 fois par seconde (3 états en boucle)."""
    global _BOIL
    if _BOIL is None:
        yy, xx = np.mgrid[0:H, 0:W]
        _BOIL = []
        for k in range(3):
            fx = np.asarray(Image.fromarray(fbm(W // 8, H // 8, 300 + k, 3, 5)).resize((W, H), Image.BICUBIC), np.float32)
            fy = np.asarray(Image.fromarray(fbm(W // 8, H // 8, 400 + k, 3, 5)).resize((W, H), Image.BICUBIC), np.float32)
            dx = (fx - 0.5) * 7.0; dy = (fy - 0.5) * 7.0
            sx = np.clip(np.rint(xx + dx), 0, W - 1).astype(np.int32)
            sy = np.clip(np.rint(yy + dy), 0, H - 1).astype(np.int32)
            _BOIL.append((sy * W + sx).ravel())
    k = int(t * 8) % 3
    a = np.ascontiguousarray(arr, np.float32)
    return a.reshape(-1, 3)[_BOIL[k]].reshape(H, W, 3)

def finish_frame(arr, t, grade=None, vign=0.6, label=True):
    global LABEL
    init_fx()
    f = Image.fromarray(finish(boil(arr, t), t, vign=vign, grade=grade)).convert("RGBA")
    if label:
        if LABEL is None: LABEL = sub_img("LE PROBLÈME AVEC... #02", 34, (236, 226, 210), track=0.22)
        f.alpha_composite(LABEL, (int(W / 2 - LABEL.width / 2), 150))
    return f

def spring(t, t0, amp, freq=20.0, damp=7.0):
    if t < t0: return 0.0
    q = t - t0
    return amp * math.exp(-q * damp) * math.cos(q * freq)

def bump(t, t0, dur):
    """0 -> 1 -> 0 (demi-sinus) entre t0 et t0 + dur."""
    return math.sin(math.pi * prog(t, t0, t0 + dur)) if t0 < t < t0 + dur else 0.0

# ---- enveloppe de la voix (lèvres)
ENV_PATH = cpath("voice_env.npy")
def _decode(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)

def build_env():
    if os.path.exists(ENV_PATH): return
    v = _decode(os.path.join(EP, "voix_complete.wav"))[int(SHIFT * 16000):]
    lp = _decode(LOOP_MP3)
    n = int(DUR * 16000) + 16000
    y = np.zeros(n, np.float32); y[:min(n, len(v))] = v[:n]
    i0 = int(LOOP_START * 16000); y[i0:i0 + len(lp)] += lp[:max(0, n - i0)]
    hop = 16000 // 12
    rms = np.array([np.sqrt(np.mean(y[k * hop:(k + 1) * hop] ** 2)) for k in range(n // hop)])
    ref = np.percentile(rms[rms > 1e-4], 90)
    np.save(ENV_PATH, np.digitize(rms / ref, [0.15, 0.42, 0.78]).astype(np.int8))

ENV = None
def mouth_level(t):
    global ENV
    if ENV is None: ENV = np.load(ENV_PATH)
    i = int(t * 12)
    return int(ENV[i]) if 0 <= i < len(ENV) else 0

# ---- la mascotte : clignements, respiration, lèvres, écrasement / étirement
HEROES = {"A": (640, 1560, 1.9), "R": (930, 1620, 1.0), "I": (660, 1620, 1.15), "V": (300, 1770, 0.8), "H": (330, 1585, 1.0)}
def hero_geom(pre):
    x, gy, s = HEROES[pre]
    bot = gy - 40 * s; top = bot - 180 * s
    return x, gy, s, top, (top + bot) / 2

_BBOX = {}
def _bbox(name):
    if name not in _BBOX: _BBOX[name] = L_(name).getbbox()
    return _BBOX[name]

_SKIN = {}
def _skin(name, pts):
    key = (name, tuple(pts))
    if key not in _SKIN:
        a = np.asarray(L_(name), np.float32)
        _SKIN[key] = [tuple(int(v) for v in a[int(y) - 3:int(y) + 4, int(x) - 3:int(x) + 4, :3].reshape(-1, 3).mean(0)) for x, y in pts]
    return _SKIN[key]

def blinking(t, seed):
    return (t + seed * 1.37) % 3.4 < 0.13

def rig(f, pre, ex, z, dx, dy, t, ox=0.0, oy=0.0, sx=1.0, sy=1.0, rot=0.0, talk=False, blink=True, cape=True, amp=12, breathe=1.0):
    """Dessine la mascotte (cape + corps) avec ses animations, déplacée de (ox, oy), écrasée (sx, sy) autour des pieds."""
    x, gy, s, top, cy = hero_geom(pre)
    tq = math.floor(t * 12) / 12
    bname = f"{pre}_hero" + (f"_{ex}" if pre == "D" else "")
    body = L_(bname)
    box = list(_bbox(bname))
    if cape:
        meta = N_(f"{pre}_meta")
        cb = [int(v) for v in meta[:4]]
        box = [min(box[0], cb[0]), min(box[1], cb[1]), max(box[2], cb[2]), max(box[3], cb[3])]
    box = [max(0, box[0] - 20), max(0, box[1] - 20), min(CW, box[2] + 20), min(CH, box[3] + 20)]
    crop = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), (0, 0, 0, 0))
    if cape: crop.alpha_composite(cape_wave(L_(f"{pre}_cape"), meta[:4], tq, amp, -1).crop(box))
    crop.alpha_composite(body.crop(box))
    d = ImageDraw.Draw(crop)
    X0, Y0 = box[0], box[1]
    ey, my = cy - 18 * s, cy + 32 * s
    if blink and blinking(t, ord(pre)):
        for side, col in zip((-1, 1), _skin(bname, ((x - 46 * s, ey + 30 * s), (x + 46 * s, ey + 30 * s)))):
            ex_, ey_ = x + side * 46 * s - X0, ey - Y0
            d.ellipse((ex_ - 18 * s, ey_ - 21 * s, ex_ + 18 * s, ey_ + 21 * s), fill=col + (255,))
            d.line((ex_ - 13 * s, ey_ + 3 * s, ex_ + 13 * s, ey_ + 3 * s), fill=INK + (255,), width=max(2, int(5 * s)))
    lvl = mouth_level(t) if (talk and ex != "shock") else 0
    if lvl:
        col = _skin(bname, ((x, cy + 12 * s),))[0]
        mx, my_ = x - X0, my - Y0
        d.ellipse((mx - 22 * s, my_ - 7 * s, mx + 22 * s, my_ + 12 * s), fill=col + (255,))
        rx, ry = ((11, 6), (14, 10), (16, 12))[lvl - 1]
        d.ellipse((mx - rx * s, my_ - 2 * s, mx + rx * s, my_ - 2 * s + ry * 1.4 * s), fill=INK + (255,))
        if lvl >= 2:
            d.ellipse((mx - rx * 0.55 * s, my_ - 2 * s + ry * 0.75 * s, mx + rx * 0.55 * s, my_ - 2 * s + ry * 1.35 * s), fill=(196, 64, 78, 255))
    br = math.sin(tq * 2.6) * 0.012 * breathe
    sx2, sy2 = sx * (1 - br * 0.6), sy * (1 + br)
    fx, fy = x - X0, gy - Y0
    w2, h2 = max(2, int(crop.width * sx2)), max(2, int(crop.height * sy2))
    im = crop.resize((w2, h2), Image.BILINEAR) if (w2, h2) != crop.size else crop
    fx2, fy2 = fx * w2 / crop.width, fy * h2 / crop.height
    if abs(rot) > 0.05:
        im2 = im.rotate(rot, resample=Image.BICUBIC, expand=True)
        a = math.radians(rot); vx, vy = fx2 - im.width / 2, fy2 - im.height / 2
        fx2 = im2.width / 2 + vx * math.cos(a) + vy * math.sin(a)
        fy2 = im2.height / 2 - vx * math.sin(a) + vy * math.cos(a)
        im = im2
    L = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    L.paste(im, (int(round(x + ox - fx2)), int(round(gy + oy - fy2))), im)
    f.alpha_composite(cam_layer(L, z, dx, dy))

def hero_glow(arr, pre, z, dx, dy, tq):
    arr += emis_layer(f"{pre}_emis", z, dx, dy, (255, 70, 50), 0.5 + 0.2 * math.sin(tq * 4))
    arr += emis_layer(f"{pre}_lens", z, dx, dy, (170, 80, 255), 0.7 + 0.3 * math.sin(tq * 2.5))

def sprite_sq(sp, cx, cy, sx=1.0, sy=1.0, rot=0.0, alpha=1.0):
    """Sprite centré en (cx, cy), écrasé (sx, sy) en gardant le bas en place."""
    w2, h2 = max(2, int(sp.width * sx)), max(2, int(sp.height * sy))
    im = sp.resize((w2, h2), Image.BILINEAR) if (w2, h2) != sp.size else sp
    cy = cy + sp.height / 2 - h2 / 2
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    L = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    L.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)
    return L

def additive(arr, mask_canvas, col, k, z, dx=0, dy=0):
    im = Image.fromarray(np.clip(mask_canvas * 200, 0, 255).astype(np.uint8)).convert("RGBA")
    e = np.asarray(cam_layer(im, z, dx, dy).getchannel("R"), np.float32) / 200
    arr += e[..., None] * C(col) * k

def glow_draw(arr, draw_fn, col, k=1.0, r=14, core=1.0):
    """Dessin lumineux en coordonnées image (trait net + halo flouté), ajouté à arr."""
    g = Image.new("L", (W // 2, H // 2), 0); draw_fn(ImageDraw.Draw(g), 0.5)
    gg = np.asarray(g, np.float32) / 255
    big = blur(gg, r // 2) * 2.2 + gg * core
    arr += np.asarray(Image.fromarray(np.clip(big * 120, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32)[..., None] / 120 * C(col) * k

# ---- mots clés
STRIKE = (226, 40, 52)
def KW(f, txt, size, y, tin, tout, t, style="gold", strike=None, x=None):
    put_title(f, txt, size, y, tin, tout, t, style=style, x=x)
    if strike is None or t < strike or t < tin or t > tout + 0.14: return
    im = SP._TCACHE.get((txt, size, style, "title"))
    if im is None: return
    a = 1 - prog(t, tout, tout + 0.14)
    q = out_cubic(prog(t, strike, strike + 0.16))
    cx = W / 2 if x is None else x
    x0, x1 = cx - im.width * 0.42, cx + im.width * 0.42
    y0, y1 = y + size * 0.16, y - size * 0.02
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
    xe, ye = lerp(x0, x1, q), lerp(y0, y1, q)
    d.line((x0, y0, xe, ye), fill=INK + (int(255 * a),), width=int(size * 0.2))
    d.line((x0, y0, xe, ye), fill=STRIKE + (int(255 * a),), width=int(size * 0.12))
    f.alpha_composite(g)

def SB(f, txt, size, y, tin, tout, t, col=CREAMT):
    put_title(f, txt, size, y, tin, tout, t, style=col, kind="sub")

def stamp(f, txt, size, x, y, tin, t, style="orange", rot=-8, tout=99):
    """Mot « tamponné » qui claque (scale 1.6 -> 1)."""
    if t < tin or t > tout + 0.14: return
    key = ("stamp", txt, size, style, rot)
    if key not in SP._TCACHE:
        im0 = title_img(txt, size, style=style)
        if im0.width > 980: im0 = im0.resize((980, int(im0.height * 980 / im0.width)), Image.LANCZOS)
        SP._TCACHE[key] = im0.rotate(rot, resample=Image.BICUBIC, expand=True)
    im = SP._TCACHE[key]
    p = prog(t, tin, tin + 0.18)
    sc = 1.6 - 0.6 * out_cubic(p)
    a = min(1, p * 2.5) * (1 - prog(t, tout, tout + 0.14))
    im2 = im.resize((max(2, int(im.width * sc)), max(2, int(im.height * sc))), Image.BILINEAR)
    if a < 1: im2.putalpha(im2.getchannel("A").point(lambda v: int(v * a)))
    f.alpha_composite(im2, (int(x - im2.width / 2), int(y - im2.height / 2)))

# ----------------------------------------------------------------------- 1 · accroche : le héros tombe du ciel
LAND = 0.12
def camA(lt):
    p = lt / segstart(2)
    return 1.0 + 0.07 * inout(clamp(p)), 0.0, -40 + 70 * p

def heroA_state(lt):
    t0 = LAND - 0.42
    if lt < t0: return False, 0.0, 1.0, 1.0
    if lt < LAND:
        q = (lt - t0) / 0.42
        return True, -1500 * (1 - q * q), 0.86, 1.2
    k = spring(lt, LAND, 0.3, 22, 7)
    return True, 0.0, 1 + 0.8 * k, 1 - k

def A_arr(t, lt, talk=True):
    tq = math.floor(t * 12) / 12
    z, _, dy = camA(lt)
    p = lt / segstart(2)
    sh = spring(lt, LAND, 16, 47, 9)
    sx_, sy_ = sh, sh * 0.6
    f = cam_layer(L_("A_bg"), z * 0.97, sx_ * 0.3, dy * 0.1)
    f.alpha_composite(cam_layer(L_("A_far"), z * 0.98, sx_ * 0.4, dy * 0.25 + sy_ * 0.4))
    mid = L_("A_mid").copy()
    smoke(mid, N_("A_chim"), tq, 7, scale=0.7, col=(90, 80, 110))
    f.alpha_composite(cam_layer(mid, z * 0.99, sx_ * 0.6, dy * 0.45 + sy_ * 0.6))
    arr = np.asarray(f.convert("RGB"), np.float32)
    arr += em_layer("A_mid_em", z * 0.99, sx_ * 0.6, dy * 0.45 + sy_ * 0.6) * (0.45 + 0.1 * math.sin(tq * 3))
    f = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    f.alpha_composite(cam_layer(L_("A_ledge"), z * 1.01, sx_, dy * 1.05 + sy_))
    on, oy, hsx, hsy = heroA_state(lt)
    if on: rig(f, "A", "", z, sx_, dy + sy_, t, oy=oy, sx=hsx, sy=hsy, talk=talk, amp=14)
    f.alpha_composite(cam_layer(L_("A_rail"), z * 1.03, sx_, dy * 1.3 + sy_))
    f.alpha_composite(cam_layer(L_("A_wall"), z * 1.05, -20 * p + sx_, dy * 1.5 + sy_))
    arr = np.asarray(f.convert("RGB"), np.float32)
    if on:
        arr += emis_layer("A_emis", z, sx_, dy + sy_ - oy, (255, 70, 50), 0.5 + 0.2 * math.sin(tq * 4))
        arr += emis_layer("A_lens", z, sx_, dy + sy_ - oy, (170, 80, 255), 0.7 + 0.3 * math.sin(tq * 2.5))
    arr += emis_layer("A_wall_em", z * 1.05, -20 * p, dy * 1.5, (255, 60, 170), 0.55 + 0.25 * (math.sin(tq * 9) > -0.7))
    fx_, fy_ = to_frame(640, 1560, z, sx_, dy + sy_)
    if on and lt < LAND:   # traits de vitesse pendant la chute
        hx, hy = to_frame(640, 1400 + oy, z, sx_, dy + sy_)
        rng = np.random.default_rng(int(tq * 12) + 5)
        def dr(d, k):
            for _ in range(14):
                x = hx + rng.uniform(-330, 330); y = hy + rng.uniform(-600, 0)
                d.line((x * k, y * k, x * k, (y - rng.uniform(150, 420)) * k), fill=255, width=2)
        glow_draw(arr, dr, (230, 200, 255), 0.8, r=6)
    if LAND <= lt < LAND + 0.55:   # onde de choc + éclats à l'atterrissage
        q = prog(lt, LAND, LAND + 0.55)
        rx = 120 + 700 * out_cubic(q)
        glow_draw(arr, lambda d, k: d.ellipse(((fx_ - rx) * k, (fy_ - rx * 0.16) * k, (fx_ + rx) * k, (fy_ + rx * 0.16) * k), outline=255, width=max(1, int(10 * k))),
                  (200, 140, 255), 1.2 * (1 - q), r=10)
        rng = np.random.default_rng(3)
        def deb(d, k):
            for _ in range(18):
                vx, vy = rng.uniform(-900, 900), rng.uniform(-900, -300)
                dt = lt - LAND
                x = fx_ + vx * dt; y = fy_ + vy * dt + 1600 * dt * dt
                d.ellipse(((x - 7) * k, (y - 7) * k, (x + 7) * k, (y + 7) * k), fill=255)
        glow_draw(arr, deb, (255, 200, 150), 0.6 * (1 - q), r=4)
        arr += 70 * (1 - prog(lt, LAND, LAND + 0.12))
    embers(arr, tq, 11, 45, (210, 150, 255), (0, 400, W, H), up=50, size=(1, 3), drift=30)
    return arr

def scA(t, end=False):
    lt = t - DUR if end else t
    f = finish_frame(A_arr(t, lt, talk=not end), t)
    if not end:
        stamp(f, "FORTNITE", 180, W / 2, 420, LAND, t, style="gold", rot=-4, tout=T(1, "et") - 0.12)
        KW(f, "PROBLÈME", 120, 600, T(1, "problème") - 0.05, T(1, "et") - 0.12, t, style="orange")
        KW(f, "TRICHEURS", 140, 480, T(1, "tricheurs") - 0.1, 99, t, style="teal", strike=T(1, "tricheurs") + 0.55)
    return f
# ======================================================================= Ep.02 : décors et scènes propres à Fortnite (formes originales, aucun personnage réel)
FIGS = [(230, 1600, 0.62), (450, 1500, 0.55), (870, 1500, 0.55), (1090, 1600, 0.62)]
FIG_COLS = [(236, 140, 40), (52, 50, 62), (210, 40, 50), (232, 214, 170)]
def figure(light, x, gy, s, col, seed):
    """Silhouette anonyme « skin de licence » : corps-capsule coloré, visage marqué d'un « ? »."""
    cv = Canvas()
    def part(m, c, puff=40, gloss=0.3):
        cv.over(shade(m, c, light, puff=puff, rim_w=1.4, gloss=gloss), m, ink=5, ao=0.4, ao_r=14, ao_dy=6)
    for lx in (-38, 38):
        part(mask_from(lambda d, s_: d.polygon(S(rrect_pts(x + lx - 30 * s, gy - 150 * s, x + lx + 30 * s, gy, 14 * s), s_), fill=255)),
             tuple(int(v * 0.7) for v in col), 20)
    part(mask_from(lambda d, s_: d.polygon(S(rrect_pts(x - 95 * s, gy - 420 * s, x + 95 * s, gy - 130 * s, 60 * s), s_), fill=255)), col, 60)
    for side in (-1, 1):
        part(mask_from(lambda d, s_: d.polygon(S(ell_pts(x + side * 112 * s, gy - 300 * s, 30 * s, 110 * s, side * 0.2), s_), fill=255)), col, 30)
    head = mask_from(lambda d, s_: d.ellipse(((x - 78 * s) * s_, (gy - 590 * s) * s_, (x + 78 * s) * s_, (gy - 420 * s) * s_), fill=255))
    part(head, tuple(int(min(255, v * 1.08 + 12)) for v in col), 50, 0.6)
    q = text_mask("?", int(130 * s), x, gy - 505 * s)
    cv.over(flat((250, 244, 226), q), q * 0.92)
    return cv

def build_I():
    """Seg 2 : l'île en plein soleil, le héros au milieu."""
    light = Light((0.45, -0.6, 0.66), (255, 236, 200), (-0.9, -0.2, 0), (140, 200, 255), (90, 110, 150))
    img = sky((34, 92, 196), (92, 160, 232), (196, 222, 236), (1100, 300), (170, 150, 110), 1120, seed=44, clouds=0.9, rays=0.15)
    Y, X = np.mgrid[0:CH, 0:CW].astype(np.float32)
    sea = Y > 1120
    sc = lerp(C((120, 196, 220)), C((26, 86, 150)), np.clip((Y - 1120) / 700, 0, 1)[..., None])
    sp = np.clip((fbm(CW, CH, 46, 5, 30, aspect=0.3) - 0.62) * 6, 0, 1)
    img = np.where(sea[..., None], sc + sp[..., None] * 90, img)
    bg = Canvas(); bg.rgb = img.astype(np.float32); bg.a[:] = 1
    sand = mask_from(lambda d, s: d.ellipse(((CW / 2 - 1000) * s, 1330 * s, (CW / 2 + 1000) * s, 2500 * s), fill=255))
    bg.over(shade(sand, (236, 206, 150), light, puff=60, bump=fbm(CW, CH, 47, 5, 20) * 10, bump_k=1, rim_w=0.6), sand, ink=5)
    grass = mask_from(lambda d, s: d.ellipse(((CW / 2 - 880) * s, 1400 * s, (CW / 2 + 880) * s, 2560 * s), fill=255))
    bg.over(shade(grass, (96, 172, 84), light, puff=80, bump=fbm(CW, CH, 48, 5, 16) * 16, bump_k=1, rim_w=0.8), grass, ink=5)
    rng = np.random.default_rng(49)
    for _ in range(9):   # buissons
        bx, by, r = rng.uniform(60, CW - 60), rng.uniform(1420, 1520), rng.uniform(40, 80)
        if abs(bx - CW / 2) < 330: continue
        m = mask_from(lambda d, s: d.ellipse(((bx - r) * s, (by - r * 0.8) * s, (bx + r) * s, (by + r * 0.6) * s), fill=255))
        bg.over(shade(m, (60, 130, 70), light, puff=30, rim_w=1.0), m, ink=4)
    save_canvas(bg, "I_bg", 8, fine=0.01, big=0.03, hue=1.2)
    for i, ((x, gy, s), col) in enumerate(zip(FIGS, FIG_COLS)):
        cv = figure(light, x, gy, s, col, i)
        crop_save(cv, f"I_fig{i}", (x - 200 * s, gy - 640 * s, x + 200 * s, gy + 30 * s), 2, fine=0.0, big=0.015, hue=0.3)
    hero_save("I", light, "determined")

def build_V():
    """Seg 3 : la rue de nuit transformée en vitrine ; le petit héros original, oublié sur le trottoir."""
    light = Light((0.3, -0.5, 0.8), (130, 120, 170), (0.9, -0.2, 0), (255, 90, 190), (30, 26, 44))
    st = Canvas()
    m = mask_from(lambda d, s: d.rectangle((0, 1700 * s, CW * s, CH * s), fill=255))
    Y = np.mgrid[0:CH, 0:CW][0].astype(np.float32)
    col = lerp(C((40, 34, 60)), C((14, 12, 22)), np.clip((Y - 1700) / 500, 0, 1)[..., None])
    st.over(col * (1 + 0.1 * BLOTCH()[..., None]), m, ink=5)
    save_canvas(st, "V_street", 4, fine=0.01, big=0.03, hue=0.6)
    hero_save("V", light, "sad")

def build_H():
    """Seg 4 : le chapitre 1, au crépuscule ; tours lointaines, colline au premier plan."""
    light = Light((0.5, -0.5, 0.7), (255, 190, 140), (-0.9, -0.2, 0), (150, 110, 255), (70, 50, 90))
    img = sky((34, 30, 80), (150, 80, 120), (255, 170, 110), (900, 1200), (255, 180, 110), 1300, seed=52, clouds=0.8, rays=0.5)
    img, _ = mountains(img, 1380, 220, 53, (60, 44, 80), (190, 120, 130), (200, 130, 140), 0.35)
    bg = Canvas(); bg.rgb = img.astype(np.float32); bg.a[:] = 1
    save_canvas(bg, "H_bg", 9, fine=0.005, big=0.02, hue=1.2)
    tw, tw_em, _ = city(54, 620, 1240, 1560, 260, 560, 70, 130, (70, 56, 90), (44, 34, 60), (255, 190, 140),
                        [(255, 210, 130)], 0.3, (120, 80, 110), 0.15, roofs=("flat", "tower", "spire"), banners=0.0, chim=0.0)
    save_canvas(tw, "H_towers", 5, fine=0.005, big=0.02, hue=1.0)
    np.save(cpath("H_towers_em.npy"), tw_em.astype(np.float16))
    hl = Canvas()
    hm = mask_from(lambda d, s: d.ellipse((-500 * s, 1560 * s, (CW + 300) * s, 2900 * s), fill=255))
    hl.over(shade(hm, (80, 120, 70), light, puff=80, bump=fbm(CW, CH, 55, 5, 16) * 14, bump_k=1, rim_w=1.2), hm, ink=5)
    save_canvas(hl, "H_hill", 5, fine=0.01, big=0.03, hue=1.0)
    hero_save("H", light, "happy")

def hero_save(pre, light, expr):
    x, gy, s = HEROES[pre]
    hz = hero(light, x, gy, s, expr, cape_dir=-1)
    save_canvas(hz["body"], f"{pre}_hero", 2, fine=0.0, big=0.015, hue=0.3)
    save_canvas(hz["cape"], f"{pre}_cape", 3, fine=0.0, big=0.02, hue=0.3)
    np.save(cpath(f"{pre}_meta.npy"), np.array(hz["cape_box"], np.float32))
    np.save(cpath(f"{pre}_emis.npy"), hz["emis"].astype(np.float16))
    np.save(cpath(f"{pre}_lens.npy"), hz["lens"].astype(np.float16))

POSTERS = [("CHAPITRE 1", "LE RETOUR", (420, 960, -6)), ("44,7 M", "JOUEURS", (960, 880, 5)), ("EN 1", "JOUR", (560, 1300, 4))]
def build_posters():
    light = Light((-0.4, -0.6, 0.7), (230, 190, 150), (0.9, -0.3, 0), (90, 230, 230), (50, 40, 70))
    for i, (l1, l2, _) in enumerate(POSTERS):
        cv = Canvas()
        x0, y0, x1, y1 = 400, 600, 760, 1060
        rr = np.random.default_rng(40 + i)
        pts = [(x0 + rr.uniform(-8, 8), y0 + rr.uniform(-8, 8)), (x1 + rr.uniform(-8, 8), y0 + rr.uniform(-8, 8)),
               (x1 + rr.uniform(-8, 8), y1 + rr.uniform(-8, 8)), (x0 + 120, y1 - 20), (x0 + rr.uniform(-8, 8), y1 + rr.uniform(-8, 8))]
        m = mask_from(lambda d, s: d.polygon(S(pts, s), fill=255))
        cv.over(shade(m, (232, 220, 196), light, puff=40, rim_w=0.4) * (1 + 0.05 * BLOTCH()[..., None]), m, ink=4)
        for txt, yy, sz in ((l1, 760, 64 if len(l1) < 9 else 54), (l2, 880, 72 if len(l2) < 9 else 58)):
            tm = text_mask(txt, sz, 580, yy)
            cv.over(flat((140, 30, 50) if txt == l2 else (40, 30, 34), tm), tm)
        pin = mask_from(lambda d, s: d.ellipse((565 * s, 615 * s, 595 * s, 645 * s), fill=255))
        cv.over(shade(pin, (220, 50, 60), light, puff=10, gloss=1.0), pin, ink=2)
        crop_save(cv, f"R_poster{i}", (380, 580, 780, 1080), 2, fine=0.0, big=0.02, hue=0.4)

def build_R():
    light = Light((-0.4, -0.6, 0.7), (230, 190, 150), (0.9, -0.3, 0), (90, 230, 230), (50, 40, 70))
    Y, X = np.mgrid[0:CH, 0:CW].astype(np.float32)
    bg = Canvas(); bg.rgb = np.zeros((CH, CW, 3), np.float32) + C((40, 30, 44)); bg.a[:] = 1
    rng = np.random.default_rng(21)
    def draw(d, s):
        for by in range(0, 1700, 64):
            for bx in range(-80 + (by // 64 % 2) * 70, CW, 140):
                tone = rng.uniform(0.7, 1.15)
                col = (int(120 * tone), int(66 * tone), int(64 * tone), 255)
                d.rectangle(((bx + 4) * s, (by + 4) * s, (bx + 136) * s, (by + 60) * s), fill=col)
    rgb, al = _flat_layer(draw)
    bg.over(rgb, al)
    lamp = np.exp(-(((X - 1100) / 520) ** 2 + ((Y - 380) / 700) ** 2))
    bg.rgb = bg.rgb * (0.35 + 0.9 * lamp)[..., None] + lamp[..., None] * C((60, 40, 20))
    tags = np.zeros((CH, CW), np.float32)
    for k in range(9):
        cx_, cy_ = rng.uniform(60, CW - 60), rng.uniform(300, 1650)
        pts = [(cx_ + rng.uniform(-110, 110), cy_ + rng.uniform(-80, 80)) for _ in range(6)]
        tags += mask_from(lambda d, s: d.line(S(pts, s), fill=255, width=int(rng.uniform(8, 16) * s), joint="curve"))
    tags = np.clip(tags, 0, 1)
    tcol = np.where((X > CW / 2)[..., None], C((60, 220, 220)), C((255, 70, 170)))
    bg.over(tcol, tags * 0.8)
    fm = mask_from(lambda d, s: d.rectangle((0, 1700 * s, CW * s, CH * s), fill=255))
    bg.over(shade(fm, (40, 34, 44), light, puff=10, bump=fbm(CW, CH, 3, 5, 30) * 6, bump_k=1), fm, ink=5)
    save_canvas(bg, "R_bg", 7, fine=0.01, big=0.04, hue=1.2)
    np.save(cpath("R_tags.npy"), (blur(tags, 16) * 1.1).astype(np.float16))
    for i, (l1, l2, (px, py, rot)) in enumerate(POSTERS):
        cv = Canvas()
        x0, y0, x1, y1 = 400, 600, 760, 1060
        rr = np.random.default_rng(40 + i)
        pts = [(x0 + rr.uniform(-8, 8), y0 + rr.uniform(-8, 8)), (x1 + rr.uniform(-8, 8), y0 + rr.uniform(-8, 8)),
               (x1 + rr.uniform(-8, 8), y1 + rr.uniform(-8, 8)), (x0 + 120, y1 - 20), (x0 + rr.uniform(-8, 8), y1 + rr.uniform(-8, 8))]
        m = mask_from(lambda d, s: d.polygon(S(pts, s), fill=255))
        cv.over(shade(m, (232, 220, 196), light, puff=40, rim_w=0.4) * (1 + 0.05 * BLOTCH()[..., None]), m, ink=4)
        for txt, yy, sz in ((l1, 760, 64), (l2, 880, 72)):
            tm = text_mask(txt, sz, 580, yy)
            cv.over(flat((140, 30, 50) if txt == l2 else (40, 30, 34), tm), tm)
        pin = mask_from(lambda d, s: d.ellipse((565 * s, 615 * s, 595 * s, 645 * s), fill=255))
        cv.over(shade(pin, (220, 50, 60), light, puff=10, gloss=1.0), pin, ink=2)
        crop_save(cv, f"R_poster{i}", (380, 580, 780, 1080), 2, fine=0.0, big=0.02, hue=0.4)
    hz = hero(light, 930, 1620, 1.0, "determined", cape_dir=-1)
    save_canvas(hz["body"], "R_hero", 2, fine=0.0, big=0.015, hue=0.3)
    save_canvas(hz["cape"], "R_cape", 3, fine=0.0, big=0.02, hue=0.3)
    np.save(cpath("R_meta.npy"), np.array(hz["cape_box"], np.float32))
    np.save(cpath("R_emis.npy"), hz["emis"].astype(np.float16))
    np.save(cpath("R_lens.npy"), hz["lens"].astype(np.float16))

def build_all():
    SP.build_all()
    for name, fn in (("N_bg", build_N), ("K_room", build_K), ("R_bg", build_R), ("I_bg", build_I), ("V_street", build_V), ("H_bg", build_H), ("R_poster0", build_posters)):
        if not have(name):
            print("peinture", name, flush=True); fn()


# ----------------------------------------------------------------------- outils Ep.02
def tag_img(txt):
    """Étiquette de prix (pièce dorée + montant), dessinée une fois."""
    key = ("tag", txt)
    if key not in SP._TCACHE:
        tx = sub_img(txt, 44, (40, 30, 34), track=0.05)
        w, h = tx.width + 80, max(tx.height + 20, 80)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((3, 3, w - 3, h - 3), 18, fill=(250, 240, 214, 255), outline=INK + (255,), width=5)
        d.ellipse((16, h / 2 - 20, 56, h / 2 + 20), fill=(250, 196, 60, 255), outline=INK + (255,), width=4)
        im.alpha_composite(tx, (64, (h - tx.height) // 2))
        SP._TCACHE[key] = im
    return SP._TCACHE[key]

def fig_layer(i, cx, gy, s_rel=1.0, oy=0.0, sq=0.0, rot=0.0, alpha=1.0, sp=None):
    """Silhouette i posée au sol en (cx, gy) (coordonnées canevas)."""
    sp = sp or L_(f"I_fig{i}")
    if s_rel != 1.0: sp = sp.resize((max(2, int(sp.width * s_rel)), max(2, int(sp.height * s_rel))), Image.BILINEAR)
    s = FIGS[i][2] * s_rel
    return sprite_sq(sp, cx, gy - 305 * s + oy, 1 + 0.8 * sq, 1 - sq, rot, alpha)

# ----------------------------------------------------------------------- 2 · tout le monde sur la même île
NAMES = [("Goku", "GOKU", "orange"), ("Dark", "DARK VADOR", "gold"), ("Spider", "SPIDER-MAN", "teal"), ("Peter", "PETER GRIFFIN", "orange")]
PRICES = ["1 500", "2 000", "1 500", "1 800"]
def scI(t):
    s0, s1 = segstart(2), segstart(3)
    tq = math.floor(t * 12) / 12
    z = 1.0 + 0.08 * inout(clamp((t - s0) / (s1 - s0)))
    f = cam_layer(L_("I_bg"), z * 0.98, 0, 0)
    tins = [T(2, w) - 0.08 for w, _, _ in NAMES]
    t_il = T(2, "même", 2) - 0.05
    def fig(i):
        tin = tins[i]
        if t < tin: return
        x, gy, s = FIGS[i]
        q = prog(t, tin, tin + 0.22)
        oy = -1100 * (1 - q) ** 2
        k = spring(t, tin + 0.22, 0.25, 22, 8)
        bob = math.sin(tq * 3 + i) * 4
        f.alpha_composite(cam_layer(fig_layer(i, x, gy, oy=oy + bob, sq=k), z, 0, 0))
        if t > tin + 0.25:   # l'étiquette de prix qui se balance
            tg = tag_img(PRICES[i])
            sw = spring(t, tin + 0.25, 18, 9, 3)
            f.alpha_composite(cam_layer(sprite_layer(tg, x + 40 * s, gy - 690 * s + bob, rot=sw, sc=min(1, prog(t, tin + 0.25, tin + 0.4) * 1.2)), z, 0, 0))
    fig(1); fig(2)
    k = sum(spring(t, tin + 0.24, 0.1, 24, 9) for tin in tins) + spring(t, t_il, 0.18, 22, 7)
    rig(f, "I", "", z * 1.01, 0, 0, t, oy=-60 * bump(t, t_il - 0.1, 0.35), sx=1 + 0.8 * k, sy=1 - k, talk=True, amp=10)
    fig(0); fig(3)
    arr = np.asarray(f.convert("RGB"), np.float32)
    hero_glow(arr, "I", z * 1.01, 0, 0, tq)
    for i, tin in enumerate(tins):   # poussière à l'atterrissage
        if tin + 0.2 < t < tin + 0.7:
            q = prog(t, tin + 0.2, tin + 0.7)
            fx_, fy_ = to_frame(FIGS[i][0], FIGS[i][1], z, 0, 0)
            rx = 80 + 260 * out_cubic(q)
            glow_draw(arr, lambda d, k_: d.ellipse(((fx_ - rx) * k_, (fy_ - rx * 0.18) * k_, (fx_ + rx) * k_, (fy_ + rx * 0.18) * k_), outline=255, width=max(1, int(9 * k_))),
                      (255, 240, 200), 0.9 * (1 - q), r=8)
    embers(arr, tq, 61, 35, (255, 240, 200), (0, 300, W, 1500), up=20, size=(1, 3), drift=20)
    f = finish_frame(arr, t, vign=0.5)
    SB(f, "AUJOURD'HUI, DANS UNE PARTIE", 54, 330, T(2, "Aujourd") - 0.05, tins[0] - 0.1, t)
    for j, (_, name, sty) in enumerate(NAMES):
        tout = tins[j + 1] - 0.08 if j < 3 else t_il - 0.1
        KW(f, name, 130 if len(name) < 11 else 110, 420, tins[j], tout, t, style=sty)
    stamp(f, "MÊME ÎLE", 170, W / 2, 430, t_il, t, style="gold", rot=-5)
    return f

# ----------------------------------------------------------------------- 3 · la vitrine de pubs
BILL = [(150, 470, 560, 1000, 1), (700, 420, 1100, 960, 2), (360, 1080, 900, 1520, 0), (980, 1050, 1230, 1450, 3)]
_PANEL = {}
def panel(j):
    """Panneau publicitaire j (canevas) : fond sombre + silhouette de licence + « PUB »."""
    if j not in _PANEL:
        x0, y0, x1, y1, fi = BILL[j]
        L = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
        d.rectangle((x0, y0, x1, y1), fill=(24, 18, 40, 255), outline=INK + (255,), width=8)
        sp = L_(f"I_fig{fi}")
        sc = min((x1 - x0) * 0.8 / sp.width, (y1 - y0) * 0.78 / sp.height)
        im = sp.resize((int(sp.width * sc), int(sp.height * sc)), Image.BILINEAR)
        L.alpha_composite(im, (int((x0 + x1) / 2 - im.width / 2), int(y1 - im.height - 14)))
        pb = sub_img("PUB", 40, (255, 230, 120), track=0.2)
        L.alpha_composite(pb, (int(x0 + 18), int(y0 + 12)))
        _PANEL[j] = L
    return _PANEL[j]

def scV(t):
    s0, s1 = segstart(3), segstart(4)
    tq = math.floor(t * 12) / 12
    z = 1.0 + 0.1 * inout(clamp((t - s0) / (s1 - s0)))
    t_id, t_sk, t_pe, t_vi = T(3, "d'identit"), T(3, "skins"), T(3, "personne"), T(3, "vitrine")
    f = cam_layer(L_("N_bg"), z * 0.97, 0, 0)
    cty = L_("N_city").copy()
    smoke(cty, N_("N_chim"), tq, 9, scale=0.6, col=(40, 34, 60))
    f.alpha_composite(cam_layer(cty, z * 0.99, 0, 0))
    ons = []
    for j in range(4):
        tin = s0 + 0.1 + j * 0.25 if j < 2 else t_vi - 0.1 + (j - 2) * 0.18
        if t < tin: ons.append(0.0); continue
        q = t - tin
        on = 1.0 if q > 0.4 else (1.0 if int(q * 24) % 3 != 1 else 0.15)
        if j < 2 and t < t_vi - 0.1: on *= 0.55
        ons.append(on)
        f.alpha_composite(cam_layer(panel(j), z * 0.995, 0, 0))
    f.alpha_composite(cam_layer(L_("V_street"), z * 1.01, 0, 0))
    k = spring(t, t_vi, 0.12, 24, 8)
    rig(f, "V", "", z * 1.01, 0, 0, t, sx=1 + 0.8 * k, sy=1 - k, talk=True, amp=6)
    arr = np.asarray(f.convert("RGB"), np.float32)
    arr += em_layer("N_city_em", z * 0.99, 0, 0) * 0.45
    for j, on in enumerate(ons):
        if on <= 0: continue
        x0, y0, x1, y1, _ = BILL[j]
        a0 = to_frame(x0, y0, z * 0.995, 0, 0); a1 = to_frame(x1, y1, z * 0.995, 0, 0)
        col = ((255, 80, 190), (90, 220, 255), (255, 200, 90), (150, 255, 160))[j]
        glow_draw(arr, lambda d, k_: d.rectangle((a0[0] * k_, a0[1] * k_, a1[0] * k_, a1[1] * k_), outline=255, width=max(1, int(12 * k_))), col, on, r=18)
        arr[int(max(0, a0[1])):int(min(H, a1[1])), int(max(0, a0[0])):int(min(W, a1[0]))] *= 1 + 0.25 * on
    hero_glow(arr, "V", z * 1.01, 0, 0, tq)
    if t > t_pe:   # la poussière tombe sur le héros oublié
        hx, hy = to_frame(HEROES["V"][0], HEROES["V"][1] - 260, z * 1.01, 0, 0)
        embers(arr, tq, 71, 26, (190, 180, 170), (hx - 160, hy - 260, hx + 160, hy + 160), up=-50, size=(1, 3), drift=10)
    rng = np.random.default_rng(int(t * 30))
    rain = Image.new("L", (W, H), 0); d = ImageDraw.Draw(rain)
    for _ in range(110):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        d.line((x, y, x - 8, y + 40), fill=int(rng.uniform(30, 80)), width=2)
    arr += (np.asarray(rain, np.float32) / 255)[..., None] * C((170, 140, 220))
    f = finish_frame(arr, t, vign=0.75)
    KW(f, "IDENTITÉ", 160, 400, t_id - 0.1, t_sk - 0.2, t, style="teal", strike=t_id + 0.5)
    KW(f, "SKINS ORIGINAUX", 110, 400, t_sk - 0.05, t_vi - 0.2, t, style="gold")
    SB(f, "PLUS PERSONNE NE LES JOUE", 52, 540, t_pe - 0.1, t_vi - 0.2, t)
    stamp(f, "VITRINE DE PUBS", 130, W / 2, 440, t_vi - 0.05, t, style="orange", rot=-5)
    return f

# ----------------------------------------------------------------------- 4 · avant : le chapitre 1 et ses événements
def scH(t):
    s0, s1 = segstart(4), segstart(5)
    tq = math.floor(t * 12) / 12
    z = 1.0 + 0.07 * inout(clamp((t - s0) / (s1 - s0)))
    t_m, t_tw, t_tr, t_sa, t_se = T(4, "météorite"), T(4, "Tilted"), T(4, "trou"), T(4, "saison"), T(4, "série")
    f = cam_layer(L_("H_bg"), z * 0.97, 0, 0)
    rise = out_cubic(prog(t, t_tw - 0.15, t_tw + 0.4))
    sh = math.sin(tq * 40) * 6 * (1 - prog(t, t_tw + 0.3, t_tw + 0.7)) if t > t_tw - 0.15 else 0
    if rise > 0:
        f.alpha_composite(cam_layer(L_("H_towers"), z * 0.985, sh, -(1 - rise) * 650))
    f.alpha_composite(cam_layer(L_("H_hill"), z, 0, 0))
    k = spring(t, t_se, 0.2, 20, 7) + spring(t, t_m + 0.4, 0.1, 24, 9)
    rig(f, "H", "", z, 0, 0, t, oy=-80 * bump(t, t_se - 0.1, 0.4), sx=1 + 0.8 * k, sy=1 - k, talk=True, amp=12)
    arr = np.asarray(f.convert("RGB"), np.float32)
    if rise > 0:
        arr += em_layer("H_towers_em", z * 0.985, sh, -(1 - rise) * 650) * 0.6 * rise
    hero_glow(arr, "H", z, 0, 0, tq)
    # la météorite : traverse le ciel puis reste suspendue, menaçante
    if t > t_m - 0.15:
        q = out_cubic(prog(t, t_m - 0.15, t_m + 0.45))
        P0, P1 = (1080, 120), (560, 560)
        hx, hy = lerp(P0[0], P1[0], q), lerp(P0[1], P1[1], q)
        tl = 160 + 260 * (1 - q) * (q < 1)
        dxu, dyu = (P0[0] - P1[0]), (P0[1] - P1[1]); n_ = math.hypot(dxu, dyu); dxu /= n_; dyu /= n_
        fl = 0.85 + 0.15 * math.sin(tq * 20)
        glow_draw(arr, lambda d, k_: (d.line((hx * k_, hy * k_, (hx + dxu * tl) * k_, (hy + dyu * tl) * k_), fill=255, width=max(1, int(16 * k_))),
                                      d.ellipse(((hx - 26) * k_, (hy - 26) * k_, (hx + 26) * k_, (hy + 26) * k_), fill=255)),
                  (140, 180, 255), 1.3 * fl, r=26)
        if q < 1: arr += 60 * (1 - q) * (t < t_m + 0.1)
    # le trou noir qui s'ouvre au-dessus de l'île
    if t > t_tr - 0.1:
        q = out_cubic(prog(t, t_tr - 0.1, t_tr + 0.5))
        cx, cy, R = 800, 360, 150 * q
        Y, X = np.ogrid[0:H, 0:W]
        dd = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        hole = np.clip((R - dd) / 12, 0, 1)
        ring = np.exp(-((dd - R * 1.12) / (12 + 10 * q)) ** 2) * q
        arr *= (1 - 0.97 * hole)[..., None] * (1 - 0.18 * q * np.exp(-(dd / 700) ** 2))[..., None]
        arr += ring[..., None] * C((200, 130, 255)) * 1.4
        ang = tq * 2.5
        def sw(d, k_):
            for j in range(5):
                a0 = math.degrees(ang + j * 1.256)
                rr = R * (1.35 + 0.18 * j)
                d.arc(((cx - rr) * k_, (cy - rr * 0.9) * k_, (cx + rr) * k_, (cy + rr * 0.9) * k_), a0, a0 + 70, fill=255, width=max(1, int(6 * k_)))
        if R > 4: glow_draw(arr, sw, (170, 110, 255), 0.8 * q, r=10)
    embers(arr, tq, 81, 40, (255, 200, 150), (0, 500, W, 1700), up=30, size=(1, 3), drift=25)
    f = finish_frame(arr, t, vign=0.65)
    end = t_sa - 0.2
    SB(f, "AVANT", 70, 330, T(4, "Avant") - 0.05, T(4, "chapitre") - 0.15, t)
    KW(f, "CHAPITRE 1", 150, 420, T(4, "chapitre") - 0.05, t_m - 0.15, t, style="gold")
    SB(f, "L'ÎLE AVAIT UNE HISTOIRE", 54, 560, T(4, "histoire") - 0.2, t_m - 0.15, t)
    KW(f, "LA MÉTÉORITE", 120, 760, t_m - 0.1, t_tw - 0.12, t, style="teal")
    KW(f, "TILTED TOWERS", 120, 760, t_tw - 0.08, t_tr - 0.12, t, style="orange")
    KW(f, "LE TROU NOIR", 130, 760, t_tr - 0.08, end, t, style="gold")
    KW(f, "CHAQUE SAISON", 120, 420, t_sa - 0.15, 99, t, style="teal")
    stamp(f, "COMME UNE SÉRIE", 120, W / 2, 590, t_se - 0.1, t, style="orange", rot=-4)
    return f

# ----------------------------------------------------------------------- 6 · la boutique : collabs, prix, compte à rebours
def scS(t):
    s0, s1 = segstart(6), segstart(7)
    tq = math.floor(t * 12) / 12
    z = 1.0 + 0.06 * inout(clamp((t - s0) / (s1 - s0)))
    t_co, t_ra, t_id, t_sk, t_ve = T(6, "collab"), T(6, "rapporte"), T(6, "idée"), T(6, "skin"), T(6, "vend")
    t_bo, t_ch, t_pe, t_rt = T(6, "boutique"), T(6, "chaque"), T(6, "peur"), T(6, "rater")
    f = cam_layer(L_("K_fac"), z * 0.98, 0, 0)
    gr = L_("K_gear")
    x_off = (t - s0) * 320 + max(0, t - t_ve) * 500
    for (gx, gy, sc, dirn) in ((160, 560, 1.0, 1), (1180, 700, 0.8, -1)):
        f.alpha_composite(cam_layer(sprite_layer(gr, gx, gy, rot=dirn * x_off * 0.25, sc=sc), z * 0.99, 0, 0))
    f.alpha_composite(cam_layer(L_("K_belt"), z, 0, 0))
    lay = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    gap = 330
    for idx in range(math.floor((x_off - CW - 400) / gap), math.ceil(x_off / gap) + 1):
        x = CW + 200 + idx * gap - x_off
        if -200 < x < CW + 200:
            fi = idx % 4
            hopk = abs(math.sin(x / 90 + tq * 8)) * 6
            L1 = fig_layer(fi, x, 1450 - hopk, s_rel=0.62 / FIGS[fi][2] * 0.75)
            lay.alpha_composite(L1)
            tg = tag_img(PRICES[fi])
            lay.alpha_composite(tg, (int(x - tg.width / 2), int(1450 - hopk - 0.465 * 640 - 70)))
    f.alpha_composite(cam_layer(lay, z, 0, 0))
    arr = np.asarray(f.convert("RGB"), np.float32)
    if t_ra - 0.05 < t < t_ra + 2.2:   # pluie de pièces
        rng = np.random.default_rng(5)
        dt = t - (t_ra - 0.05)
        def coins(d, k_):
            for j in range(40):
                x = rng.uniform(40, W - 40); v = rng.uniform(900, 1700); d0 = rng.uniform(0, 0.6)
                y = -60 + v * max(0, dt - d0)
                w_ = abs(math.cos(tq * 7 + j)) * 22 + 6
                if -60 < y < H: d.ellipse(((x - w_) * k_, (y - 24) * k_, (x + w_) * k_, (y + 24) * k_), fill=255)
        glow_draw(arr, coins, (255, 205, 80), 0.9 * (1 - prog(t, t_ra + 1.7, t_ra + 2.2)), r=6, core=1.6)
    if t > t_bo - 0.1:   # compte à rebours de la boutique
        a = out_cubic(prog(t, t_bo - 0.1, t_bo + 0.25))
        rem = max(0, int(86399 - (t - t_bo) * 2300))
        txt = "%02d:%02d:%02d" % (rem // 3600, rem // 60 % 60, rem % 60)
        key = ("timer", txt)
        if key not in SP._TCACHE: SP._TCACHE[key] = sub_img(txt, 120, (255, 236, 220), track=0.08)
        im = SP._TCACHE[key]
        hot = t > t_pe - 0.1
        cx, cy = W / 2, 820
        pw, ph = 380, 110
        bx = (cx - pw, cy - ph, cx + pw, cy + ph)
        Y, X = np.ogrid[0:H, 0:W]
        arr[int(bx[1]):int(bx[3]), int(bx[0]):int(bx[2])] = lerp(arr[int(bx[1]):int(bx[3]), int(bx[0]):int(bx[2])], C((20, 10, 18)), 0.75 * a)
        pul = 0.75 + 0.25 * math.sin(tq * (16 if hot else 6))
        glow_draw(arr, lambda d, k_: d.rounded_rectangle(tuple(v * k_ for v in bx), radius=30 * k_, outline=255, width=max(1, int(12 * k_))),
                  (255, 60, 70) if hot else (90, 220, 255), a * pul * 1.2, r=18)
    embers(arr, tq, 51, 50, (255, 170, 90), (0, 200, W, 1400), up=70, size=(1, 3), drift=30)
    f = finish_frame(arr, t)
    if t > t_bo - 0.1:
        a = out_cubic(prog(t, t_bo - 0.1, t_bo + 0.25))
        im2 = im.copy()
        if a < 1: im2.putalpha(im2.getchannel("A").point(lambda v: int(v * a)))
        f.alpha_composite(im2, (int(W / 2 - im.width / 2 + (math.sin(tq * 50) * 5 if t > t_rt else 0)), int(820 - im.height / 2)))
    KW(f, "COLLAB", 160, 380, t_co - 0.1, t_sk - 0.25, t, style="gold")
    KW(f, "> IDÉE", 130, 540, t_id - 0.1, t_sk - 0.25, t, style="teal", strike=t_id + 0.45)
    KW(f, "SKIN DE LICENCE", 110, 380, t_sk - 0.1, t_bo - 0.2, t, style="orange")
    SB(f, "SE VEND TOUT SEUL", 60, 520, t_ve - 0.1, t_bo - 0.2, t)
    KW(f, "BOUTIQUE", 140, 420, t_bo - 0.1, 99, t, style="teal")
    SB(f, "CHANGE CHAQUE JOUR", 56, 560, t_ch - 0.1, t_pe - 0.15, t)
    stamp(f, "PEUR DE LE RATER", 110, W / 2, 1040, t_pe - 0.05, t, style="orange", rot=-4)
    return f

# ----------------------------------------------------------------------- 5 · pourquoi Epic ?
def camN(t):
    s0, s1 = segstart(5), segstart(6)
    return 1.0 + 0.12 * inout(clamp((t - s0) / (s1 - s0)))

def scN(t):
    tq = math.floor(t * 12) / 12
    z = camN(t)
    f = cam_layer(L_("N_bg"), z * 0.97, 0, 0)
    cty = L_("N_city").copy()
    smoke(cty, N_("N_chim"), tq, 9, scale=0.6, col=(40, 34, 60))
    f.alpha_composite(cam_layer(cty, z * 0.99, 0, 0))
    f.alpha_composite(cam_layer(L_("N_sign"), z, 0, 0))
    arr = np.asarray(f.convert("RGB"), np.float32)
    arr += em_layer("N_city_em", z * 0.99, 0, 0) * 0.5
    ne = N_("N_neon")
    t_m = T(5, "Mais")
    on = 0.0
    if t > t_m - 0.1:
        q = t - (t_m - 0.1)
        on = 1.0 if q > 0.5 else (1.0 if (int(q * 24) % 3 != 1) else 0.1)
        if q > 0.5 and math.sin(tq * 17) > 0.93: on = 0.35
    if on > 0:
        additive(arr, ne[0], (255, 200, 240), on, z)
        additive(arr, ne[1], (255, 60, 170), on, z)
        additive(arr, ne[2], (200, 40, 160), on * 0.6, z)
    rng = np.random.default_rng(int(t * 30))
    rain = Image.new("L", (W, H), 0); d = ImageDraw.Draw(rain)
    for _ in range(140):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        d.line((x, y, x - 8, y + 40), fill=int(rng.uniform(30, 90)), width=2)
    arr += (np.asarray(rain, np.float32) / 255)[..., None] * C((170, 140, 220))
    f = finish_frame(arr, t, vign=0.8)
    KW(f, "POURQUOI", 140, 360, T(5, "pourquoi") - 0.05, 99, t, style="gold")
    KW(f, "EPIC ?", 170, 1440, T(5, "Epic") - 0.05, 99, t, style="teal")
    return f

_QDOT = None
def qdot():
    global _QDOT
    if _QDOT is None:
        core = N_("N_neon")[0]
        ys, xs = np.nonzero(core > 0.5)
        sel = ys > ys.max() - 90
        _QDOT = (float(xs[sel].mean()), float(ys[sel].mean()))
    return _QDOT
# ----------------------------------------------------------------------- 7 · le trophée qui se fissure
def confetti(f, t, t0, ox, oy, grey):
    if not (t0 < t < t0 + 3.5): return
    rng = np.random.default_rng(7)
    dt = t - t0
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
    pal = [(255, 90, 150), (90, 220, 230), (255, 210, 90), (160, 120, 255)]
    a = 1 - prog(t, t0 + 2.6, t0 + 3.5)
    for i in range(110):
        vx, vy, w_ = rng.uniform(-1100, 1100), rng.uniform(-1900, -500), rng.uniform(-14, 14)
        col = pal[i % 4]
        lum = sum(col) / 3
        col = tuple(int(lerp(c, lum * 0.6, grey)) for c in col)
        x = ox + vx * (1 - math.exp(-2.2 * dt)) / 2.2
        y = oy + vy * (1 - math.exp(-2.2 * dt)) / 2.2 + 420 * dt * (1 + grey * 1.5)
        th = w_ * dt + i
        c_, s_ = math.cos(th), math.sin(th)
        pts = [(x + c_ * px - s_ * py, y + s_ * px + c_ * py) for px, py in ((-11, -6), (11, -6), (11, 6), (-11, 6))]
        d.polygon(pts, fill=col + (int(255 * a),))
    f.alpha_composite(g)

# ----------------------------------------------------------------------- 7 · quand tout le monde est une star…
def scC(t):
    s0, s1 = segstart(7), segstart(8)
    tq = math.floor(t * 12) / 12
    p = (t - s0) / (s1 - s0)
    z = 1.02 + 0.08 * inout(clamp(p))
    t_ve, t_sp, t_v, t_r = T(7, "vendre"), T(7, "spécial"), T(7, "star"), T(7, "personne")
    c1 = T(7, "Quand") - 0.2
    gr = prog(t, t_r, t_r + 0.6)
    shake = math.sin(tq * 50) * 10 * (1 - prog(t, t_r, t_r + 0.5)) if t > t_r else 0
    f = cam_layer(L_("C_bg"), z * 0.99, 0, 0)
    tr = L_("C_trophy")
    if gr > 0:
        a = np.asarray(tr, np.float32).copy()
        lum = a[..., :3].mean(axis=2, keepdims=True)
        a[..., :3] = lerp(a[..., :3], lum * 0.75 + 10, gr)
        tr = Image.fromarray(a.astype(np.uint8), "RGBA")
        cr = ImageDraw.Draw(tr)
        cx_ = CW / 2
        pts = [(cx_ - 10, 1700 - 680 * 1.25 + 10), (cx_ + 40, 1700 - 600 * 1.25), (cx_ - 30, 1700 - 520 * 1.25), (cx_ + 30, 1700 - 430 * 1.25), (cx_ - 5, 1700 - 300 * 1.25)]
        k = max(2, int(len(pts) * prog(t, t_r, t_r + 0.3)))
        cr.line(pts[:k], fill=(20, 14, 16, 255), width=10, joint="curve")
    tk = spring(t, t_v, -0.08, 20, 7)
    f.alpha_composite(cam_layer(sprite_sq(tr, CW / 2, CH / 2, 1 + 0.8 * tk, 1 - tk), z, shake, math.sin(tq * 1.2) * 3))
    ox_, oy_ = to_frame(CW / 2, 1700 - 690 * 1.25, z, 0, 0)
    confetti(f, t, t_v - 0.05, ox_, oy_, prog(t, t_r, t_r + 0.6))
    arr = np.asarray(f.convert("RGB"), np.float32)
    if t_v - 0.05 < t < t_v + 0.6:
        q = prog(t, t_v - 0.05, t_v + 0.6)
        Y, X = np.ogrid[0:H, 0:W]
        band = np.exp(-(((X - lerp(200, 900, q)) - (Y - 900) * 0.5) / 60) ** 2) * (np.abs(Y - 1100) < 600)
        arr += band[..., None] * C((255, 230, 170)) * 0.6 * (1 - gr)
    arr *= (1 - 0.35 * gr)
    embers(arr, tq, 21, int(110 * (1 - 0.7 * gr)) + 1, (255, 220, 160), (300, 200, 780, 1700), up=-12 if gr < 0.5 else -70, size=(1, 3), drift=25)
    f = finish_frame(arr, t, vign=0.8)
    KW(f, "TOUT VENDRE", 130, 400, t_ve - 0.1, c1, t, style="orange")
    KW(f, "SPÉCIAL", 160, 570, t_sp - 0.05, c1, t, style="teal", strike=t_sp + 0.45)
    KW(f, "TOUT LE MONDE", 110, 400, T(7, "tout", 2) - 0.05, t_r - 0.15, t, style="teal")
    KW(f, "= UNE STAR", 140, 560, t_v - 0.1, t_r - 0.15, t, style="gold")
    stamp(f, "= PERSONNE", 160, W / 2 + 20, 480, t_r - 0.05, t, style="orange", rot=-5)
    return f

# ----------------------------------------------------------------------- 8 · le retour de la carte + question (zoom sur le héros)
def camR(t):
    s0 = segstart(8)
    p = (t - s0) / (LOOP_START - s0)
    e = inout(prog(t, T(8, "vous") - 0.3, T(8, "vous") + 0.35))
    return 1.0 + 0.06 * inout(clamp(p)) + 0.42 * e, 260 * e, 330 * e

def scR(t):
    tq = math.floor(t * 12) / 12
    z, dx, dy = camR(t)
    c1 = T(8, "vous") - 0.25
    t_an, t_qu, t_le, t_fo, t_ca = T(8, "l'ancienne"), T(8, "quarante"), T(8, "Les"), T(8, "Fortnite"), T(8, "catalogue")
    f = cam_layer(L_("R_bg"), z * 0.99, dx * 0.95, dy * 0.95)
    ins = []
    for i, (w, (l1, l2, (px, py, rot))) in enumerate(zip(("l'ancienne", "quarante", "journée"), POSTERS)):
        tin = T(8, w) - 0.1; ins.append(tin)
        if t > tin:
            q = prog(t, tin, tin + 0.18)
            sc = 1.5 - 0.5 * out_cubic(q)
            f.alpha_composite(cam_layer(sprite_layer(L_(f"R_poster{i}"), px, py, rot=rot, sc=sc, alpha=min(1, q * 2)), z, dx, dy))
    oy = -sum(40 * bump(t, tin + 0.1, 0.25) for tin in ins)
    k = sum(spring(t, tin + 0.35, 0.12, 24, 9) for tin in ins)
    rig(f, "R", "", z * 1.01, dx, dy, t, oy=oy, sx=1 + 0.8 * k, sy=1 - k, talk=True, amp=8)
    arr = np.asarray(f.convert("RGB"), np.float32)
    additive(arr, N_("R_tags"), (255, 90, 190), 0.6 + 0.2 * (math.sin(tq * 7) > -0.5), z * 0.99, dx * 0.95, dy * 0.95)
    hero_glow(arr, "R", z * 1.01, dx, dy - oy, tq)
    t_c = T(8, "vous") + 0.3
    if t > t_c:
        a = out_cubic(prog(t, t_c, t_c + 0.3)) * (1 - prog(t, LOOP_START - 0.2, LOOP_START))
        bob = abs(math.sin(tq * 5)) * 24
        x0, y0 = 790, 1020 + bob
        def dr(d, k_):
            pts = [(x0, y0), (x0 + 100, y0 + 70), (x0 + 160, y0 + 190)]
            d.line([(px * k_, py * k_) for px, py in pts], fill=255, width=max(1, int(14 * k_)), joint="curve")
            d.line(((x0 + 160) * k_, (y0 + 190) * k_, (x0 + 95) * k_, (y0 + 160) * k_), fill=255, width=max(1, int(14 * k_)))
            d.line(((x0 + 160) * k_, (y0 + 190) * k_, (x0 + 175) * k_, (y0 + 118) * k_), fill=255, width=max(1, int(14 * k_)))
        glow_draw(arr, dr, (90, 240, 240), a, r=12)
    f = finish_frame(arr, t)
    end = LOOP_START - 0.1
    KW(f, "L'ANCIENNE CARTE", 110, 430, t_an - 0.05, t_le - 0.2, t, style="gold")
    KW(f, "+ 40 MILLIONS", 130, 590, t_qu - 0.05, t_le - 0.2, t, style="teal")
    SB(f, "EN UNE JOURNÉE", 56, 700, T(8, "journée") - 0.15, t_le - 0.2, t)
    KW(f, "FORTNITE", 150, 430, t_fo - 0.05, c1, t, style="gold")
    KW(f, "CATALOGUE", 120, 590, t_ca - 0.05, c1, t, style="orange", strike=t_ca + 0.4)
    KW(f, "ET VOUS ?", 170, 430, c1 + 0.2, end, t, style="gold")
    SB(f, "C'ÉTAIT MIEUX AVANT ?", 56, 590, T(8, "mieux") - 0.2, end, t, col=(150, 245, 245))
    return f

# ======================================================================= transitions sans coupure
def zoom_img(img, s, P, c):
    """Agrandit img d'un facteur s autour du point P, qui se retrouve en c."""
    return img.transform((W, H), Image.AFFINE, (1 / s, 0, P[0] - c[0] / s, 0, 1 / s, P[1] - c[1] / s), resample=Image.BILINEAR)

def tr_portal(Af, Nf, tt, b, h0, h1, spec):
    """La caméra plonge DANS un objet (verre, écran, néon...) : la scène suivante est déjà à l'intérieur."""
    P, w0, hh0, col = spec()
    s_end = max(2 * max(P[0], W - P[0]) / w0, 2 * max(P[1], H - P[1]) / hh0) * 1.03
    m = max(w0 / W, hh0 / H)
    kfit = s_end * m
    if tt >= b:
        u = out_cubic(prog(tt, b, b + h1))
        k = lerp(kfit, 1.0, u)
        N = Nf(tt).convert("RGB")
        return N if abs(k - 1) < 1e-3 else zoom_img(N, k, (W / 2, H / 2), (W / 2, H / 2))
    p = prog(tt, b - h0, b)
    e = p * p * (3 - 2 * p)
    s = s_end ** e
    A = Af(tt).convert("RGB")
    Az = zoom_img(A, s, P, P)
    if e > 0.05:
        Az = Image.blend(Image.blend(Az, zoom_img(A, s * 0.95, P, P), 0.4), zoom_img(A, s * 0.9, P, P), 0.25)
    N = Nf(b).convert("RGB")
    cN = (lerp(P[0], W / 2, e), lerp(P[1], H / 2, e))
    Nz = zoom_img(N, s * m, (W / 2, H / 2), cN)
    w, h = max(4.0, w0 * s), max(4.0, hh0 * s)
    rad = max(0.0, min(w, h) / 2 * (1 - e ** 3) - 2)  # marge : PIL refuse un rayon > demi-côté
    mk = Image.new("L", (W, H), 0); d = ImageDraw.Draw(mk)
    box = (P[0] - w / 2, P[1] - h / 2, P[0] + w / 2, P[1] + h / 2)
    d.rounded_rectangle(box, radius=max(0, rad), fill=255)
    out = Image.composite(Nz, Az, mk.filter(ImageFilter.GaussianBlur(2)))
    arr = np.asarray(out, np.float32).copy()
    glow_draw(arr, lambda dd, k_: dd.rounded_rectangle(tuple(v * k_ for v in box), radius=max(0, rad * k_), outline=255, width=max(1, int(10 * k_))),
              col, 1.4 * math.sin(math.pi * min(1, e * 1.1)), r=18)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

def vhs(img, k, t):
    """Effet « rembobinage » de cassette : sépia, lignes qui sautent, icône ◀◀."""
    a = np.asarray(img, np.float32).copy()
    lum = a.mean(axis=2, keepdims=True)
    a = lerp(a, lum * C((1.12, 0.96, 0.74)), 0.65 * k)
    rng = np.random.default_rng(int(t * 60))
    for _ in range(int(7 * k)):
        y0 = int(rng.integers(0, H - 60)); hh = int(rng.integers(8, 60)); sh = int(rng.integers(-50, 50))
        a[y0:y0 + hh] = np.roll(a[y0:y0 + hh], sh, axis=1)
    a[::4] *= 1 - 0.3 * k
    yb = int((t * 1700) % (H - 50)); a[yb:yb + 50] = lerp(a[yb:yb + 50], 230.0, 0.35 * k)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    if k > 0.3:
        d = ImageDraw.Draw(im)
        for j in range(2):
            x0 = 90 + j * 62
            d.polygon([(x0 + 62, 250), (x0 + 62, 340), (x0, 295)], fill=(245, 240, 230), outline=INK, width=4)
    return im

def vwhip(A, N, p):
    e = inout(p)
    a = np.asarray(A, np.float32); n = np.asarray(N, np.float32)
    off = int(e * H)
    out = np.empty_like(a)
    out[off:] = a[:H - off]; out[:off] = n[H - off:]
    r = int(math.sin(math.pi * p) * 90)
    if r > 1: out = box1(box1(out, r, 0), max(1, r // 2), 0)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))

def tr_rewind(Af, Nf, tt, b, h0, h1):
    """« Avant » : la scène précédente se rembobine (cassette), puis la caméra bascule vers le passé."""
    r0 = b - h0
    if tt < b - 0.12:
        ta = r0 - (tt - r0) * 4.5
        return vhs(Af(ta).convert("RGB"), prog(tt, r0, r0 + 0.1), tt)
    u = prog(tt, b - 0.12, b + h1)
    ta = r0 - (b - 0.12 - r0) * 4.5
    A = vhs(Af(ta).convert("RGB"), 1.0, tt)
    N = Nf(max(tt, b)).convert("RGB")
    if u > 0.5: N = vhs(N, (1 - u) * 1.6, tt)
    return vwhip(A, N, u)

_OBJ = {}
def wipe_obj(kind):
    """Objet de premier plan qui passe devant la caméra et cache le raccord."""
    if kind in _OBJ: return _OBJ[kind]
    if kind == "cloud":
        ow = int(W * 1.5)
        n = fbm(ow, H, 77, 5, 4)
        xs = np.abs(np.arange(ow) - ow / 2) / (ow / 2)
        dd = xs[None, :] + (n - 0.5) * 1.2
        al = np.clip((0.8 - dd) / 0.14, 0, 1)
        tone = fbm(ow, H, 78, 5, 6)
        rgb = lerp(C((12, 14, 26)), C((74, 78, 110)), np.clip(tone * 1.2 - 0.25 + (0.8 - dd) * 0.3, 0, 1)[..., None])
        im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), al * 255]).astype(np.uint8), "RGBA")
    elif kind == "box":
        sp = L_("K_box2")
        hh = int(H * 1.2); ww = int(sp.width * hh / sp.height)
        im = sp.resize((ww, hh), Image.BICUBIC).rotate(-6, resample=Image.BICUBIC, expand=True)
    else:   # colonne sombre du hall, floue (premier plan)
        ow = 760
        xs = np.linspace(-1, 1, ow)[None, :]
        sh = np.clip(1 - xs ** 2, 0, 1) ** 0.6
        tone = fbm(ow, H, 91, 4, 3)
        rgb = lerp(C((8, 6, 8)), C((96, 66, 50)), (sh * (0.4 + 0.25 * xs) * (0.8 + 0.4 * tone))[..., None].clip(0, 1))
        al = np.clip((1 - np.abs(xs)) / 0.06, 0, 1) * np.ones((H, 1))
        im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), al * 255]).astype(np.uint8), "RGBA")
    a = np.asarray(im, np.float32)
    pm = a[..., :3] * a[..., 3:] / 255
    pm = box1(box1(pm, 22, 1), 11, 1); al_ = box1(box1(a[..., 3], 22, 1), 11, 1)
    rgb = pm / np.maximum(al_[..., None], 1e-3) * 255
    _OBJ[kind] = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), np.clip(al_, 0, 255)]).astype(np.uint8), "RGBA")
    return _OBJ[kind]

def tr_wipe(A, N, p, kind):
    obj = wipe_obj(kind)
    e = inout(p)
    ow = obj.width
    cx = W + ow / 2 - e * (W + ow)
    seam = int(clamp(cx, 0, W))
    As = A.transform((W, H), Image.AFFINE, (1, 0, e * 110, 0, 1, 0), resample=Image.BILINEAR)
    Ns = N.transform((W, H), Image.AFFINE, (1, 0, -(1 - e) * 110, 0, 1, 0), resample=Image.BILINEAR)
    out = As.copy()
    if seam < W: out.paste(Ns.crop((seam, 0, W, H)), (seam, 0))
    out = out.convert("RGBA")
    out.alpha_composite(obj, (int(cx - ow / 2), (H - obj.height) // 2)) if obj.height <= H else \
        out.paste(obj, (int(cx - ow / 2), (H - obj.height) // 2), obj)
    return out.convert("RGB")

def spec_lens(pre, cam, tb):
    def f():
        b = SCENES[tb][0]; z, dx, dy = cam(b)
        x, gy, s, top, cy = hero_geom(pre)
        r = 40 * s * z
        return to_frame(x - 52 * s, top - 13 * s, z, dx, dy), r, r, (190, 110, 255)
    return f
def spec_qdot():
    b = SCENES[5][0]; z = camN(b)
    return to_frame(*qdot(), z, 0, 0), 96 * z, 96 * z, (255, 80, 190)

SCENES = [(0.0, scA), (segstart(2) - 0.1, scI), (segstart(3) - 0.1, scV), (segstart(4) - 0.1, scH), (segstart(5) - 0.1, scN),
          (segstart(6) - 0.1, scS), (segstart(7) - 0.1, scC), (segstart(8) - 0.1, scR), (LOOP_START - 0.05, lambda t: scA(t, end=True))]
TRANS = {1: ("portal", spec_lens("A", lambda b: camA(b), 1)), 2: ("wipe", "cloud"), 3: ("rewind", None), 4: ("wipe", "column"),
         5: ("portal", spec_qdot), 6: ("wipe", "box"), 7: ("wipe", "cloud"), 8: ("portal", spec_lens("R", camR, 8))}
TR_WIN = {"portal": (0.42, 0.3), "rewind": (0.6, 0.22), "wipe": (0.32, 0.32)}

def render(tt):
    tt = float(tt)
    for i, (kind, arg) in TRANS.items():
        b = SCENES[i][0]
        h0, h1 = TR_WIN[kind]
        if b - h0 <= tt < b + h1:
            Af, Nf = SCENES[i - 1][1], SCENES[i][1]
            if kind == "portal": return tr_portal(Af, Nf, tt, b, h0, h1, arg)
            if kind == "rewind": return tr_rewind(Af, Nf, tt, b, h0, h1)
            return tr_wipe(Af(min(tt, b)).convert("RGB"), Nf(max(tt, b)).convert("RGB"), prog(tt, b - h0, b + h1), arg)
    idx = max(i for i, (s0, _) in enumerate(SCENES) if tt >= s0)
    return SCENES[idx][1](tt).convert("RGB")

# ======================================================================= son : musique générée + bruitages
SFX = {
    "whoosh": "anoisesrc=d=0.5:c=pink:a=0.6,highpass=f=500,lowpass=f=4500,afade=t=in:d=0.22,afade=t=out:st=0.22:d=0.28,volume=0.4",
    "riser": "anoisesrc=d=0.5:c=pink:a=0.5,highpass=f=800,afade=t=in:d=0.45:curve=exp,afade=t=out:st=0.45:d=0.05,volume=0.5",
    "pop": "aevalsrc='0.6*sin(2*PI*(420+1600*exp(-t*28))*t)*exp(-t*22)':d=0.25",
    "click": "aevalsrc='0.5*sin(2*PI*1900*t)*exp(-t*110)':d=0.06",
    "thud": "aevalsrc='0.9*sin(2*PI*(55+140*exp(-t*18))*t)*exp(-t*8)':d=0.6",
    "impact": "aevalsrc='0.9*sin(2*PI*(42+110*exp(-t*9))*t)*exp(-t*3.2)':d=1.3",
    "zap": "aevalsrc='0.4*sin(2*PI*(700+2600*exp(-t*25))*t)*exp(-t*12)':d=0.3",
    "boing": "aevalsrc='0.6*sin(2*PI*(180+60*sin(2*PI*14*t))*t*(1+exp(-t*3)))*exp(-t*4)':d=0.7",
    "hop": "aevalsrc='0.4*sin(2*PI*(300+900*t)*t)*exp(-t*12)':d=0.22",
    "ding": "aevalsrc='0.35*sin(2*PI*1320*t)*exp(-t*5)+0.25*sin(2*PI*1980*t)*exp(-t*6)':d=0.8",
    "crumble": "anoisesrc=d=0.9:c=brown:a=0.8,lowpass=f=900,tremolo=f=30:d=0.9,afade=t=out:st=0.3:d=0.6,volume=0.6",
    "chain": "anoisesrc=d=0.5:c=white:a=0.4,bandpass=f=4200:w=2000,tremolo=f=28:d=1,afade=t=out:st=0.2:d=0.3,volume=0.5",
    "buzz": "aevalsrc='0.15*sin(2*PI*120*t)*(0.5+0.5*sin(2*PI*31*t))':d=0.7",
    "rewind": "aevalsrc='0.3*sin(2*PI*(2200*t-1500*t*t))*(0.6+0.4*sin(2*PI*45*t))':d=0.7",
    "strike": "anoisesrc=d=0.2:c=white:a=0.5,bandpass=f=2500:w=1500,afade=t=out:st=0.05:d=0.15,volume=0.6",
}
def sfx_events():
    ev = []
    for i, (kind, _) in TRANS.items():
        b = SCENES[i][0]
        if kind == "portal": ev += [("riser", b - 0.45), ("whoosh", b - 0.15)]
        elif kind == "wipe": ev += [("whoosh", b - 0.3)]
        else: ev += [("rewind", b - 0.6), ("whoosh", b - 0.1)]
    ev += [("whoosh", 0.0), ("impact", LAND), ("thud", LAND), ("whoosh", DUR - 0.4)]
    ev += [("strike", T(1, "tricheurs") + 0.55), ("strike", T(3, "d'identit") + 0.5), ("strike", T(6, "idée") + 0.45),
           ("strike", T(7, "spécial") + 0.45), ("strike", T(8, "catalogue") + 0.4)]
    for w, _, _ in NAMES:
        x = T(2, w) - 0.08
        ev += [("thud", x + 0.2), ("hop", x + 0.22), ("ding", x + 0.3)]
    ev += [("impact", T(2, "même", 2)), ("impact", T(3, "vitrine")), ("buzz", T(3, "vitrine") - 0.1)]
    ev += [("zap", T(4, "météorite") - 0.1), ("crumble", T(4, "Tilted")), ("riser", T(4, "trou") - 0.4), ("thud", T(4, "trou") + 0.1),
           ("impact", T(4, "série")), ("hop", T(4, "série") - 0.05)]
    ev += [("buzz", T(5, "Mais") - 0.1), ("impact", T(5, "Epic"))]
    ev += [("ding", T(6, "rapporte") + k * 0.12) for k in range(6)]
    ev += [("click", T(6, "boutique") + k * 0.25) for k in range(12)] + [("impact", T(6, "peur"))]
    ev += [("pop", T(7, "star") - 0.05), ("ding", T(7, "star")), ("crumble", T(7, "personne") + 0.05), ("impact", T(7, "personne"))]
    ev += [("pop", T(8, w) - 0.1) for w in ("l'ancienne", "quarante", "journée")] + [("impact", T(8, "vous"))]
    return [(k, x) for k, x in ev if 0 <= x < DUR - 0.2]

def build_audio():
    """Voix + boucle + bruitages, SANS musique."""
    sd = os.path.join(HERE, "sfx"); os.makedirs(sd, exist_ok=True)
    for k, expr in SFX.items():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", expr, "-ar", "48000", "-ac", "1", os.path.join(sd, k + ".wav")], check=True)
    ev = sfx_events()
    lm = int(LOOP_START * 1000)
    inputs = ["-i", os.path.join(EP, "voix_complete.wav"), "-i", LOOP_MP3]
    fc = [f"[0:a]atrim=start={SHIFT},asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono[v]",
          f"[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,adelay={lm}|{lm}[lp]",
          f"[v][lp]amix=inputs=2:normalize=0:duration=longest,apad=whole_dur={DUR},atrim=0:{DUR}[vo]"]
    labels = ["[vo]"]
    for i, (k, x) in enumerate(ev):
        inputs += ["-i", os.path.join(sd, k + ".wav")]
        ms = max(0, int(x * 1000))
        fc.append(f"[{i + 2}:a]adelay={ms}|{ms},volume=0.45[s{i}]"); labels.append(f"[s{i}]")
    graph = ";".join(fc) + ";" + "".join(labels) + \
        f"amix=inputs={len(labels)}:normalize=0:duration=first,atrim=0:{DUR},afade=t=out:st={DUR - 0.03}:d=0.03,loudnorm=I=-14:TP=-1.5:LRA=11[out]"
    out = os.path.join(HERE, "audio_splash.wav")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "[out]", "-ar", "48000", "-ac", "2", out], check=True)
    return out

def render_part(args):
    k, a, b = args
    path = os.path.join(HERE, "parts", f"part{k:03d}.mp4")
    if os.path.exists(path + ".ok"): return path  # déjà fait (reprise après plantage)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for i in range(a, b): p.stdin.write(render(i / FPS).tobytes())
    p.stdin.close(); p.wait()
    open(path + ".ok", "w").close(); return path
def cover():
    t = 2.0
    f = finish_frame(A_arr(t, t, talk=False), t, label=False)
    SB(f, "LE PROBLÈME AVEC... #02", 64, 380, -1, 99, 9)
    put_title(f, "FORTNITE", 190, 540, -1, 99, 9)
    p = os.path.join(HERE, "couverture_ep02_splash.png"); f.convert("RGB").save(p); print(p)

def sheet(times, name):
    with Pool(min(19, len(times))) as pool: frames = pool.map(render, times)
    thumbs = [fr.resize((270, 480)) for fr in frames]
    cols = 8; rows = math.ceil(len(thumbs) / cols)
    sh = Image.new("RGB", (cols * 270, rows * 500), (255, 255, 255))
    for i, (im, x) in enumerate(zip(thumbs, times)):
        sh.paste(im, ((i % cols) * 270, (i // cols) * 500))
        ImageDraw.Draw(sh).text(((i % cols) * 270 + 4, (i // cols) * 500 + 484), f"{x:.2f}s", fill=(0, 0, 0))
    p = os.path.join(HERE, name); sh.save(p); print(p)
def main():
    build_all(); build_env()
    if "--build" in sys.argv: return
    if "--cover" in sys.argv: return cover()
    if "--frame" in sys.argv:
        x = float(sys.argv[sys.argv.index("--frame") + 1])
        p = os.path.join(HERE, "apercu_%.2f.png" % x); render(x).save(p); print(p); return
    if "--times" in sys.argv:
        return sheet([float(v) for v in sys.argv[sys.argv.index("--times") + 1].split(",")], sys.argv[sys.argv.index("--times") + 2])
    if "--sheet" in sys.argv:
        return sheet([round(0.5 + i * 2.0, 2) for i in range(int(DUR / 2.0))] + [DUR - 1 / FPS], "planche_ep02.png")
    if "--audio" in sys.argv: print(build_audio()); return
    os.makedirs(os.path.join(HERE, "parts"), exist_ok=True)
    n = int(DUR * FPS); wk = int(os.environ.get("EP_WORKERS", 7)); ch = 60  # petits morceaux d'1 s : reprise possible
    jobs = [(k, k * ch, min(n, (k + 1) * ch)) for k in range(math.ceil(n / ch))]
    print(f"{n} images, {len(jobs)} morceaux, {wk} processus", flush=True)
    with Pool(wk, maxtasksperchild=8) as pool:
        parts = []
        for i, pth in enumerate(pool.imap(render_part, jobs)):
            parts.append(pth); print(f"{i + 1}/{len(jobs)}", flush=True)
    lst = os.path.join(HERE, "parts", "list.txt")
    with open(lst, "w") as fh:
        for p in parts: fh.write(f"file '{p}'\n")
    audio = build_audio()
    final = os.path.join(HERE, "ep02_splash_tiktok.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio, "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final], check=True)
    print("OK", final)

if __name__ == "__main__":
    main()
