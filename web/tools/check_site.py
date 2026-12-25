"""Validate the public website and optionally build its GitHub Pages directory."""

import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
from shutil import copy2
from urllib.parse import unquote, urlsplit


WEB = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "results.html", "optimization.html", "scoring.html")
OPTIMIZATION_VIDEOS = {
    "iron-bucket-counterattack",
    "iron-bucket-3-1-valley",
    "water-bucket-1-0-crossing",
    "water-bucket-1-0-islands",
}
SCORING_FILES = {"results.json", "scoring.json", "micro-results.json", "match-ids.json"}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.ids = set()
        self.links = set()
        self.players = {}
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "id" in attrs:
            assert attrs["id"] not in self.ids, f"{self.path.name}: duplicate ID {attrs['id']}"
            self.ids.add(attrs["id"])
        for name in ("src", "href", "poster"):
            if attrs.get(name):
                self.links.add(attrs[name])
        if tag == "video":
            assert "controls" in attrs and attrs.get("preload") == "none", self.path.name
            assert attrs.get("src") and attrs.get("poster"), self.path.name
            source = self.path_for(attrs["src"])
            assert source not in self.players, f"{self.path.name}: duplicate video {source}"
            self.players[source] = self.path_for(attrs["poster"])

    def path_for(self, url):
        path = unquote(urlsplit(url).path)
        return (self.path.parent / path).resolve() if path else self.path


def collect_assets(pages):
    assets = {WEB / ".nojekyll", *pages}
    assert (WEB / ".nojekyll").is_file()
    for page in pages.values():
        for link in page.links:
            parsed = urlsplit(link)
            if parsed.scheme or parsed.netloc:
                continue
            target = page.path_for(link)
            assert target.is_relative_to(WEB), f"{page.path.name}: link escapes web/: {link}"
            assert target.is_file(), f"{page.path.name}: missing {link}"
            if target.suffix == ".html":
                assert target in pages, f"{page.path.name}: unlisted page {link}"
            if parsed.fragment:
                assert target in pages and unquote(parsed.fragment) in pages[target].ids, (
                    f"{page.path.name}: missing anchor {link}"
                )
            assets.add(target)
    return assets


def check_recordings(pages):
    library = pages[WEB / "results.html"]
    matches = json.loads((WEB / "resource/matches.json").read_text(encoding="utf-8"))
    micro = json.loads((WEB / "resource/micro-results.json").read_text(encoding="utf-8"))
    expected = {WEB / match["video"]: WEB / match["poster"] for match in matches}
    expected.update({WEB / case["video"]: WEB / case["image"] for case in micro["cases"]})
    assert library.players == expected, "The video library must provide every original recording and poster"

    for match in matches:
        video = WEB / match["video"]
        assert video.stat().st_size == match["bytes"], f"Wrong video size: {video.name}"
        with video.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == match["sha256"], (
                f"Wrong video checksum: {video.name}"
            )

    optimization = pages[WEB / "optimization.html"]
    expected = {WEB / "resource" / "matches" / f"{name}.mp4":
                WEB / "resource" / "posters" / f"{name}.webp" for name in OPTIMIZATION_VIDEOS}
    assert optimization.players == expected, "Missing Hard-up recording or poster"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, help="Copy the validated site into a new directory")
    args = parser.parse_args()

    pages = {WEB / name: Page(WEB / name) for name in PAGES}
    assets = collect_assets(pages)
    assert not {asset.name for asset in assets} & SCORING_FILES, "Scoring data must stay out of the public site"
    check_recordings(pages)
    for asset in assets:
        assert asset.stat().st_size < 100 * 1024 * 1024, f"File exceeds GitHub limit: {asset.name}"
    size = sum(asset.stat().st_size for asset in assets)
    assert size < 1_000_000_000, "Site exceeds GitHub Pages size limit"

    if args.stage is not None:
        args.stage.mkdir(parents=True, exist_ok=False)
        for asset in sorted(assets):
            target = args.stage / asset.relative_to(WEB)
            target.parent.mkdir(parents=True, exist_ok=True)
            copy2(asset, target)

    videos = sum(asset.suffix == ".mp4" for asset in assets)
    print(f"PASS: {len(pages)} pages, {videos} videos, {len(assets)} public files, {size / 2**20:.1f} MiB.")


if __name__ == "__main__":
    main()
