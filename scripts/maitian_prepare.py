#!/usr/bin/env python3
"""MediaForge adapter for local Maitian preparation and direct workbench checks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MAITIAN = Path(os.environ.get("MAITIAN_HOME", "~/maitian")).expanduser().resolve()
OUT = ROOT / "output/maitian-prep"


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def local(p):
    q = (ROOT / p).resolve(strict=True)
    if not q.is_relative_to(ROOT):
        raise ValueError("输入必须在工作区内")
    return q


def visible_text(post):
    text = post["text"]
    # Only omit a single, structurally verified, non-visible attachment URL.
    # Never strip an ordinary link, rewrite a model name, or guess boundaries.
    media = (post.get("entities") or {}).get("media") or []
    visible = post.get("displayTextRange")
    if len(media) == 1 and isinstance(visible, list) and len(visible) == 2 and visible[0] == 0:
        end = visible[1]
        if type(end) is int and 0 < end < len(text):
            token = media[0].get("url")
            if token and text[end:] == " " + token and media[0].get("indices") == [end + 1, len(text)]:
                return text[:end]
    return text


FIELDS = {"douyin": "title", "channels": "shortTitle"}
MAX_BATCH = 5
STOP_PLATFORM_ON = ("risk_control", "captcha", "permission_error", "upload_failed", "unknown_result")

# Use the installed workbench's own doctor action, not hub run (which has
# post-fill submission hooks). Keep its database and HTTP listener isolated.
WORKBENCH_CHECK = r"""
import http from 'node:http';
import { once } from 'node:events';
import { config } from './src/feishu.mjs';
import { mode } from './src/driver.mjs';
if (mode !== 'direct' || (config.disabled || []).includes('channels'))
  throw Error('需使用现有 direct 配置，且视频号必须启用');
const cookie = config.web?.key ? { cookie: 'mt_key=' + config.web.key } : {};
const { startWeb } = await import('./src/web.mjs');
const listen = http.Server.prototype.listen;
const log = console.log;
let server;
try {
  http.Server.prototype.listen = function (port, host, cb) {
    if (host !== '0.0.0.0') throw Error('未知工作台监听行为，停止');
    return listen.call(this, 0, '127.0.0.1', cb);
  };
  // The upstream listening message contains the workbench access key.
  console.log = line => { if (!String(line).startsWith('麦田网页：')) log(line); };
  server = startWeb();
  await once(server, 'listening');
} finally { http.Server.prototype.listen = listen; console.log = log; }
try {
  const addr = server.address();
  if (addr.address !== '127.0.0.1') throw Error('拒绝非回环监听');
  const base = 'http://127.0.0.1:' + addr.port;
  const req = (route, options = {}) => fetch(base + route, {
    ...options, headers: { ...cookie, ...options.headers }, signal: AbortSignal.timeout(5000),
    redirect: 'error',
  });
  const home = await req('/');
  if (!home.ok) throw Error('工作台首页 HTTP ' + home.status);
  await home.arrayBuffer();
  const start = await req('/api/action', { method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ type: 'doctor', platform: 'channels' }) });
  if (!start.ok || !(await start.json()).ok) throw Error('视频号体检未启动，HTTP ' + start.status);
  for (let i = 0; i < 60; i++) {
    await new Promise(r => setTimeout(r, 1000));
    const response = await req('/api/overview');
    if (!response.ok) throw Error('工作台概览 HTTP ' + response.status);
    const data = await response.json();
    if (data.driver !== 'direct') throw Error('工作台未报告 direct');
    const action = data.actions.find(a => a.type === 'doctor' && a.platform === 'channels');
    const channels = data.health.platforms.find(p => p.id === 'channels');
    if (action?.done) {
      console.log(JSON.stringify({driver: mode, workbench_http: home.status,
        logged_in: action.ok && channels?.state === 'ok',
        reason: channels?.reason || (!action.ok ? action.tail : ''),
        uploaded: false, published: false}));
      break;
    }
    if (i === 59) throw Error('视频号体检超时；未重试');
  }
} finally { server.closeAllConnections(); await new Promise(r => server.close(r)); }
"""


def workbench_check(project_arg):
    project = local(project_arg)
    if project.parent != OUT.resolve():
        raise ValueError("需要 output/maitian-prep 下的单条工程")
    prev = load(local(project / "receipt.json"))
    identity = prev["identity"]
    video = local(project / "成片.mp4")
    body = local(project / ("摘要.txt" if identity.get("body_kind") == "approved_summary" else "原文.txt")).read_text(encoding="utf-8")
    if (prev["status"] != "local_ready" or sha(video) != identity["video_sha256"]
            or hashlib.sha256(body.encode()).hexdigest() != identity["body_sha256"]
            or not exact_project(load(local(project / "publish.json")), identity["title"], body,
                                 identity["tags"], ("channels",))):
        raise ValueError("视频号工程、原文或成片与备稿回执不符")
    env = {k: v for k, v in os.environ.items()
           if k not in ("MAITIAN_CONFIG", "HUB_DRIVER", "NODE_OPTIONS")}
    with tempfile.TemporaryDirectory(prefix="mediaforge-maitian-") as temp:
        env.update(MAITIAN_DB=str(Path(temp) / "hub.db"), HUB_NO_WEB="1")
        r = subprocess.run(["node", "--input-type=module", "-e", WORKBENCH_CHECK],
                           cwd=MAITIAN, env=env, capture_output=True, text=True, timeout=90)
    if r.returncode or not r.stdout.strip():
        raise ValueError("麦田工作台体检失败：" + (r.stderr.strip().splitlines() or ["无输出"])[0])
    result = json.loads(r.stdout.strip().splitlines()[-1])
    print(json.dumps({**result, "platform": "channels", "project": str(project.relative_to(ROOT)),
                      "video": str(video), "title": identity["title"], "body": body,
                      "tags": identity["tags"], "upload_mode": "preflight_only",
                      "max_batch": MAX_BATCH, "stop_platform_on": STOP_PLATFORM_ON,
                      "automatic_retry": False}, ensure_ascii=False))
    return 0 if result["logged_in"] else 1


def exact_project(data, title, body, tags, selected):
    platforms = data["platforms"]
    return (set(platforms) == set(selected) and "schedule" not in data and
            data["video"] == "成片.mp4" and
            all(platforms[k]["body"] == body and platforms[k]["topics"] == tags and
                platforms[k][FIELDS[k]] == title and not platforms[k].get("skip")
                for k in selected))


def video_evidence(folder):
    video, qa = local(folder / "video.mp4"), load(local(folder / "qa.json"))
    if qa.get("status") != "pass" or sha(video) != qa.get("video_sha256"):
        raise ValueError("视频未通过既有 QA 或哈希不符；本工具不替代人工验收")
    shot = local(qa["inputs"]["screenshot"])
    if not shot.is_relative_to(ROOT / "raw/post-screenshot") or shot.name != "compliance_screenshot.png":
        raise ValueError("缺少可自动核对的原生截图存证；不按视频名猜测原文")
    src = load(local(shot.with_name("source.json")))
    if sha(shot) != qa["signature"]["inputs_sha256"]["screenshot"] or sha(shot) != src["compliance_sha256"]:
        raise ValueError("处理版截图哈希不符")
    pid = src["post_id"]
    url = f"https://x.com/AIPMAndy/status/{pid}"
    if not isinstance(pid, str) or not re.fullmatch(r"[0-9]{5,30}", pid) or src["url"] != url:
        raise ValueError("原帖 ID 或作者不一致")
    canonical = ROOT / "raw/post-screenshot" / pid
    revision = shot.parent.parent == canonical / "revisions" and re.fullmatch(r"[a-z0-9-]{1,48}", shot.parent.name)
    if shot.parent != canonical and not revision:
        raise ValueError("原帖 ID 或存证目录不一致")
    if revision:
        original_hash = src.get("original_sha256")
        if (not original_hash or sha(local(shot.with_name("original_screenshot.png"))) != original_hash
                or sha(local(canonical / "original_screenshot.png")) != original_hash):
            raise ValueError("修订版原始存证与历史原图不一致")
        parent_hash = src.get("parent_original_sha256")
        if parent_hash and (sha(local(shot.with_name("parent_original.png"))) != parent_hash
                            or sha(local(canonical / "parent_original.png")) != parent_hash):
            raise ValueError("修订版父帖存证与历史原图不一致")
    return video, qa, src, pid, url


def prepare(a):
    video, qa, src, pid, url = video_evidence(local(a.video_dir))
    platforms = (a.platform,) if a.platform else tuple(FIELDS)
    matches = [t for t in load(local(a.archive)) if t.get("id") == pid and t.get("url") == url]
    if len(matches) != 1:
        raise ValueError("原文匹配不是唯一记录")
    post = matches[0]
    if post["author"]["userName"].casefold() != "aipmandy" or post.get("isRetweet"):
        raise ValueError("存档未确认是 Andy 的原帖、回复或引用")
    if any(bool(post.get(api)) != bool(src.get(evidence)) for api, evidence in
           (("isReply", "is_reply"), ("isQuote", "is_quote"))):
        raise ValueError("存档与截图的回复/引用关系不一致")
    body = visible_text(post)
    native = src.get("native_body")
    boundary = post.get("displayTextRange")
    if native is not None and native != body:
        # Reply-to mentions are platform UI, not part of visible tweetText.
        if (post.get("isReply") and isinstance(boundary, list) and len(boundary) == 2
                and type(boundary[0]) is int and 0 < boundary[0] < len(body)
                and re.fullmatch(r"(?:@[A-Za-z0-9_]+ )+", body[:boundary[0]])
                and body[boundary[0]:] == native):
            body = native
        elif body.startswith(native + "\nhttps://t.co/"):
            # A real link card is not an attachment. Keep the archived link
            # and let Maitian report the platform-specific validation error.
            pass
        else:
            raise ValueError("原站可见正文与留档不一致；不猜测或改写")
    if (not body or body != body.strip() or "\r" in body or any(line.rstrip() != line for line in body.split("\n"))
            or re.search(r"(?m)^(?:## |\*\*[^*\n]+：\*\*|> 定时发布：)", body)):
        raise ValueError("正文不适合麦田 Markdown 解析，须人工核对，不能改写")
    if "\n" in a.title or "\r" in a.title or not 6 <= len(a.title) <= 16 or a.title not in body:
        raise ValueError("标题须是原文中连续的 6–16 字")
    if (not 3 <= len(a.tags) <= 5 or len({x.casefold() for x in a.tags}) != len(a.tags)
            or not all(re.fullmatch(r"[^\W_]{1,24}", x) for x in a.tags)):
        raise ValueError("需要 3–5 个互异且无空格的中英文或数字话题")
    original_body = body
    if a.approved_summary:
        if a.platform != "channels":
            raise ValueError("摘要例外仅用于用户明确批准的视频号单条备稿")
        summary = local(a.approved_summary)
        if not summary.is_relative_to(ROOT / "logs"):
            raise ValueError("摘要与授权证据须保存在 logs")
        summary_data = load(summary)
        if (summary_data.get("post_id") != pid or not summary_data.get("authorization_note")
                or not summary_data["text"].startswith("原帖摘要：")
                or not 8 <= len(summary_data["text"]) <= 1000
                or any(c in summary_data["text"] for c in ("\n", "\r"))):
            raise ValueError("摘要授权记录或格式不符")
        body = summary_data["text"]
    config = load(MAITIAN / "config.json")
    root = Path(config["rootPath"]).expanduser().resolve()
    out = OUT.resolve()
    if not out.is_relative_to(ROOT / "output") or out.is_relative_to(root) or root.is_relative_to(out):
        raise ValueError("备稿位置不得与麦田监控目录重叠")
    if (MAITIAN / "src/make-publish.local.mjs").exists():
        raise ValueError("存在本地生成钩子，须先审查其副作用")
    if not shutil.which("node"):
        raise ValueError("缺少 node")
    out.mkdir(parents=True, exist_ok=True)
    project = out / (pid + "-" + qa["video_sha256"][:20] + ("-" + a.platform if a.platform else ""))
    identity = dict(post_id=pid, video_sha256=qa["video_sha256"], url=url, title=a.title, tags=a.tags,
                    body_sha256=hashlib.sha256(body.encode()).hexdigest())
    if a.approved_summary:
        identity.update(body_kind="approved_summary", original_body_sha256=hashlib.sha256(original_body.encode()).hexdigest(),
                        summary_evidence=str(summary.relative_to(ROOT)))
        project = project.with_name(project.name + "-summary-" + identity["body_sha256"][:12])
    receipt = project / "receipt.json"
    if project.exists():
        if project.is_symlink() or not receipt.is_file():
            raise ValueError("备稿存在但无完整回执；先人工核对，不重跑")
        prev = load(receipt)
        if prev["identity"] != identity or sha(project / "成片.mp4") != qa["video_sha256"]:
            raise ValueError("同一成片已备稿但素材或参数有异；不覆盖")
        if prev["status"] == "local_ready" and not exact_project(load(project / "publish.json"), a.title, body, a.tags, platforms):
            raise ValueError("已有工程与存证不符；不复用")
        print(json.dumps({**prev, "reused": True}, ensure_ascii=False))
        return 0 if prev["status"] == "local_ready" else 1
    project.mkdir(mode=0o700)
    shutil.copyfile(video, project / "成片.mp4")
    if sha(project / "成片.mp4") != qa["video_sha256"]:
        raise ValueError("复制期间视频发生变化")
    (project / "原文.txt").write_text(original_body, encoding="utf-8")
    if a.approved_summary:
        (project / "摘要.txt").write_text(body, encoding="utf-8")
    tags = " ".join("#" + x for x in a.tags)
    md = project / "发布素材.md"
    sections = {"douyin": ("抖音", "标题", "正文"), "channels": ("视频号", "短标题", "描述")}
    md.write_text(f"# {a.title}\n" + "".join(
        f"\n## {sections[k][0]}\n**{sections[k][1]}：**\n{a.title}\n**{sections[k][2]}：**\n{body}\n{tags}\n"
        for k in platforms), encoding="utf-8")
    logs, codes = [], []
    try:
        env = {k: v for k, v in os.environ.items()
               if k not in ("PUBLISH_REQUIRE_TAG", "MAITIAN_CONFIG", "NODE_OPTIONS")}
        for command in (["src/make-publish.mjs", md, project], ["src/validate.mjs", project]):
            r = subprocess.run(["node", *command], cwd=MAITIAN, env=env, capture_output=True, text=True, timeout=30)
            logs.append(r.stdout + r.stderr)
            codes.append(r.returncode)
            if not (project / "publish.json").is_file():
                break
        data = load(project / "publish.json")
        exact = exact_project(data, a.title, body, a.tags, platforms)
        if not exact:
            logs.append("生成结果的正文、话题、标题、视频或目标范围不一致")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        exact = False
        logs.append(str(e))
    ok = exact and codes == [0, 0]
    if not ok and (project / "publish.json").is_file():
        (project / "publish.json").rename(project / "publish.rejected.json")
    (project / "validation.log").write_text("\n".join(logs), encoding="utf-8")
    record = dict(status="local_ready" if ok else "blocked_local_validation", directory=str(project.relative_to(ROOT)),
                  identity=identity, exact_body_and_platforms=exact, tool_exit_codes=codes, uploaded=False)
    receipt.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False))
    return 0 if ok else 1


def batch(manifest, archive, platform):
    jobs = load(manifest)
    if not isinstance(jobs, list) or not 1 <= len(jobs) <= MAX_BATCH:
        raise ValueError("单批只能含 1–5 条，不拆开自动续批")
    if not all(isinstance(j, dict) and set(j) == {"video_dir", "title", "tags"}
               and isinstance(j["video_dir"], str) and isinstance(j["title"], str)
               and isinstance(j["tags"], list) and all(isinstance(t, str) for t in j["tags"]) for j in jobs):
        raise ValueError("批次项必须仅包含 video_dir、title、tags")
    evidence = [video_evidence(local(j["video_dir"])) for j in jobs]
    if len({e[3] for e in evidence}) != len(jobs) or len({e[1]["video_sha256"] for e in evidence}) != len(jobs):
        raise ValueError("批次有重复原帖或成片 SHA-256")
    lock = manifest.with_name("batch-in-progress.json")
    receipt = manifest.with_name("batch-receipt.json")
    if receipt.exists() or lock.exists():
        raise ValueError("已有审核回执或中断记录；先核验，不重跑或自动开启下一批")
    records = []
    with lock.open("x", encoding="utf-8") as f:
        f.write(json.dumps({"platform": platform, "state": "preparing_local", "count": len(jobs)}) + "\n")
    for j, e in zip(jobs, evidence):
        args = [sys.executable, __file__, j["video_dir"], "--platform", platform,
                "--archive", archive, "--title", j["title"], "--tags", *j["tags"]]
        r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
        data = json.loads((r.stdout or r.stderr).splitlines()[-1])
        records.append({**data, "post_id": e[3], "video_sha256": e[1]["video_sha256"]})
    result = {"state": "awaiting_human_review", "platform": platform,
              "upload_mode": "manual_only", "uploaded": False,
              "stop_platform_on": STOP_PLATFORM_ON,
              "automatic_retry": False, "automatic_next_batch": False, "items": records}
    with receipt.open("x", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    lock.unlink()
    print(json.dumps(result, ensure_ascii=False))
    return 1 if any(j["status"] != "local_ready" for j in records) else 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video_dir", nargs="?")
    p.add_argument("--batch", help="工作区 logs 下的 1–5 条备稿清单")
    p.add_argument("--workbench-check", metavar="PROJECT", help="通过麦田工作台 direct 体检并核对单条视频号工程；不上传")
    p.add_argument("--platform", choices=tuple(FIELDS), help="将工程限定到一个平台")
    p.add_argument("--archive", help="工作区内已留存的 TwitterAPI 帖子数组")
    p.add_argument("--title", help="必须逐字摘自可见原文")
    p.add_argument("--tags", nargs="+", help="3–5 个相关话题，不需 #")
    p.add_argument("--approved-summary", help="限用户明确批准的单条视频号摘要，提供本地 JSON 授权证据")
    a = p.parse_args()
    if a.workbench_check:
        if any((a.video_dir, a.batch, a.platform, a.archive, a.title, a.tags, a.approved_summary)):
            p.error("--workbench-check 必须单独使用")
        return workbench_check(a.workbench_check)
    if not a.archive:
        p.error("备稿模式需要 --archive")
    if a.batch:
        if a.video_dir or a.title or a.tags or a.approved_summary or not a.platform:
            p.error("--batch 仅与 --archive、--platform 一起使用")
        manifest = local(a.batch)
        if not manifest.is_relative_to(ROOT / "logs"):
            raise ValueError("批次清单须放在工作区 logs")
        return batch(manifest, a.archive, a.platform)
    if not a.video_dir or not a.title or not a.tags:
        p.error("单条模式需要 video_dir、--title 和 --tags")
    return prepare(a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as e:
        print(json.dumps({"status": "blocked", "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(2)
