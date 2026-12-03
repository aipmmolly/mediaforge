# MediaForge V1.0

面向 OpenClaw 的本地内容生产工作流：授权采集 → X 原生截图与审核处理 → 竖屏视频 → 麦田备稿 → 按授权批量上传与填写 → 人工审核发布。默认仅本地备稿；实际上传复用本机麦田的 direct 命令，不自动提交或定时。

## 给别人的复用入口

1. [Agent 一步步操作说明](docs/agent-quickstart.md)：复制第 0 步给你的 Agent，先离线复跑，再按授权走采集、截图、制作和备稿。
2. [成品展示：静态与长图滚动](examples/demo/README.md)：预览效果、下载两条 MP4，也可用同一批次清单自行重渲染。

示例使用虚构测试素材，不含真实帖子。

## 批量上传（可选，需要授权）

麦田提供原生上传命令。视频号在已验证的 direct 环境下，先将每批最多 5 条生成并校验为独立的 `publish.json` 工程；再逐条调用：

```sh
node "$MAITIAN_HOME/src/hub.mjs" run "$PROJECT" --only channels
```

`PROJECT` 是单条已审核且通过校验的工程目录。执行前须核对目标账号、无定时、麦田的 `manual` 包含 `channels`，并确认未发布交接路径。完整前置检查、批量顺序、去重和异常处理见 [麦田 direct 批量上传说明](docs/maitian-batch-upload.md)。麦田「待你发布」不等于已保存草稿，正式发布由用户点击。

## 安装与使用

将此项目作为独立工作区使用。需要 macOS（验收版使用系统 Georgia 和 STHeiti 字体）、Python 3.11+、Pillow、带 libx264/AAC 的 FFmpeg 与 FFprobe；截图阶段还需用户授权的 Chrome Existing Session；麦田阶段另需本地麦田 0.4.0 和 Node.js 22.5+。现有工作区可以仅复制所需文件，保留自己的配置。

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install Pillow
mkdir -p raw processed logs output
python3 scripts/motion_library.py
python3 scripts/video_production.py --version
```

将审核过的处理版截图放到工作区的 `processed/`，例如执行 `python3 scripts/video_production.py --screenshots processed/reviewed-compliance.png`。每批最多 5 张，生成成片、预览和 QA；主题与真实字符数可用清单指定。背景及纯音乐由原有本地脚本重建；可选日食背景：`python3 scripts/eclipse_loop.py assets/backgrounds/eclipse-procedural-v1.mp4`。不使用真实帖作为测试夹具。

- [批次编排及交接](docs/workflow.md)：24 小时 UTC 窗口、优先回复与引用、去重、异常和人工审核状态。
- [采集 Skill](skills/content-collector/SKILL.md)：API 为可选的当次授权步骤，需通过 Gateway 保护密钥和限定出站。未授权时用人工提供的已核验资料，不绕过风控。旧卡片入口不属于 V1.0 生产流程。
- [截图 Skill](skills/post-screenshot/SKILL.md)：原生截图操作、合规模糊和图片自检；浏览器与合规目检由 Agent 执行，不是无人值守脚本。
- [视频 Skill](skills/video-production/SKILL.md)：保持 V1.0 全屏动背景、双金边、静态或内部滚动、配乐与质检。
- [备稿 Skill](skills/maitian-publish/SKILL.md)：将 `MAITIAN_HOME` 指向已有麦田源码目录（默认 `~/maitian`）。先生成离线工程，必要时只读 direct 预检；人工审核及正式发布独立进行。

不包含 API Key、Cookie、实际原文、真实截图、业务成片、客户素材、业务日志、麦田配置或草稿。第三方平台授权及版权须由操作者独立核对。
