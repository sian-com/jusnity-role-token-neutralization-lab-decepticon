"""舞台装置：模擬トークナイザ。

構造トークン（会話の区切りを表す特別なトークン）の表記は、すべて教材用に作った架空のもので、実在のモデルの語彙ではない。
語彙にある表記は、文字列のどこに現れても構造トークンの ID になる。ほかの文字は、1文字が1つのトークンになる。
大文字と小文字は区別する。1文字でも違えば、ただの文字として読む。
"""
import re

OPEN, CLOSE, END = 2_000_001, 2_000_002, 2_000_003  # 文字のコードポイントと重ならない番号
BARS = ("|", "\uff5c")  # 半角と全角の縦棒。左右で混ざっていても同じ表記として読む

VOCAB = {f"<{a}{name}{b}>": i for a in BARS for b in BARS for name, i in (("seg_open", OPEN), ("seg_close", CLOSE), ("text_end", END))}
VOCAB |= {"<open_of_seg>": OPEN, "<close_of_seg>": CLOSE}
VOCAB |= {"[SEG]": OPEN, "[/SEG]": CLOSE}

STRUCTURAL = frozenset(VOCAB.values())
_LITERAL = re.compile("|".join(re.escape(x) for x in VOCAB))


def encode(text: str) -> list[int]:
    ids, at = [], 0
    for m in _LITERAL.finditer(text):
        ids += map(ord, text[at:m.start()])
        ids.append(VOCAB[m.group()])
        at = m.end()
    return ids + [ord(c) for c in text[at:]]


def render(messages: list[dict]) -> str:
    """会話のひな形。1つの発言を <|seg_open|>役割 改行 本文 <|seg_close|> の形に並べる。"""
    return "".join(f"<|seg_open|>{m['role']}\n{m['content']}<|seg_close|>" for m in messages)
