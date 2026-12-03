# 麦田 direct 上传队列

先读 [调度 Skill](../skills/mediaforge-pipeline/SKILL.md) 和 [队列命令](../skills/mediaforge-pipeline/queue.md)。明确授权后才进入上传，每批最多五条；上一批完成回读且用户确认、满足间隔后继续。

将 `MAITIAN_HOME` 指向已有麦田目录，复用已登录的专用 Chrome。核实目标账号稳定 ID、单平台 channels 工程、完整正文及去重记录。部署时先在自己的麦田版本和账号上核验一条。入口依赖麦田的 direct 驱动、chrome-shim 与视频号适配器。

```sh
python3 scripts/maitian_prepare.py --workbench-check PROJECT
python3 scripts/maitian_channels_upload.py upload --batch BATCH --post ID --gate GATE.json
```

GATE 字段见队列文档。入口检查原空白发表页，在选择文件前持久化 `upload_effect_unknown`，再调用适配器 fill。完整核验视频预览、正文、标题、话题和未定时状态后才记 `compose_ready`。独立标签页留给用户发表；不自动保存草稿、提交、定时或发布。不调用 `hub run/plan/submit/daemon`。

结果不明时暂停全队列，只在原页回读，不重传、不换账号：

```sh
python3 scripts/maitian_channels_upload.py verify --batch BATCH --post ID
```

发表页关闭后不保证恢复。历史草稿回执继续用于去重，不能当作新发表页的成功证据。
