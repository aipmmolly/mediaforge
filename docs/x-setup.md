# 第一次连接 X：自己登录，再让 Agent 截图

**采集数据和截图是两个入口。** TwitterAPI.io 找帖子、读取原文，不负责原站截图；Chrome Existing Session 负责截图，不需要 TwitterAPI.io Key。已有真实帖子链接时，先跳过 API 配置，直接验收一条。

## 1. 可选：用第三方 API 找帖子

1. 由使用者本人打开 [TwitterAPI.io 注册入口](https://twitterapi.io/) 并完成注册和验证；进入 [Dashboard](https://twitterapi.io/dashboard) 检查赠送余额（Bonus Credits）并创建自己的 API Key。供应商提供符合条件的新账号免费起步额度；资格、数额和有效期以其当前规则和 Dashboard 为准。**不要充值来做首次验收。**
2. 只在 OpenClaw 的受保护密钥输入界面填写 Key，命名为 `TWITTERAPI_IO_API_KEY`；限定出站主机 `api.twitterapi.io`。可让 Agent 发起 `secrets.request` 安全输入，用户自己在界面填写；不把 Key 发到聊天、写进仓库或传给第三方。如果当前 Agent/部署没有 Gateway Protected HTTPS egress 或 `gateway_exec`，跳过 API，用用户提供的已核验原帖资料。不要把明文环境变量当后备路径。
3. 告诉 Agent 当次预算和授权，由它按 [采集 Skill](../skills/content-collector/SKILL.md) 执行一页限额流程。首次余额总和低于脚本保留线时停，自己在 Dashboard 核对 Bonus 与 Recharge，不充值、不自动重试。

## 2. 用户自己连接已登录的 Chrome

1. 使用运行 OpenClaw 浏览器的那台电脑上的 **Google Chrome 144+**；如果 Gateway 在远端，确认 Agent 使用连接到这台电脑的已授权浏览器节点，而非远端托管 Chrome。用 **同一个 Chrome 配置**打开 [X 登录页](https://x.com/i/flow/login)，用户本人完成登录和验证码；不要把密码或 Cookie 给 Agent。先手动打开一条有权限访问的公开详情页，复制 `https://x.com/作者/status/帖子ID`。
2. 用户在同一个 Chrome 的地址栏打开 `chrome://inspect/#remote-debugging`，启用远程调试并保留 Chrome 运行。不要把调试端口开放到公网。仅在自己发起的连接出现确认框时点「允许」。参见 [OpenClaw Existing Session 官方说明](https://docs.openclaw.ai/tools/browser/existing-session)。
3. Agent 选 `profile: "user"`，不要选独立的 `openclaw` 托管配置。使用 Browser 的 start/status/open/snapshot/screenshot；本机 CLI 等价方法如下：

```sh
openclaw browser --browser-profile user start
openclaw browser --browser-profile user status
# 把 URL 替换成你刚才能打开的原帖详情链接
openclaw browser --browser-profile user --json open 'https://x.com/作者/status/帖子ID'
# 把 TAB 替换成上一步 suggestedTargetId（如 t11，不使用示例值）
openclaw browser --browser-profile user snapshot --format ai --urls --target-id 'TAB'
# 把 REF 替换成当前快照里经核对的目标帖子主体 ref
openclaw browser --browser-profile user screenshot --ref 'REF' 'TAB'
```

状态应为 `running: true`、`transport: chrome-mcp`。截图命令返回存放路径；打开文件核查实际像素，确认是目标帖主体、正文图文完整，并按 [截图 Skill](../skills/post-screenshot/SKILL.md) 留存原图和处理版。不要抄示例 ref；若 ref 过期，在同一 tab 重新快照一次。没找到主体 ref，或截图被遮挡/截断，不声称成功。

## 3. 截不了时，按失败阶段处理

- **连不上 Chrome / 等待超时**：查看 `openclaw browser doctor`、Chrome 版本、运行主机和连接确认。仅在确认浏览器确实未连接后重新启动连接；不关 SSRF、不改 DNS。独立的浏览器账号未登录不等于 Existing Session 未登录。
- **X 原帖没加载 / 受限**：先由用户在同一个 Chrome 确认链接和账号访问权限。登录、2FA 由用户完成；遇验证码、平台限流、政策拒绝或删帖，停止自动操作，不反复尝试或换镜像。
- **用户正常可见，但 Agent 无法连接或取图**：用户可在自己的正常 Chrome 页面手动截下原生帖子主体（只含授权帖图文，无无关标签页或私信），把 PNG 交给 Agent。保留原帖链接、正文和采集时间；这是手动原站截图，不是重绘。按截图 Skill 处理后，若只想做视频，把处理版放 `processed/` 并执行：

```sh
.venv/bin/python scripts/video_production.py --screenshots processed/reviewed-compliance.png
```

要继续麦田备稿，仍需完整原帖存证及 SHA-256（见 [步骤 4–5](agent-quickstart.md#4-截图处理渲染)）；不要把无来源的普通 PNG 当成原生证据。默认不登录麦田、不上传；真要上传，由操作者自己登录视频号并按 [麦田说明](maitian-batch-upload.md) 确认账号和授权。
