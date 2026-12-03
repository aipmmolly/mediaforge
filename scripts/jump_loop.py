#!/usr/bin/env python3
"""Render an original looping platform-hop background locally (Pillow + FFmpeg)."""
import math
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, FRAMES = 1080, 570, 30, 180

def frame_base():
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        d.line((0,y,W,y), fill=(18+y//32,27+y//19,55+y//13))
    for y in range(146,H,40):
        for x in range(65,W,40):
            d.ellipse((x,y,x+2,y+2), fill="#3b496a")
    font = ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc', 26)
    d.text((64,58),'跳台 · 示意动画',font=font,fill="#b9c6e5")
    d.line((64,112,1016,112),fill="#485d87")
    return im

def render(base, n):
    im=base.copy()
    d=ImageDraw.Draw(im)
    step, u=divmod(n,60)
    u/=60
    sites=[(220,405),(540,324),(860,385)]
    ax,ay=sites[step]
    bx,by=sites[(step+1)%3]
    v=(1-math.cos(math.pi*u))/2
    x=ax+(bx-ax)*v
    y=ay+(by-ay)*v-218*u*(1-u)*2-42
    for i,(px,py) in enumerate(sites):
        ink=('#59d9b3','#8c9cff','#ffae81')[i]
        d.rounded_rectangle((px-95,py,px+95,py+28),radius=13,fill=ink)
        d.rounded_rectangle((px-70,py+33,px+70,py+39),radius=3,fill="#485a8a")
    for i in range(3):
        r=5+i*3
        g=(i+1)*0.035
        z=max(0,u-g)
        zz=(1-math.cos(math.pi*z))/2
        xx=ax+(bx-ax)*zz
        yy=ay+(by-ay)*zz-436*z*(1-z)-42
        if u>g and u<0.92:
            d.ellipse((xx-r,yy-r,xx+r,yy+r),fill=("#5b628c","#6d779d","#8790ad")[i])
    d.rounded_rectangle((x-27,y-27,x+27,y+27),radius=17,fill="#f9df9f")
    for dx in (-9,9):
        d.ellipse((x+dx-3,y-7,x+dx+3,y),fill="#27304a")
    d.arc((x-7,y-2,x+7,y+10),0,180,fill="#27304a",width=2)
    for i in range(3):
        left=64+22*i
        d.ellipse((left,502,left+7,509),fill=('#f9df9f' if i==step else '#7383a9'))
    return im

if __name__=='__main__':
    out=Path(sys.argv[1])
    if out.exists(): raise SystemExit('不会覆盖已有背景')
    p=subprocess.Popen(['ffmpeg','-nostdin','-n','-v','error','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(FPS),'-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','16','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
    with p.stdin as pipe:
        base=frame_base()
        for i in range(FRAMES): pipe.write(render(base,i).tobytes())
    raise SystemExit(p.wait())
