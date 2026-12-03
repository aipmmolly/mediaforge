#!/usr/bin/env python3
"""Local MediaForge checkpoint ledger. No API, browser, or upload side effects."""
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STAGES = ("selected", "native_verified", "rendered_qa_pass", "local_ready",
          "upload_effect_unknown", "draft_verified")
CST = timezone(timedelta(hours=8))


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def path(value):
    p = (ROOT / value).resolve(strict=True)
    if not p.is_relative_to(ROOT):
        raise ValueError("证据必须在工作区内")
    return p


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(p, value):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=p.parent, delete=False) as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
        tmp = Path(f.name)
    tmp.replace(p)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def act(a, base):
    files = sorted(base.glob("*/state.json"))
    now = datetime.now(CST).replace(microsecond=0)
    if a.command == "begin":
        active = [p for p in files if not load(p).get("closed")]
        require(len(active) <= 1, "存在多个未关闭批次；需先人工核对")
        if active:
            return load(active[0])
        ident = now.strftime("%Y%m%d-%H%M%S-%f") + "-" + os.urandom(3).hex()
        folder = base / ident
        folder.mkdir(mode=0o700)
        s = dict(batch=ident, platform="channels", limit=a.limit,
                 window_start=(now-timedelta(days=1)).isoformat(), window_end=now.isoformat(),
                 closed=False, platform_block=None, items={}, events=[])
        save(folder / "state.json", s)
        return s
    require(bool(a.batch and re.fullmatch(r"[\w-]{1,64}", a.batch)), "需要有效 --batch")
    f = base / a.batch / "state.json"
    s = load(f)
    if a.command == "status":
        return s
    require(not s["closed"], "这批已关闭；不要新增或重试，按报告人工处理")
    if a.command == "close":
        require(not any(i["stage"] == "upload_effect_unknown" for i in s["items"].values()),
                "尚有上传结果未核实，不关闭、不开户新批次")
        require(all(i["stage"] == "draft_verified" or i.get("blocked")
                    for i in s["items"].values()), "还有可执行的中间阶段")
        s["closed"] = True
        s["outcome"] = "awaiting_human_review"
    elif a.command == "unblock-platform":
        require(s["platform_block"] and a.reason and not any(
            i["stage"] == "upload_effect_unknown" for i in s["items"].values()),
            "须先核对恢复条件；有不明上传时不得解除")
        s["platform_block"] = None
    elif a.command == "block-platform":
        require(bool(a.reason), "需要平台停止的原因")
        s["platform_block"] = a.reason
    else:
        pid = a.post
        require(bool(pid and re.fullmatch(r"[0-9]{5,30}", pid)), "需要 --post 原帖 ID")
        if a.command == "advance" and a.stage == "selected":
            require(pid not in s["items"] and len(s["items"]) < s["limit"], "重复帖子或达到批次上限")
            require(not any(pid in load(p)["items"] and
                            load(p)["items"][pid]["stage"] == "draft_verified" for p in files),
                    "历史批次已保存草稿")
            s["items"][pid] = {"stage": None, "evidence": {}}
        i = s["items"][pid]
        if a.command == "block-item":
            require(i["stage"] not in ("draft_verified", "upload_effect_unknown") and a.reason,
                    "不要覆盖成功或未核实上传，且应提供原因")
            i["blocked"] = a.reason
        else:
            require(not i.get("blocked"), "该帖子已拦截")
            prev = STAGES.index(i["stage"]) if i["stage"] else -1
            require(prev+1 < len(STAGES) and STAGES[prev+1] == a.stage, "状态必须顺序推进")
            p = path(a.evidence)
            data = load(p)
            if a.stage == "selected":
                require(data["post_id"] == pid and data["url"] == f"https://x.com/AIPMAndy/status/{pid}"
                        and bool(data["text"]) and bool(data["reason"]), "选题存证不全")
                timestamp = datetime.fromisoformat(data["published_at"])
                require(datetime.fromisoformat(s["window_start"]) <= timestamp <
                        datetime.fromisoformat(s["window_end"]), "不在本批 24 小时窗")
            elif a.stage == "native_verified":
                canonical = ROOT / "raw/post-screenshot" / pid
                folder = p.parent
                revision = folder.parent == canonical / "revisions" and re.fullmatch(r"[a-z0-9-]{1,48}", folder.name)
                require((folder == canonical or revision) and p.name == "source.json" and data["post_id"] == pid
                        and data["url"] == f"https://x.com/AIPMAndy/status/{pid}"
                        and data["original_sha256"] == sha(folder/"original_screenshot.png")
                        and data["compliance_sha256"] == sha(folder/"compliance_screenshot.png"),
                        "原生截图证据或哈希不匹配")
                if revision:
                    require(data["original_sha256"] == sha(canonical / "original_screenshot.png"),
                            "修订不得替换原始证据")
                    if "parent_original_sha256" in data:
                        require(data["parent_original_sha256"] == sha(folder / "parent_original.png")
                                == sha(canonical / "parent_original.png"), "修订版父帖原图哈希不一致")
                i["screenshot_sha256"] = data["compliance_sha256"]
            elif a.stage == "rendered_qa_pass":
                require(data["status"] == "pass" and bool(data["checks"]) and all(data["checks"].values())
                        and data["signature"]["inputs_sha256"]["screenshot"] == i["screenshot_sha256"]
                        and data["video_sha256"] == sha(p.with_name("video.mp4")), "成片未通过 QA 或不匹配")
                i["video_sha256"] = data["video_sha256"]
            elif a.stage == "local_ready":
                entry = data["identity"]
                pub = load(p.with_name("publish.json"))
                body = pub["platforms"]["channels"]["body"]
                require(data["status"] == "local_ready" and data["tool_exit_codes"] == [0, 0]
                        and data["exact_body_and_platforms"] is True and entry["post_id"] == pid
                        and entry["video_sha256"] == i["video_sha256"] == sha(p.with_name("成片.mp4"))
                        and set(pub["platforms"]) == {"channels"} and "schedule" not in pub
                        and hashlib.sha256(body.encode()).hexdigest() == entry["body_sha256"],
                        "麦田本地备稿未通过或不匹配")
                i["body_sha256"] = entry["body_sha256"]
            elif a.stage == "upload_effect_unknown":
                require(not s["platform_block"], "平台已停止")
                require(not any(j["stage"] == "upload_effect_unknown" for file in files
                                for j in load(file)["items"].values()), "有未核实上传，停止平台")
                require(data["platform"] == "channels" and data["driver"] == "direct"
                        and bool(data["account_id"]) and data["post_id"] == pid
                        and data["video_sha256"] == i["video_sha256"]
                        and data.get("authorization_confirmed") is True
                        and data.get("account_verified") is True
                        and data.get("draft_path_verified") is True
                        and data.get("duplicate_checked") is True, "上传门禁未满足")
                i["account_id"] = data["account_id"]
                for file in files:
                    for j in load(file)["items"].values():
                        require(not (j.get("account_id") == i["account_id"] and
                                     j.get("video_sha256") == i["video_sha256"] and
                                     j["stage"] == "draft_verified"), "同账号已存在此成片回执")
            elif a.stage == "draft_verified":
                require(data["platform"] == "channels" and data["driver"] == "direct"
                        and data["account_id"] == i["account_id"] and data["post_id"] == pid
                        and data["video_sha256"] == i["video_sha256"] and data["body_sha256"] == i["body_sha256"]
                        and data["published"] is False and data["scheduled"] is False
                        and data["media_preview_present"] is True and data["body_exact"] is True
                        and data["topics_exact"] is True and bool(data["draft_reference"])
                        and data["status"] == "unpublished_draft_verified_in_list",
                        "未核实可重新打开的未发布草稿，不能计成功")
            i["stage"] = a.stage
            i["evidence"][a.stage] = str(p.relative_to(ROOT))
    s["events"].append(dict(at=now.isoformat(), action=a.command, post=a.post,
                            stage=a.stage, reason=a.reason))
    save(f, s)
    return s


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("begin","status","advance","block-item","block-platform","unblock-platform","close"))
    p.add_argument("--batch")
    p.add_argument("--limit", type=int, choices=range(1,6), default=5)
    p.add_argument("--post")
    p.add_argument("--stage", choices=STAGES)
    p.add_argument("--evidence")
    p.add_argument("--reason")
    a = p.parse_args()
    base = ROOT / "logs/mediaforge-pipeline"
    base.mkdir(parents=True, mode=0o700, exist_ok=True)
    try:
        with (base / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            print(json.dumps(act(a, base), ensure_ascii=False, indent=2))
    except (ValueError, OSError, TypeError, KeyError) as e:
        p.exit(2, f"停止：{e}\n")


if __name__ == "__main__":
    main()
