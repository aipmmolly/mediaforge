#!/usr/bin/env python3
"""Original, deterministic motion plates and instrumental loops; no network."""
import math as m, random, subprocess, tempfile, wave
from array import array
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
ROOT=Path(__file__).resolve().parents[1]
STYLES={
 'cosmic':((6,10,30),(37,91,181),98,[45,41,48,43]),
 'nature':((4,25,37),(30,145,136),92,[45,48,43,41]),
 'tech':((4,11,30),(20,113,186),120,[45,45,41,43]),
 'cinematic':((23,10,20),(189,87,29),108,[45,41,48,43]),
 'abstract':((19,6,37),(123,42,155),112,[46,41,48,43]),
}
W,H,F,N=360,640,24,288
TAU=m.tau

def plate(style,dst):
    dark,bright,_,_=STYLES[style]
    rng=random.Random(style)
    stars=[(rng.random()*W,rng.random()*H,rng.random(),rng.random()*TAU) for _ in range(135)]
    base=Image.new('RGB',(W,H))
    draw=ImageDraw.Draw(base)
    for y in range(H):
        s=.18+.20*m.sin(m.pi*y/H)**2
        draw.line((0,y,W,y),fill=tuple(round(a+s*b) for a,b in zip(dark,bright)))
    with tempfile.TemporaryDirectory(dir=dst.parent) as td:
        tmp=Path(td)/'asset.mp4'
        p=subprocess.Popen(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(F),'-i','-','-an','-vf','scale=1080:1920:flags=bicubic','-c:v','libx264','-preset','veryfast','-threads','2','-crf','19','-pix_fmt','yuv420p',str(tmp)],stdin=subprocess.PIPE)
        with p.stdin as pipe:
            for i in range(N):
                t=TAU*i/N
                im=base.copy()
                fog=Image.new('RGB',(W,H)); d=ImageDraw.Draw(fog)
                for j in range(3):
                    xx=W*(.5+.43*m.cos(t+j*2.1)); yy=H*(.5+.4*m.sin(t+j*2.8))
                    d.ellipse((xx-85,yy-110,xx+85,yy+110),fill=tuple(int(c*(.33+.11*j)) for c in bright))
                from PIL import ImageChops
                im=ImageChops.add(im,fog.filter(ImageFilter.GaussianBlur(52)))
                d=ImageDraw.Draw(im)
                for j in range(20 if style!='tech' else 13):
                    color=tuple(min(255,int(a+b*(.18+j*.028))) for a,b in zip(dark,bright))
                    if style in ('nature','abstract','cinematic'):
                        pts=[(x, H*(.35 if style=='nature' else .56)+(j-10)*14+35*m.sin(x*.019+t*(1+j%2)+j*.21)+15*m.sin(x*.032-t+j*.29)) for x in range(-12,W+14,6)]
                        d.line(pts,fill=color,width=1+j%3)
                    else:
                        rx=44+j*13
                        xx=W/2+74*m.cos(t+j*.10); yy=H*.53+79*m.sin(t+j*.11)
                        d.arc((xx-rx,yy-rx*.72,xx+rx,yy+rx*.72),int((t/TAU*720+j*25)%360),int((t/TAU*720+j*25)%360)+100,fill=color,width=1+j%2)
                for x,y,k,phase in stars:
                    dx=(x+22*m.sin(t+phase))%W; dy=(y+35*m.cos(t+phase))%H
                    r=1 if k>.89 else 0
                    f=.18+k*.7*(.55+.45*m.sin(t+phase)**2)
                    d.ellipse((dx-r,dy-r,dx+r,dy+r),fill=tuple(min(255,int(a+f*b)) for a,b in zip(dark,bright)))
                pipe.write(im.tobytes())
        if p.wait(): raise RuntimeError(style)
        tmp.rename(dst)

def score(style,dst):
    _,_,bpm,roots=STYLES[style]; r=24000; beat=60/bpm
    n=round(beat*32*r); mono=[0.0]*n
    def note(start,dur,midi,amp,kind):
        f=440*2**((midi-69)/12); start=round(start*r)
        for i in range(round(dur*r)):
            s=i/r; phase=TAU*f*s
            env=min(1,s/(.12 if kind=='pad' else .012))*min(1,(dur-s)/(.26 if kind=='pad' else .09))
            if kind=='pad':
                v=(m.sin(phase)+.30*m.sin(2.003*phase)+.13*m.sin(3.01*phase))*.75
            else:
                v=(m.sin(phase)+.24*m.sin(2*phase))*m.exp(-s*(2.5 if kind=='bass' else 5))
            mono[(start+i)%n]+=amp*env*v
    for bar in range(8):
        root=roots[bar%4]; third=3 if root%12 in (9,10) else 4
        onset=bar*4*beat
        for k in (0,third,7):
            note(onset,4.25*beat,root+12+k,.044,'pad')
        for b in range(4):
            note(onset+b*beat,beat*.86,root-12+(7 if b==3 else 0),.105,'bass')
        seq=(12,19,12+third,24,19,12+third,24,19) if style!='cinematic' else (12,19,24,19,12+third,19,24,31)
        for j,k in enumerate(seq):
            note(onset+j*beat/2,beat*.67,root+k,.063 if j%2==0 else .048,'pluck')
    pcm=array('h')
    for i,v in enumerate(mono):
        delayed=mono[(i-round(.125*r))%n]*.16
        pcm.extend((round(32767*(v+delayed)),round(32767*(v+mono[(i-round(.1875*r))%n]*.17))))
    with wave.open(str(dst),'wb') as w:
        w.setparams((2,2,r,n,'NONE','not compressed')); w.writeframes(pcm.tobytes())

if __name__=='__main__':
    for style in STYLES:
        for kind,fn,ext in [('backgrounds',plate,'mp4'),('audio',score,'wav')]:
            d=ROOT/'assets'/kind;d.mkdir(parents=True,exist_ok=True)
            p=d/f'{style}-motion-v1.{ext}'
            if not p.exists(): fn(style,p)
