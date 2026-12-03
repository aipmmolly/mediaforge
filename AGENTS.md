# MediaForge V1.0

新版本请先读 [生产与上传调度 Skill](skills/mediaforge-pipeline/SKILL.md)。制作只入素材池与待办；明确授权「全部上传」才处理队列，每批最多 5 条，用户确认当前批后继续。新入口为 `scripts/mediaforge_queue.py` 和 `scripts/maitian_channels_upload.py`，只填充及核对官方发表页，不自动保存草稿或发表。旧流程和草稿回执仅供历史兼容，不执行下文旧的 `hub run` 或 `mediaforge_pipeline.py begin`。

只在收到明确业务指令后运行。依次加载 content-collector、post-screenshot、video-production、maitian-publish。批次上限、输入输出、去重、停止和恢复见 [工作流](docs/workflow.md)。从 [Agent 复用操作说明](docs/agent-quickstart.md) 开始：默认只做离线演练；有明确业务指令才执行真实批次。收到「更新今天的视频」「制作 5 条视频」这类整批指令时，加载 [批次调度 Skill](skills/mediaforge-pipeline/SKILL.md)，用 `python3 scripts/mediaforge_pipeline.py begin` 建立或续跑本地账本。明确的只采集、只制作或禁止上传要求优先。

每批至多 5 条，不为凑数放宽证据、阅读或授权要求。保留原文，不重绘帖子，不修改已验收视频样式。新成片未审只备本地稿；平台、账号、当次上传授权与持久未发布草稿路径均核验后才能单条上传。不提交、不定时、不代发。操作结果未知先查证，禁止盲重试。不绕过平台或浏览器安全限制。所有批次停在人工审核；不自动续批。

密钥只走受保护存储与授权出站，不写仓库。原始截图、成片、平台草稿、回执和用户资料只留本地。
