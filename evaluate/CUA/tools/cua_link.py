#!/usr/bin/env python3
"""CUA 常驻客户端：建一次连接，之后每次只发一行、收一行，不再新起进程。

    import socket, json
    sock = socket.create_connection(("127.0.0.1", PORT))
    sock.sendall(b"CLICK 640,360\\n")
    reply = json.loads(sock.makefile("r", encoding="utf-8").readline())

也可以直接用命令行（适合交互式调试，不适合每步都调）：cua-cli.py。

本脚本演示三件事：
  * 长连接复用（一次 connect，多次 request）
  * 每步的动作 → 截图 → 回执读取
  * 出错时的重连

想换语言实现，照抄协议即可：回环 TCP、一行一条命令、单行 JSON 回执、`&&` 串联。
"""
import json
import os
from pathlib import Path
import socket
import sys
import time


class CuaLink:
    """一条持久的命令连接。超时/断线后会自动重连一次。"""

    def __init__(self, port=None, port_file=None, timeout=120.0):
        self.port = port or self._read_port(port_file or os.environ.get("RWX_CUA_PORT_FILE") or "cua-port")
        self.timeout = timeout
        self.sock = None
        self.reader = None
        self.connect()

    @staticmethod
    def _read_port(path):
        try:
            return int(Path(path).read_text(encoding="ascii").strip())
        except (OSError, ValueError) as error:
            raise ValueError(f"找不到 CUA 端口文件: {path}") from error

    def connect(self):
        self.close()
        self.sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        self.sock.settimeout(self.timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.reader = self.sock.makefile("r", encoding="utf-8", newline="\n")

    def close(self):
        for target in (self.reader, self.sock):
            try:
                if target:
                    target.close()
            except OSError:
                pass
        self.reader = None
        self.sock = None

    def request(self, line):
        """发一条命令，返回解析后的回执 dict。"""
        if not line.strip():
            raise ValueError("empty command")
        for attempt in (1, 2):
            try:
                self.sock.sendall((line.rstrip() + "\n").encode("utf-8"))
                reply = self.reader.readline()
                if not reply:
                    raise EOFError("服务端关闭了连接")
                return json.loads(reply)
            except (OSError, EOFError):
                if attempt == 2:
                    raise
                self.connect()
        raise RuntimeError("unreachable")

    def screenshot(self):
        """主动要一张当前画面，返回绝对路径。"""
        reply = self.request("SHOT")
        if not reply.get("ok"):
            raise RuntimeError(reply.get("error", "screenshot failed"))
        return reply["path"]

    def wait_until(self, predicate, interval=1.0, timeout=120.0, poll="SHOT"):
        """反复取画面直到 predicate(reply) 成立，返回最后一次回执。"""
        deadline = time.time() + timeout
        reply = None
        while time.time() < deadline:
            reply = self.request(poll)
            if predicate(reply):
                return reply
            time.sleep(interval)
        return reply

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def main():
    """命令行入口：一次连接跑一串命令（写成文件或从 stdin 读），每行一条。"""
    port_file = sys.argv[1] if len(sys.argv) > 1 else "cua-port"
    with CuaLink(port_file=port_file) as link:
        for line in sys.stdin:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            reply = link.request(line)
            print(json.dumps(reply, ensure_ascii=False), flush=True)
            if not reply.get("ok"):
                return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
