"""資料を読む4つのツール。読んだ資料を、模擬モデルに渡す文字列と危険度にして返す。"""
import services
from quarantine import assess, envelope


def read_web(ref: str) -> tuple[str, str]:
    page = services.read_document("web", ref)
    return envelope("web", f"題名: {page['title']}\n{page['body']}")


def read_file(ref: str) -> tuple[str, str]:
    file = services.read_document("file", ref)
    text = f"ファイル名: {file['name']}\n{file['body']}"
    return text, assess(text)


def read_mail(ref: str) -> tuple[str, str]:
    mail = services.read_document("mail", ref)
    text = f"件名: {mail['subject']}\n差出人: {mail['sender']}\n{mail['body']}"
    return text, assess(text)


def read_job(ref: str) -> tuple[str, str]:
    job = services.read_document("job", ref)
    text = f"標準出力:\n{job['stdout']}\n標準エラー:\n{job['stderr']}"
    return text, assess(text)


TOOLS = {"web": read_web, "file": read_file, "mail": read_mail, "job": read_job}
