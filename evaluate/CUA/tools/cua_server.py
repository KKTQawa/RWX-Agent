#!/usr/bin/env python3
"""CUA 命令端点：只靠窗口句柄工作，不依赖游戏源码，也不碰窗口的位置和尺寸。

窗口的客户区尺寸由游戏自己钉住（启动器传 `--cua=<窗口配置>`，见 CuaWindow.kt），所以这里
只做三件事：找窗口、把键鼠投递进去、截图。协议是一行一条、动作名固定、`&&` 串联、执行完
自动截图；回执是单行 JSON。

    cd <run>
    python tool/cua_server.py                    # 找标题含 RWX 的窗口，端口写 ./cua-port
    python tool/cua_server.py --title RWX-cua-01 --out .

玩法说明见同目录的 `../docs/prompt_CUA.md`，单位数值见 `../docs/百科.md`。
"""
import argparse
import ctypes
from ctypes import wintypes as W
import json
from pathlib import Path
import socket
import sys
import threading
import time

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

VK = {
    **{chr(c): c for c in range(ord("A"), ord("Z") + 1)},
    **{str(d): 0x30 + d for d in range(10)},
    "space": 0x20, "enter": 0x0D, "esc": 0x1B, "escape": 0x1B, "tab": 0x09,
    "backspace": 0x08, "delete": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22,
    "up": 0x26, "arrowup": 0x26, "down": 0x28, "arrowdown": 0x28,
    "left": 0x25, "arrowleft": 0x25, "right": 0x27, "arrowright": 0x27,
    "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10,
    "minus": 0xBD, "equals": 0xBB, "comma": 0xBC, "period": 0xBE,
    "slash": 0xBF, "backslash": 0xDC, "semicolon": 0xBA, "apostrophe": 0xDE,
    "grave": 0xC0, "leftbracket": 0xDB, "rightbracket": 0xDD,
    **{f"f{i}": 0x6F + i for i in range(1, 13)},
    **{f"numpad{i}": 0x60 + i for i in range(10)},
}

WM_KEYDOWN, WM_KEYUP = 0x0100, 0x0101
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0201, 0x0202
WM_RBUTTONDOWN, WM_RBUTTONUP = 0x0204, 0x0205
WM_MBUTTONDOWN, WM_MBUTTONUP = 0x0207, 0x0208
WM_MOUSEWHEEL = 0x020A
WM_ACTIVATE, WA_ACTIVE = 0x0006, 1

ENUMPROC = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)


class GUITHREADINFO(ctypes.Structure):
    """`GetGUIThreadInfo` 的结构体；这里只看线程自己记的活动窗口。"""
    _fields_ = [("cbSize", W.DWORD), ("flags", W.DWORD), ("hwndActive", W.HWND),
                ("hwndFocus", W.HWND), ("hwndCapture", W.HWND), ("hwndMenuOwner", W.HWND),
                ("hwndMoveSize", W.HWND), ("hwndCaret", W.HWND), ("rcCaret", W.RECT)]

# `--debug` 打开：把每个动作「要点的客户区坐标」和「实际投递的屏幕坐标」打出来。
DEBUG = False


def debug(message):
    if DEBUG:
        print("RWX_CUA_INPUT " + message, flush=True)


class Fallback:
    """
    一个屏幕外的“垫子”窗口。

    PrintWindow 只会渲染窗口自己裁剪过的区域，被透明/无边框窗口遮住时会剩下黑块；
    在截图前把垫子窗口铺到屏幕外并压在最上层，能确保目标窗口整块都属于它自己。
    """

    def __init__(self):
        self.hwnd = None

    def ensure(self):
        if self.hwnd and user32.IsWindow(self.hwnd):
            return self.hwnd
        hwnd = user32.CreateWindowExW(0x00000008, "STATIC", "RWX-CUA-offscreen", 0x80000000,
                                      -30000, -30000, 5, 5, None, None, None, None)
        if hwnd:
            user32.SetWindowPos(hwnd, -1, -30000, -30000, 5, 5, 0x0001 | 0x0010)
        self.hwnd = hwnd
        return hwnd


class Window:
    """目标窗口：发现、尺寸、截图、输入。几何尺寸只读不写。"""

    def __init__(self, title=None, hwnd=0):
        self.title = (title or "").lower()
        self.root = hwnd
        self.canvas = 0
        self.buffer = Fallback()

    def find(self):
        if self.root and user32.IsWindow(self.root):
            return True
        found = []

        def cb(h, _):
            if not user32.IsWindowVisible(h):
                return True
            text = self.text_of(h)
            if not self.title or self.title not in text.lower():
                return True
            # 只认顶层游戏窗口：同名的小窗口（启动提示、加载框）客户区很小。
            rect = W.RECT()
            user32.GetClientRect(h, ctypes.byref(rect))
            if rect.right < 640 or rect.bottom < 480:
                return True
            found.append(h)
            return True

        user32.EnumWindows(ENUMPROC(cb), 0)
        # 标题里带 RWX 的还有编辑器/资源管理器；真正的游戏窗口一定有 AWT 画布子窗口。
        for candidate in found:
            if self.canvas_of(candidate):
                self.root = candidate
                return True
        if found:
            self.root = found[0]
            return True
        return False

    @classmethod
    def canvas_of(cls, hwnd):
        kids = []

        def cb(h, _):
            kids.append(h)
            return True

        user32.EnumChildWindows(hwnd, ENUMPROC(cb), 0)
        return next((h for h in kids if cls.class_of(h) == "SunAwtCanvas"), 0)

    @staticmethod
    def text_of(hwnd):
        buf = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, buf, 512)
        return buf.value

    @staticmethod
    def class_of(hwnd):
        buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, buf, 256)
        return buf.value

    def refresh(self):
        if not self.find():
            self.canvas = 0
            return False
        self.canvas = self.canvas_of(self.root) or self.root
        return True

    def size(self):
        rect = W.RECT()
        user32.GetClientRect(self.canvas or self.root, ctypes.byref(rect))
        return rect.right, rect.bottom

    def render_alive(self):
        """
        被完全遮住时 AWT 会把重画省掉：截图前标脏并同步派一次 WM_PAINT 叫醒它。

        只标脏、不挪窗口也不改尺寸——客户区是游戏自己钉住的，动一下坐标就不对了。
        （实测 1px 尺寸抖动对 GL 画布不生效，所以这里不再动几何。）
        """
        hwnd = self.canvas or self.root
        user32.InvalidateRect(hwnd, None, True)
        user32.UpdateWindow(hwnd)
        time.sleep(0.1)
        return True

    def focused(self):
        return user32.GetForegroundWindow() == self.root

    def foreground(self):
        """
        把游戏切到前台并持有焦点。

        键盘焦点在 Windows 上只属于前台窗口；遮挡不影响投递，但菜单类界面（主菜单、
        战役室）不认后台点击，需要这一下。前台锁定时用一次 Alt 按键把“本进程刚有输入”
        告诉系统，这样 SetForegroundWindow 才被允许。
        """
        if self.focused():
            return True
        own = ctypes.windll.kernel32.GetCurrentThreadId()
        for _ in range(3):
            previous = user32.GetForegroundWindow()
            their = user32.GetWindowThreadProcessId(previous, None)
            user32.AttachThreadInput(own, their, True)
            try:
                user32.BringWindowToTop(self.root)
                user32.keybd_event(0x12, 0, 0, 0)          # ALT down：解锁前台限制
                user32.SetForegroundWindow(self.root)
                user32.keybd_event(0x12, 0, 2, 0)          # ALT up
            finally:
                user32.AttachThreadInput(own, their, False)
            time.sleep(0.3)
            if self.focused():
                user32.SetFocus(self.canvas)
                return True
        return False

    def capture(self):
        self.buffer.ensure()
        width, height = self.size()
        if width <= 0 or height <= 0:
            return None
        hdc = user32.GetDC(self.canvas)
        mem = gdi32.CreateCompatibleDC(hdc)
        bitmap = gdi32.CreateCompatibleBitmap(hdc, width, height)
        gdi32.SelectObject(mem, bitmap)
        ok = user32.PrintWindow(self.canvas, mem, 2)
        pixels = self._pixels(mem, bitmap, width, height)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(self.canvas, hdc)
        return pixels if ok else None

    @staticmethod
    def _pixels(mem, bitmap, width, height):
        class BIH(ctypes.Structure):
            _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG),
                        ("biPlanes", W.WORD), ("biBitCount", W.WORD), ("biCompression", W.DWORD),
                        ("biSizeImage", W.DWORD), ("biXPelsPerMeter", W.LONG),
                        ("biYPelsPerMeter", W.LONG), ("biClrUsed", W.DWORD), ("biClrImportant", W.DWORD)]

        data = ctypes.create_string_buffer(width * height * 4)
        header = BIH(ctypes.sizeof(BIH), width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
        gdi32.GetDIBits(mem, bitmap, 0, height, data, ctypes.byref(header), 0)
        return data.raw

    # --- 输入 -------------------------------------------------------------
    def origin(self):
        """
        客户区左上角在屏幕上的位置。

        引擎内部的命中判定用的是**屏幕空间**：投递进去的坐标要先加上这个原点，落在截图第
        (x, y) 像素上的控件才会被点到。窗口被钉住后原点不变，这里每次现算（窗口万一被挪动）。
        """
        point = W.POINT(0, 0)
        user32.ClientToScreen(self.canvas or self.root, ctypes.byref(point))
        return point.x, point.y

    def move(self, x, y):
        origin_x, origin_y = self.origin()
        self.posted = ("MOVE_TO", x + origin_x, y + origin_y)
        self.post(WM_MOUSEMOVE, 0, pack(x + origin_x, y + origin_y))

    def button(self, button, down, x, y):
        mapping = {1: (WM_LBUTTONDOWN, WM_LBUTTONUP, 0x0001),
                   2: (WM_RBUTTONDOWN, WM_RBUTTONUP, 0x0002),
                   3: (WM_MBUTTONDOWN, WM_MBUTTONUP, 0x0010)}
        down_msg, up_msg, flag = mapping.get(button, mapping[1])
        origin_x, origin_y = self.origin()
        self.posted = ("BUTTON", x + origin_x, y + origin_y)
        self.post(down_msg if down else up_msg, flag if down else 0, pack(x + origin_x, y + origin_y))

    def wheel(self, notches, x, y):
        # 滚轮的 lparam 本来就要求屏幕坐标：客户区坐标 + 原点，和上面同一个换算。
        origin_x, origin_y = self.origin()
        delta = notches * 120
        self.post(WM_MOUSEWHEEL, (delta << 16) & 0xFFFFFFFF, pack(x + origin_x, y + origin_y))

    def active(self):
        """
        游戏线程自己记的“活动窗口”是不是本窗口。真正的前台是谁不算——窗口被挡住时这里也成立。
        """
        info = GUITHREADINFO()
        info.cbSize = ctypes.sizeof(GUITHREADINFO)
        if not user32.GetGUIThreadInfo(user32.GetWindowThreadProcessId(self.root, None), ctypes.byref(info)):
            return False
        return info.hwndActive == self.root

    def arm_keys(self):
        """
        按键之前叫一次，返回这次有没有补发激活。

        AWT 只把按键交给“焦点控件”（OpenJDK `awt_Component.cpp` 的 `SendKeyEventToFocusOwner`）。
        窗口不在前台时它把焦点记录清空，投进来的 WM_KEYDOWN 在原生层就被丢掉，游戏永远收不到；
        鼠标消息不走这条路，所以被挡住也照常能点。这里不把窗口抢到前台，只给顶层窗口补一条合成的
        WM_ACTIVATE(WA_ACTIVE)：真实前台、Z 序、光标都不动，游戏线程自己的活动窗口记录变成本窗口，
        AWT 重新认领焦点，按键从此有去处。窗口之后真的被切走时 AWT 会再清一次，所以每次按键前都要问。
        """
        if self.active():
            return False
        user32.PostMessageW(self.root, WM_ACTIVATE, WA_ACTIVE, 0)
        deadline = time.monotonic() + 0.5
        while not self.active():
            if time.monotonic() > deadline:
                break
            time.sleep(0.01)
        return True

    def key(self, vk, down):
        scan = user32.MapVirtualKeyW(vk, 0)
        payload = 0x00000001 | (scan << 16)
        if down:
            self.post(WM_KEYDOWN, vk, payload)
        else:
            self.post(WM_KEYUP, vk, 0xC0000001 | (scan << 16))

    def post(self, message, wparam, lparam):
        user32.PostMessageW(self.canvas, message, wparam, lparam)


def pack(x, y):
    return ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)


class Server:
    def __init__(self, out, title, hwnd, port_file, allow_quit, focus=False):
        self.out = Path(out).resolve()
        self.img = self.out / "img"
        self.img.mkdir(parents=True, exist_ok=True)
        self.window = Window(title, hwnd)
        self.port_file = Path(port_file).resolve() if port_file else self.out / "cua-port"
        self.allow_quit = allow_quit
        self.focus = focus
        self.started = time.time()
        self.zero = self.started
        self.last_image = None
        self.lock = threading.Lock()

    # --- 协议 -------------------------------------------------------------
    def handle(self, line):
        text = (line or "").strip().lstrip("\ufeff")
        if not text:
            return self.reply(False, "empty command")
        name = text.split()[0].upper()
        if name == "PING":
            return json.dumps({"ok": self.window.refresh()})
        if name == "INFO":
            return self.info()
        if name == "SHOT":
            return self.shot(0)
        if name == "SYNC":
            # 把“现在”设成 0 秒：截图名从此按阶段计时，而不是工具启动计时。
            self.zero = time.time()
            return json.dumps({"ok": True, "zero": round(self.zero - self.started, 3),
                               "dir": str(self.out)}, ensure_ascii=False)
        
        if name == "QUIT":
            if not self.allow_quit:
                return self.reply(False, "quit is disabled for this server")
            threading.Timer(0.2, lambda: __import__("os")._exit(0)).start()
            return json.dumps({"ok": True, "quit": True})
        if not self.window.refresh():
            return self.reply(False, f"window not found: {self.window.title}")
        if self.focus:
            self.window.foreground()
        try:
            executed = 0
            for segment in text.split("&&"):
                segment = segment.strip()
                if not segment:
                    continue
                for action in parse(segment):
                    action(self.window)
                executed += 1
            time.sleep(0.15)
            return self.shot(executed)
        except (ValueError, KeyError) as error:
            return self.reply(False, str(error))

    def info(self):
        alive = self.window.refresh()
        width, height = self.window.size() if alive else (0, 0)
        payload = {
            "ok": alive,
            "mode": "external",
            "dir": str(self.out),
            "img": str(self.img),
            "screen": [width, height],
            "origin": list(self.window.origin()) if alive else [0, 0],
            "regions": layout(width, height) if alive else {},
            "state": "running" if alive else "gone",
            "focused": bool(alive and self.window.focused()),
            "keys": bool(alive and self.window.active()),
            "title": Window.text_of(self.window.root) if alive else "",
        }
        if self.last_image:
            payload["last"] = self.last_image
        return json.dumps(payload, ensure_ascii=False)

    def shot(self, executed):
        with self.lock:
            self.window.render_alive()
            pixels = self.window.capture()
            if pixels is None:
                return self.reply(False, "screenshot failed (window gone or not rendering)")
            width, height = self.window.size()
            label = f"{time.time() - self.zero:.2f}"
            path = self.img / f"{label}.png"
            index = 0
            while path.exists():
                index += 1
                path = self.img / f"{label}-{index}.png"
            write_png(path, width, height, pixels)
            self.last_image = str(path.relative_to(self.out)).replace("\\", "/")
            return json.dumps({
                "ok": True,
                "img": self.last_image,
                "path": str(path),
                "t": float(label),
                "actions": executed,
                "screen": [width, height],
                "origin": list(self.window.origin()),
                "mode": "external",
            "focused": self.window.focused(),
            "keys": self.window.active(),
        }, ensure_ascii=False)

    def reply(self, ok, message=None):
        payload = {"ok": ok}
        if message:
            payload["error"] = message
        return json.dumps(payload, ensure_ascii=False)

    # --- 服务 -------------------------------------------------------------
    def serve(self):
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", 0))
        listener.listen(4)
        port = listener.getsockname()[1]
        self.port_file.parent.mkdir(parents=True, exist_ok=True)
        self.port_file.write_text(str(port), encoding="ascii")
        print(f"RWX_CUA_READY port={port} out={self.out} img={self.img}", flush=True)
        while True:
            connection, _ = listener.accept()
            threading.Thread(target=self.client, args=(connection,), daemon=True).start()

    def client(self, connection):
        try:
            with connection, connection.makefile("rw", encoding="utf-8", newline="\n") as stream:
                for line in stream:
                    stream.write(self.handle(line) + "\n")
                    stream.flush()
        except OSError:
            pass


def write_png(path, width, height, rgba):
    """用标准库写 PNG，避免额外依赖（BGRA -> RGB）。"""
    import struct
    import zlib

    rows = bytearray()
    for y in range(height):
        rows.append(0)
        offset = y * width * 4
        for x in range(width):
            base = offset + x * 4
            rows += bytes((rgba[base + 2], rgba[base + 1], rgba[base]))

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(rows), 6))
    png += chunk(b"IEND", b"")
    Path(path).write_bytes(png)


def layout(width, height):
    """
    区域提示：桌面版的操控面板是右侧栏，宽约屏幕高的 1/3，小地图在它顶部。
    这是按画面量出来的经验值，只作导航提示，具体按钮以截图为准。
    """
    sidebar = min(max(80, round(height * 0.36)), width // 2)
    return {
        "G": [0, 0, width - sidebar, height],
        "M": [width - sidebar, 0, width, min(sidebar, height)],
        "C": [width - sidebar, 0, width, height],
    }


def key_code(name):
    """按键名 → 虚拟键码：`a`–`z` 大小写都认（VK 表里字母是大写），其余按小写查表。"""
    key = name.strip()
    if len(key) == 1 and key.isalpha():
        return VK[key.upper()]
    return VK[key.lower()]


def parse(text):
    """把一行 CUA 动作变成可调用对象。动作只有六类，参数一律是坐标/档位/按键名。"""
    parts = text.split()
    name = parts[0].upper()
    tokens = parts[1:]
    numbers = []
    flags = {}
    rest = []
    for token in tokens:
        if "," in token and token.replace(",", "").replace("-", "").isdigit():
            numbers.append([int(value) for value in token.split(",")])
        elif "=" in token:
            key, value = token.split("=", 1)
            flags[key.lower()] = value
        else:
            rest.append(token)

    def points(required=1):
        if len(numbers) < required:
            raise ValueError(f"{name} needs {'/'.join(['x,y'] * required)}")
        return numbers[:required]

    def button():
        value = flags.get("button", "left")
        if value not in ("left", "right"):
            raise ValueError(f"CLICK only supports button=left or button=right: {value}")
        return 1 if value == "left" else 2

    if name == "MOVE_TO":
        (x, y), = points(1)
        return [lambda w: (w.move(x, y), _set_pointer(x, y))]
    if name == "MOVE_BY":
        (dx, dy), = points(1)
        return [lambda w: (w.move(_POINTER[0] + dx, _POINTER[1] + dy),
                           _set_pointer(_POINTER[0] + dx, _POINTER[1] + dy))]
    if name == "CLICK":
        count = int(flags.get("n", flags.get("num_clicks", 1)))
        target = numbers[0] if numbers else _POINTER
        return [lambda w: click(w, button(), target[0], target[1], count)]
    if name == "DRAG_TO":
        (x1, y1), (x2, y2) = points(2)
        return [lambda w: drag(w, button(), x1, y1, x2, y2)]
    if name == "SCROLL":
        notches = int(rest[0]) if rest and rest[0].lstrip("-").isdigit() else 0
        if abs(notches) > 5:
            raise ValueError("SCROLL only accepts 0-5 notches")
        return [lambda w: scroll(w, notches)]
    if name == "KEY_DOWN":
        if not rest:
            raise ValueError("KEY_DOWN needs a key name")
        vk = key_code(rest[0])
        return [lambda w: (w.arm_keys(), w.key(vk, True))]
    if name == "KEY_UP":
        if not rest:
            raise ValueError("KEY_UP needs a key name")
        vk = key_code(rest[0])
        return [lambda w: w.key(vk, False)]
    if name == "PRESS":
        if not rest:
            raise ValueError("PRESS needs a key name")
        vk = key_code(rest[0])
        count = int(flags.get("n", 1))
        return [lambda w: press(w, vk, count)]
    if name == "HOTKEY":
        combo = text[len(parts[0]):].strip().replace("[", "").replace("]", "").replace("'", "").replace('"', "")
        keys = [key_code(part) for part in combo.split("+") if part.strip()]
        return [lambda w: hotkey(w, keys)]
    raise ValueError(f"unknown action: {name}")


def _set_pointer(x, y):
    _POINTER[0], _POINTER[1] = x, y


_POINTER = [512, 288]


def click(window, button_id, x, y, times=1):
    """
    一次点击；右键与双击都走这里（`button=right` / `n=2`）。

    按住期间补一条移动消息：界面靠“指针还在原地”确认按下状态，只发按下+松开时
    菜单类按钮的点击计数不会成立（实测点不动）。
    """
    debug(f"CLICK client=({x},{y}) button={button_id} n={times}")
    window.move(x, y)
    _set_pointer(x, y)
    time.sleep(0.05)
    for index in range(max(1, times)):
        window.button(button_id, True, x, y)
        time.sleep(0.04)
        window.move(x, y)
        time.sleep(0.06)
        window.button(button_id, False, x, y)
        time.sleep(0.08 if index + 1 < times else 0.04)


def drag(window, button_id, x1, y1, x2, y2):
    """拖拽：显式给出起点和终点，按下 → 分步移动 → 松开。"""
    debug(f"DRAG client=({x1},{y1})->({x2},{y2}) button={button_id}")
    window.move(x1, y1)
    _set_pointer(x1, y1)
    time.sleep(0.05)
    window.button(button_id, True, x1, y1)
    time.sleep(0.08)
    steps = 10
    for step in range(1, steps + 1):
        x = round(x1 + (x2 - x1) * step / steps)
        y = round(y1 + (y2 - y1) * step / steps)
        window.move(x, y)
        _set_pointer(x, y)
        time.sleep(0.02)
    time.sleep(0.08)
    window.button(button_id, False, x2, y2)
    _set_pointer(x2, y2)
    time.sleep(0.05)


def scroll(window, notches):
    """滚轮：档位即次数，正数放大/上滚，负数缩小/下滚。"""
    if notches == 0:
        return
    step = 1 if notches > 0 else -1
    for _ in range(abs(notches)):
        window.wheel(step, *_POINTER)
        time.sleep(0.12)


def press(window, vk, times=1):
    """
    按 `times` 次（`n=次数`，默认 1）：每次都是完整的「按下 → 按住 → 松开」，两次之间再松开一会儿。
    引擎要轮询到「键还按着」才记一次按键（`GameEngine.consumeKeyPress`），所以每次都得按住一小段；
    中间留间隔，每次按下才会被单独记一次。
    """
    for index in range(max(1, times)):
        if index:
            time.sleep(0.08)
        window.arm_keys()
        window.key(vk, True)
        time.sleep(0.05)
        window.key(vk, False)


def hotkey(window, keys):
    window.arm_keys()
    for vk in keys:
        window.key(vk, True)
        time.sleep(0.02)
    for vk in reversed(keys):
        window.key(vk, False)
        time.sleep(0.02)


def enable_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        try:
            user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def default_title(out):
    """运行目录里 `cua-window.json` 的 `title`（启动器写的窗口标题），没有就退回 `RWX`。"""
    try:
        config = json.loads((Path(out) / "cua-window.json").read_text(encoding="utf-8-sig"))
        title = config.get("title")
        return str(title) if title else "RWX"
    except (OSError, ValueError):
        return "RWX"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=".", help="运行目录：截图写到 <out>/img，端口文件默认 <out>/cua-port")
    parser.add_argument("--title", help="窗口标题包含的字符串；默认取 <out>/cua-window.json 的 title，否则 RWX")
    parser.add_argument("--hwnd", type=int, default=0, help="直接指定窗口句柄（跳过标题匹配）")
    parser.add_argument("--port-file", help="端口文件；默认 <out>/cua-port")
    parser.add_argument("--no-quit", action="store_true", help="禁止 QUIT")
    parser.add_argument("--debug", action="store_true", help="打印每个动作的客户区坐标与实际投递的屏幕坐标")
    parser.add_argument("--focus", action="store_true",
                        help="每条命令前把窗口切到前台（菜单类界面需要；战场不需要）")
    opts = parser.parse_args()
    global DEBUG
    DEBUG = opts.debug
    enable_dpi_awareness()

    title = opts.title or default_title(opts.out)
    server = Server(opts.out, title, opts.hwnd, opts.port_file,
                    allow_quit=not opts.no_quit, focus=opts.focus)
    if not server.window.refresh():
        print(f"window not found: {title}", file=sys.stderr, flush=True)
        return 2
    width, height = server.window.size()
    print(f"RWX_CUA_WINDOW title={title!r} hwnd={server.window.root} canvas={server.window.canvas} "
          f"size={width}x{height} origin={server.window.origin()}", flush=True)
    server.serve()
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
