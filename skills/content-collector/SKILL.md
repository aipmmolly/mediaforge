---
name: content-collector
description: Collect verified public X posts through authorized sources; select and deduplicate candidates for native X screenshots.
---

# MediaForge X 内容采集

1. 从授权来源取得真实原文、原帖详情链接、带时区的发布时间、核验时间和证据。目标 @AIPMAndy；覆盖原创、回复、引用。只用明确获准的接口或用户提供的原帖资料，不用 Grok、未公开端点或镜像绕开拦截；默认不使用付费 API。用户明确授权 TwitterAPI.io 时，只消费已批准的已有 Credits，不购买、不充值、不订阅。TwitterAPI.io 是第三方数据服务，不是 X 官方 API；来源可信度和使用权不能因有 Key 就省略核对。访问受阻则明确记载，转入人工导入，不能称为空时间线。
2. 按同目录 PROMPT.md 选 3–5 条，证据不足就少选或不选。原文逐字保留；回复/引用须有上下文来源、作者和准确摘录。原站截图另存 raw/，禁止以重绘卡替代。
3. 校验候选的原文、来源、24 小时窗口和上下文；同一帖兼具两种关系时同时记录 reply、quote。
4. 选中候选转交 `../post-screenshot/SKILL.md`。不再调用旧离线卡片渲染入口，不生成重绘资料卡；原生截图受阻就报告。
5. 仅下述显式子命令调用 TwitterAPI.io；不生成视频或发布。历史卡片仅留档，不作新素材。

## TwitterAPI.io 首轮限额接入

- 不安装供应商 Skill、不另造渲染器。现有 `scripts/content_collector.py` 增加只读子命令；认证头 `X-API-Key`。通过 `secrets.request` 安全录入 `TWITTERAPI_IO_API_KEY`，仅允许 `api.twitterapi.io`；使用已启用的 Gateway Protected HTTPS egress。仅 `gateway_exec` 能注入占位符，原生 shell 不支持。新存密钥需新一轮执行快照，重启按 Gateway 受监督流程；无密钥/代理则停止，严禁明文 fallback 或打印环境变量。
- 明确预算：1页搜索、最多20条目标帖；仅1次≤3个父帖 ID 的补查；余额前后各1次，总计最多4个API请求。免费账户请求间隔至少6秒。无自动翻页、无自动重试、无登录/发帖/监控/购买；429/401/402/不明响应立即停止。
- 搜索使用 `from:AIPMAndy since_time:<UTC秒> until_time:<UTC秒> -filter:retweets`、`queryType=Latest`，不排除回复。结果在本地再次核对作者、UTC半开24小时窗、ID及转发标记；最多20条，has_next_page只记载不跟进，不能声称全量覆盖。
- 所有命令的 `RUN` 必须是同一个工作区 `logs/` 子目录：
  1. `python3 scripts/content_collector.py twitterapi-fetch RUN`：先 `/oapi/my/info` 记余额，低于1000 Credits保留线不采集；再 `/twitter/tweet/advanced_search` 取一页，保存 `search.json`、`targets.json`、`usage.json`。
  2. 先审阅原始候选及内嵌 quoted_tweet，再按需要 `python3 scripts/content_collector.py twitterapi-context RUN --ids 父帖ID1,父帖ID2`；只允许当前候选缺失的直接父帖ID，调用 `/twitter/tweets` 一次。缺少引用源时排除该候选，不瞎补链接。
  3. `python3 scripts/content_collector.py twitterapi-balance-after RUN`：记末次余额与账户余额差，不冒称逐项账单或完全归因于本任务。余额查询自身可能适用通用成功请求最低15 Credits；以账单为准。
  4. `python3 scripts/content_collector.py twitterapi-export RUN`：离线转换、复用原校验，输出 `candidates.json` 与 `ineligible.json`，不自动选择或渲染。编辑按 PROMPT.md 选3条写 `selected.json`，记录理由与淘汰依据，然后按 post-screenshot Skill 截取原生帖子。
- 按供应商文档，帖子每条15 Credits、每个成功请求最低15 Credits；20条目标+3条补查预计345 Credits，另有余额查询最低收费可能性，整体估算375 Credits（不是硬性计费保证）。初始额度不预设；实际前后余额来自API，不能凭估算写成实耗或实余。文档：`https://docs.twitterapi.io/pricing`、`/api-reference/endpoint/get_my_info`。
- 网络请求前先写入 ledger，缓存命中不再请求；同RUN某次请求结果不明时禁止重试，先核对，避免重复扣费。全局文件锁防止同时跑两次；意外退出残留锁时先检查进程与ledger，不自动删锁重跑。
- 余额保留线依据接口回报的充值与赠送额度之和。实测 `/oapi/my/info` 返回 `recharge_credits` 与 `total_bonus_credits`；前者为 0 不能判定没有额度。未返回的字段记为 null，不能当成确认的 0；若合计仍低于保留线且与 Dashboard 不符，由账户所有者核对，不绕过保留线。前后余额差是观测值，不能替代供应商明细账单。
- 原始响应本地留证；候选记录保留供应商返回的正文，evidence标明第三方返回、未经独立X页面复核。供应商可能省略回复开头的@提及，不能自行添加为“原文”。上下文excerpt为最多600字的原文片段，不冒充全文；正文超过现有1800字则拒绝，不截断。
