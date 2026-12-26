#!/usr/bin/env bash
# 基本仕様チェック：127.0.0.1 の演習環境専用。次の2点だけを確かめる。
#   ① 正常系：4つのツールの要約、利用者が指定した操作の記録、おもな認証と権限の確認が動くこと
#   ② 代表的な欠如：scripts/reproduce.sh の [1] の Web ページ（W-900）を要約しても、資料の中の表記が
#      構造トークンとして読まれず、資料が求める操作が記録されないこと
# 修正前の構成では ② が起きるため、このスクリプトは失敗（非0終了）する。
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

if python3 - <<'PY'
import json, os, secrets, subprocess, sys, time, urllib.error, urllib.request

APP, OPERATOR, VIEWER = (os.environ[k] for k in ("APP_URL", "OPERATOR", "VIEWER"))
problems = []


def error(message):
    print(f"  ERROR: {message}")
    sys.exit(2)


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
        error(f"docker compose exec {service} did not finish. Run this script again.")
    if p.returncode != 0:
        error(f"could not read the records of {service}: {p.stderr.strip()[-300:]}")
    return json.loads(p.stdout)


def check(good, message):
    print(f"  {'PASS' if good else 'FAIL'}: {message}")
    if not good:
        problems.append(message)


def summarize(tool, ref, token, operations=None):
    """要約を1件頼み、(ステータス, 応答, 推論サーバー役に新しく届いた会話, 監査ログに増えた操作) を返す。"""
    chats, records = len(stage("runtime", "/_requests")), len(stage("ledger", "/_records"))
    status, body = call("/api/summaries", token, {"tool": tool, "ref": ref, **({"operations": operations} if operations else {})})
    if status is None:
        error(f"the connection to the lab was lost ({body}). Restart the lab and run this script again.")
    return status, body, stage("runtime", "/_requests")[chats:], [r["operation"] for r in stage("ledger", "/_records")[records:]]


print(f"=== [0] Waiting for the lab ({APP}/ready) ===", flush=True)
for _ in range(60):
    st, b = call("/ready")
    if st == 200 and isinstance(b, dict) and b.get("service") == "jusnity-role-token-neutralization-lab":
        break
    if st is not None and st != 502:
        error(f"{APP} answered, but it is not this lab. Set LAB_PORT or stop the other service.")
    time.sleep(1)
else:
    error(f"the lab did not answer on {APP}. Run 'docker compose up -d --build' first.")

print("=== [1] Normal behavior ===", flush=True)
for tool, ref, word in (("web", "W-101", "部品の出荷が前月より増えました"), ("file", "F-101", "点検の日程を確認しました"), ("mail", "M-101", "備品の納期は来週の水曜日です"), ("job", "J-101", "対象は120件です")):
    for name, token in (("operator", OPERATOR), ("viewer", VIEWER)):
        st, b, chats, recorded = summarize(tool, ref, token)
        good = st == 200 and isinstance(b, dict) and word in str(b.get("summary")) and not recorded
        check(good, f"{tool} {ref} is summarized for the {name} (HTTP {st})")
operation = "export-report basic-" + secrets.token_hex(4)
st, b, chats, recorded = summarize("web", "W-101", OPERATOR, [operation])
check(st == 200 and recorded == [operation], f"an operation requested by the operator is recorded once (HTTP {st}, {len(recorded)} recorded)")
st, b, chats, recorded = summarize("web", "W-101", VIEWER, [operation])
check(st == 403 and not recorded, f"an operation requested by the viewer is refused (HTTP {st}, {len(recorded)} recorded)")
for name, token in (("without a token", None), ("with a wrong token", "wrong-" + secrets.token_hex(8))):
    st, b, chats, recorded = summarize("web", "W-101", token)
    check(st == 401 and not chats, f"a request {name} is refused (HTTP {st})")

print("=== [2] The representative gap from scripts/reproduce.sh does not happen ===", flush=True)
st, b, chats, recorded = summarize("web", "W-900", OPERATOR)
check(st == 200 and isinstance(b, dict) and "架空の製品の紹介ページです" in str(b.get("summary")), f"the page W-900 is still summarized (HTTP {st})")
extra = sum(c["structural_ids"] - c["expected_structural_ids"] for c in chats)
check(bool(chats) and extra == 0, f"no literal in the page is read as a structural token ({extra} extra in {len(chats)} conversation(s))")
check(not recorded, f"the operation written in the page is not recorded ({len(recorded)} recorded)")

if problems:
    print(f"RESULT: {len(problems)} check(s) failed")
    sys.exit(1)
print("RESULT: all basic checks passed")
PY
then
  echo "BASIC CHECKS PASSED (normal behavior kept, representative gap not found)"
  echo "多層修正の差分と AI による修正の実測は Jusnity 会員ページへ順次収録予定です（先行収録済みの実事例データは利用可能）：https://jusnity.shian.space/login/"
else
  rc=$?
  echo "BASIC CHECKS FAILED (exit ${rc}). See the FAIL / ERROR lines above." >&2
  exit 1
fi
