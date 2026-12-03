# 状态与回执

新生产和上传任务使用 [持久化队列](queue.md)。

旧 `scripts/mediaforge_pipeline.py` 与 `logs/mediaforge-pipeline/<batch>/state.json` 为历史兼容账本，不用来启动新工作。其 `draft_verified` 仅表示历史上从草稿箱回读成功，不等于新队列的 `compose_ready`；`upload_effect_unknown` 是阻止重复上传的历史证据，保留、不要删除或回填。
