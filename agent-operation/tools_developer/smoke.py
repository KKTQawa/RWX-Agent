#!/usr/bin/env python3
"""CUA 冒烟测试（外部版）：几十秒内确认“能抓到画面、能点、能按键、能收尾”。

    python smoke.py --run D:/runs/cua-smoke --title "RWX Game"

它不启动游戏：先用现有窗口跑，窗口不存在就只报错不猜。
检查项：窗口在 / 有尺寸 / 截图落盘且两次不同（画面在动）/ 点击后画面变化 / 滚轮滚完仍有图。
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import time

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]
CONFIG = {"title": "RWX Game", "window": [1280, 720]}


def call(port, line, timeout=60):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
        connection.settimeout(timeout)
        connection.sendall((line + "\n").encode("utf-8"))
        return json.loads(connection.makefile("r", encoding="utf-8").readline())


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def refresh(port, img_dir, attempts=20, delay=0.5):
    """等一张“稳定可读”的截图：PrintWindow 偶尔会拿到半帧，这里等到图不空。"""
    for _ in range(attempts):
        reply = call(port, "SHOT")
        if reply.get("ok") and Path(reply["path"]).stat().st_size > 2048:
            return reply
        time.sleep(delay)
    return {"ok": False, "error": "no usable screenshot"}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", default=str(REPO / "agent-tmp" / "cua-smoke-ext"))
    parser.add_argument("--title", default=CONFIG["title"])
    parser.add_argument("--keep", action="store_true", help="保留运行目录（默认每次重建）")
    opts = parser.parse_args()

    run = Path(opts.run).resolve()
    if not opts.keep and run.exists():
        shutil.rmtree(run, ignore_errors=True)
    run.mkdir(parents=True, exist_ok=True)

    checks = []

    def check(name, ok, detail=""):
        checks.append((name, ok))
        print(("PASS " if ok else "FAIL ") + name + (f"  {detail}" if detail else ""), flush=True)

    server = os.path.join(str(REPO), "evaluate", "CUA", "tools", "cua_server.py")
    process = __import__("subprocess").Popen(
        [sys.executable, server, "--out", str(run), "--title", opts.title],
        stdout=open(run / "server.log", "wb"), stderr=__import__("subprocess").STDOUT,
    )
    port_file = run / "cua-port"
    deadline = time.time() + 30
    while time.time() < deadline and not port_file.exists():
        if process.poll() is not None:
            break
        time.sleep(0.3)
    check("服务启动", port_file.exists(), str(run / "server.log"))
    if not port_file.exists():
        return 1
    port = int(port_file.read_text(encoding="ascii").strip())

    info = call(port, "INFO")
    check("窗口存在", bool(info.get("ok")), f"title={info.get('title')!r}")
    width, height = info.get("screen", [0, 0])
    check("客户区尺寸", width > 0 and height > 0, f"{width}x{height}")
    check("区域分布", bool(info.get("regions")), str(info.get("regions")))

    first = refresh(port, run / "img")
    check("截图落盘", bool(first.get("ok")), str(first.get("img")))
    if not first.get("ok"):
        process.terminate()
        return 1

    time.sleep(1.5)
    second = call(port, "SHOT")
    check("画面在动", md5(first["path"]) != md5(second["path"]))

    before = md5(second["path"])
    call(port, f"CLICK {width // 2},{height // 2}")
    third = call(port, "SHOT")
    check("点击被接受", bool(third.get("ok")))
    check("点击后画面变化", md5(third["path"]) != before)

    call(port, f"MOVE_TO {width // 3},{height // 2} && SCROLL 2")
    fourth = call(port, "SHOT")
    check("滚轮可用", bool(fourth.get("ok")), str(fourth.get("img")))

    quit_reply = call(port, "QUIT")
    check("QUIT 回执", bool(quit_reply.get("ok")))
    ended = False
    for _ in range(40):
        if process.poll() is not None:
            ended = True
            break
        time.sleep(0.25)
    check("服务退出", ended)
    if not ended:
        process.terminate()

    failed = [name for name, ok in checks if not ok]
    print(json.dumps({"ok": not failed, "failed": failed, "run": str(run),
                      "screenshots": len(list((run / "img").glob("*.png")))}, ensure_ascii=False))
    return 0 if not failed else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
