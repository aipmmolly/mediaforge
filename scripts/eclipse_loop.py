#!/usr/bin/env python3
"""Original procedural eclipse plate; Pillow + FFmpeg, no external assets."""
import math, random, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageOps
W,H,FPS,N=540,960,24,288
rng=random.Random(341128)
base=Image.new('RGB',(W,H))
d=ImageDraw.Draw(base)
for y in range(H): d.line((0,y,W,y),fill=(5+int(7*math.sin(math.pi*y/H)),5,10))
for _ in range(330):
    x,y=rng.randrange(W),rng.randrange(H); k=rng.randrange(14,83)
    d.point((x,y),fill=(k,k,k+10))
S=670
surf=Image.new('L',(S,S),128)
for size,weight in [(8,.22),(24,.24),(76,.24),(210,.20),(480,.10)]:
    noise=Image.frombytes('L',(size,size),rng.randbytes(size*size))
    surf=Image.blend(surf,noise.resize((S,S),Image.Resampling.BICUBIC),weight)
surf=ImageOps.autocontrast(surf,cutoff=1)
surf=ImageOps.colorize(surf,'#370907','#ffd281',mid='#a3320e')
mask=Image.new('L',(S,S))
ImageDraw.Draw(mask).ellipse((1,1,S-2,S-2),fill=255)
mask=mask.filter(ImageFilter.GaussianBlur(1))
glow=Image.new('L',(W,H))
ImageDraw.Draw(glow).ellipse((-66,138,606,810),fill=155)
glow=glow.filter(ImageFilter.GaussianBlur(36))
base=Image.composite(Image.new('RGB',(W,H),'#7e230c'),base,glow)
moon=Image.new('L',(S,S)); ImageDraw.Draw(moon).ellipse((1,1,S-2,S-2),fill=255)
moon=moon.filter(ImageFilter.GaussianBlur(.7))
out=Path(sys.argv[1])
if out.exists(): raise SystemExit('output exists')
p=subprocess.Popen(['ffmpeg','-nostdin','-n','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-vf','scale=1080:1920:flags=bicubic','-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
with p.stdin as pipe:
    for i in range(N):
        t=2*math.pi*i/N
        f=base.copy()
        f.paste(surf,(-65,140),mask)
        x=round(-66+640*math.cos(t+0.48)); y=round(42+235*math.sin(t+0.48))
        f.paste((3,4,9),(x,y,x+S,y+S),moon)
        pipe.write(f.tobytes())
raise SystemExit(p.wait())
