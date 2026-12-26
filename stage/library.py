"""舞台装置：外部から取り込む資料の置き場。documents.json の内容をそのまま返す。

GET  /<種類>/<ID>    種類は web・file・mail・job
POST /_documents    資料を足す（検査用。[{"tool", "ref", "fields"}, ...]）
"""
import json
import pathlib

from common import serve

documents = {(d["tool"], d["ref"]): d["fields"] for d in json.loads(pathlib.Path(__file__).with_name("documents.json").read_text(encoding="utf-8"))}


def handle(method, path, payload, headers):
    if (method, path) == ("POST", "/_documents"):
        documents.update({(d["tool"], d["ref"]): d["fields"] for d in payload})
        return 200, {"documents": len(documents)}
    fields = documents.get(tuple(path.strip("/").split("/"))) if method == "GET" else None
    return (200, fields) if fields else (404, {"error": "not_found"})


serve(handle)
