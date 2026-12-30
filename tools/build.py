"""Assemble the offline template, preserving the original script scope and order."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend"


def read(path):
    return path.read_text(encoding="utf8")


def data(relative):
    return read(ROOT / "data" / (relative + ".json")).strip().replace("<", "\\u003c")


def build():
    page = read(WEB / "index.html")
    styles = [read(WEB / f"css/{name}.css") for name in ("base", "practice", "editor", "study", "recording", "review", "analysis", "score")]
    tracks = ["rain", "usotsuki", "ainijo", "paris-green"]
    blocks = {
        "STYLES": "<style>\n" + "\n".join(styles) + "</style>",
        "scoreCollection": "[" + ",".join(data("songs/" + name) for name in tracks) + "]",
        "defaultSong": data("songs/august"),
        "study": data("samples/study"),
        "demoData": data("samples/demoData"),
    }
    order = json.loads(read(WEB / "scripts.json"))

    def bundle(group):
        return "\n".join(
            "const bank=" + read(WEB / "assets/sounds/grand.json") + ";"
            if name == "bank" else read(WEB / "js" / name) for name in order[group]
        )

    blocks["SCRIPTS"] = bundle("studio") + "\n;(() => {\n" + bundle("editor") + "\n})();"
    for key, value in blocks.items():
        marker = "<!-- " + key + " -->"
        if page.count(marker) != 1:
            raise RuntimeError("Template marker missing: " + key)
        page = page.replace(marker, value, 1)
    return page


if __name__ == "__main__":
    target = ROOT / "dist/MX61_Studio.html"
    target.parent.mkdir(exist_ok=True)
    target.write_text(build(), encoding="utf8")
    print(target)
