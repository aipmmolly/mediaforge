# MediaForge V1.0

新版本请先读 [生产与上传调度 Skill](skills/mediaforge-pipeline/SKILL.md)。制作只入素材池与待办；明确授权「全部上传」才处理队列，每批最多 5 条，用户确认当前批后继续。新入口为 `scripts/mediaforge_queue.py` 和 `scripts/maitian_channels_upload.py`，只填充及核对官方发表页，不自动保存草稿或发表。旧流程和草稿回执仅供历史兼容，不执行下文旧的 `hub run` 或 `mediaforge_pipeline.py begin`。

面向 OpenClaw 的本地内容生产工作流：授权采集 → X 原生截图与审核处理 → 竖屏视频 → 麦田备稿 → 按授权批量上传与填写 → 人工审核发布。默认仅本地备稿；实际上传复用本机麦田的 direct 命令，不自动提交或定时。

## 给别人的复用入口

1. [Agent 一步步操作说明](docs/agent-quickstart.md)：复制第 0 步给你的 Agent，先离线复跑，再按授权走采集、截图、制作和备稿。
2. [成品展示：静态与长图滚动](examples/demo/README.md)：预览效果、下载两条 MP4，也可用同一批次清单自行重渲染。

示例使用虚构测试素材，不含真实帖子。

## 批次调度与续跑

明确收到真实批次指令后，Agent 先阅读 [批次调度 Skill](skills/mediaforge-pipeline/SKILL.md)，再运行 `python3 scripts/mediaforge_pipeline.py begin`。命令只建立或恢复本地账本，锁定 24 小时窗口和每批上限。它检查阶段证据、文件哈希和草稿回执；浏览器操作仍由 Agent 按授权执行。上传结果不明时保留进度，先核实草稿再继续。

## 批量上传（可选，需要授权）

麦田提供原生上传命令。视频号在已验证的 direct 环境下，先将每批最多 5 条生成并校验为独立的 `publish.json` 工程；再逐条调用：

```sh
node "$MAITIAN_HOME/src/hub.mjs" run "$PROJECT" --only channels
```

`PROJECT` 是单条已审核且通过校验的工程目录。执行前须核对目标账号、无定时、麦田的 `manual` 包含 `channels`，并确认未发布交接路径。完整前置检查、批量顺序、去重和异常处理见 [麦田 direct 批量上传说明](docs/maitian-batch-upload.md)。麦田「待你发布」不等于已保存草稿，正式发布由用户点击。

## 下载后先跑通（macOS）

从 GitHub 选择 **Code → Download ZIP** 并解压（或克隆仓库）；在终端进入含此 README 的目录。需 Python 3.11+、带 libx264/AAC 的 FFmpeg、FFprobe 及 macOS 系统字体；安装 Pillow 时可能联网。已有 Homebrew 的机器可用 `brew install python ffmpeg` 补齐依赖。

```sh
bash scripts/setup-demo.sh
```

该命令建立独立虚拟环境、生成本地背景和配乐、输出两条带 QA 的 MP4（`output/local-demo/`）；不要求任何平台登录或 API Key。

**真帖怎么抓？** 见 [X 注册、免费额度、Chrome 自助登录和截图排障](docs/x-setup.md)。已有帖子链接不用开通 API；用户自己登录 X 和批准 Chrome 连接。如果自动截图不可用，可以交付手动截取的真实原图，不影响视频模块。麦田另行安装，Node.js 22.5+，视频号由用户本人登录。

将审核过的处理版截图放到工作区的 `processed/`，例如执行 `.venv/bin/python scripts/video_production.py --screenshots processed/reviewed-compliance.png`。每批最多 5 张，生成成片、预览和 QA；主题与真实字符数可用清单指定。背景及纯音乐由原有本地脚本重建；可选日食背景：`.venv/bin/python scripts/eclipse_loop.py assets/backgrounds/eclipse-procedural-v1.mp4`。独立的跳台示意动画可用 `.venv/bin/python scripts/jump_loop.py output/jump-loop.mp4` 生成，默认渲染流程不会使用它。不使用真实帖作为测试夹具。

- [批次编排及交接](docs/workflow.md)：24 小时 UTC 窗口、优先回复与引用、去重、异常和人工审核状态。
- [采集 Skill](skills/content-collector/SKILL.md)：API 为可选的当次授权步骤，需通过 Gateway 保护密钥和限定出站。未授权时用人工提供的已核验资料，不绕过风控。旧卡片入口不属于 V1.0 生产流程。
- [截图 Skill](skills/post-screenshot/SKILL.md)：原生截图操作、合规模糊和图片自检；浏览器与合规目检由 Agent 执行，不是无人值守脚本。
- [视频 Skill](skills/video-production/SKILL.md)：保持 V1.0 全屏动背景、双金边、静态或内部滚动、配乐与质检。
- [备稿 Skill](skills/maitian-publish/SKILL.md)：将 `MAITIAN_HOME` 指向已有麦田源码目录（默认 `~/maitian`）。先生成离线工程，必要时只读 direct 预检；人工审核及正式发布独立进行。

不包含 API Key、Cookie、实际原文、真实截图、业务成片、客户素材、业务日志、麦田配置或草稿。第三方平台授权及版权须由操作者独立核对。
