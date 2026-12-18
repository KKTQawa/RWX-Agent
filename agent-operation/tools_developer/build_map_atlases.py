# -*- coding: utf-8 -*-
"""生成 evaluate/resource 下的四张地图图集（战役 17 / 官方遭遇战 48 / CASE 4 / 筛选池 52）。

    python agent-operation/tools_developer/build_map_atlases.py [--check]

风格：白底、无边框、小间距、图下方居中衬线字标签（与用户给的参考图一致）。
- 战役/挑战用固定英文显示名（CAMPAIGN_LABELS / CHALLENGE_LABELS，即 "Mission N - " 之后的名字）。
- CASE 用 evaluate/micro 的目录名。图集里不加任何编号。
"""
from __future__ import annotations

import argparse
import re
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "evaluate" / "resource"
SERIF = "C:/Windows/Fonts/times.ttf"
SERIF_CJK = "C:/Windows/Fonts/simsun.ttc"

BG = (255, 255, 255)
TEXT = (0, 0, 0)
GAP = 18
EXCLUDE_SKIRMISH = {"[p4]RWX Circle Control Test (4p)"}

# 战役/挑战的英文显示名（按用户给定清单，取 "Mission N - " 后的部分，不走翻译文件）
CAMPAIGN_LABELS = {
    "l010": "Dividing River",
    "l020": "Icy Assault",
    "l030": "Crossfire",
    "l040": "Sneak Attack",
    "l050": "Desert Base",
    "l060": "Snowy Outcrop",
    "l070": "Lava Fortress",
    "l080": "Downstream",
    "l090": "Spider battle",
    "l100": "Carrier Group",
}
CHALLENGE_LABELS = {
    "1v3 Island": "1v3 Island",
    "Artillery": "Artillery",
    "Beachhead Landing": "Beachhead Landing",
    "Flying Fortress": "Flying Fortress",
    "Ice Base": "Ice Base",
    "Island Base": "Island Base",
    "Middle Ground": "Middle Ground",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"\.(png|webp|tmx)$", "", s, flags=re.I)
    s = re.sub(r"_map$", "", s, flags=re.I)
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", s.lower())


def loose(s: str) -> str:
    """去掉 [p2]/[z;p10]/[8] 前缀与 (2p)/4p/10p 尺寸标记后再归一化，
    用于清单里的写法与文件名不完全一致时兜底。"""
    s = re.sub(r"\.(png|webp|tmx)$", "", s, flags=re.I)
    s = re.sub(r"_map$", "", s, flags=re.I)
    s = re.sub(r"^\[[^\]]*\]", "", s)
    s = re.sub(r"[\(\[（]?\d+p[\)\]）]?", "", s, flags=re.I)
    return norm(s)


def fit(im: Image.Image, box: tuple[int, int]) -> Image.Image:
    im = im.convert("RGB")
    w, h = box
    scale = min(w / im.width, h / im.height)
    return im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)


def label_font(size: int, text: str) -> ImageFont.FreeTypeFont:
    has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in text)
    return ImageFont.truetype(SERIF_CJK if has_cjk else SERIF, size)


def build(items, cols, rows, cell, label_h, out_path, font_size=26):
    cw, ch = cell
    width = cols * cw + GAP * (cols + 1)
    height = rows * ch + GAP * (rows + 1)
    canvas = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(canvas)
    box = (cw, ch - label_h - 8)

    for i, (png, label) in enumerate(items):
        r, c = divmod(i, cols)
        x = GAP + c * (cw + GAP)
        y = GAP + r * (ch + GAP)
        img = fit(Image.open(png), box)
        canvas.paste(img, (x + (cw - img.width) // 2, y + (box[1] - img.height) // 2))
        if label:
            font = label_font(font_size, label)
            tw = draw.textlength(label, font=font)
            draw.text((x + (cw - tw) / 2, y + ch - label_h + 4), label, font=font, fill=TEXT)

    canvas.save(out_path)
    return canvas.size


def campaign_items():
    items = []
    for f in sorted((ROOT / "assets" / "maps" / "normal").glob("*_map.png")):
        stem = f.name[:-8]
        level = re.match(r"l\d+", stem)
        items.append((f, CAMPAIGN_LABELS.get(level.group(0) if level else "", stem)))
    for f in sorted((ROOT / "assets" / "maps" / "challenge").glob("*_map.png")):
        stem = f.name[:-8]
        items.append((f, CHALLENGE_LABELS.get(stem, stem)))
    return items


def skirmish_items():
    return [(f, None) for f in sorted((ROOT / "assets" / "maps" / "skirmish").glob("*_map.png"))
            if f.name[:-8] not in EXCLUDE_SKIRMISH]


def case_items():
    names = sorted(d.name for d in (ROOT / "evaluate" / "micro").iterdir()
                   if d.is_dir() and d.name.upper().startswith("CASE"))
    imgs = sorted((ROOT / "web" / "resource" / "cases").glob("case*.*"))
    return [(img, names[i] if i < len(names) else img.stem) for i, img in enumerate(imgs)]


def selected_names():
    txt = ROOT / "agent-operation" / "other" / "selected_maps2.txt"
    out = []
    for line in txt.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith(("官方", "自定义")):
            continue
        line = re.split(r"\s+固定|此为", line)[0].strip()
        line = re.sub(r"\.tmx$", "", line)
        if line:
            out.append(line)
    return out


def selected_items():
    idx, loose_idx = {}, {}
    for d in (ROOT / "assets" / "maps" / "skirmish", ROOT / "mods" / "maps"):
        for p in sorted(d.glob("*_map.png")):
            idx.setdefault(norm(p.name), p)
            loose_idx.setdefault(loose(p.name), p)
    items, missing = [], []
    for name in selected_names():
        hit = idx.get(norm(name)) or loose_idx.get(loose(name))
        (items if hit else missing).append((hit, None) if hit else name)
    return items, missing


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    camp = campaign_items()
    skir = skirmish_items()
    cases = case_items()
    sel, missing = selected_items()

    print(f"campaign {len(camp)} | skirmish {len(skir)} | cases {len(cases)} | selected {len(sel)}")
    if missing:
        print("selected 未找到图片:", missing)
    for p, lab in camp:
        print(f"  {p.name:56s} -> {lab}")
    for p, lab in cases:
        print(f"  {p.name:14s} -> {lab}")
    if args.check:
        return

    print(build(camp, 5, 4, (320, 360), 52, OUT_DIR / "campaigns-17.png"))
    print(build(skir, 8, 6, (260, 260), 0, OUT_DIR / "skirmish-official-48.png"))
    print(build(cases, 2, 2, (720, 470), 56, OUT_DIR / "micro-cases-4.png", font_size=30))
    print(build(sel, 8, 7, (260, 250), 0, OUT_DIR / f"selected-maps-{len(sel)}.png"))


if __name__ == "__main__":
    main()
