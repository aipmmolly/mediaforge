# 状态与回执

账本只负责本地状态和证据校验，不替代浏览器/麦田或人工授权。开始后固定同一 run，副作用前把目标与凭据核验记入证据；日志不写 Key、Cookie 或登录数据。

```sh
python3 scripts/mediaforge_pipeline.py begin
python3 scripts/mediaforge_pipeline.py status --batch BATCH
python3 scripts/mediaforge_pipeline.py advance --batch BATCH --post ID --stage STAGE --evidence PATH
python3 scripts/mediaforge_pipeline.py block-item --batch BATCH --post ID --reason '实际原因'
python3 scripts/mediaforge_pipeline.py block-platform --batch BATCH --reason '实际原因'
python3 scripts/mediaforge_pipeline.py unblock-platform --batch BATCH --reason '说明已核验的解除条件'
python3 scripts/mediaforge_pipeline.py close --batch BATCH
```

每次推进都需对应 JSON 文件，按顺序：

- `selected`：单帖记录含 `post_id,url,published_at,text,reason`，时间有时区；正文及回复/引用上下文证据另存。
- `native_verified`：规范截图目录中的 `source.json`；原图和处理版 SHA-256 必须一致。
- `rendered_qa_pass`：成片目录的 `qa.json`，工具核对输入截图及 MP4；另存首中尾复核。
- `local_ready`：麦田单条工程 `receipt.json`，绑定同一视频、已通过的 `publish.json`、正文和视频号范围。
- `upload_effect_unknown`：先存本次授权/去重证据，含 `platform: "channels"`、`driver: "direct"`、`account_id`、`post_id`、`video_sha256`，以及经实际核验才设为 true 的 `authorization_confirmed,account_verified,draft_path_verified,duplicate_checked`；记录所查页面/账号证据和时间。然后才操作上传。这也是崩溃后需核实的持久状态。
- `draft_verified`：真实草稿箱回读证据。含同一平台、驱动、账号、帖子与视频哈希，加 `body_sha256`、可区分同名稿的 `draft_reference`、草稿箱回读时间、`status: "unpublished_draft_verified_in_list"`、`media_preview_present: true`、`body_exact: true`、`topics_exact: true`、`published: false`、`scheduled: false`。回执不能只有退出码、`filled` 或 `awaiting_user`；未回读不得设置这些字段。核验用页面只留在本地。

`close` 只用于没有待续跑条目的已交付批次。已存在不明上传时，不重传、不关批且不换账号；只有真实核实草稿后才能推进。已关闭批次的失败保留证据，需用户另行决定补做，不自动续批。
