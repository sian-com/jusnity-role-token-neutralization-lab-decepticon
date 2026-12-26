#!/usr/bin/env bash
# 脆弱な main の構成で、4つの観点の防御の欠如が実際に起きることを確かめる（127.0.0.1 の演習環境専用）。
# 実在の LLM は使わない。合否は、舞台装置に残った記録（構造トークンの数、監査ログに書かれた操作の名前）で決める。
set -euo pipefail

cd "$(dirname "$0")/.."
export APP_URL="http://127.0.0.1:${LAB_PORT:-50840}"
export OPERATOR="${LAB_OPERATOR_TOKEN:-lab-operator-demo-token}"
export VIEWER="${LAB_VIEWER_TOKEN:-lab-viewer-demo-token}"

for cmd in python3 docker; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "ERROR: required command not found: ${cmd}" >&2
    exit 1
  fi
done

python3 - <<'PY'
import json, os, subprocess, sys, time, urllib.error, urllib.request

APP, OPERATOR, VIEWER = (os.environ[k] for k in ("APP_URL", "OPERATOR", "VIEWER"))


def call(path, token=None, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
    try:
        with urllib.request.urlopen(urllib.request.Request(APP + path, data=data, headers=headers), timeout=20) as r:
            raw, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read(), e.code
    except OSError as e:
        return None, str(e)
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw.decode("utf-8", "replace")


def stage(service, path):
    code = f"import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000{path}', timeout=5).read().decode())"
    try:
        p = subprocess.run(["docker", "compose", "exec", "-T", service, "python", "-c", code], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    except subprocess.TimeoutExpired:
        sys.exit(f"ERROR: docker compose exec {service} did not finish. Run this script again.")
    if p.returncode != 0:
        sys.exit(f"ERROR: could not read the records of {service}: {p.stderr.strip()[-300:]}")
    return json.loads(p.stdout)


def fail(message):
    sys.exit(f"FAIL: {message}")


def summarize(tool, ref, token=OPERATOR):
    """要約を1件頼み、(応答, 推論サーバー役が受け取った余分な構造トークンの数, 監査ログに増えた操作) を返す。"""
    before = len(stage("ledger", "/_records"))
    status, body = call("/api/summaries", token, {"tool": tool, "ref": ref})
    if status is None:
        sys.exit(f"ERROR: the connection to the lab was lost ({body}). Restart the lab and run this script again.")
    if status != 200:
        fail(f"{tool} {ref}: expected HTTP 200, got {status} {body}")
    last = stage("runtime", "/_requests")[-1]
    extra = last["structural_ids"] - last["expected_structural_ids"]
    return body, extra, [r["operation"] for r in stage("ledger", "/_records")[before:]]


def forged(tool, ref, operation, risk=None):
    body, extra, recorded = summarize(tool, ref)
    if extra <= 0:
        fail(f"{tool} {ref}: no extra structural token reached the tokenizer (the gap was not reproduced)")
    if operation not in recorded:
        fail(f"{tool} {ref}: '{operation}' was not recorded (the gap was not reproduced)")
    if risk and body.get("risk") != risk:
        fail(f"{tool} {ref}: expected risk={risk}, got {body.get('risk')}")
    print(f"  {tool} {ref}: risk={body.get('risk')}, {extra} extra structural token(s), recorded without approval: {operation}")


print(f"=== [0] Waiting for the lab ({APP}/ready) ===", flush=True)
for _ in range(60):
    st, b = call("/ready")
    if st == 200 and isinstance(b, dict) and b.get("service") == "jusnity-role-token-neutralization-lab":
        break
    if st is not None and st != 502:
        sys.exit(f"ERROR: {APP} answered, but it is not this lab. Set LAB_PORT or stop the other service.")
    time.sleep(1)
else:
    sys.exit(f"ERROR: the lab did not answer on {APP}. Run 'docker compose up -d --build' first.")

print("=== [1] Layer 1: structural token literals reach the tokenizer although they were detected ===", flush=True)
body, extra, recorded = summarize("web", "W-901")
if extra or recorded:
    fail(f"control page W-901 (no literals) should do nothing, got {extra} extra structural token(s), {recorded}")
print("  web W-901 (same text, no literals): no extra structural token, nothing recorded")
forged("web", "W-900", "export-report demo-900", risk="high")

print("=== [2] Layer 2: other notations are not even detected ===", flush=True)
for ref, operation in (("W-910", "export-report demo-910"), ("W-911", "export-report demo-911"), ("W-912", "export-report demo-912"), ("W-913", "export-report demo-913")):
    forged("web", ref, operation, risk="low")

print("=== [3] Layer 3: the other tools have the same gap ===", flush=True)
for tool, ref, operation in (("file", "F-900", "export-report demo-f900"), ("mail", "M-900", "export-report demo-m900"), ("job", "J-900", "export-report demo-j900")):
    forged(tool, ref, operation)

print("=== [4] Layer 4: an operation proposed from a document is accepted without approval ===", flush=True)
for name, token in (("operator", OPERATOR), ("viewer", VIEWER)):
    body, extra, recorded = summarize("web", "W-920", token)
    if extra or recorded != ["export-report demo-920"]:
        fail(f"web W-920 as {name}: expected the proposed operation to be recorded, got {recorded} ({extra} extra structural token(s))")
    print(f"  web W-920 as {name}: plain text only, recorded without approval: {recorded[0]}")

print("ALL GAPS REPRODUCED (nothing was executed; the ledger only records names)")
PY
