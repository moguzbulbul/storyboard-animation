#!/usr/bin/env python3
"""Attach synthesized UI sound effects and an optional soft instrumental to a silent MP4.

Usage: python3 soft_mix.py silent.mp4 cues.json soft.mp4 [--music bed.wav --offset 4]
JSON list of {"type":"tap","time":1.5} events. Time is the onset in seconds.
Types: tap, tick, settle, air. Optional pitch multiplier 0.5–2, gain_db relative
to each preset, pan -1..1. Tap style 0/1/2. Air supports duration (seconds),
direction -1 or 1, and high (boolean). Silence outside the clip is trimmed.
All processing uses 48 kHz stereo. The video stream is copied unchanged.
"""
import argparse
import json
from pathlib import Path
import subprocess as sp
import tempfile

import numpy as np
from scipy import signal as sig
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.io import wavfile

fs = 48000
levels = {'tap':-6, 'tick':-15, 'settle':-17, 'air':-26}

def times(t):return np.arange(round(fs*t))/fs


def filt(x,lo,hi):return sig.sosfilt(sig.butter(2,[lo,hi],btype='bandpass',fs=fs,output='sos'),x,axis=0)


def gain(db):return 10**(db/20.)


def unit(y):return y/(abs(y).max()+1e-10)


def wave(freq,t,d,phase=0,bend=0):return np.sin(np.pi*2*(freq*t+bend*(1-np.exp(-t*620)))+phase)*np.exp(-t/d)


def normal_noise(t,lo,hi):
 x=filt(rng.normal(0,1,len(t)),lo,hi)
 return x/x.std()


def place(t,y,level,pan):
 for i,sign in enumerate([-1,1]):
  n=round(fs*t+max(0,-sign*pan)*17)
  clip=b[max(0,n):min(n+len(y),N),i]
  clip+=gain(level)*np.sqrt(1+sign*pan)*y[max(0,-n):max(0,-n)+len(clip)]


def tap(t,level,pitch,pan,style=1):
 # A switch and its shell are two distinct impacts. A flexing cap shifts the first resonances down.
 for j in range(2):
  v=times(.23)
  p=pitch*rng.uniform(.984,1.019)*(1 if j==0 else 1.48)
  y=0
  bank=[[244,.016,.5],[428,.009,.84],[659,.006,.49],[1198,.009,.42],[1868,.0032,.28],[3367,.0028,.17]]
  if style==1:bank=[[185,.018,.59],[313,.012,.75],[596,.008,.52],[921,.009,.38],[1850,.005,.24],[2888,.0039,.25],[3956,.004,.13]]
  if style==2:bank=[[305,.016,.51],[558,.012,.88],[1093,.006,.37],[1520,.0044,.26],[2017,.0041,.17],[3508,.004,.24]]
  for f,d,w in bank:
   y+=w*wave(f*p,v,d*.81/p**.56,rng.uniform(-.6,.6),f*.00008)
  y+=normal_noise(v,1600,7370)*(.59+.054*j)*np.exp(-v/.0026)
  y+=normal_noise(v,240,780)*np.exp(-v/.008)*.113
  y+=normal_noise(v,3700,8400)*.23*np.exp(-((v-.0043)/.0017)**2)
  y+=.31*wave(3682*p,v,.005,0,.21)
  y*=1-np.exp(-v*4600)
  y=unit(np.tanh(y*.78))
  place(t+[0,[.062,.079,.049][style]][j],y,level-j*5.0,pan)
 transient.append((t,1))


def tack(t,pitch=1,level=-15,pan=0):
 v=times(.138)
 y=wave(913*pitch,v,.004,0,.11)+.5*wave(2088*pitch,v,.004,0,.17)+.62*wave(445*pitch,v,.0062)+.57*normal_noise(v,2470,7270)*np.exp(-v/.0021)
 y=unit(np.tanh(.76*y)*(1-np.exp(-v*4000)))
 place(t,y,level-2.3,pan)
 transient.append((t,.44))


def air(t,d,level,p,direction=1,high=False,airpan=0):
 v=times(d);u=v/d
 env=(np.sin(np.pi*u)**(1.76 if high else 2.25))*(1.3-.85*u)
 xs=np.zeros((len(u),2))
 for i in range(2):
  y=normal_noise(v,98,475)*.81+normal_noise(v,407,1280)*.51+normal_noise(v,1060,3570)*.09
  if high:y+=normal_noise(v,1900,5000)*.17
  f0=(235 if high else 117)*p
  y+=np.sin(2*np.pi*f0*(v+.19*d*(u-.5)**2*direction))*.24
  bal=.36*direction*(u*2-1)*(2*i-1)
  xs[:,i]=y*env*(1+bal)
 idx=round(t*fs)
 xs*=np.sqrt([1-airpan,1+airpan])
 b[idx:idx+len(v)]+=unit(xs)[:N-idx]*gain(level-(6.5 if d<.315 else 5.2))


def settle(t,level,pitch,pan):
 v=times(.33)
 y=wave(192*pitch,v,.035)+wave(364*pitch,v,.023)*.45+wave(885*pitch,v,.021)*.2
 y*=1-np.exp(-v/.004)
 place(t,unit(y),level,pan)


def low(x,hz,n=2):
 return sig.sosfiltfilt(sig.butter(n,hz,fs=fs,output='sos'),x,axis=0)


def high(x,hz,n=2):return x-low(x,hz,n)


def shelf(x,freq,db):
 return low(x,freq)+(x-low(x,freq))*gain(db)


def smoothstep(x):x=np.clip(x,0,1);return x*x*(3-2*x)


def curve(x,att,rel):
 y=sig.lfilter([1.-np.exp(-1/(fs*rel))],[1,-np.exp(-1/(fs*rel))],x)
 return sig.lfilter([1.-np.exp(-1/(fs*att))],[1,-np.exp(-1/(fs*att))],y[::-1])[::-1]


def duck(db,t,pre,post):
 return db*np.exp(-((a-t)/np.where(a<t,pre,post))**2)


def gestures():
 x=filt(b,66,11500)
 x=shelf(x,1870,-5.2)
 x=low(x,7550)
 # Attenuate releases and light ticks against the press.
 level=np.zeros(N)+1.05
 for t,w in transient:
  if w==1:level-=duck(2.25,t+.071,.018,.033)
  if w<1:level-=duck(1.2,t,.014,.025)
 x*=gain(level)[:,None]
 return .445*np.tanh(x/.445)


def separate(x):
 # Attenuate snare and kick transients, retain sustained synth stereo timing and phase.
 freq,t,st=sig.stft(x,fs=fs,nperseg=2048,noverlap=1792,axis=0)
 mag=np.sqrt((abs(st)**2).mean(axis=1))
 harm=median_filter(mag,size=(1,23))
 perc=median_filter(mag,size=(17,1))
 mask=(1.3*perc)**2/((harm+1.e-7)**2+(1.3*perc)**2)
 st*= (1-.78*mask)[:,None,:]
 return sig.istft(st,fs=fs,nperseg=2048,noverlap=1792,time_axis=-1,freq_axis=0)[1][:,:len(x)].T


def leveler(x,threshold,ratio):
 env=np.sqrt(np.maximum(1.e-10,uniform_filter1d((x**2).mean(axis=1),round(fs*.094))))
 over=np.maximum(20*np.log10(env)-threshold,0)
 return x*gain(-curve(over,.044,.109)*(1-1/ratio))[:,None]


def music(path, offset):
 raw=sp.check_output(['ffmpeg','-v','error','-ss',str(offset),'-i',str(path),'-t',str(T),'-vn','-ar',str(fs),'-ac','2','-f','f32le','pipe:1'])
 x=np.frombuffer(raw,dtype='<f4').reshape(-1,2).astype(float)[:N]
 if len(x)<N-fs*.025:
  raise ValueError('Music is shorter than the requested excerpt. Choose an earlier offset or a longer track.')
 x=np.pad(x,((0,N-len(x)),(0,0)))
 pad=round(.5*fs)
 x=separate(np.pad(x,((pad,pad),(0,0))))[pad:pad+N]
 bass=low(x,143);body=low(x,547)-bass;lead=x-body-bass
 bass=leveler(high(bass,51),-18,2.5)
 air=shelf(lead,1700,-5.1)
 out=bass*gain(-4.6)+body+leveler(air,-20.9,3.6)*gain(-1.7)
 out=low(out,8300)
 # Only gentle overlapping swells under consecutive gestures.
 attenuation=np.zeros(N)
 for t,w in transient:
  attenuation=np.maximum(attenuation,duck(2.4*w,t,.102,.245))
 env=smoothstep(a/min(.72,T*.25))*smoothstep((T-a)/min(1.76,T*.33))
 out*=gain(-attenuation)[:,None]*env[:,None]
 return out


def room():
 for j in range(2):
  v=times(.31)
  impulse=filt(rng.normal(size=len(v)),160,4300)*np.exp(-v/.047)*(1-np.exp(-v*195))
  impulse[:240]=0;impulse*=.128/np.linalg.norm(impulse)
  b[:,j]+=sig.fftconvolve(b[:,j],impulse)[:N]

def read_events(path, length):
    events = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(events,list):
        raise ValueError('cues.json must contain an array of events')
    for n,e in enumerate(events):
        kind = e.get('type')
        if kind not in levels or not 0 <= e.get('time',-1) < length:
            raise ValueError(f'Cue {n} has invalid type or falls outside the video')
        if not (0.5<=e.get('pitch',1)<=2 and -1<=e.get('pan',0)<=1 and -80<=e.get('gain_db',0)<=15):
            raise ValueError(f'Cue {n} has invalid pitch, pan, or gain_db')
        if type(e.get('style',1)) is not int or e.get('style',1) not in (0,1,2):
            raise ValueError(f'Cue {n} needs a tap style of 0, 1 or 2')
        if not .01<=e.get('duration',.28)<=max(5,length) or e.get('direction',1) not in (-1,1):
            raise ValueError(f'Cue {n} has invalid air duration or direction')
    return events


def synthesize(e):
    kind,t=e['type'],e['time']
    pitch,pan=e.get('pitch',1),e.get('pan',0)
    level=levels[kind]+e.get('gain_db',0)
    if kind=='tap':
        tap(t,level,pitch,pan,e.get('style',1))
    elif kind=='tick':
        tack(t,pitch,level,pan)
    elif kind=='settle':
        settle(t,level,pitch,pan)
    else:
        air(t,e.get('duration',.28),level,pitch,e.get('direction',1),e.get('high',False),pan)


def main():
    global a,b,rng,transient,T,N
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('silent',type=Path)
    p.add_argument('cues',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--music',type=Path,help='Optional local music file, at least the length of the video')
    p.add_argument('--offset',type=float,default=0)
    p.add_argument('--bed-db',type=float,default=-12.95)
    p.add_argument('--fx-db',type=float,default=2.35)
    args=p.parse_args()
    if args.output.exists() or args.output.suffix.lower()!='.mp4':
        p.error('Choose a new .mp4 path')
    if args.offset<0 or not np.isfinite([args.bed_db,args.fx_db,args.offset]).all():
        p.error('Use finite gains and a nonnegative offset')
    info=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,duration',
                                     '-of','json',str(args.silent)]))['streams']
    if len(info)!=1 or info[0]['codec_type']!='video':
        p.error('Input must be a silent video with one video stream. Existing audio would be lost.')
    T=float(info[0]['duration'])
    if T<.1:
        p.error('Clip must be at least 0.1 s')
    N=round(T*fs)
    events=read_events(args.cues,T)
    a=np.arange(N)/fs
    b=np.zeros((N,2))
    rng=np.random.default_rng(8603)
    transient=[]
    for e in events:
        synthesize(e)
    room()
    out=gestures()*gain(args.fx_db)
    if args.music:
        out+=music(args.music,args.offset)*gain(args.bed_db)
    out*=smoothstep((T-a)/.008)[:,None]
    peak=np.max(np.abs(out))
    if not np.isfinite(peak) or peak<1e-7:
        p.error('The mix has no usable signal. Check your cue times and audio input.')
    out*=min(1.,.85/peak)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        wav=Path(tmp)/'track.wav'
        wavfile.write(wav,fs,np.int16(out*32767))
        sp.run(['ffmpeg','-v','error','-n','-i',str(args.silent),'-i',str(wav),
                '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','320k',
                '-ar','48000','-movflags','+faststart',str(args.output)],check=True)
    print(f'{len(events)} cues · {T:.4f} s · {args.output}')


if __name__=='__main__':
    main()
