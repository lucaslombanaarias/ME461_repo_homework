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
def data_uri(name, mime):
    path = os.path.join(PY, "data", "assets", name)
    if not os.path.exists(path):
        return ""
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode("ascii")


html = (html.replace("__STORY__", json.dumps(story, separators=(",", ":"), ensure_ascii=False))
        .replace("__PHOTO__", photo)
        .replace("__BODY_GUY__", data_uri("body_guy.png", "image/png"))
        .replace("__BODY_GIRL__", data_uri("body_girl.png", "image/png")))
out = os.path.join(HERE, "index.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print(f"wrote {out} ({os.path.getsize(out) // 1024} KB)")
