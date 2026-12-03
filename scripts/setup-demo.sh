#!/usr/bin/env bash
# No X access, credentials, platform login, or upload. pip may download Pillow.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Darwin ]]; then
  echo '当前 V1.0 渲染验证范围为 macOS（依赖系统字体）；请在 Mac 上运行。' >&2
  exit 1
fi
for tool in python3 ffmpeg ffprobe; do
  command -v "$tool" >/dev/null || { echo "缺少 $tool。请先安装（macOS 可用 brew install python ffmpeg）。" >&2; exit 1; }
done
python3 -c 'import sys; sys.exit("需要 Python 3.11 或更新版本") if sys.version_info < (3, 11) else None'
for font in '/System/Library/Fonts/Supplemental/Georgia.ttf' '/System/Library/Fonts/STHeiti Medium.ttc'; do
  [[ -r "$font" ]] || { echo "缺少系统字体：$font" >&2; exit 1; }
done
encoders="$(ffmpeg -hide_banner -encoders 2>/dev/null)"
for codec in libx264 aac; do
  grep -Eq "[[:space:]]${codec}[[:space:]]" <<< "$encoders" || { echo "FFmpeg 缺少编码器：$codec" >&2; exit 1; }
done
[[ -x .venv/bin/python ]] || python3 -m venv .venv
.venv/bin/python -c 'import PIL' 2>/dev/null || .venv/bin/python -m pip install Pillow
mkdir -p raw processed logs output
.venv/bin/python scripts/motion_library.py
.venv/bin/python scripts/video_production.py examples/demo/jobs.json --out output/local-demo
.venv/bin/python - <<'PY'
from pathlib import Path
import json
for mode in ("static", "scroll"):
    out = Path("output/local-demo") / mode
    qa = json.loads((out / "qa.json").read_text())
    if qa["status"] != "pass" or qa["display_mode"] != mode or not all(qa["checks"].values()):
        raise SystemExit(f"验收失败：{out}")
    print(f"{mode}: QA pass — {out / 'video.mp4'}")
PY
