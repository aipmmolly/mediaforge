---
name: video-production
description: Render one or more reviewed native post screenshots as local MediaForge V1.0 cinematic 9:16 videos, automatically choosing paired assets and static or scrolling presentation.
---

# MediaForge V1.0 · 默认视频制作

以用户验收通过的两条 v4 成片为准。读 [PROMPT.md](PROMPT.md) 确认视觉、音乐和人工验收规则。原验收环境的标准成片仅本地留存，不随仓库发布；样式与参数见 PROMPT，仅以授权截图渲染。

1. 从已授权的任务中取得已按 `post-screenshot` 规范处理的真实截图，检查全文、头像、真实蓝标（原帖如有）、配图和必要上下文；不使用内部原图、重绘卡或未验收的隐私处理。按来源和截图哈希检查已有成片，已通过且未要求变更时复用。
2. 从工作区运行以下命令。支持单张或多张 PNG/JPG，路径有空格时逐条加引号；只给截图即可，不要求用户另交背景、音乐、文案或清单。
   ```bash
   python3 scripts/video_production.py --screenshots "processed/video-inputs/reviewed-compliance.png"
   ```
   直传用截图哈希分配稳定 ID，从本地已配对的风格库选择背景和纯音乐，用截图高度估算阅读量（不是 OCR）。需要精确匹配主题时，Agent 可自行按 [jobs.example.json](jobs.example.json) 填 `style` 和能核实的 `reading_chars`，再运行 `python3 scripts/video_production.py logs/<jobs>.json`。可选 `template/background/audio/reading_cps/duration`；默认 `cinematic`，不随意改版。外部素材须有明确商用授权。库及依赖见工作区 `assets/VIDEO_LIBRARY.md`；缺少本地生成的风格对时用 `python3 scripts/motion_library.py` 补齐，不用网络素材或静音兜底。
3. 保持验收参数：按原比例缩放至宽 950 px，展示区上限默认 1000 px（`cinematic-tall` 为 1140 px）。在上限内完整静态显示；超出才按原宽在固定视窗内平滑上滚，从顶部到底部，首尾各停 1 秒。滚动的时间预算沿用 v4（相对 v3 的滚动预算约快 1.5 倍，不额外提速）。按阅读量及移动距离自动定时：默认 5 字符/秒，成片至少 6 秒，显式时长只抬高下限。超过 120 秒或比例无法安全呈现则暂停，另行确认分段，不压缩字号或裁去内容。
4. 输出 `output/video-production/<id>/{video.mp4,preview.png,ffprobe.json,qa.json}`；验证用 `--out output/<隔离目录>`。依赖本机 Python/Pillow、FFmpeg/FFprobe、macOS Georgia 和 STHeiti。每项输出 JSON 结果：退出码 0 为通过或复用，1 为有单项失败，2 为全局输入/环境错误。通过的成片不覆盖；不交付未通过 QA 的文件。
5. 自动 QA：1080×1920、24 fps、帧数/时长、H.264/yuv420p/SAR 1:1、AAC 48 kHz 立体声、faststart、全片解码、背景抽样变化、截图运动与停留、音频时长与音量。随后人工复核首/中/尾：手机可读性、圆角不吃字、长帖末尾配图与时间行完整、动态连贯、音乐无歌词/人声且无明显接缝、授权及模糊处理。抽样变化不是全片动态或发布合规的证明。仅本地交付审核，不采集、不重绘、不上传或发布。
