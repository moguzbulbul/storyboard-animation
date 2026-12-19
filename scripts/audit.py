#!/usr/bin/env python3
"""Check a local UI reel and make a timestamped proof from decoded frames.

Example: python3 audit.py soft.mp4 proof.jpg --times 0 1.6 2.4 3.5
Times in seconds select the nearest video frames. Also checks silent masters.
An A/V drift over one frame, clipping, or exceeding --max-mb returns status 1.
Requires ffmpeg, ffprobe, numpy and OpenCV. Never overwrites the source or proof.
"""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess as sp
import sys

import cv2
import numpy as np


def probe(source):
    result = json.loads(sp.check_output([
        'ffprobe', '-v', 'error', '-show_entries',
        'stream=codec_name,codec_type,width,height,avg_frame_rate,pix_fmt,nb_frames,'
        'sample_rate,channels,duration,start_time,color_space:format=duration',
        '-of', 'json', source]))
    video = next((s for s in result['streams'] if s['codec_type'] == 'video'), None)
    if not video:
        raise ValueError('No video stream')
    audio = next((s for s in result['streams'] if s['codec_type'] == 'audio'), None)
    duration = float(video.get('duration') or result['format']['duration'])
    # Actual timestamps also handle nonuniform capture intervals and B-frame reordering.
    records = json.loads(sp.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'frame=best_effort_timestamp_time', '-of', 'json', source]))['frames']
    if not records or not math.isfinite(duration) or duration <= 0:
        raise ValueError('No decodable frames or invalid duration')
    pts = np.array([float(p['best_effort_timestamp_time']) for p in records])
    return video, audio, duration, pts - pts[0]


def loudness(source):
    log = sp.run(['ffmpeg', '-nostdin', '-nostats', '-hide_banner', '-xerror',
                  '-i', source, '-map', '0:a:0', '-af', 'ebur128=peak=true',
                  '-f', 'null', '-'], stderr=sp.PIPE, text=True)
    if log.returncode:
        raise ValueError(log.stderr[-400:])
    summary = log.stderr.rsplit('Summary:', 1)[-1]
    value = re.search(r'I:\s+([\d.\-+inf]+) LUFS', summary)
    peak = re.search(r'Peak:\s+([\d.\-+inf]+) dBFS', summary)
    if not value or not peak:
        raise ValueError('Could not read ebur128 summary. Check FFmpeg filter support.')
    return float(value[1]), float(peak[1])


def make_sheet(source, output, video, pts, indices, columns):
    w, h = int(video['width']), int(video['height'])
    scale = min(420/w, 440/h, 1)
    w, h = max(2, round(w*scale)), max(2, round(h*scale))
    selection = '+'.join(f'eq(n\\,{i})' for i in indices)
    raw = sp.check_output([
        'ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-noautorotate', '-i', source,
        '-map', '0:v:0', '-vf', f'select={selection},scale={w}:{h}:flags=lanczos',
        '-fps_mode', 'passthrough', '-pix_fmt', 'bgr24', '-f', 'rawvideo', 'pipe:1'])
    if len(raw) != len(indices)*w*h*3:
        raise ValueError('Decoded frame count differs from request')
    frames = np.frombuffer(raw, np.uint8).reshape(len(indices), h, w, 3)
    rows = math.ceil(len(indices)/columns)
    gutter, thumb = 6, max(w, 176)
    sheet = np.full((rows*(h+32)+gutter, columns*(thumb+gutter)+gutter, 3), 28, np.uint8)
    for j, i in enumerate(indices):
        x = gutter+(j % columns)*(thumb+gutter)+(thumb-w)//2
        y = gutter+(j // columns)*(h+32)
        sheet[y:y+h, x:x+w] = frames[j]
        cv2.putText(sheet, f'{pts[i]:.3f}s   #{i}', (x-(thumb-w)//2+4, y+h+18),
                    cv2.FONT_HERSHEY_SIMPLEX, .44, (212, 212, 212), 1, cv2.LINE_AA)
    params = [] if output.suffix.lower() == '.png' else [cv2.IMWRITE_JPEG_QUALITY, 94]
    ok, buf = cv2.imencode(output.suffix.lower(), sheet, params)
    if not ok:
        raise ValueError('Failed to encode proof')
    with output.open('xb') as f:
        f.write(buf)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('video', type=Path)
    p.add_argument('proof', type=Path)
    p.add_argument('--times', nargs='+', type=float, help='Seconds, up to 48 distinct frames')
    p.add_argument('--columns', type=int, choices=range(1, 7), default=3)
    p.add_argument('--max-mb', type=float, help='Optional decimal MB limit')
    p.add_argument('--skip-loudness', action='store_true', help='Skip EBU R128 audio analysis')
    a = p.parse_args()
    if not a.video.is_file():
        p.error('Choose an existing local movie')
    if a.proof.exists() or a.proof.suffix.lower() not in ('.jpg', '.jpeg', '.png'):
        p.error('Choose a new JPEG or PNG proof path')
    if a.max_mb is not None and (not math.isfinite(a.max_mb) or a.max_mb <= 0):
        p.error('Use a positive size limit')
    source = str(a.video.resolve())
    v, audio, duration, pts = probe(source)
    events = a.times if a.times is not None else np.linspace(0, pts[-1], 12)
    if any(not 0 <= t <= duration for t in events):
        p.error(f'Use timestamps between 0 and {duration:.6f} seconds')
    indices = sorted({int(np.argmin(np.abs(pts-t))) for t in events})
    if len(indices) > 48:
        p.error('At most 48 proof frames per run')
    n = len(pts)
    dt = duration/n
    mb = a.video.stat().st_size/1e6
    errors = []
    print(f"{v['codec_name']} {v['width']}x{v['height']} {v.get('pix_fmt')} "
          f"{v.get('color_space','untagged')} | {n} decoded frames | {1/dt:.3f} fps avg | "
          f"{duration:.6f}s | {mb:.3f} MB")
    if a.max_mb and mb > a.max_mb:
        errors.append(f'File exceeds {a.max_mb} MB')
    if v.get('nb_frames') and n != int(v['nb_frames']):
        errors.append('Frame count disagrees with stream metadata')
    if n > 1 and np.max(abs(np.diff(pts)-dt)) > max(.0011, dt*.1):
        print('Check cadence: timestamps are uneven')
    if audio:
        desc = f"{audio['codec_name']} {audio['sample_rate']} Hz {audio['channels']}ch"
        if 'duration' in audio:
            offset = float(audio.get('start_time', 0))-float(v.get('start_time', 0))
            end_delta = offset+float(audio['duration'])-duration
            print(f'{desc} | A/V start {1000*offset:+.2f} ms | end {1000*end_delta:+.2f} ms')
            if max(abs(offset), abs(end_delta)) > dt+.000001:
                errors.append('Audio and video differ by more than one frame')
        else:
            print(f'{desc} | stream timing unavailable, verify alignment separately')
        if not a.skip_loudness:
            value, peak = loudness(source)
            print(f'Integrated {value:.1f} LUFS | true peak {peak:.1f} dBTP')
            if peak >= 0:
                errors.append('True peak reaches or exceeds 0 dBTP')
            if not math.isfinite(peak):
                errors.append('Audio stream is silent')
    else:
        print('No audio stream')
    make_sheet(source, a.proof, v, pts, indices, min(a.columns, len(indices)))
    print(f'{len(indices)} proof frames → {a.proof}')
    for message in errors:
        print('Review:', message, file=sys.stderr)
    return int(bool(errors))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, sp.CalledProcessError) as exc:
        sys.exit(f'Audit failed: {exc}')
