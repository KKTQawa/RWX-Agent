#!/usr/bin/env python3
"""Portable loopback client for RWX's argv/framed CLI protocol (Python 3.9+)."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import shlex
import socket
import sys

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PORT_FILE = ROOT / "agent-operation" / "tmp" / "port"


SESSION_PATTERN = re.compile(r"[A-Za-z0-9_.:-]{1,64}\Z")


def valid_session(value):
    return value is None or bool(SESSION_PATTERN.fullmatch(value))


def is_chain(line):
    """True when the line chains commands with `&&` / `&&&`.

    The tab transport below carries exactly one command by construction, so a chained line must go
    out as raw text — the server parses quotes and operators itself. Without this the second
    command is sent as *arguments* of the first one, which most commands ignore (or reject as
    `Unexpected argument`), and the chain silently never runs.
    """
    return "&&" in line


def request(port, arguments, timeout=60, session=None):
    raw = arguments[0] if len(arguments) == 1 else None
    with socket.create_connection(("127.0.0.1", port), timeout=min(timeout, 3)) as connection:
        connection.settimeout(timeout)
        if raw is not None and is_chain(raw):
            connection.sendall((raw + "\n").encode("utf-8"))
        else:
            arguments = [*arguments, "--session", session] if session else arguments
            encoded = ",".join(base64.b64encode(arg.encode("utf-8")).decode("ascii") for arg in arguments[1:])
            connection.sendall((arguments[0] + "\t" + encoded + "\n").encode("utf-8"))
        connection.shutdown(socket.SHUT_WR)
        chunks = []
        while True:
            chunk = connection.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks).decode("utf-8").rstrip("\r\n")


def alive(port):
    try:
        # Full-game CLI replies "pong"; micro cases wrap every reply as "ok: ...".
        reply = request(port, ["rwx-ping"], 1)
        return 0 < port < 65536 and (reply == "pong" or reply.startswith("ok: pong"))
    except (OSError, ValueError, UnicodeError):
        return False


def port_from_file(path):
    try:
        port = int(Path(path).read_text(encoding="ascii").strip())
        return port if alive(port) else None
    except (OSError, ValueError):
        return None


def discover(explicit_port=None, port_file=None):
    if explicit_port is not None:
        if alive(explicit_port):
            return explicit_port
        raise ValueError("Specified CLI port is not a live RWX endpoint")
    configured = port_file or os.environ.get("RWX_CLI_PORT_FILE")
    primary = Path(configured) if configured else DEFAULT_PORT_FILE
    port = port_from_file(primary)
    if port:
        return port
    if configured:
        raise ValueError(f"Missing/stale instance port file: {primary}")
    instances = sorted(primary.with_name(primary.name + ".instances").glob("*.port"))
    candidates = {p for path in instances if (p := port_from_file(path))}
    if len(candidates) == 1:
        return candidates.pop()
    if len(candidates) > 1:
        raise ValueError("Multiple RWX instances: select --port-file or --port explicitly")
    raise ValueError(f"No live RWX CLI; start with --rwx-cli or --headless (stale file ignored: {primary})")


def print_frame(output):
    response = {"error": output.startswith("error:"), "reply": output}
    payload = output.split("\n\n<rwx-alerts", 1)[0]
    if payload.lstrip().startswith(("{", "[")):
        try:
            response["data"] = json.loads(payload)
        except json.JSONDecodeError:
            pass
    print(json.dumps(response, ensure_ascii=False), flush=True)


def framed(port, lines, timeout, stdio=False, session=None):
    """One persistent TCP connection; no shared request/response mailbox."""
    with socket.create_connection(("127.0.0.1", port), timeout=3) as connection:
        connection.settimeout(timeout)
        connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        pending = bytearray()

        def reply():
            while True:
                if pending and pending[0] != 0x1e:
                    raise ValueError("Unexpected data before CLI reply frame")
                end = pending.find(b"\x1e", 1)
                if end >= 0:
                    data = bytes(pending[1:end])
                    del pending[:end + 1]
                    return data.decode("utf-8")
                chunk = connection.recv(65536)
                if not chunk:
                    raise EOFError("CLI connection closed or reply truncated")
                pending.extend(chunk)

        connection.sendall(b"!!framed\n")
        if reply() != "ready":
            raise ValueError("Unexpected CLI handshake")
        if session:
            connection.sendall(("!!session " + session + "\n").encode("utf-8"))
            if reply() != "ready":
                raise ValueError("CLI rejected session")
        if stdio and lines is sys.stdin:
            print("ready", file=sys.stderr, flush=True)
        failed = False
        for line in lines:
            if is_chain(line):
                # Raw text: the server owns chain parsing (and reports what it skipped).
                connection.sendall((line.rstrip("\n") + "\n").encode("utf-8"))
                output = reply()
                if stdio:
                    print_frame(output)
                else:
                    print(output, flush=True)
                failed |= output.startswith("error:")
                continue
            try:
                args = shlex.split(line)
            except ValueError as error:
                if not stdio:
                    raise
                print_frame(f"error: {error}")
                failed = True
                continue
            if not args or args[0].startswith("#"):
                continue
            encoded = ",".join(base64.b64encode(a.encode()).decode() for a in args[1:])
            connection.sendall((args[0] + "\t" + encoded + "\n").encode())
            output = reply()
            if stdio:
                print_frame(output)
            else:
                print(output, flush=True)
            failed |= output.startswith("error:")
        return 4 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int)
    parser.add_argument("--port-file")
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--line")
    parser.add_argument("--batch-file")
    parser.add_argument("--interactive", action="store_true")
    parser.add_argument("--stdio", action="store_true",
                        help="JSONL replies for stdin, --line or --batch-file on one connection")
    parser.add_argument("--session", help="logical alert-delivery cursor (1-64: A-Z a-z 0-9 - _ . :)")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    opts = parser.parse_args()
    try:
        if not valid_session(opts.session):
            parser.error("--session must be 1-64 characters of A-Z a-z 0-9 - _ . :")
        port = discover(opts.port, opts.port_file)
        if opts.list:
            print(f"CLI port: {port} (loopback)")
            return 0
        if opts.batch_file:
            return framed(port, Path(opts.batch_file).read_text(encoding="utf-8-sig").splitlines(), opts.timeout,
                          stdio=opts.stdio, session=opts.session)
        if opts.stdio:
            return framed(port, [opts.line] if opts.line is not None else sys.stdin, opts.timeout,
                          stdio=True, session=opts.session)
        if opts.interactive:
            def lines():
                while True:
                    try:
                        line = input("rwx> ")
                    except EOFError:
                        return
                    if line in ("exit", "quit", ":q"):
                        return
                    yield line
            return framed(port, lines(), opts.timeout, session=opts.session)
        if opts.line is not None and is_chain(opts.line):
            # Keep the raw text: splitting it would turn the chain into arguments of its first
            # command and drop every command after a successful one.
            arguments = [opts.line]
        else:
            arguments = shlex.split(opts.line) if opts.line else opts.command
        if not arguments:
            parser.error("supply a command, --batch-file, --line, --interactive or --stdio")
        output = request(port, arguments, opts.timeout, session=opts.session)
        print(output)
        return 4 if output.startswith("error:") else 0
    except (OSError, ValueError, EOFError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
