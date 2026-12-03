### MediaForge V1.0 批次调度与回执

新版本请先读 [生产与上传调度 Skill](../skills/mediaforge-pipeline/SKILL.md)。制作只入素材池与待办；明确授权「全部上传」才处理队列，每批最多 5 条，用户确认当前批后继续。新入口为 `scripts/mediaforge_queue.py` 和 `scripts/maitian_channels_upload.py`，只填充及核对官方发表页，不自动保存草稿或发表。旧流程和草稿回执仅供历史兼容，不执行下文旧的 `hub run` 或 `mediaforge_pipeline.py begin`。

[批次调度 Skill](../skills/mediaforge-pipeline/SKILL.md) 使用 `scripts/mediaforge_pipeline.py` 维护本地账本。`begin` 建立或恢复未关闭的批次，`status` 查看进度，`advance` 按证据推进。`upload_effect_unknown` 在执行获授权的上传前落盘。只有从草稿箱回读并核验后，才记录 `draft_verified`。见 [账本状态与回执格式](../skills/mediaforge-pipeline/state.md)。

- **初始化 `collecting`：**只在收到明确批次指令后开始。固定北京时间对应的 UTC 半开 24 小时窗，在 `logs/mediaforge-pipeline/<batch>/` 保存窗口、来源、授权预算及各阶段起止时间。调用 `content-collector` 和 `scripts/content_collector.py`，同一批次逐条运行限额命令（导出也占采集锁），保留 `targets.json`、`usage.json`、`candidates.json` 和 `ineligible.json`。回复、引用优先，但须有独立观点及上下文；最多 5 条，不为凑数翻页。预筛检查原帖全文（X Article 不能按 API 引言算）及固定阅读参数下的 120 秒上限。
- **截图 `selected → native_verified`：**按真实帖子 ID 和历史成片查重；以 `selected.json` 交接链接、正文、必要父帖/引用及理由。调用 `post-screenshot` 与授权 Browser Existing Session，保存 `raw/post-screenshot/<id>/{original_screenshot.png,compliance_screenshot.png,source.json}`。核对原生正文、媒体、必要上下文和模糊版 SHA-256；只把合格处理版交给视频模块。取景样张或拼接未经验证不入生产目录。
- **成片 `native_verified → rendered_qa_pass`：**用 `video-production` 与既有 Python/FFmpeg 工具，按 `render-jobs.json` 或处理图直传，自动匹配本地背景/纯音乐、静态/滚动。按原帖 ID、截图 SHA-256 和已过 QA 的成片去重。保留 `video.mp4`、`qa.json`、预览和抽帧；核对首中尾及内容与权利。超长不缩字、不加速或截断，另行审批分段。
- **备稿 `rendered_qa_pass → local_ready → awaiting_human_review`：**以 QA、截图存证及已保存的 Andy 原文做逐字匹配，另加 3–5 标签；`publish-jobs.json` 交 `maitian-publish` / `scripts/maitian_prepare.py --batch ... --platform channels`，已有工程隔离保存。用 `--workbench-check` 体检 direct；默认不使用扩展侧栏，也不调用 `hub run`；另行获准实传时，按 [麦田 direct 批量上传说明](maitian-batch-upload.md) 核验并限定到人工发布模式的视频号。新成片未经人工审核只做本地备稿。部署时要在自己的账号和环境里核验持久未发布草稿路径；其他环境的单条成功案例不是新账号或下一批上传授权。实传前须确认当次授权、平台和目标账号，按账号、平台、成片哈希核对草稿/作品/历史回执；只保存未发布草稿，核对列表回执，不代发或定时。
- **截图修订：**发现已存截图有误遮时，保留历史原图与旧派生物，按 [截图 Skill](../skills/post-screenshot/SKILL.md) 把修订版存入对应帖子的 `revisions/<revision>/`。账本和麦田备稿同时核对修订版原图与历史原图的 SHA-256。
- **恢复和停止：**每项记录 ID、阶段、输入/输出、北京时间耗时及失败原因。单项 `blocked_item` 不阻断独立条目；平台风控、验证码、权限、账号异常或回执不明则 `blocked_platform`，停止该平台。不确定的网络/上传操作先核对进程、锁、账本、草稿和作品，不重试、不转入口；已落盘且哈希吻合的阶段复用。批次以 `awaiting_human_review` 交接；零条通过时同样交报告并标明验收未通过，不自动开启下一批。
