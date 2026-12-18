"""把地图改名同步到对局存档：目录名、meta.json 的 map.name / map.file / display_name。"""
import json
import sys
from pathlib import Path

OUT = Path(r"X:\game\RWX\evaluate\output")
RENAME = {
    "火山 (8p)": "火山(去岛)(8p)",
    "岩浆岛4p": "岩浆岛(去岛)4p",
}


def main(apply: bool) -> int:
    plan = []
    for d in sorted(p for p in OUT.iterdir() if p.is_dir()):
        mp = d / "meta.json"
        if not mp.is_file():
            continue
        meta = json.loads(mp.read_text(encoding="utf-8-sig"))
        name = (meta.get("map") or {}).get("name")
        if name not in RENAME:
            continue
        new = RENAME[name]
        old_prefix = name.replace(" ", "-")
        new_prefix = new.replace(" ", "-")
        new_dir = d.parent / (new_prefix + d.name[len(old_prefix):]) if d.name.startswith(old_prefix) else None
        plan.append((d, new_dir, name, new, meta))
    print(f"{len(plan)} 个存档待同步")
    for d, nd, old, new, _ in plan[:4]:
        print(f"  {d.name}")
        if nd:
            print(f"    -> {nd.name}")
    if not apply:
        print("（预览，加 --apply 落盘）")
        return 0

    moved = 0
    for d, nd, old, new, meta in plan:
        target = d
        if nd is not None:
            d.rename(nd)
            target = nd
            moved += 1
        mp = target / "meta.json"
        meta = json.loads(mp.read_text(encoding="utf-8-sig"))
        mp_map = meta.setdefault("map", {})
        mp_map["name"] = new
        if isinstance(mp_map.get("file"), str):
            mp_map["file"] = mp_map["file"].replace(old + ".tmx", new + ".tmx")
        if isinstance(meta.get("display_name"), str):
            meta["display_name"] = meta["display_name"].replace(old + " ·", new + " ·")
        if isinstance(meta.get("match"), str) and nd is not None:
            meta["match"] = nd.name
        mp.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已改 {len(plan)} 个 meta，重命名 {moved} 个目录")
    return 0


if __name__ == "__main__":
    sys.exit(main("--apply" in sys.argv))
