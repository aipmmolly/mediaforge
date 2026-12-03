---
name: mediaforge-pipeline
description: Run or resume the full MediaForge daily production batch from Andy's latest 24 hours to verified unpublished WeChat Channels drafts. Trigger on 更新今天的视频、制作5条视频、开始今天的内容生产, not isolated collection or render requests.
---

# MediaForge 日常生产总调度

可信请求者发出「更新今天的视频」「制作5条视频」「开始今天的内容生产」即启动或续跑完整生产，**不是仅采集或渲染**。默认最近 24 小时、最多 5 条、仅视频号。明确限定「只采集／只渲染／不上传」则按限制。默认只做本地备稿；另外取得本次上传授权并核实账号及持久未发布草稿路径后，才能上传到该目标；本次生产指令不授权换账号、花费、定时或正式发布。正式发布永远由用户点击。

1. **接管检查。** 在工作区运行 `python3 scripts/mediaforge_pipeline.py begin`（可用 `--limit 1..5` 指定更小上限），使用返回的批次和窗口。不要并发启动同批工作；若另一会话仍在操作，先观察而非重跑。账本在 `logs/mediaforge-pipeline/<batch>/state.json`。已存在未关闭批次返回原窗口和进度；优先查证恢复，不重开。将日志和清单就近保存在该目录。账本命令与回执字段见 [状态与回执](state.md)。
2. **采集与挑选。** 加载 [content-collector](../content-collector/SKILL.md) 与其 Prompt。优先复用本窗口的原站核验记录；需要更新时，通过获授权的 Chrome Existing Session 查看 Andy 公开帖子/回复。只有本次明确批准已有 Credits 时才调用 TwitterAPI.io；不把旧授权当预算。优先回复/引用的独立观点、再选原创，核验全文、精确时间、作者、链接和必要上下文。结合历史成片、审核回执、已有原帖 ID 去重；先筛掉在现有阅读参数下必超 120 秒的长帖、缺上下文或需改写才能发布的条目，不截断、不凑数。记录淘汰原因，逐条推进 `selected`。
3. **原生截图与处理。** 加载 [post-screenshot](../post-screenshot/SKILL.md)，在原站准确定位对应 article，保留原图、处理版与存证；核对图文、署名、蓝标（有则保留）、上下文、必要授权和遮罩。未完整验证的拼接、旧取景画面、重绘卡不能进入生产。校验文件后推进 `native_verified`。
4. **视频、QA、文案。** 加载 [video-production](../video-production/SKILL.md)，使用现有清单和 `scripts/video_production.py`；不修改 V1.0 样式、阅读速度或时长规则。首中尾抽帧和自动 QA 均通过后，推进 `rendered_qa_pass`。然后加载 [maitian-publish](../maitian-publish/SKILL.md)，逐条用 `scripts/maitian_prepare.py <成片目录> --archive <原文档案> --title <逐字标题> --tags ... --platform channels` 备稿，便于单项恢复。正文逐字匹配，链接不擅自删改，话题另列 3–5 个；校验过才记 `local_ready`。某条失败用 `block-item` 记入账本 并推进其他可执行条目。
5. **只传未发布草稿。** 使用麦田工作台 `--workbench-check` 和已经验收的 direct 上传/官方创作页存草稿路径。先确认当次授权、目标账号的稳定可见标识和权利/审核要求；不得把登录正常、相同昵称或旧验收单独当作账号授权。仍要求人为预审时，先做好其他所有可执行步骤再一次性请用户确认。按平台、账号标识、视频 SHA-256 查历史回执、线上草稿及作品；仅使用经验证的空白创作页。**选择文件之前**先在账本写 `upload_effect_unknown`。不调用含提交/定时逻辑的 `hub run/submit/plan/daemon`，不换扩展侧栏。通过 direct 上传并填写，回读媒体、正文、标签，存为未发布草稿，再从草稿箱重新打开核对。只有凭平台可核验的草稿回执推进 `draft_verified`。不点发表、审核提交或定时。
6. **恢复与交接。** 本地阶段复核路径、哈希和真实产物后复用；失败写实因。不因成片或本地稿完成而提前结束。平台权限、账号、风控、验证码、上传失败或回执不明立刻停该平台，独立的本地条目可继续。未知上传不得重送，先对照页面、历史和账本；不能确认就留下原记录，等待处理。已知平台阻塞且有本地稿时保持批次开放供续跑；解除已核实问题才使用 `unblock-platform`。所有可执行阶段已完毕才交付，逐条报告成功/阻塞、视频路径、草稿证据和耗时；成功数只计 `draft_verified`。没有通过选题的内容可以 0 条收尾，但要保存有来源的候选和排除理由。绝不自动启动下一批。

续跑中发现历史截图误遮，按 [原生截图修订规范](../post-screenshot/SKILL.md) 只修不合格派生物，保留旧回执与原图；用修订版的实际哈希推进原批次。遇麦田登录跳转，按 [麦田专用 Chrome 核对](../maitian-publish/SKILL.md) 先排除 Profile 不一致，确认已登出的才请用户扫码。正文外链被拦时保留原文与校验记录，列入人工决策，不因同批其他条成功而重试或改写。
