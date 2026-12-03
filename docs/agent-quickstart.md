# MediaForge V1.0：复制给你的 Agent，按步骤复用

新版本请先读 [生产与上传调度 Skill](../skills/mediaforge-pipeline/SKILL.md)。制作只入素材池与待办；明确授权「全部上传」才处理队列，每批最多 5 条，用户确认当前批后继续。新入口为 `scripts/mediaforge_queue.py` 和 `scripts/maitian_channels_upload.py`，只填充及核对官方发表页，不自动保存草稿或发表。旧流程和草稿回执仅供历史兼容，不执行下文旧的 `hub run` 或 `mediaforge_pipeline.py begin`。

先完成 **步骤 1–2 的离线演练**，不需要 API Key、X 登录或麦田。只有用户明确要求跑一批真实业务时，才继续步骤 3–6。Agent 应自己执行能执行的步骤；遇到需要人来做的授权，只说明当前动作和原因，不要求用户逐步指挥。

## 第 0 步：复制给 Agent

把以下整段发给能读取文件和执行本地命令的 Agent。如果 Agent 无法访问 GitHub，把下载并解压后的整个仓库交给它，不要只给一个 Agent 无法打开的链接。

> 请在独立的本地目录复用 MediaForge V1.0。仓库： https://github.com/aipmmolly/mediaforge 。若我已提供仓库目录，直接使用，不重复克隆。先阅读仓库内的 `AGENTS.md`、`docs/agent-quickstart.md` 和相关 `skills/*/SKILL.md`。实际执行步骤 1–2 的离线演练，交付静态和滚动两条新生成的 MP4、预览和 QA，并复跑确认去重。默认不访问 X、不调用 API、不登录麦田、不上传。只有我明确授权一批真实任务时，才按步骤 3–6 继续；单批最多 5 条，回复及引用优先，不够不凑数。只在权限、登录或素材确实缺失时向我索取最少必要输入；不绕过限制、不重绘、不重试不明操作、不定时、不发布。最后汇报成片、备稿目录、成本、耗时、缺失项，停在人工审核。先执行，再汇报，不要只给方案。

如已明确要同时跑真实业务，可在后面补一句：「离线通过后，用我提供的已核验原帖资料跑一批，渠道为微信视频号，只做本地备稿。」使用 TwitterAPI.io 时另行写明当次授权及额度；不要把 Key 填进这段指令。

## 1. 准备环境

在含 README 的仓库根目录运行 `bash scripts/setup-demo.sh`，即可完成步骤 1–2 的环境准备与首轮渲染。下面是分步命令，供逐项诊断。当前渲染器使用 macOS 的 Georgia 和 STHeiti 系统字体；不要宣称 Windows/Linux 开箱即用。X 抓图需要已获许可的 OpenClaw Browser；其他 Agent 能运行离线脚本，但必须有等价且获授权的浏览器能力才能抓图。麦田只在步骤 5 需要。

```sh
python3 --version                 # 3.11+
ffmpeg -version
ffprobe -version
ffmpeg -hide_banner -encoders | grep -E 'libx264|aac'
test -r '/System/Library/Fonts/Supplemental/Georgia.ttf' &&
test -r '/System/Library/Fonts/STHeiti Medium.ttc'
python3 -m venv .venv
.venv/bin/python -m pip install Pillow
mkdir -p raw processed logs output
.venv/bin/python scripts/video_production.py --version
.venv/bin/python scripts/motion_library.py
```

环境检查有缺项时先补齐或报告，不改 Gateway/浏览器安全策略。素材脚本在本地生成五组动态背景和无歌词配乐，不需要模型 API。Agent 使用该独立目录内的文件；如果 Skill 未注册，直接阅读仓内的 Skill 文件，不覆盖用户的全局配置。

## 2. 跑两条离线样片

```sh
.venv/bin/python scripts/video_production.py examples/demo/jobs.json --out output/local-demo
```

查看 `output/local-demo/static/` 和 `output/local-demo/scroll/` 的 `video.mp4`、`preview.png`、`qa.json`。要求两个 `qa.json` 都为 `pass`，`display_mode` 分别是 `static`、`scroll`，背景和音轨均通过检查；目检长图首、中、尾完整。把上一条命令再跑一遍，应显示 `reused`。对照 [成品展示](../examples/demo/README.md)。演示内容是虚构测试图，不是 X 截图，不能进入真实备稿。

## 3. 启动真实批次：收集、核验、选择

- 取得用户明确指令后先读 [批次调度 Skill](../skills/mediaforge-pipeline/SKILL.md)，运行 `python3 scripts/mediaforge_pipeline.py begin`，使用账本给出的 24 小时半开窗口和 `logs/mediaforge-pipeline/<批次>/`。已有未完成的批次会返回原窗口和进度。来源、授权和阶段证据放在批次目录。先读 [采集 Skill](../skills/content-collector/SKILL.md) 和其 Prompt；按原帖 ID、截图哈希与历史成片查重。
- **无需 API 的路径：**使用用户提供的真实 X 详情链接、逐字原文、带时区的发布时间及父帖/引用上下文。用已授权的原生页面复核，按候选与入选记录写入该批次目录。不调用旧的本地资料卡入口。
- **可选的 API 路径：**先按 [自助接入说明](x-setup.md) 注册、核对免费额度并安全录入 Key。用户在受保护输入中存入 `TWITTERAPI_IO_API_KEY`，只允许发往 `api.twitterapi.io`；Agent 用启用了受保护 HTTPS 出站的 Gateway 工具执行，不能把 Key 写进命令、文件或日志。按采集 Skill 的顺序在同一批次目录执行 `twitterapi-fetch` → 按需 `twitterapi-context --ids …` → `twitterapi-balance-after` → `twitterapi-export`。一页最多 20 条，最多补查 3 个父帖，最多 4 次请求；没有安全出站就停用此路径。把实际余额差与估算成本分别记账。
- 回复、引用须有独立观点和可核验的必要上下文，优先选择；其次原创。写 `selected.json`，每项记录字符串 ID、原帖 URL、作者、原文、发布时间、类型、必要上下文、入选理由；其他候选记跳过原因。最多 5 条，不按 API 摘要冒充帖文。

## 4. 截图、处理、渲染

1. 先读 [Chrome 自助登录与截图说明](x-setup.md)，由用户本人登录并同意连接。按 [截图 Skill](../skills/post-screenshot/SKILL.md)，用获授权的 Chrome Existing Session 打开准确的帖子 URL，只定位该帖。用户只在 Chrome 发起调试连接授权时需要确认；不要读取无关标签。核对作者、可见正文、真实蓝标（若有）、配图以及必要上下文。原生页面不可用时停止该条，不用仿制图；如果用户可以正常查看该帖，可按自助说明交原生截图。
2. 保存 `raw/post-screenshot/<原帖ID>/original_screenshot.png`（内部存证）、`compliance_screenshot.png`（审核处理版）、`source.json`。记录 `post_id`（字符串）、`url`、`native_body`（逐字可见正文）、`is_reply`、`is_quote`、`compliance_sha256`，另留采集时间、原图哈希和处理说明。按 Skill 模糊并目检；不确定的拼接或素材权利不要交付。
3. 运行下例，替换实际目录名。可以一次传 1–5 个文件；正式批次按 [视频 Skill](../skills/video-production/SKILL.md) 用清单明确主题 `style` 和经核验的 `reading_chars`，不被示例值限制。

```sh
.venv/bin/python scripts/video_production.py --screenshots 'raw/post-screenshot/<原帖ID>/compliance_screenshot.png'
# 或：.venv/bin/python scripts/video_production.py 'logs/<批次>/render-jobs.json'
```

只交付 QA 通过且首中尾人工复核的成片；超 120 秒另行确认分段，不压缩文字或截帖。默认风格与署名来自 V1.0，不为部署而改动。

## 5. 麦田离线备稿（以微信视频号为例）

1. 另备本地麦田 0.4.0、Node.js 22.5+，将 `MAITIAN_HOME` 指向有 `src/make-publish.mjs` 和 `src/validate.mjs` 的已有麦田目录。先读 [备稿 Skill](../skills/maitian-publish/SKILL.md)。缺麦田时可交付成片和人工可读原文，但不要声称麦田已校验。
2. 用同一批次的 `targets.json`。API 路径使用原有档案；手动路径将已核验的资料整理成 JSON 数组，每项使用 `id`（字符串）、`url`、`author: {"userName": "AIPMAndy"}`、`text`、`isReply`、`isQuote`、`isRetweet`。必须与截图存证和可见正文一致；不伪造元数据，不为通过校验删改原文。
3. 写 `publish-jobs.json`（JSON 数组，最多 5 项）：每项只含 `video_dir`（带 `qa.json` 的成片目录）、`title`（原文连续 6–16 字）、`tags`（3–5 个不带 # 的独立话题）。用实际成片和原文替换，不猜标题或正文。

```sh
export MAITIAN_HOME='/实际路径/maitian'
.venv/bin/python scripts/maitian_prepare.py \
  --batch 'logs/<批次>/publish-jobs.json' \
  --archive 'logs/<批次>/targets.json' --platform channels
```

`output/maitian-prep/` 下应有通过校验的本地发布工程（成片、发布素材及 `publish.json`）；在批次目录检查 `batch-receipt.json`。本地通过不等于平台草稿。若用户授权做视频号登录预检，可另用 `--workbench-check 'output/maitian-prep/<单条视频号工程>'` 核对 direct；这个命令不上传。本步骤不调用任何上传或发布命令。**只有用户另行授权真实上传**，且账号、去重和未发布交接路径均经核验后，才按 [麦田 direct 批量上传说明](maitian-batch-upload.md) 使用麦田原生命令；条件不明则保留人工操作。

## 6. 交付并停在人工审核

逐条列出原帖链接、QA、成片路径、本地备稿/线上草稿的实际状态、失败原因；汇报每阶段耗时、API 前后余额和次数。部分失败不阻断独立条目；遇权限异常、风控、验证码、上传失败或结果未知，停对应平台，不盲重试。按 [批次工作流](workflow.md) 核对回执与可复用产物。即使 0 条也交报告，状态为 `awaiting_human_review`，不自动开始下一批。

**复用边界：**当前采集、备稿校验和底部署名针对 Andy。其他团队可直接复用方法和视频模板；若要换作者，先由 Agent 在独立副本中把采集与备稿中的固定账号校验、截图规范里的作者规则以及视频署名一起改为获授权目标，再重跑离线示例和本地备稿核对。不是只改提示词或给一个新链接就能换作者；必须保留来源验证。
