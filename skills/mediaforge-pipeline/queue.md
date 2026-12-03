# 生产窗口、素材池与上传队列

唯一运行账本：`logs/mediaforge-queue/state.json`（原子写入与并发锁）。历史 `logs/mediaforge-pipeline/*/state.json`、attempt 日志及草稿回执只作为存证/去重，不用旧 `begin` 启动新业务。所有命令从工作区运行，以下 `Q` 代表 `python3 scripts/mediaforge_queue.py`。

- `Q status`：恢复前先检查开放生产窗口、当前上传批次、素材状态。
- `Q production-start --scheduled --start START --end END`：精确时间带时区，返回 `run` 和实际窗口。手动生产省略 `--scheduled`，加 `--limit N`。有定时水位时向后裁掉重叠区；不允许结算有缺口的窗口。
- `Q register --run RUN --published-at TIME --video VIDEO_DIR --evidence REVIEW --reason 复核结论`：依据真实原帖时间及首中尾复核。迁移已有合格素材时可省略 `--run/--published-at`，但不得省略可信复核证据；不把扫描到的测试视频、素材权利待确认项或同帖不同版本批量标作合格。
- `Q production-close --run RUN --evidence REPORT --reason 结算说明 --complete`：报告记录采集覆盖、逐条结论、异常及成片。只有确认窗口扫描完整，且每个候选有结论才加 `--complete`。
- `Q enqueue POST_ID ...` / `Q enqueue --all`：登记待上传，不操作浏览器；旧尝试或草稿匹配自动标记 `history_hold`，防止跨版本重传。
- `Q attach --post ID --project PROJECT`：绑定麦田已验收的单平台工程。原文无法通过校验时保持原样并报告，不再生成同义替代稿。不把旧摘要授权推及本次。
- `Q authorize --account ID --reason 当次授权和账号证据`：仅「全部上传」等明确授权；把当前待办纳入该账号的队列。重复调用不会解除暂停或跳过人工确认。
- `Q configure --interval SECONDS`：非负秒，默认 0（只代表无额外本地等待，不代表平台允许零等待）。按平台要求设额外间隔，不自行试探频率。间隔从用户确认上一批起算。
- `Q next`：取或恢复当前最多 5 条；在上一批未确认时只返回原批，间隔未到不创建新批。新批不要跨过同一队列的现有批。
- 上传用 [麦田 Skill](../maitian-publish/SKILL.md) 中的稳定入口；它会在一次加锁执行中落盘门禁、调用麦田 direct、写回真实回执。以下底层证据字段供核对和恢复，不是要求另编临时 Shell。`Q before-upload --batch BATCH --post ID --evidence GATE` 须在选择文件前执行。证据：`platform:channels, driver:direct, account_id, post_id, video_sha256, body_sha256, compose_reference`，并由真实检查填写 `account_verified, duplicate_checked, blank_compose_verified: true`。发表页引用用专用 Chrome 的真实 CDP target ID，不能用每个进程重新分配的数字 tab ID。
- `Q verify --batch BATCH --post ID --evidence RECEIPT`：同一上传身份和发表页引用，`status:compose_ready`；`upload_complete, media_preview_present, body_exact, title_exact, topics_exact, publish_button_enabled:true`；`published, scheduled:false`。上传进度、命令成功或编辑器里看到一部分文字均不算。发表页不是持久草稿，交接时请用户保留这些页。
- `Q pause --reason REASON` 暂停全队列；`Q resume --evidence REVIEW --reason REASON` 仅在人工对账后解除，不明上传须先只读核验或人工明确排除。经用户明确批准放弃某条，可用 `Q exclude --batch BATCH --post ID --evidence REVIEW --reason 原因`，排除不算成功，也不能再传该条。
- `Q confirm --batch BATCH --reason 用户确认来源`：仅在真实收到针对当前批的确认后调用；必须完成逐条核验或明确排除。暂停时不能跳过确认。直到队列处理完毕，不自动启动新队列。
