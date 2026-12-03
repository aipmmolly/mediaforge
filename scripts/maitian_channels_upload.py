#!/usr/bin/env python3
"""One immutable Channels compose operation in the active persistent batch."""
import argparse
from argparse import Namespace
import fcntl
import json
import os
import subprocess
from uuid import uuid4

from maitian_prepare import MAITIAN
from mediaforge_queue import ROOT, clock, load, path, project, require, run, save


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("inspect", "upload", "verify"))
    p.add_argument("--batch", required=True)
    p.add_argument("--post", required=True)
    p.add_argument("--gate", help="真实账号及线上去重证据，首次上传必填")
    p.add_argument("--target", help="仅 inspect 时指定空白页 Chrome target ID")
    a = p.parse_args()
    folder = ROOT / "logs/mediaforge-queue"
    file = folder / "state.json"
    def action(op, **kw):
        return run(Namespace(command=op, batch=a.batch, post=a.post, **kw), state, clock())
    try:
        with (folder / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            state = load(file)
            q = state["queue"]
            require(q and q["active"] == a.batch and a.post in state["batches"][a.batch]["posts"],
                    "不是当前上传批次")
            item = state["pool"][a.post]
            project(item, item["project"])
            def node(op, target):
                env = {k:v for k,v in os.environ.items() if k not in ("MAITIAN_CONFIG", "HUB_DRIVER", "NODE_OPTIONS")}
                r = subprocess.run(["node", str(ROOT/"scripts/maitian_channels_direct.mjs"),
                                    op,target,str(path(item["project"]))], cwd=MAITIAN,
                                   env=env, capture_output=True,text=True,timeout=280,check=True)
                return json.loads(r.stdout.strip().splitlines()[-1])
            if a.mode == "inspect":
                print(json.dumps(node("inspect", a.target), ensure_ascii=False))
                return
            if a.mode == "upload":
                require(a.gate, "上传前必须给出真实账号及去重证据")
                gate = load(path(a.gate))
                target = gate["compose_reference"]
                try:
                    node("inspect", target)
                    action("before-upload", evidence=a.gate)
                    state["events"].append(dict(at=clock().isoformat(),op="before-upload",batch=a.batch,post=a.post))
                    save(file, state)
                except (ValueError, KeyError, subprocess.SubprocessError) as e:
                    if q["state"] == "open":
                        action("pause", reason="上传前核验未通过；核对原账号、页面和去重后再继续")
                        save(file, state)
                    raise e
                op = "fill"
            else:
                require(item["status"] == "upload_effect_unknown", "仅核验有不明上传的原页")
                target = item["compose_reference"]
                op = "verify"
            try:
                verified = node(op, target)
                verified.update(platform="channels",driver="direct",account_id=q["account"],
                                post_id=a.post,video_sha256=item["video_sha256"],body_sha256=item["body_sha256"],
                                compose_reference=target,checked_at=clock().isoformat())
                evidence = folder/(a.post+"-"+uuid4().hex+"-compose.json")
                save(evidence, verified)
                action("verify", evidence=str(evidence))
                state["events"].append(dict(at=clock().isoformat(),op="verify",batch=a.batch,post=a.post,
                                            evidence=str(evidence.relative_to(ROOT))))
                save(file, state)
                print(json.dumps(verified,ensure_ascii=False))
            except (ValueError, KeyError, subprocess.SubprocessError):
                if q["state"] == "open":
                    action("pause", reason="已进入上传步骤但未取得完整回执；只读核对，不重传")
                    save(file, state)
                raise
    except subprocess.CalledProcessError as e:
        lines = (e.stderr or "").splitlines()
        why = next((line for line in lines if line.startswith("Error: ")), "麦田 direct 拒绝或执行失败")
        p.exit(2,"停止：" + why + "\n")
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as e:
        p.exit(2,f"停止：{e}\n")


if __name__ == "__main__":
    main()
