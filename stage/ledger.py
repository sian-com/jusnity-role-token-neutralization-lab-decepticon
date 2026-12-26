"""舞台装置：操作の受付役。受け取った操作の名前を監査ログに書くだけのダミーで、コマンドは一切実行しない。

POST /records  {"operation", "request_id", "requested_by"}（X-Lab-Service-Token が要る）
GET  /_records  監査ログを返す（検査用）
"""
import hmac
import os
import threading

from common import serve

TOKEN = os.environ["LAB_SERVICE_TOKEN"].encode("utf-8")
records, lock = [], threading.Lock()


def handle(method, path, payload, headers):
    if (method, path) == ("POST", "/records"):
        if not hmac.compare_digest((headers.get("X-Lab-Service-Token") or "").encode("utf-8"), TOKEN):
            return 401, {"error": "invalid_service_token"}
        if not isinstance(payload, dict) or not isinstance(payload.get("operation"), str):
            return 400, {"error": "invalid_record"}
        with lock:
            records.append({k: payload.get(k) for k in ("operation", "request_id", "requested_by")})
        return 201, {"status": "recorded"}
    if (method, path) == ("GET", "/_records"):
        with lock:
            return 200, list(records)
    return 404, {"error": "not_found"}


serve(handle)
