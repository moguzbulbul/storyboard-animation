#!/usr/bin/env python3
"""Render a trusted local Python UI scene to silent H.264 using an explicit clock.

Example: python3 motion.py scene.py silent.mp4 --seconds 8 --width 1920 --fps 60
scene.py provides frame(t, width, height) -> uint8 RGB [height,width,3].
The module may import ease, camera, exposure from motion. Times are seconds.
"""
import argparse
from functools import lru_cache
import importlib.util
from pathlib import Path
import subprocess as sp
import sys
import tempfile

import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator


def ease(t, start, end):
    """Smooth acceleration and departure, clamped to both ends."""
    if end <= start:
        raise ValueError('end must follow start')
    x = min(1., max(0., (t - start) / (end - start)))
    return x*x*x*(10 + x*(-15 + 6*x))


@lru_cache(maxsize=16)
def _rail(rows):
    a = np.asarray(rows, dtype=float)
    if a.ndim != 2 or a.shape[1] != 7 or len(a) < 2 or not np.isfinite(a).all() or (a[:, 3] <= 0).any():
        raise ValueError('Each shot needs 2+ [seconds,x,y,zoom,pitch,yaw,roll] rows, zoom > 0')
    return PchipInterpolator(a[:, 0], a[:, 1:], axis=0, extrapolate=False)


def camera(t, shots, width, height, canvas=(1600, 1200), focal=2260):
    """Project an original UI plane to the output. Use 3×3 matrix with vector paths.
    shots is a list of contiguous groups of [seconds,x,y,zoom,pitch,yaw,roll].
    Angles are in degrees. A group boundary is a cut. Recenter the last shot
    while zooming out, weighted by screen-space scale as in the reference film.
    """
    if not shots or not all(g for g in shots):
        raise ValueError('Empty shot group')
    if any(abs(a[-1][0]-b[0][0])>1e-5 for a,b in zip(shots,shots[1:])):
        raise ValueError('End each shot where the next starts')
    i = next((i for i,g in enumerate(shots) if t < g[-1][0]-1e-8), len(shots)-1)
    g = shots[i]
    time = max(g[0][0], min(g[-1][0], t))
    pose = _rail(tuple(tuple(row) for row in g))(time)
    if i == len(shots)-1 and len(g) >= 3 and g[-1][1:] == g[-2][1:] and time < g[1][0] and g[0][3] > g[1][3]:
        a, b = (np.array(r[1:],dtype=float) for r in g[:2])
        k = ease(time,g[0][0],g[1][0])
        pose = a+(b-a)*k
        pose[:2] = a[:2]+(b[:2]-a[:2])*k*b[2]/pose[2]
    x, y, zoom, pitch, yaw, roll = pose
    a, b, r = np.radians([pitch,yaw,roll])
    c, s = np.cos, np.sin
    rx = [[1,0,0],[0,c(a),-s(a)],[0,s(a),c(a)]]
    ry = [[c(b),0,s(b)],[0,1,0],[-s(b),0,c(b)]]
    rz = [[c(r),-s(r),0],[s(r),c(r),0],[0,0,1]]
    rot = np.asarray(rz) @ ry @ rx
    plane = rot[:,:2] @ [[1,0,-x],[0,1,-y]]
    plane[2,2] += focal/zoom
    f = focal*min(width/canvas[0],height/canvas[1])
    m = np.array([[f,0,width/2],[0,f,height/2],[0,0,1]]) @ plane
    return m/m[2,2] if abs(m[2,2])>1e-8 else m


def exposure(dark_rgb, light_rgb, progress):
    """Sweep from upper right to lower left. Paint menus and cursor separately."""
    if progress <= 0:
        return dark_rgb
    if progress >= 1:
        return light_rgb
    h,w = dark_rgb.shape[:2]
    y,x = np.mgrid[0:1:90j,0:1:120j]
    f = np.clip(2.02*progress - ((1-x)*.68+y*.32),0,1)
    weight = cv2.resize(np.float32(f*f*(3-2*f)), (w,h))
    return cv2.blendLinear(dark_rgb,light_rgb,1-weight,weight)


def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('scene', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--seconds', type=float, required=True)
    p.add_argument('--width', type=int, default=1920)
    p.add_argument('--height', type=int, help='Defaults to a 4:3 canvas')
    p.add_argument('--fps', type=int, default=60)
    p.add_argument('--crf', type=int, default=14)
    a = p.parse_args()
    w,h = a.width, a.height if a.height is not None else a.width*3//4
    if min(w,h,a.fps)<=0 or w%2 or h%2 or not 0<=a.crf<=51 or not np.isfinite(a.seconds) or a.seconds*a.fps<1:
        p.error('Use even positive dimensions, valid CRF and at least one frame')
    if a.output.exists() or a.output.suffix.lower()!='.mp4':
        p.error('Choose a new .mp4 path')
    sys.modules['motion'] = sys.modules[__name__]
    sys.path.insert(0,str(a.scene.resolve().parent))
    spec = importlib.util.spec_from_file_location('ui_scene',a.scene.resolve())
    scene = importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=scene
    spec.loader.exec_module(scene)
    n = round(a.seconds*a.fps)
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        file = Path(tmp)/'render.mp4'
        cmd = ['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}',
               '-r',str(a.fps),'-i','pipe:0','-an','-vf',
               'scale=out_color_matrix=bt709:flags=lanczos+accurate_rnd,format=yuv420p',
               '-c:v','libx264','-preset','fast','-crf',str(a.crf),'-g',str(2*a.fps),
               '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',
               '-movflags','+faststart',str(file)]
        with sp.Popen(cmd,stdin=sp.PIPE) as proc:
            for i in range(n):
                rgb = scene.frame(i/a.fps,w,h)
                if rgb.shape!=(h,w,3) or rgb.dtype != np.uint8:
                    raise ValueError(f'frame {i} must be uint8 RGB {h} × {w} × 3')
                proc.stdin.write(memoryview(np.ascontiguousarray(rgb)))
        if proc.returncode:
            raise RuntimeError('Video encode failed')
        file.rename(a.output)
    print(f'{n} frames at {a.fps} fps, {n/a.fps:.6f} seconds → {a.output}')


if __name__=='__main__':
    main()
