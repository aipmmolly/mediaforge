#!/usr/bin/env python3
"""Render MediaForge V1.0 local 9:16 videos from screenshots or a JSON job manifest."""
import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Approved v4 render pipeline: V1.0 adds an input shortcut, not a new design.
STANDARD = "MediaForge V1.0"
APPROVED_RENDERER_SHA256 = "8bd292888b71728a7a8c60bfa485b855b88610cacac2e4ac4faead42d20db7d4"
V1_SCREENSHOT_ENTRY_SHA256 = "3efe3d8a6784b5c04ea8f324dc627fdf63db6f586a3d4dc8c141ff12047ef86e"
MAX_BATCH = 5
WIDTH, HEIGHT, FPS = 1080, 1920, 24
PROFILES = {"cinematic": 1000, "cinematic-tall": 1140}
STYLES = ("cosmic", "nature", "tech", "cinematic", "abstract")
IMAGES = {".png": "png_pipe", ".jpg": "jpeg_pipe", ".jpeg": "jpeg_pipe"}
MOVIES = {".mp4": "mov", ".mov": "mov", ".m4v": "mov", ".mkv": "matroska", ".webm": "matroska"}
AUDIO = {".mp3": "mp3", ".wav": "wav", ".m4a": "mov", ".aac": "aac", ".flac": "flac"}
TOOLS = {}


def invoke(name, args, timeout=120):
    r = subprocess.run([TOOLS[name], *map(str, args)], capture_output=True, timeout=timeout, check=False)
    if r.returncode:
        raise ValueError(f"{name} exit {r.returncode}: {r.stderr.decode(errors='replace').strip()[-1500:]}")
    return r.stdout


def probe(p, fmt=None):
    return json.loads(invoke("ffprobe", ["-v", "error", "-protocol_whitelist", "file", *(["-f", fmt] if fmt else []), "-show_streams", "-show_format", "-of", "json", p], 30))


def source(value, types):
    if not isinstance(value, str) or not value:
        raise ValueError("素材路径必须为非空字符串")
    p = (ROOT / value).resolve(strict=True)
    if not p.is_relative_to(ROOT) or not p.is_file() or p.suffix.lower() not in types:
        raise ValueError(f"仅接受工作区内常规素材文件：{value}")
    return p, types[p.suffix.lower()]


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def uniform_json(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def screenshot_job(value):
    shot, _ = source(value, IMAGES)
    key = digest(shot)
    # Stable fallback when only an image is provided. The manifest supports a
    # deliberate theme choice; the same style always selects its paired score.
    return {"id": f"v1-{key[:60]}", "screenshot": str(shot.relative_to(ROOT)),
            "style": STYLES[int(key, 16) % len(STYLES)]}


def matches_signature(previous, current):
    # Only the specific approved v4 renderer is equivalent to this V1.0
    # wrapper. Revisit this exception before changing rendering or QA.
    return previous in (current, {**current, "script_sha256": APPROVED_RENDERER_SHA256},
                        {**current, "script_sha256": V1_SCREENSHOT_ENTRY_SHA256})


def render(job, out):
    if not isinstance(job, dict) or set(job) - {"id", "screenshot", "background", "audio", "duration", "template", "style", "reading_chars", "reading_cps"}:
        raise ValueError("任务不是对象或含未知字段")
    tag = job.get("id", "")
    if not isinstance(tag, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", tag):
        raise ValueError("id 必须是 1–64 位 ASCII 字母、数字、下划线或连字符")
    template = job.get("template", "cinematic")
    if not isinstance(template, str) or template not in PROFILES:
        raise ValueError("未知模板")
    shot,sf=source(job.get("screenshot"),IMAGES)
    if shot.is_relative_to(ROOT/"raw/post-screenshot") and shot.name!="compliance_screenshot.png":
        raise ValueError("原生截图素材只允许使用审核处理版")
    style=job.get("style","cinematic")
    if style not in STYLES: raise ValueError("未知背景风格")
    bg,bf=source(job.get("background",f"assets/backgrounds/{style}-motion-v1.mp4"),MOVIES)
    audio,af=source(job.get("audio",f"assets/audio/{style}-motion-v1.wav"),AUDIO)
    pv=next((v for v in probe(shot,sf)["streams"] if v["codec_type"]=="video"),None)
    if not pv: raise ValueError("无截图尺寸")
    sw,sh=pv["width"],pv["height"]
    w=950
    full_h=2*round(sh*w/sw/2)
    h=min(full_h,PROFILES[template])
    travel=full_h-h
    if h<2 or full_h>12000: raise ValueError("截图尺寸不适合，需分段")
    chars=job.get("reading_chars")
    chars_estimated=chars is None
    if chars is None: chars=max(24,round(full_h/10))
    cps=job.get("reading_cps",5)
    if type(chars) is not int or not 0<=chars<=5000 or type(cps) not in (int,float) or not 2<=cps<=10:
        raise ValueError("reading_chars 需为非负整数；reading_cps 必须在 2–10")
    hold=1.0
    legacy=max(6,math.ceil(chars/cps+3),math.ceil(3.5+1.5*travel/42))
    minimum=max(6,2*hold+(legacy-3.5)/1.5) if travel else legacy
    requested=job.get("duration",minimum)
    if type(requested) not in (int,float) or not math.isfinite(requested) or not 1<=requested<=120:
        raise ValueError("duration 必须为 1–120 秒")
    frames=math.ceil(max(minimum,requested)*FPS)
    seconds=frames/FPS
    if seconds>120: raise ValueError("按阅读预算超过 120 秒，需另行分段，不加速或缩字")
    files = {"screenshot": shot, "background": bg, **({"audio": audio} if audio else {})}
    hashes = {k: digest(v) for k, v in files.items()}
    signature = {"script_sha256": digest(Path(__file__)), "tools": {k: invoke(k, ["-version"], 10).decode().splitlines()[0] for k in TOOLS}, "template": template, "style":style, "reading_chars":chars, "reading_cps":cps, "chars_estimated":chars_estimated, "frames": frames, "inputs_sha256": hashes}
    folder = out / tag
    if folder.exists():
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError(f"输出冲突：{folder}")
        q = folder / "qa.json"
        try:
            cached = json.loads(q.read_text())
            if cached.get("status") == "pass" and matches_signature(cached.get("signature"), signature) and (folder / "preview.png").is_file() and digest(folder / "video.mp4") == cached.get("video_sha256"):
                return {"id": tag, "status": "reused", "directory": str(folder.relative_to(ROOT))}
        except (OSError, ValueError):
            pass
        raise ValueError(f"输出冲突（不会覆盖）；检查已有目录或改用新 id：{folder}")
    pv = next((s for s in probe(shot, sf)["streams"] if s["codec_type"] == "video"), None)
    if not pv or not pv.get("width") or not pv.get("height"):
        raise ValueError("截图无有效图像")
    bv = next((s for s in probe(bg, bf)["streams"] if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if not bv:
        raise ValueError("背景无有效视频流")
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    x,y=(WIDTH-w)//2,(HEIGHT-h)//2-46
    u=f"clip((t-{hold})/{seconds-2*hold},0,1)"
    offset=f"-{travel}*({u})*({u})*(3-2*({u}))" if travel else "0"
    fade=min(1.2,seconds/4)
    graph=(
        f"[1:{bv['index']}]fps={FPS},scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:force_divisible_by=2,"
        f"crop={WIDTH}:{HEIGHT},setsar=1,eq=brightness=-0.025:saturation=0.85[bg];"
        "[bg][3:v:0]overlay=0:0:format=auto[panel];"
        f"[0:v:0]scale={w}:{full_h}:flags=lanczos,setsar=1[shot];"
        f"color=c=white:s={w}x{h}:r={FPS}[viewport];[viewport][shot]overlay=x=0:y='{offset}':eval=frame[visible];"
        "[visible]format=rgb24[card];[4:v:0]format=gray[mask];[card][mask]alphamerge[rounded];"
        f"[panel][rounded]overlay={x}:{y}:format=auto,format=yuv420p[v];"
        f"[2:a:0]aresample=48000,aformat=channel_layouts=stereo,highpass=f=35,"
        f"volume=0.95,alimiter=limit=0.22:level=false,afade=t=in:d={fade},"
        f"afade=t=out:st={seconds-fade}:d={fade}[a]"
    )
    ff = ["-nostdin", "-hide_banner", "-v", "error", "-xerror"]
    with tempfile.TemporaryDirectory(prefix=f".stage-{tag}-", dir=out) as tmp:
        stage=Path(tmp)
        video=stage/"video.mp4"
        decor=Image.new("RGBA",(WIDTH,HEIGHT))
        draw=ImageDraw.Draw(decor)
        box=(x-28,y-80,x+w+28,y+h+80)
        draw.rounded_rectangle(box,radius=42,fill=(9,13,17,191),outline=(203,165,104,126),width=2)
        draw.rounded_rectangle((box[0]+6,box[1]+6,box[2]-6,box[3]-6),radius=36,outline=(203,165,104,72),width=1)
        shadow=Image.new("L",(WIDTH,HEIGHT))
        ImageDraw.Draw(shadow).rounded_rectangle((x-3,y+3,x+w+3,y+h+13),radius=31,fill=115)
        shaded=Image.new("RGBA",(WIDTH,HEIGHT))
        shaded.putalpha(shadow.filter(ImageFilter.GaussianBlur(9)))
        decor=Image.alpha_composite(decor,shaded)
        draw=ImageDraw.Draw(decor)
        mask=Image.new("L",(w*3,h*3))
        ImageDraw.Draw(mask).rounded_rectangle((0,0,w*3-1,h*3-1),radius=78,fill=255)
        mask.resize((w,h),Image.Resampling.LANCZOS).save(stage/"mask.png")
        font="/System/Library/Fonts/Supplemental/Georgia.ttf"
        caption=ImageFont.truetype(font,17)
        note=ImageFont.truetype(font,15)
        quote=ImageFont.truetype(font,58)
        sign=ImageFont.truetype("/System/Library/Fonts/STHeiti Medium.ttc",32)
        gold=(222,184,124,255)
        draw.text((x+3,y-47),"“",font=quote,fill=gold,anchor="lm")
        draw.text((x+49,y-43),"V I E W P O I N T",font=caption,fill=gold,anchor="lm")
        draw.line((x+49,y-27,x+181,y-27),fill=(204,157,103,170),width=1)
        draw.text((x+7,y+h+43),"S E L E C T E D   N O T E",font=note,fill=(205,177,137,233),anchor="lm")
        draw.text((x+w-7,y+h+47),"”",font=quote,fill=gold,anchor="rm")
        draw.text((70,1744),"-AI酋长Andy",font=sign,fill=(255,242,224,255),stroke_width=1,stroke_fill=(22,14,18,255))
        decor.save(stage/"decor.png")
        audio_input = ["-stream_loop", "-1", "-protocol_whitelist", "file", "-f", af, "-i", audio]
        invoke("ffmpeg", [*ff, "-n", "-loop", "1", "-framerate", FPS, "-protocol_whitelist", "file", "-f", "image2", "-c:v", {"png_pipe":"png", "jpeg_pipe":"mjpeg"}[sf], "-pattern_type", "none", "-i", shot,
            "-stream_loop", "-1", "-protocol_whitelist", "file", "-f", bf, "-i", bg, *audio_input, "-loop", "1", "-framerate", FPS, "-i", stage/"decor.png", "-loop", "1", "-framerate", FPS, "-i", stage/"mask.png",
            "-filter_complex_threads", "2", "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
            "-map_metadata", "-1", "-map_chapters", "-1", "-t", f"{seconds:.6f}", "-frames:v", frames,
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-threads", "4", "-pix_fmt", "yuv420p", "-color_range", "tv", "-aspect", "9:16",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", video], timeout=360)
        info = probe(video, "mov")
        streams = info["streams"]
        v, a = [next((s for s in streams if s["codec_type"] == kind), {}) for kind in ("video", "audio")]
        dur = float(info["format"]["duration"])
        with video.open("rb") as f:
            prefix = f.read(1024 * 1024)
        checks = {"1080x1920": (v.get("width"), v.get("height")) == (WIDTH, HEIGHT),
                  "24fps_and_frame_count": v.get("avg_frame_rate") == f"{FPS}/1" and v.get("nb_frames") == str(frames),
                  "h264_yuv420p_sar1": (v.get("codec_name"), v.get("pix_fmt"), v.get("sample_aspect_ratio")) == ("h264", "yuv420p", "1:1"),
                  "aac_48k_stereo": (a.get("codec_name"), a.get("sample_rate"), a.get("channels")) == ("aac", "48000", 2),
                  "duration": abs(dur-seconds) <= 0.05 and abs(float(a.get("duration",0))-seconds) <= 0.08,
                  "faststart": 0 <= prefix.find(b"moov") < prefix.find(b"mdat")}
        invoke("ffmpeg", [*ff, "-i", video, "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], 180)
        checks["full_decode"] = True
        hashes_motion = {invoke("ffmpeg", [*ff, "-ss", f"{seconds*k:.6f}", "-i", video, "-frames:v", 1,
            "-vf", f"crop={WIDTH}:200:0:{max(0,y-220)},scale=120:120", "-an", "-f", "hash", "-"]).strip() for k in (0.15, 0.50, 0.85)}
        if not all(checks.values()):
            raise ValueError(f"质量检查失败：{[key for key, val in checks.items() if not val]}；实际 codec/pix_fmt/SAR={v.get('codec_name')}/{v.get('pix_fmt')}/{v.get('sample_aspect_ratio')}")
        invoke("ffmpeg", [*ff, "-ss", f"{seconds/2:.6f}", "-i", video, "-frames:v", 1, "-update", 1, stage / "preview.png"])
        rendered_w = w
        warnings = [] if w>=929 else ["截图受高度约束，低于86%画宽；审核手机可读性。"]
        stats = subprocess.run([TOOLS["ffmpeg"],"-nostdin","-hide_banner","-i",str(video),"-vn","-af","volumedetect","-f","null","-"],capture_output=True,check=True,timeout=60).stderr.decode()
        mean,peak=[float(re.search(fr"{k}_volume: ([-.0-9]+) dB",stats).group(1)) for k in ("mean","max")]
        checks.update(dynamic_background=len(hashes_motion)>1,non_silent_safe_audio=-47<=mean<=-17 and peak<=-3)
        if not all(checks.values()): raise ValueError(f"动态/音量质检失败：{checks}；均值 {mean}dBFS，峰值 {peak}dBFS")
        screen_hashes=[]
        for t in (.20,hold-.20,seconds/2,seconds-hold+.20,seconds-.20):
            raw_frame=invoke("ffmpeg",[*ff,"-ss",f"{t:.6f}","-i",video,"-frames:v",1,
                "-vf",f"crop={w-24}:{h-24}:{x+12}:{y+12},scale=64:64,format=gray","-f","rawvideo","-"])
            screen_hashes.append(raw_frame)
        def frame_diff(a,b):
            return sum(abs(x-y) for x,y in zip(a,b))/len(a)
        edge_stability=[round(frame_diff(screen_hashes[i],screen_hashes[j]),4) for i,j in ((0,1),(3,4))]
        screen_change=round(frame_diff(screen_hashes[0],screen_hashes[-1]),4)
        checks["post_motion_matches_mode"]=max(edge_stability)<2 and (screen_change>2 if travel else screen_change<2)
        if not all(checks.values()): raise ValueError(f"截图运动检查失败：{edge_stability}, {screen_change}")
        if any(digest(p) != hashes[k] for k, p in files.items()):
            raise ValueError("渲染期间素材被改动，请稳定素材后重跑")
        uniform_json(stage / "ffprobe.json", info)
        uniform_json(stage / "qa.json", {"status": "pass", "checks": checks, "duration_seconds": dur,
            "background_changed_between_samples": len(hashes_motion) > 1, "distinct_background_samples": len(hashes_motion), "estimate_screenshot_width_px": rendered_w,
            "source_size": [sw,sh], "style":style, "display_mode":"scroll" if travel else "static", "scroll_travel_px":travel,"rounded_card_radius_px":26,"panel_inset_xy_px":[28,80],"scroll_speed_multiplier":1.5 if travel else None, "scroll_edge_hold_seconds":hold if travel else 0, "reading_chars":chars,"reading_chars_estimated":chars_estimated,"reading_cps":cps,"static_hold_differences":edge_stability,"top_to_bottom_difference":screen_change, "screenshot_rect_xywh": [x,y,w,h], "audio_mean_dbfs":mean, "audio_peak_dbfs":peak, "audio_fade_seconds":fade, "warnings": warnings,
            "visual_review_required": True, "inputs": {k: str(v.relative_to(ROOT)) for k, v in files.items()},
            "signature": signature, "video_sha256": digest(video)})
        # Exclusive final directory reservation. Move the QA receipt last, so incomplete output cannot be reused.
        folder.mkdir()
        try:
            for name in ("video.mp4", "preview.png", "ffprobe.json", "qa.json"):
                (stage / name).replace(folder / name)
        except OSError:
            shutil.rmtree(folder)
            raise
    return {"id": tag, "status": "pass", "directory": str(folder.relative_to(ROOT)), "warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="?", type=Path, help="JSON array of local video job objects")
    parser.add_argument("--screenshots", nargs="+", metavar="IMAGE",
                        help="one or more reviewed local screenshots; choose paired assets and reading time automatically")
    parser.add_argument("--out", default="output/video-production", help="output subdirectory within workspace output/")
    parser.add_argument("--version", action="version", version=STANDARD)
    args = parser.parse_args()
    if (args.manifest is None) == (args.screenshots is None):
        parser.error("choose exactly one: a manifest or --screenshots")
    try:
        for name in ("ffmpeg", "ffprobe"):
            TOOLS[name] = shutil.which(name)
            if not TOOLS[name]:
                raise ValueError(f"缺少依赖：{name}")
        out = (ROOT / args.out).resolve()
        if not out.is_relative_to(ROOT / "output"):
            raise ValueError("--out 必须位于工作区 output/ 内")
        if args.screenshots is not None:
            jobs = args.screenshots
        else:
            manifest = (ROOT / args.manifest).resolve(strict=True)
            if not manifest.is_relative_to(ROOT) or not manifest.is_file():
                raise ValueError("清单必须是工作区内的文件")
            jobs = json.loads(manifest.read_text(encoding="utf-8"))
            if not isinstance(jobs, list) or not jobs:
                raise ValueError("清单必须是非空 JSON 数组")
            ids = [j.get("id").lower() for j in jobs if isinstance(j, dict) and isinstance(j.get("id"), str)]
            if len(set(ids)) != len(ids):
                raise ValueError("同一批次 id 不得重复（含大小写变体）")
        if len(jobs) > MAX_BATCH:
            raise ValueError("单批最多 5 条；不自动拆批或开启下一批")
        out.mkdir(parents=True, exist_ok=True)
    except (OSError, ValueError) as e:
        print(json.dumps({"status": "invalid_manifest", "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 2
    failures = 0
    for entry in jobs:
        job = entry
        try:
            if args.screenshots is not None:
                job = screenshot_job(entry)
            record = render(job, out)
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
            failures += 1
            record = {"id": job.get("id") if isinstance(job, dict) else None, "status": "failed", "error": str(e)}
        if args.screenshots is not None:
            record["screenshot"] = entry
        print(json.dumps(record, ensure_ascii=False), flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
