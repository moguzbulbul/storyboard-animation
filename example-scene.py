"""A six-second UI study. Run this file directly to print its sound cues.
Pass the file to scripts/motion.py to render the same events as video.
"""
import json
import math
from functools import lru_cache
from pathlib import Path
import os

# Six successive four-hour buckets per day, in minutes. All labels use this data.
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MINUTES = (
    (9, 24, 32, 18, 28, 12), (14, 28, 19, 37, 45, 31),
    (8, 12, 26, 15, 22, 9), (11, 26, 39, 24, 46, 30),
    (7, 14, 21, 31, 16, 14), (12, 32, 45, 54, 38, 26),
    (8, 20, 16, 19, 33, 15),
)
# Times when the cursor crosses the boundary of a day.
SCRUB = ((0.91, 1), (1.34, 2), (1.60, 3), (1.96, 4), (2.24, 5))
LEAVE, TAP = 2.91, 3.76


def cues():
    events = [dict(type="air", time=0.02, duration=0.73, gain_db=-4)]
    for t, i in SCRUB:
        events.append(dict(type="tick", time=t, pan=(i-3)*0.12,
                           pitch=.80+i*.08, gain_db=1.5))
    events.extend([dict(type="tap", time=TAP, pan=.25),
                   dict(type="settle", time=TAP+.135, pan=.25),
                   dict(type="air", time=TAP+.14, duration=.73, direction=-1)])
    return events


if __name__ == "__main__":
    print(json.dumps(cues(), indent=2))
    raise SystemExit

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from motion import camera, ease, exposure

# Work in points, rasterize at high density, then project the active UI plane.
S = 3
W, H = 800, 600
ROUTE = [[
    [0, 390, 300, 1.30, -19, -21, -8],
    [.97, 379, 305, 1.35, -9, -8, -4],
    [1.7, 381, 298, 1.34, -5, -3, -2],
    [2.82, 413, 301, 1.27, 1, 5, 2],
    [3.61, 582, 216, 2.74, 16, 16, 7],
    [3.98, 581, 210, 2.73, 9, 14, 5],
    [4.96, 400, 300, 1.06, 0, 0, 0],
    [6, 400, 300, 1.06, 0, 0, 0],
]]
MATTE = (235, 235, 237)
SUN = (609, 166)


@lru_cache(None)
def font(px, medium=False):
    custom = os.getenv("DOLLYTAP_FONT")
    if custom:
        return ImageFont.truetype(custom, px*S)
    mac = Path("/System/Library/Fonts/HelveticaNeue.ttc")
    if mac.exists():
        return ImageFont.truetype(str(mac), px*S, index=10 if medium else 0)
    for face in (("Arial Bold.ttf" if medium else "Arial.ttf"),
                 ("DejaVuSans-Bold.ttf" if medium else "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(face, px*S)
        except OSError:
            pass
    raise OSError("Point DOLLYTAP_FONT to a readable local TTF.")


def box(coords):
    return tuple(round(v*S) for v in coords)


@lru_cache(None)
def paper():
    # Cache the stationary shadow separately from the controls.
    mask = Image.new("L", (W*S, H*S))
    ImageDraw.Draw(mask).rounded_rectangle(box((148, 135, 652, 489)), 38*S, fill=48)
    soft = cv2.resize(np.asarray(mask), (W, H))
    soft = cv2.GaussianBlur(soft, (0, 0), 19)
    base = Image.new("RGB", mask.size, MATTE)
    base.paste((0, 0, 0), (0, 0, *mask.size), Image.fromarray(cv2.resize(soft, mask.size)))
    return base


def pointer(t):
    keys = [(.30, 228, 527), (SCRUB[0][0], 272, 449), (1.11, 277, 376)]
    keys += [(s, 208+(i-.5)*64, 364+9*math.cos(i)) for s, i in SCRUB[1:]]
    keys += [(2.60, 530, 349), (LEAVE, 554, 298), (TAP-.17, *SUN),
             (TAP+.24, *SUN), (4.70, 884, 276)]
    x, y = keys[0][1:]
    for (a, u, v), (b, p, q) in zip(keys, keys[1:]):
        k = ease(t, a, b) if b <= 1.11 or a >= 2.60 else max(0.,min(1.,(t-a)/(b-a)))
        x += (p-u)*k
        y += (q-v)*k
        if b-a > .45 and p != u:
            x -= math.sin(math.pi*k)*8
    return x, y


def surface(t, light):
    img = paper().copy()
    d = ImageDraw.Draw(img)
    ink, muted, base, quiet, chip = (
        ("#17181a", "#656568", "#ffffff", "#f0efef", "#f3f3f5") if light else
        ("#fafaf9", "#b8b8bb", "#19191b", "#373739", "#303033"))
    accent = "#fc5124" if light else "#ff6941"
    def pill(x, y, w, h, color):
        rect = box((x,y,x+w,y+h))
        if w == h:
            d.ellipse(rect, fill=color)
        else:
            radius = min(rect[2]-rect[0], rect[3]-rect[1])//2
            d.rounded_rectangle(rect, radius-1, fill=color)
    def label(x, y, value, size, fill, medium=False, anchor="lm"):
        d.text(box((x, y)), value, font=font(size, medium), fill=fill, anchor=anchor)

    d.rounded_rectangle(box((146, 120, 654, 480)), 36*S, fill=base)
    for i, h in enumerate((9, 18, 26, 15, 8)):
        pill(177+5*i, 166-h/2, 3, h, accent)
    label(211, 166, "Listening time", 20, ink, True)

    press = math.exp(-((t-TAP)/.065)**2)
    r = 18+1.5*(ease(t,TAP-.24,TAP-.12)-ease(t,TAP+.18,TAP+.32))-2.5*press
    x, y = SUN
    pill(x-r,y-r,r*2,r*2,chip)
    if light:
        pill(x-9,y-9,18,18,ink)
        pill(x-3,y-12,16,16,chip)
    else:
        d.ellipse(box((x-4.5,y-4.5,x+4.5,y+4.5)), outline=ink, width=5)
        for a in np.arange(8)*math.pi/4:
            u, v = math.cos(a), math.sin(a)
            d.line(box((x+7*u,y+7*v,x+10*u,y+10*v)),fill=ink,width=5)
    active = next((i for s, i in reversed(SCRUB) if s <= t < LEAVE), None)
    minutes = sum(MINUTES[active]) if active is not None else sum(map(sum, MINUTES))
    label(175, 230, f"{minutes//60}h {minutes%60:02d}m", 45, ink, True)
    caption = "This week" if active is None else DAYS[active]+", Jun "+str(8+active)
    label(178, 271, caption, 16, muted)
    for i, buckets in enumerate(MINUTES):
        cx = 208+64*i
        selected = active == i
        if selected:
            pill(cx-25,425,50,28,chip)
        label(cx,439,DAYS[i],14,ink if selected else muted,selected,"mm")
        # Fade the other groups but preserve the scale.
        begin = next((s for s,j in SCRUB if j==i), None)
        end = next((s for s,j in SCRUB if j==i+1), LEAVE)
        focus = (ease(t,begin-.053,begin+.025)-ease(t,end-.053,end+.025)) if begin else 0
        strength = 1-(ease(t,SCRUB[0][0]-.053,SCRUB[0][0]+.025)-ease(t,LEAVE-.053,LEAVE+.025))
        k = min(1, strength+focus)
        tint = tuple(round(int(quiet[a:a+2],16)*(1-k)+int(accent[a:a+2],16)*k) for a in (1,3,5))
        for n, amount in enumerate(buckets):
            h = amount*1.95
            pill(cx-23+8*n,408-h,5.5,h,tint)
    return np.asarray(img)


def frame(t, width, height):
    transition = (t-TAP-.13)/.76
    if 0 < transition < 1:
        rgb = exposure(surface(t,False),surface(t,True),transition)
    else:
        rgb = surface(t, transition>=1)
    if .30 < t < 4.7:
        img = Image.fromarray(rgb)
        draw = ImageDraw.Draw(img)
        px,py = pointer(t)
        size = ease(t,.30,.60)*(1-.105*math.exp(-((t-TAP)/.063)**2))
        path = [(0,0),(1,23),(7,17),(12,27),(17,24),(12,15),(21,14),(0,0)]
        xy = [box((px+x*size,py+y*size)) for x,y in path]
        draw.polygon(xy, fill="#141416")
        draw.line(xy, fill="white", width=max(1,round(S*1.65*size)),joint="curve")
        rgb = np.asarray(img)
    matrix = camera(t,ROUTE,width,height,canvas=(W,H),focal=1280)
    return cv2.warpPerspective(rgb, matrix @ np.diag([1/S,1/S,1]),
                               (width,height), flags=cv2.INTER_CUBIC, borderValue=MATTE)
