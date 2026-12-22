# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "pillow"]
# ///
"""Draws the page's background: a floodlit pitch at dusk, no photo and no club. Takes about a minute.

uv run scripts/draw_stadium.py server/src/cotrainer/page/stadium.webp
A second argument draws a small preview instead.
"""
import sys
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

W, H = (2560, 1600) if len(sys.argv) < 3 else (1280, 800)
SS = 2
rng = np.random.default_rng(27)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hash2(i, j, s=0.0):
    v = np.sin(i * 127.1 + j * 311.7 + s * 74.7) * 43758.5453
    return v - np.floor(v)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]) ** 2.2


def render(w, h):
    xs = (np.arange(w) + .5 - w / 2) / w
    ys = (h * .5 - np.arange(h) - .5) / w
    u, v = np.meshgrid(xs, ys)
    f, pitch = .66, np.radians(-3.2)
    cam = np.array([-16., -13., 9.5])
    yaw = np.radians(11)
    dx, dy, dz = u, np.full_like(u, f), v
    dy, dz = dy * np.cos(pitch) - dz * np.sin(pitch), dy * np.sin(pitch) + dz * np.cos(pitch)
    dx, dy = dx * np.cos(yaw) + dy * np.sin(yaw), -dx * np.sin(yaw) + dy * np.cos(yaw)
    n = np.sqrt(dx**2 + dy**2 + dz**2)
    dx, dy, dz = dx / n, dy / n, dz / n

    # sky
    e = dz
    sky = (rgb('ff9a6b')[None, None] * (1 - smooth(.0, .16, e))[..., None]
           + rgb('b8509a')[None, None] * (smooth(.0, .16, e) * (1 - smooth(.12, .3, e)))[..., None]
           + rgb('2b2f8f')[None, None] * smooth(.12, .34, e)[..., None])
    img = sky * .75
    best = np.full_like(u, 1e9)

    def put(t, mask, col):
        m = mask & (t > 0) & (t < best)
        img[m] = col[m]
        best[m] = t[m]

    # ground
    t = -cam[2] / np.where(dz < -1e-6, dz, -1e-6)
    X, Y = cam[0] + t * dx, cam[1] + t * dy
    px = t / f / w  # metres per pixel
    stripe = np.sin(X / 5.25 * np.pi)
    stripe = np.tanh(stripe * 6)
    cross = np.tanh(np.sin((Y) / 5.67 * np.pi) * 6)
    g = .5 + .5 * (1.0 * stripe)
    noise = hash2(np.floor(X * 14), np.floor(Y * 9)) * .5 + hash2(np.floor(X * 45), np.floor(Y * 26), 2) * .5
    noise = (noise - .5) * np.clip(.035 / np.maximum(px, 1e-4), 0, 1)
    grass = rgb('0a4a36') * (1 - g)[..., None] + rgb('1f8a4a') * g[..., None]
    grass = grass * (1 + .75 * noise)[..., None]
    # light pools of the floodlights
    pool = .3 + 1.0 * np.exp(-((X - 8) / 42)**2 - ((Y - 40) / 26)**2)
    grass = grass * pool[..., None]
    outside = (np.abs(X) > 57) | (Y < -5) | (Y > 72)
    grass[outside] = (rgb('26304f') * .55)
    lw = .07 + px * .7

    def line(d):
        return np.clip((lw - np.abs(d)) / np.maximum(px * 1.2, 1e-3) + .5, 0, 1)

    def seg(a0, a1, a):
        return ((a >= a0 - .06) & (a <= a1 + .06)).astype(float)
    L = np.zeros_like(u)
    for yy in (0, 68):
        L = np.maximum(L, line(Y - yy) * seg(-52.5, 52.5, X))
    for xx in (-52.5, 0, 52.5):
        L = np.maximum(L, line(X - xx) * seg(0, 68, Y))
    r = np.hypot(X, Y - 34)
    L = np.maximum(L, line(r - 9.15))
    L = np.maximum(L, (r < .25).astype(float))
    for s in (-1, 1):
        Xs = X * s
        L = np.maximum(L, line(Xs - 36) * seg(13.85, 54.15, Y))
        L = np.maximum(L, line(Xs - 47) * seg(24.85, 43.15, Y))
        for a, b, d in ((36, 13.85, 0), (36, 54.15, 0), (47, 24.85, 0), (47, 43.15, 0)):
            L = np.maximum(L, line(Y - b) * seg(a, 52.5, Xs))
        rp = np.hypot(Xs - 41.5, Y - 34)
        L = np.maximum(L, line(rp - 9.15) * (Xs < 36))
        L = np.maximum(L, (rp < .25).astype(float))
    L *= .85 * np.clip(.12 / np.maximum(px, 1e-4), .25, 1)
    grass = grass * (1 - L[..., None]) + np.array([.92, .97, .93]) * L[..., None] * np.clip(pool, .5, 1.1)[..., None]
    put(t, dz < -1e-5, grass)

    # advertising boards: plain light panels, no brands
    def plane(axis, sign, dist, z0, slope, z1, tint, seed):
        """A stand rising away from the pitch behind |axis| = dist."""
        o, d = (cam[1], dy) if axis == 'y' else (cam[0] * sign, dx * sign)
        denom = dz - slope * d
        t = (z0 + slope * (o - dist) - cam[2]) / np.where(np.abs(denom) < 1e-6, 1e-6, denom)
        depth, z = o + t * d, cam[2] + t * dz
        along = (cam[0] + t * dx) if axis == 'y' else (cam[1] + t * dy)
        ok = (z >= z0) & (z <= z1) & (depth >= dist - .01)
        row, seat = np.floor((z - z0) / .42), np.floor(along / .52 + .5 * (np.floor((z - z0) / .42) % 2))
        fx, fz = along / .52 + .5 * (row % 2) - seat - .5, (z - z0) / .42 - row - .5
        jitter = hash2(seat, row, seed)
        head = np.exp(-((fx + (jitter - .5) * .4)**2 * 9 + (fz)**2 * 7))
        shade = hash2(seat, row, seed + 3)
        pal = np.stack([rgb(c) for c in ('e8e6ff', 'ff7a66', '4a59c9', '222a63', 'f0b48f', '1a1f4b', '8f86e0', '2e3680')])
        col = pal[(hash2(seat, row, seed + 7) * 8).astype(int) % 8]
        lum = (.05 + .75 * shade**4) * head
        aisle = np.abs((along / 11.5) % 1 - .5) > .465
        lum = np.where(aisle, .03, lum)
        fall = np.exp(-((z - z0) / (z1 - z0)) * 1.1) * .9 + .22
        c = col * lum[..., None] * fall[..., None] * tint + rgb('1c2258') * .16
        put(t, ok, c)
        return t

    for axis, sign, dist, span in (('y', 1, 77, 0), ('x', 1, 62, 0), ('x', -1, 62, 0)):
        plane(axis, sign, dist, 1.6, .56, 13.5, 1.15, 1 + sign)
        plane(axis, sign, dist + 19, 17.5, .72, 35, .95, 5 + sign)

    def wall(axis, sign, dist, z0, z1, colour):
        o, d = (cam[1], dy) if axis == 'y' else (cam[0] * sign, dx * sign)
        t = (dist - o) / np.where(np.abs(d) < 1e-6, 1e-6, d)
        z = cam[2] + t * dz
        along = (cam[0] + t * dx) if axis == 'y' else (cam[1] + t * dy)
        put(t, (z >= z0) & (z <= z1) & (t > 0), colour(along, z))

    def boards(a, z):
        k = np.floor(a / 9)
        c = np.stack([rgb('ff5a4f') , rgb('f4f1ff'), rgb('5b5bff')])[(k % 3).astype(int)]
        return (c * 0 + rgb('ff6a55')) * .8 * (.75 + .25 * np.cos((z - 1) * 3))[..., None]

    def boxes(a, z):
        win = (np.abs((a / 4.2) % 1 - .5) < .45) & (z > 14.4) & (z < 16.6)
        w_ = rgb('ffd9a8') * (.06 + .4 * hash2(np.floor(a / 4.2), 1)**2)[..., None]
        return np.where(win[..., None], w_, rgb('20265c') * .5)
    for axis, sign, dist in (('y', 1, 75.5), ('x', 1, 60), ('x', -1, 60)):
        wall(axis, sign, dist, 0, 1.0, boards)
    for axis, sign, dist in (('y', 1, 95), ('x', 1, 80), ('x', -1, 80)):
        wall(axis, sign, dist, 13.4, 17.6, boxes)

    # roof: underside with trusses, leading edge with the lights
    glow = np.zeros_like(u)
    for axis, sign, dist in (('y', 1, 86), ('x', 1, 71), ('x', -1, 71)):
        zr = 41
        t = (zr - cam[2]) / np.where(np.abs(dz) < 1e-6, 1e-6, dz)
        d_ = (cam[1] + t * dy) if axis == 'y' else (cam[0] + t * dx) * sign
        a_ = (cam[0] + t * dx) if axis == 'y' else (cam[1] + t * dy)
        truss = np.exp(-((((a_ / 8) % 1) - .5) / .06)**2) * .16 + np.exp(-((((d_ / 6) % 1) - .5) / .06)**2) * .08
        near = np.exp(-(d_ - dist) / 12)
        c = rgb('2a2f78') * (.18 + truss + .55 * near)[..., None]
        put(t, (dz > 0) & (d_ > dist) & (d_ < 400), c)

        def edge(a, z):
            on = ((((a / 1.5) % 1 - .5) * 1.5)**2 + (((z - 41.1) / 1.3 % 1 - .5) * 1.3)**2) < .27
            bank = (np.abs((a / 21) % 1 - .5) < .33)
            lit = on & bank & (z > 41.1) & (z < 43.7)
            return np.where(lit[..., None], np.array([11., 11., 11.5]), rgb('31378c') * .5)
        wall(axis, sign, dist, 41, 44.2, edge)
    return img, best


img, depth = render(W * SS, H * SS)
img = img.reshape(H, SS, W, SS, 3).mean((1, 3))
depth = depth.reshape(H, SS, W, SS).min((1, 3))
# haze by distance
k = (1 - np.exp(-np.clip(depth, 0, 200) / 330))[..., None] * (depth < 1e8)[..., None]
img = img * (1 - k) + (rgb('4a48d0') * .2) * k
bright = np.clip(img - 1.2, 0, None)


def blur(a, s):
    q = max(1, int(s // 6))
    small = a[: H // q * q, : W // q * q].reshape(H // q, q, W // q, q, 3).mean((1, 3))
    small = gaussian_filter(small, (s / q, s / q, 0))
    out = np.stack([np.asarray(Image.fromarray(small[..., c].astype('f4')).resize((W, H), Image.BICUBIC)) for c in range(3)], -1)
    return out


img = np.minimum(img, 3) + blur(bright, 6) * .5 + blur(bright, 34) * .55 + blur(bright, 150) * .32 * np.array([.5, .65, 1.4])
# beams falling from the lights: smear the light downwards
beam = blur(bright, 14)
acc = np.zeros_like(beam)
for i in range(1, 60):
    acc += np.roll(beam, (i * 11, int(-i * 2.2)), (0, 1)) * (1 - i / 60) ** 1.5
img += blur(acc, 9) * .0055 * np.array([.85, .9, 1.2])
# soft focus on the far stand, sharp in the middle of the pitch
soft = blur(img, 2.2)
m = smooth(70, 90, depth)[..., None]
img = img * (1 - m) + soft * m
yy, xx = np.mgrid[0:H, 0:W]
vig = 1 - .45 * smooth(.35, .95, np.hypot((xx / W - .5) * 1.1, (yy / H - .5)))
img *= vig[..., None]
img = 1 - np.exp(-img * 1.45)
img = np.clip(img, 0, 1) ** (1 / 2.2)
img = img * .8 + .2 * (img * img * (3 - 2 * img)) * 1.05
img += rng.normal(0, .006, (H, W, 1))
Image.fromarray((np.clip(img, 0, 1) * 255).astype('u1')).save(sys.argv[1], quality=82, method=6)
