---
name: post-screenshot
description: Capture authorized native X post screenshots from existing API links using OpenClaw Browser and produce a locally redacted review copy.
---

1. Reuse existing API data and exact X status URL. Deduplicate by post ID and hash; never overwrite prior evidence or query the provider just to take a screenshot.
2. Follow the [X and Chrome setup guide](../../docs/x-setup.md) for the user's own sign-in and attach consent. Use the browser-automation Skill when available; the guide documents the equivalent CLI. Use a targeted `ai` snapshot on Existing Session and a fresh native ref (rather than assuming Playwright refs). Prefer authorized Chrome Existing Session (profile user); start or verify it, waiting for Chrome's consent if prompted. List tabs only to find the target. Reuse the exact target or open the URL yourself in a dedicated tab; do not inspect unrelated tabs. Never bypass login, access limits or security policy.
3. Use a snapshot with fresh refs to identify the matching article from author, exact URL, and text. Wait for the original image and required quote/reply context. Screenshot that article by its current ref (not a CSS selector). Check pixels, not only the accessibility label: avatar, native verification badge if actually present,正文, media and context must be visible. Never add a missing badge. Chrome MCP may scroll the article under X's sticky heading. If confirmed by hit testing, temporarily hide only the occluding page chrome outside the article, recapture, and restore the heading immediately; do not alter post DOM. This recovery was verified on an original post.
4. Prefer one element capture, even if taller than the viewport. If incomplete, consider aligned overlapping viewport segments at fixed zoom/device scale; remove only verified duplicate rows and chrome, and verify all seams against source segments. Long-post stitching is not yet validated; ambiguous seams or missing text mean stop. If the page loads but targeting fails, preserve only scoped target HTML internally (strip scripts and unrelated account data); distinguish navigation, targeting and stitching failures. Never substitute a drawn card.
5. Save original_screenshot.png, compliance_screenshot.png and source.json under raw/post-screenshot/<post-id>/. Original is internal only. Record exact URL, UTC capture time, method, SHA-256, media/context, mask regions and whether stitched. Use existing Python/Pillow for soft-edge Gaussian redaction in a separate copy, and FFprobe for dimensions. Select regions from the actual pixels: QR/mini-program codes, visible links/domains/emails, @ handles, Grok/X chrome, unrelated watermarks and promotion. Keep post wording, product names, author display attribution and genuine rights notices; if a watermark is a rights notice, leave it and flag for review rather than removing attribution. Inspect text and images at full size for missed details. Only share the redacted preview; human approval and rights review remain necessary before publishing.
6. Verification scope: one original with a real badge and one photo; no quote/reply, stitching or batch validation yet.

## 国内平台审核版：截图合规模糊规范

**统一入口：只做原生帖子主体截图。** 截不到就报告阻塞，不生成重绘资料卡。内部原图不做模糊，处理版独立保存。以本次通过验收的单条样片为基准；不把尚未验证的长图和批量流程标成已通过。

### 必须模糊

1. 所有二维码和小程序码，包括海报、配图和视频帧角落，以及旁边「微信扫一扫」「扫码进入」等提示。重度高斯模糊至无法识别；可检测时再验证不能扫出，不只看轮廓。
2. 所有外链、域名、邮箱：包括 `http://`、`https://`、`t.co/…`、`github.com/…`、`arxiv.org/…`、`youtube.com/…`，以及带 `.com`、`.org`、`.io`、`.ai`、`.xyz`、`.eth` 等后缀的网址和邮箱。
3. 主帖、引用、回复以及内嵌图/视频中的所有 `@账号`，包括作者自己的 `@AIPMAndy`、`@grok`；遮住第三方导流水印，如 `BBsee.com`、`@xxx`。如果水印同时是必要权利标识，不自行抹除或交付，标记待版权审核。
4. 所有 Grok 相关元素：圆形头像、`Grok` / `GrokBot`、`@grok`、「翻译自 / 显示翻译」左侧和回复行右侧的 `Ø` 图标。
5. 所有 X 平台标识、正文中指代平台的 X（如「逛 X」「在 X 上」「刷 X」「X 会员」「X 账号」）和「推广」按钮；检查页面右上角及内嵌素材。
6. 明显站外引流与指定敏感项：引导私信、加微、群名等站外导流话术；如「反日」「反中」等指定敏感词；非主题相关的二手平台商品截图。若处理会改变原意、抹掉必要上下文或实际只是规避平台规则，停止交付，交人工审核。

### 必须保留

- 产品和工具名：GPT、Gemini、Claude、Codex、Antigravity、DeepSeek、Qwen、GitHub（单独名称，非 URL）、Obsidian、Chrome、Notion、Namecheap、Cloudflare、AMD、Tesla／特斯拉、NVIDIA 等；明确列为遮罩项的 Grok / GrokBot 除外。
- 团队、公司与机构名：OpenAI、Anthropic、Google、DeepMind、SpaceX、Lexifina 团队等；按语义识别，不因包含字母 X 而模糊。
- 普通文件名和符号：`config.toml`、`GEMINI.md`、`llama.cpp`、乘号 `×`（如「AI × 身心」）、红叉 `❌`、型号或名称里的 X（如 `Room X.8`）。
- 保留原生排版、原文可读部分、头像、作者显示名、真实蓝标和必要权利标识；原始链接与证据在内部来源记录中保存。

### 操作与交付

- 只用柔边高斯模糊，遮罩贴紧目标，不殃及相邻正常文字；禁用黑块、涂鸦笔和粗马赛克。坐标按当张图片确定，不复用样片坐标。
- 未截全的长帖先拼后糊：固定缩放和横向边界，保留可校验重叠；上下拼接时裁掉重复内容和底部导航，核对每条接缝，没有漏行或重复。无法验证完整就不出图。
- 成图、封面、视频不得添加站外引流角标；左下角如需署名，只能用 `| AI酋长Andy`，不得出现 `X：@AIPMAndy`。
- 发图前按顺序检查：① 右上角 X 标和「推广」；② 翻译区左侧和回复行右侧的 Ø；③ 所有 @账号、链接、域名、邮箱；④ 图片/海报角落的二维码、小程序码及旁边提示；⑤ 产品名和团队名未被误糊。另扫一遍内嵌水印、引流和敏感项，检查遮罩边缘及长图接缝。通过后仅交付处理版供人工审核，不承诺平台通过，不自动发布。

### 修复已发现的误模糊（不重采）

- 先校验旧 `source.json` 绑定的原生原图哈希；包括父帖时一并校验其原图。遮罩坐标**分别以各自原图为准**，先遮罩，后按原先已核验的截取范围拼合。不要拿父帖拼入后的坐标到回复原图上套用，也不使用覆盖作者整行的框。
- 柔边会外扩，显示名、蓝标、头像和对应正文须逐区比对。对显示名及蓝标可做原图与处理图同一区域逐像素比对，再目检。只遮本帖实际账号、Grok/X 标识等命中项，不误遮署名或品牌名。
- 在 `raw/post-screenshot/<ID>/revisions/<revision>/` 另存原图副本、处理版和 `source.json`；修订字段、坐标基准、旧处理版哈希和本次哈希都记录。原图与旧派生物不覆盖；重新渲染只为这条被判不合格的派生物，另开成片 ID，不重做其他已通过条目。修订图的原图与父帖原图哈希必须等于历史存证。
