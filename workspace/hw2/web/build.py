"""Build the browser demo: inject data/story.json and the board photo into
index.template.html -> index.html.  Run from anywhere:

    python build.py
"""

import base64
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "python")

with open(os.path.join(PY, "data", "story.json"), encoding="utf-8-sig") as f:
    story = json.load(f)
photo_path = os.path.join(PY, "data", "assets", "board.png")
photo = ""
if os.path.exists(photo_path):
    with open(photo_path, "rb") as f:
        photo = "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")

with open(os.path.join(HERE, "index.template.html"), encoding="utf-8") as f:
    html = f.read()
html = (html.replace("__STORY__", json.dumps(story, separators=(",", ":"), ensure_ascii=False))
        .replace("__PHOTO__", photo)
)
out = os.path.join(HERE, "index.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print(f"wrote {out} ({os.path.getsize(out) // 1024} KB)")
