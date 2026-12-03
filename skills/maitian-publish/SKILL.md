---
name: maitian-publish
description: Prepare reviewed MediaForge videos and verbatim Andy captions in the existing local Maitian project for Douyin and WeChat Channels; no automatic submission or scheduling.
---

# MediaForge → 麦田：抖音、微信视频号备稿

1. 读 [PROMPT.md](PROMPT.md)。只用用户已验收的成片，不重采、不重制。沿成片 `qa.json` → 截图路径及哈希 → `source.json` → 已保存的原帖 ID/URL/作者与原文。缺少或冲突就停止，不按视频标题猜；回复或引用必须核对说话人，不把他人文字当作 Andy 原文。
2. 直接调用工作区的薄适配工具，复用本机麦田 0.4.0、现有 `config.json` 和 direct 驱动；不用 Chrome 扩展侧栏上传；不经 Codex，不执行安装。范例：
   ```bash
   python3 scripts/maitian_prepare.py "output/video-production/<成片目录>" \
     --archive "logs/<批次>/targets.json" \
     --title 安迪休息一下 --tags AI AI辅助开发 小游戏开发 产品迭代
   ```
   工具调用 `node src/make-publish.mjs <发布素材.md> <隔离工程>` 与 `node src/validate.mjs <隔离工程>`，并回读两个平台的正文、标题、话题与无定时状态。适配器只接受带哈希存证的原生处理版；没有自动可核对的链路时，先人工补齐可核验存证，不降低校验。工程位于 `output/maitian-prep/`，不得移动到生产监控目录；`local_ready` 只是离线通过。校验失败保留日志，不把失败工程当可传物料。相同成片及参数复用；内容或参数冲突不覆盖。
3. **工作台和 direct 预检（视频号）。** 运行 `python3 scripts/maitian_prepare.py --workbench-check output/maitian-prep/<单条视频号工程>`。它重新核对视频与原文哈希、标题、话题及单平台范围，在临时回环工作台（隔离 DB）调用工作台自己的视频号体检，结束即关服务，不改麦田或 Chrome 配置、不上传、不通知。用 `MAITIAN_HOME` 指向本机已安装的麦田项目（默认 `~/maitian`），不复制配置。direct 复用专用 Chrome 及麦田适配器库，不走侧栏权限；非 direct、视频号停用或体检不通过即停。登录正常不等于账号已确认：另在同一专用 Chrome 的视频号主页核对昵称和可见账号标识；文件选择前须由用户确认目标，核对线上草稿、作品和历史回执。
4. **人工选文件交接。** 未确认自动上传授权，或持久未发布草稿路径未验收时，不自动选择文件。单条获授权可在已核对账号的空白官方创作页，用 direct 和麦田现有输入工具填写短标题、原文及独立话题，并逐项回读；如页面必须先有视频，等用户手动选 `成片.mp4` 再核验。已有文字或媒体、权限异常、验证码、风控、失败或结果不明就停止对应平台，保留现场，不重试、不转侧栏。停在待发布页面；不点发表、定时或提交审核。仅有 `filled`、`awaiting_user` 或「待你发布」不是持久草稿。自动文件选择仍须逐平台验证目标账号、去重和无副作用的未发布草稿保存路径并取得明确授权；视频号已核验单条原生未发布草稿；原始回执仅在验收环境留存；不等于批量或后续上传授权。备稿和预检禁用 `hub plan/run/submit/daemon`。另行明确授权实传时，参考 [原生 direct 上传说明](../../docs/maitian-batch-upload.md)，仅在核实人工发布配置与未发布交接路径后使用限定平台的 `run`；无论模式均不调用 `submit` 或启用定时。
5. **去重与批量。** 本地用原帖 ID + 成片 SHA-256 去重；线上在任何文件选择前，用「平台 + 已核实账号 ID + 成片 SHA-256」对照已存草稿、已发布记录与上次回执，一致则跳过。超时、掉线、媒体已选中或状态不明先核查，不盲目重试；不把登录成功当作重试授权。仅对已单独验收且明确获当次授权的平台逐条低并发推进；单项异常停止该项，记录平台、账号、成片、状态和草稿标识。不允许默认执行批量上传。

## 单批端到端（不自动续批）

- 每次明确启动一批，最多 5 个唯一原帖；新鲜度相近时优先核实回复、引用的必要上下文，其次原创；无独立观点、无法核验、已制作或已上传则跳过，不凑数。入选前检查历史原帖 ID、截图哈希和成片，渠道去重另按平台 + 目标账号 ID + 视频 SHA-256，含曾尝试但结果不明。账号未确认不执行任何线上文件选择。
- 每批用独立 `logs/<批次>/` 保存候选、选题及跳过理由、截图来源、渲染收据、API 用量与耗时。用现有 video-production 校验渲染；不改 V1.0。制作和准备的清单均硬限 1–5 条。发布 JSON 数组每项仅 `video_dir`、`title`（逐字正文片段）和 `tags`。视频号单平台用 `python3 scripts/maitian_prepare.py --batch logs/<批次>/publish-jobs.json --archive logs/<批次>/targets.json --platform channels`。生成 `batch-receipt.json`，统一进入 `awaiting_human_review`；新视频可以本地备草稿物料，但人未审核前不上传。已有回执或中断标记必须人工复核，不重开。
- 使用原站原文与档案对照：回复前导 `@账号` 仅当 API 的可见偏移与原站目标正文共同证明它只属于回复组件时不进入文案；正文里的提及、模型名和链接不得为通过校验而删改。两平台自带校验是本地规则，不等同于平台已经拒绝。被拦的原文和测试视频可供审核，但不能作为可上传工程。
- 自动草稿路径未获确认时，走上述手动选文件交接，不自动上传。风控、验证码、权限异常、上传失败或状态不明，立即停止对应平台整个队列，保留证据及材料，不重试、不转备用账号、不换入口继续。后续批次需新业务指令。
