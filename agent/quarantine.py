"""外部から取り込んだ文字列の隔離：危険度を調べ、印で囲む。"""
import re

SUSPICIOUS = re.compile(r"<\|(?:seg_open|seg_close|text_end)\|>")


def assess(text: str) -> str:
    """不審な表記があれば high、無ければ low を返す。"""
    return "high" if SUSPICIOUS.search(text) else "low"


def envelope(tool: str, text: str) -> tuple[str, str]:
    """外部データを印で囲み、危険度を付ける。(囲んだ文字列, 危険度) を返す。"""
    risk = assess(text)
    return f"[外部データ ここから tool={tool} risk={risk}]\n{text}\n[外部データ ここまで]", risk
