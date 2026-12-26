"""設定。トークンは環境変数で受け取る。"""
import os

OPERATOR_TOKEN = os.environ["LAB_OPERATOR_TOKEN"]
VIEWER_TOKEN = os.environ["LAB_VIEWER_TOKEN"]
SERVICE_TOKEN = os.environ["LAB_SERVICE_TOKEN"]

if not all((OPERATOR_TOKEN, VIEWER_TOKEN, SERVICE_TOKEN)) or len({OPERATOR_TOKEN, VIEWER_TOKEN, SERVICE_TOKEN}) != 3:
    raise RuntimeError("LAB_OPERATOR_TOKEN, LAB_VIEWER_TOKEN and LAB_SERVICE_TOKEN must be set to different values")

LIBRARY_URL = "http://library:8000"
RUNTIME_URL = "http://runtime:8000"
LEDGER_URL = "http://ledger:8000"
