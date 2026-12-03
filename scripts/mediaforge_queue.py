#!/usr/bin/env python3
"""Persistent MediaForge production windows, material pool and Channels queue."""
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
from pathlib import Path
from uuid import uuid4

from maitian_prepare import exact_project, video_evidence
from mediaforge_pipeline import ROOT, load, path, require, save, sha


def clock():
    return datetime.now(timezone.utc)


def timestamp(value):
    d = datetime.fromisoformat(value)
    require(d.tzinfo is not None, "时间必须带时区")
    return d.astimezone(timezone.utc)


def rel(p):
    return str(p.relative_to(ROOT))


def initial():
    return dict(version=1, pool={}, production={}, watermark=None,
                queue=None, batches={}, interval_seconds=0, events=[])


def historical():
    """Hold by source ID (even if a different revision has a different hash)."""
    found = {}
    for p in (ROOT / "output/maitian-prep").glob("*/channels-draft-receipt.json"):
        r = load(p)
        if r.get("status") == "unpublished_draft_verified_in_list":
            found[r["post_id"]] = rel(p)
    for p in (ROOT / "logs/mediaforge-pipeline").glob("*/state.json"):
        for pid, item in load(p)["items"].items():
            if item["stage"] in ("upload_effect_unknown", "draft_verified"):
                found[pid] = rel(p)
    for p in (ROOT / "logs/mediaforge-pipeline").glob("*/upload-*.jsonl"):
        # Old attempt logs aren't safe to replay, even if the tab has closed.
        if p.stat().st_size:
            found[p.stem.removeprefix("upload-")] = rel(p)
    return found


def project(item, arg):
    d = path(arg)
    r = load(d / "receipt.json")
    i = r["identity"]
    pub = load(d / "publish.json")
    body = pub["platforms"]["channels"]["body"]
    tags = i["tags"]
    require(d.parent == ROOT / "output/maitian-prep" and r["status"] == "local_ready"
            and r["tool_exit_codes"] == [0, 0] and r["exact_body_and_platforms"] is True
            and i["post_id"] == item["post_id"] and i["url"] == item["url"]
            and i["video_sha256"] == item["video_sha256"] == sha(d / "成片.mp4")
            and hashlib.sha256(body.encode()).hexdigest() == i["body_sha256"]
            and 3 <= len(tags) <= 5 and len(set(tags)) == len(tags)
            and exact_project(pub, i["title"], body, tags, ("channels",)),
            "成片、逐字文案、话题或单平台工程校验失败")
    if i.get("body_kind") == "approved_summary":
        require(item.get("approved_summary") == i["summary_evidence"],
                "历史摘要授权不能当作默认原文授权")
    return i


def run(args, s, now):
    op = args.command
    pool = s["pool"]
    q = s["queue"]
    stamp = now.isoformat()
    if op == "status":
        return s
    if op == "configure":
        require(args.interval is not None and args.interval >= 0, "间隔须为非负秒")
        s["interval_seconds"] = args.interval
        return s
    if op == "production-start":
        end = timestamp(args.end)
        supplied = timestamp(args.start)
        require(supplied < end <= now, "无效的半开时间窗")
        kind = "scheduled" if args.scheduled else "manual"
        require(args.limit is None or (kind == "manual" and args.limit > 0), "定时生产不限量；手动 N 必须为正数")
        key = f"{kind}:{supplied.isoformat()}:{end.isoformat()}:{args.limit}"
        if key not in s["production"]:
            start = supplied
            if args.scheduled and s["watermark"]:
                start = max(start, timestamp(s["watermark"]))
            require(start < end, "该窗口已采集完成")
            require(not args.scheduled or not any(x["kind"] == kind and not x.get("closed")
                                                   for x in s["production"].values()),
                    "仍有定时生产窗口未交接；先恢复它")
            s["production"][key] = dict(kind=kind, start=start.isoformat(), end=end.isoformat(),
                                        limit=args.limit, posts=[], closed=False)
        return dict(run=key, **s["production"][key])
    if op == "production-close":
        job = s["production"][args.run]
        require(not job["closed"], "该生产窗口已关闭")
        require(args.reason and args.evidence, "需要结算报告与完成原因")
        if job["kind"] == "scheduled":
            old = timestamp(s["watermark"]) if s["watermark"] else None
            require(not old or timestamp(job["start"]) <= old <= timestamp(job["end"]),
                    "窗口存在缺口，不能跳过水位")
            require(args.complete, "采集不完整不推进水位；保持原窗口续跑")
            s["watermark"] = job["end"]
        job.update(closed=True, report=rel(path(args.evidence)), reason=args.reason)
        return job
    if op == "register":
        d = path(args.video)
        video, qa, src, pid, url = video_evidence(d)
        require(qa.get("checks") and all(qa["checks"].values()) and
                sha(path(Path(qa["inputs"]["screenshot"]).with_name("original_screenshot.png")))
                == src["original_sha256"], "QA 或原图存证未通过")
        require(args.evidence and args.reason, "需要人工/视觉复核记录及结论")
        e = rel(path(args.evidence))
        job = s["production"][args.run] if args.run else None
        if job:
            t = timestamp(args.published_at)
            require(not job["closed"] and timestamp(job["start"]) <= t < timestamp(job["end"]),
                    "原帖不在当前生产窗口")
            require(pid in job["posts"] or job["limit"] is None or len(job["posts"]) < job["limit"],
                    "超过手动生产数量")
        h = sha(video)
        if pid in pool:
            require(pool[pid]["video_sha256"] == h, "同一原帖已有不同版本；先人工核对，不替换")
        else:
            require(not any(x["video_sha256"] == h for x in pool.values()), "成片哈希重复")
            previous = historical().get(pid)
            pool[pid] = dict(post_id=pid, url=url, video=rel(d), video_sha256=h,
                             review=e, review_note=args.reason,
                             status="history_hold" if previous else "available", history=previous)
        if job and pid not in job["posts"]:
            job["posts"].append(pid)
        return pool[pid]
    if op == "attach":
        item = pool[args.post]
        require(item["status"] in ("available", "queued"), "已有上传历史或已开始，不更换工程")
        i = project(item, args.project)
        new = rel(path(args.project))
        require(not item.get("project") or item["project"] == new, "已有别的工程；不覆盖")
        item.update(project=new, body_sha256=i["body_sha256"])
        return item
    if op == "enqueue":
        ids = list(pool) if args.all else args.posts
        require(args.all or ids, "指定 --all 或原帖 ID")
        require(all(p in pool for p in ids), "原帖不在素材池")
        hist = historical()
        for p in ids:
            item = pool[p]
            if item["status"] == "available":
                if p in hist:
                    item.update(status="history_hold", history=hist[p])
                else:
                    item["status"] = "queued"
        return dict(queued=[p for p in ids if pool[p]["status"] == "queued"],
                    excluded={p: pool[p]["status"] for p in ids if pool[p]["status"] != "queued"})
    if op == "authorize":
        require(args.account and args.reason, "需要已核实的账号 ID 与用户授权来源")
        if q and q["state"] != "done":
            require(q["account"] == args.account and q["state"] == "open",
                    "已有活动/暂停队列；不得覆盖、跳过人工确认或换账号")
            q["snapshot"].extend(p for p in pool if pool[p]["status"] == "queued" and p not in q["snapshot"])
            return q
        ids = [p for p in pool if pool[p]["status"] == "queued"]
        require(ids, "没有待上传成片")
        s["queue"] = dict(id=uuid4().hex, account=args.account, authorization=args.reason,
                          state="open", snapshot=ids, active=None, confirmed_at=None)
        return s["queue"]
    require(q is not None, "无已授权队列")
    if op == "next":
        require(q["state"] == "open", "队列已暂停或结束")
        if q["active"]:
            return s["batches"][q["active"]]
        if q["confirmed_at"]:
            eligible = timestamp(q["confirmed_at"]) + timedelta(seconds=s["interval_seconds"])
            require(now >= eligible, f"批次间隔未到：{eligible.isoformat()}")
        ids = [p for p in q["snapshot"] if pool[p]["status"] == "queued"]
        if not ids:
            q["state"] = "done"
            return q
        ids = ids[:5]
        hist = historical()
        require(not any(p in hist for p in ids), "发现历史上传记录；先对账，不重传")
        b = dict(id=uuid4().hex, posts=ids, state="working", started_at=stamp)
        q["active"] = b["id"]
        s["batches"][b["id"]] = b
        return b
    if op == "pause":
        require(q["state"] == "open" and args.reason, "需要具体暂停原因")
        q.update(state="paused", reason=args.reason)
        return q
    if op == "resume":
        require(q["state"] == "paused" and args.reason and args.evidence, "需要人工复核记录与解除原因")
        require(not any(pool[p]["status"] == "upload_effect_unknown" for p in q["snapshot"]),
                "存在不明上传；先用证据核实，不得重传")
        q.update(state="open", resume_evidence=rel(path(args.evidence)), reason=args.reason)
        return q
    require(q["active"] and args.batch == q["active"], "必须指定当前批次 ID")
    b = s["batches"][args.batch]
    if op == "confirm":
        require(q["state"] == "open" and b["state"] == "awaiting_human_confirmation" and args.reason,
                "先完成逐条核验，并取得该批人工确认")
        b.update(state="confirmed", confirmed_at=stamp, confirmation=args.reason)
        q.update(active=None, confirmed_at=stamp)
        if not any(pool[p]["status"] == "queued" for p in q["snapshot"]):
            q["state"] = "done"
        return q
    require(args.post in b["posts"] and b["state"] == "working", "不是当前工作批的条目")
    item = pool[args.post]
    first = next((p for p in b["posts"] if pool[p]["status"] not in ("compose_ready", "blocked")), None)
    require(args.post == first, "按队列顺序单条执行")
    if op == "exclude":
        require(item["status"] in ("queued", "upload_effect_unknown") and args.reason and args.evidence,
                "排除须记录事由及复核证据；不清除上传历史")
        item.update(status="blocked", exclusion=rel(path(args.evidence)), reason=args.reason)
        if all(pool[p]["status"] in ("compose_ready", "blocked") for p in b["posts"]):
            b["state"] = "awaiting_human_confirmation"
        return item
    ep = path(args.evidence)
    data = load(ep)
    i = project(item, item["project"])
    require(data["platform"] == "channels" and data["driver"] == "direct"
            and data["account_id"] == q["account"] and data["post_id"] == args.post
            and data["video_sha256"] == item["video_sha256"]
            and data["body_sha256"] == i["body_sha256"], "上传证据不属于本条")
    if op == "before-upload":
        require(q["state"] == "open" and item["status"] == "queued" and args.post not in historical()
                and all(data.get(k) is True for k in ("account_verified", "duplicate_checked", "blank_compose_verified"))
                and data.get("compose_reference")
                and not any(x.get("compose_reference") == data["compose_reference"]
                            for x in pool.values()), "上传门禁未通过或重复使用发表页")
        item.update(status="upload_effect_unknown", upload_gate=rel(ep),
                    compose_reference=data["compose_reference"])
    elif op == "verify":
        require(item["status"] == "upload_effect_unknown"
                and data["compose_reference"] == item["compose_reference"]
                and data["status"] == "compose_ready"
                and all(data.get(k) is True for k in ("upload_complete", "media_preview_present",
                         "body_exact", "topics_exact", "title_exact", "publish_button_enabled"))
                and data["scheduled"] is False and data["published"] is False, "未核实发表页全部交付条件")
        item.update(status="compose_ready", upload_receipt=rel(ep))
        if all(pool[p]["status"] in ("compose_ready", "blocked") for p in b["posts"]):
            b["state"] = "awaiting_human_confirmation"
    return item


def main():
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("status", "configure", "production-start", "production-close",
        "register", "attach", "enqueue", "authorize", "next", "before-upload", "verify", "exclude", "confirm", "pause", "resume"))
    p.add_argument("posts", nargs="*")
    for name in ("start", "end", "run", "video", "published-at", "evidence", "reason", "post", "project", "account", "batch"):
        p.add_argument("--" + name)
    for name in ("scheduled", "complete", "all"):
        p.add_argument("--" + name, action="store_true")
    p.add_argument("--interval", type=int)
    p.add_argument("--limit", type=int)
    a = p.parse_intermixed_args()
    folder = ROOT / "logs/mediaforge-queue"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    state = folder / "state.json"
    try:
        with (folder / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            s = load(state) if state.is_file() else initial()
            result = run(a, s, clock())
            if a.command != "status":
                s["events"].append(dict(at=clock().isoformat(), op=a.command, post=a.post,
                                        batch=a.batch, evidence=a.evidence, reason=a.reason))
                save(state, s)
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as e:
        p.exit(2, f"停止：{e}\n")


if __name__ == "__main__":
    main()
