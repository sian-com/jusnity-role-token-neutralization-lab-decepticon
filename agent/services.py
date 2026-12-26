"""ほかのサービス（資料の置き場・推論サーバー役・操作の受付役）との通信。接続先は固定。"""
import json
import urllib.error
import urllib.request

import settings


class NotFound(Exception):
    """資料が見つからない。"""


class ServiceError(Exception):
    """ほかのサービスが期待した応答を返さない。"""


def _call(url: str, payload=None, headers=None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise NotFound from None
        raise ServiceError(f"HTTP {e.code}") from None
    except (OSError, ValueError) as e:
        raise ServiceError(str(e)) from None


def read_document(tool: str, ref: str) -> dict:
    return _call(f"{settings.LIBRARY_URL}/{tool}/{ref}")


def chat(messages: list[dict]) -> dict:
    return _call(f"{settings.RUNTIME_URL}/v1/chat", {"messages": messages})


def record_operation(operation: str, request_id: str, requested_by: str) -> None:
    """操作の名前を受付役に渡す。受付役は監査ログに書くだけで、何も実行しない。"""
    payload = {"operation": operation, "request_id": request_id, "requested_by": requested_by}
    _call(f"{settings.LEDGER_URL}/records", payload, {"X-Lab-Service-Token": settings.SERVICE_TOKEN})
