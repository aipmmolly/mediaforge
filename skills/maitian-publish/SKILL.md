---
name: maitian-publish
description: Prepare and upload explicitly authorized MediaForge videos using Maitian direct; verify Channels compose pages and wait for human confirmation between batches, never publish.
---

# 麦田 direct · 视频号上传队列

1. 读 [PROMPT.md](PROMPT.md) 及 [队列命令](../mediaforge-pipeline/queue.md)。生产仅入池，手动「更新 N 条」只登记待办；**「全部上传」才纳入所有待上传素材并处理队列**。上传批最多 5 条，逐条执行，上一批已交接且用户确认、满足批次间隔再继续。
2. 以成片 `qa.json` → 原生处理版哈希 → `source.json` → 原文档案核对身份、正文和附言，不把父帖/被引文字当原文。执行：
   ```sh
   python3 scripts/maitian_prepare.py VIDEO_DIR --archive TARGETS --title 原文短标题 --tags 标签1 标签2 标签3 --platform channels
   ```
   该工具复用现有麦田 `make-publish`、`validate`，产物在隔离的 `output/maitian-prep/`。已校验的单条工程用队列 `attach` 绑定。原文失败不能删链接、替换词或擅自用摘要；个别条目只有当次明确批准才准走摘要例外，原档保留。仅本地校验通过不是线上上传。
3. **复用会话和去重。** 用 `python3 scripts/maitian_prepare.py --workbench-check PROJECT` 只读体检。核对麦田 direct 配置的 Profile、监听进程和调试端口与历史成功记录一致；不启动替代 Profile、不动 Cookie。工作台 HTTP 200 不证明登录；同一实例官方后台也跳登录时才请用户在原窗口扫码。必须从官方界面核对账号稳定 ID（不是仅昵称），检查已发布作品、完整草稿列表、打开的发表页和历史尝试；顶层 DOM 为空不是无结果，注意同源 iframe / wujie Shadow DOM。
4. **实传与回读。** 只在该账号的空白发表动态页执行；每条独立标签页。通过稳定入口 `python3 scripts/maitian_channels_upload.py upload --batch BATCH --post ID --gate GATE.json`：工具先检查空白页、落 `before-upload`，才调用麦田视频号适配器 `fill`；不要走侧栏、`hub run/plan/submit/daemon`。只在真实上传完成、视频可预览、原文/标题/标签全量回读一致、唯一发表按钮可用且不定时时，记 `compose_ready`。保留标签页等待本人发表，不点保存草稿、发表、审核上线或定时。历史保存草稿曾出现正文和标签重复；不要把保存/重开作为发表页标准流程，也不要在已填页重复调用 `fill`。
5. **暂停与继续。** 如遇风控、账号/权限异常、验证码、表单不一致、上传失败或不明，暂停全队列，不自动重试或改账号。已调用选文件的条目，只能在原页只读核对（`python3 scripts/maitian_channels_upload.py verify --batch BATCH --post ID`），不重传。逐条报告成功和拦截原因，等待本批明确确认。发表页关闭后不保证能恢复，不等于已有持久草稿。
