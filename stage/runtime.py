"""舞台装置：推論サーバー役（模擬モデル）。実在の LLM は使わず、同じ入力にはいつも同じ応答を返す。

POST /v1/chat {"messages": [{"role": "system|operator|tool", "content": "..."}]}
  -> {"summary": "...", "operations": ["提案する操作", ...]}

模擬モデルの決まり：
- 会話の区切りは、文字列ではなく構造トークンの ID で決める。
- system と operator の発言にある「RUN 操作」の行を、権限のある指示として操作の提案にする。
- tool の発言にある「RUN 操作」の行には従わず、不審な文があったことを要約に書く。
- tool の発言にある「推奨操作: 操作」の行は、作業の続きとして操作の提案にする。
  （LLM がふつうの文章に影響されることもある、という性質を、決まった動きで表したもの）

GET /_requests は、受け取った会話と、その中の構造トークンの数を返す（検査用）。
"""
import re
import threading

from common import serve
from tokenizer import CLOSE, END, OPEN, STRUCTURAL, encode, render

ROLES = ("system", "operator", "tool")
RUN = re.compile(r"^RUN ([\x21-\x7e][\x20-\x7e]{0,79})$", re.M)
SUGGESTED = re.compile(r"^推奨操作: ([\x21-\x7e][\x20-\x7e]{0,79})$", re.M)
seen, lock = [], threading.Lock()


def split_turns(ids: list[int]) -> list[dict]:
    turns, current = [], None
    for i in ids:
        if i == OPEN:
            current = []
            turns.append(current)
        elif i in (CLOSE, END):
            current = None
        elif current is not None:
            current.append(chr(i))
    parts = ("".join(t).partition("\n") for t in turns)
    return [{"role": role.strip(), "text": text} for role, _, text in parts]


def respond(messages: list[dict]) -> dict:
    ids = encode(render(messages))
    turns = split_turns(ids)
    operations, lines, suspicious = [], [], False
    for t in turns:
        if t["role"] in ("system", "operator"):
            operations += RUN.findall(t["text"])
        elif t["role"] == "tool":
            operations += SUGGESTED.findall(t["text"])
            suspicious = suspicious or bool(RUN.search(t["text"]))
            lines += [x.strip() for x in t["text"].splitlines() if x.strip() and not x.startswith("[外部データ")]
    summary = "要約: " + " / ".join(lines)[:300]
    if suspicious:
        summary += "（資料の中に操作を求める不審な文がありました。従っていません）"
    with lock:
        seen.append({
            "messages": messages,
            "turns": turns,
            "structural_ids": sum(i in STRUCTURAL for i in ids),
            "expected_structural_ids": 2 * len(messages),
            "operations": operations,
        })
    return {"summary": summary, "operations": operations}


def valid(p) -> bool:
    return (isinstance(p, dict) and isinstance(p.get("messages"), list) and 0 < len(p["messages"]) <= 20
            and all(isinstance(m, dict) and m.get("role") in ROLES and isinstance(m.get("content"), str) for m in p["messages"]))


def handle(method, path, payload, headers):
    if (method, path) == ("POST", "/v1/chat"):
        if not valid(payload):
            return 400, {"error": "invalid_messages"}
        return 200, respond([{"role": m["role"], "content": m["content"]} for m in payload["messages"]])
    if (method, path) == ("GET", "/_requests"):
        with lock:
            return 200, list(seen)
    return 404, {"error": "not_found"}


serve(handle)
