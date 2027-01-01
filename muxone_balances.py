"""Per-account credit balance readers for TRAE, Loomy and MiniMax Code."""
import json
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import muxone_providers as mp

_CACHE = {}
_LOCK = threading.RLock()
_TTL = 60
_NAMES = {"trae": "TRAE", "loomy": "Loomy", "minimax": "MiniMax Code", "teleagent": "TeleAgent", "freebuff": "Freebuff"}
_ROOT = Path(__file__).resolve().parent
_FREEBUFF_UA = "ai-sdk/openai-compatible/0.0.0-test/codebuff ai-sdk/provider-utils/3.0.25 runtime/browser"


def _num(value):
    try:
        return float(value or 0)
    except Exception:
        return 0.0


def _get_json(url, headers, method="GET", body=None, timeout=20):
    data = None
    headers = dict(headers)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _loomy_balance(account):
    token = str(account.get("token") or "")
    if not token:
        raise RuntimeError("还没有 token")
    data = _get_json(
        "https://loomyad.xunfei.cn/api/v1/points/records?pageNo=1&pageSize=1&recordType=all",
        {"accept": "application/json", "authorization": "Bearer " + token, "token": token},
    )
    if str(data.get("code") or "") not in ("000000", ""):
        raise RuntimeError(str(data.get("desc") or data.get("message") or "Loomy 余额查询失败"))
    row = data.get("data") if isinstance(data.get("data"), dict) else {}
    daily = _num(row.get("dailyBalance"))
    permanent = _num(row.get("balance"))
    available = _num(row.get("availableBalance") or (daily + permanent))
    return {
        "remain": available,
        "total": 0.0,
        "used": 0.0,
        "daily": daily,
        "permanent": permanent,
        "unit": "积分",
    }


def _minimax_balance(account):
    token = str(account.get("token") or "")
    if not token:
        raise RuntimeError("还没有 token")

    def fetch_details(value):
        return _get_json(
            "https://agent.minimax.cn/minimax-cloud/api/v1/credit/details",
            {"Accept": "application/json", "Authorization": "Bearer " + value},
        )

    try:
        data = fetch_details(token)
    except urllib.error.HTTPError as exc:
        if exc.code != 401 or not mp._minimax_refresh(account):
            raise
        token = str(account.get("token") or "")
        if not token:
            raise RuntimeError("MiniMax 令牌已过期，刷新失败") from exc
        data = fetch_details(token)
    base = data.get("base_resp") if isinstance(data.get("base_resp"), dict) else {}
    if base.get("status_code") not in (None, 0):
        raise RuntimeError(str(base.get("status_msg") or "MiniMax 积分查询失败"))
    rows = data.get("details") if isinstance(data.get("details"), list) else []
    remain = sum(_num(row.get("remaining_amount")) for row in rows if isinstance(row, dict))
    granted = sum(_num(row.get("granted_amount")) for row in rows if isinstance(row, dict))
    return {
        "remain": remain,
        "total": granted if granted >= remain else remain,
        "used": max(0.0, granted - remain),
        "unit": "积分",
    }


def _trae_balance(account):
    token = str(account.get("token") or "")
    if not token:
        raise RuntimeError("还没有 token")
    headers = mp._trae_headers(account, stream=False)
    headers["Accept"] = "application/json"
    headers["Content-Type"] = "application/json"
    data = _get_json(
        "https://api.trae.cn/trae/api/v2/pay/ide_user_ent_usage",
        headers,
        method="POST",
        body={"require_usage": True, "req_source": 1},
    )
    remain = _num(data.get("total_balance"))
    total = _num(data.get("total_quota"))
    if total <= 0:
        packs = data.get("user_entitlement_pack_list") if isinstance(data.get("user_entitlement_pack_list"), list) else []
        for pack in packs:
            if not isinstance(pack, dict):
                continue
            base = pack.get("entitlement_base_info") if isinstance(pack.get("entitlement_base_info"), dict) else {}
            quota = base.get("quota") if isinstance(base.get("quota"), dict) else {}
            limit = _num(quota.get("credits_limit"))
            used = _num((pack.get("usage") or {}).get("credits_amount")) if isinstance(pack.get("usage"), dict) else 0.0
            total += limit
            remain += max(0.0, limit - used)
    return {
        "remain": remain,
        "total": total if total >= remain else remain,
        "used": max(0.0, total - remain) if total else 0.0,
        "unit": "积分",
    }


def _normalize_usage(remain, total, used):
    remain = max(0.0, float(remain or 0))
    total = max(0.0, float(total or 0))
    if total > 0 and total < remain:
        total = remain
    if total > 0:
        used = max(0.0, total - remain)
    else:
        used = max(0.0, float(used or 0))
    return remain, total, used


def _teleagent_balance():
    script = _ROOT / "sidecars" / "teleagent" / "quota.mjs"
    if not script.exists():
        raise RuntimeError("TeleAgent 额度脚本缺失")
    node = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
    if not node:
        raise RuntimeError("未找到 Node.js")
    proc = subprocess.run(
        [node, str(script)],
        cwd=str(script.parent),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    try:
        data = json.loads((proc.stdout or "").strip().splitlines()[-1])
    except Exception as exc:
        raise RuntimeError((proc.stderr or proc.stdout or "TeleAgent 额度读取失败").strip()[:200]) from exc
    if not data.get("ok"):
        raise RuntimeError(str(data.get("error") or "TeleAgent 额度读取失败"))
    remain, total, used = _normalize_usage(data.get("remain"), data.get("total"), data.get("used"))
    return {
        "remain": remain,
        "total": total,
        "used": used,
        "unit": "积分",
        "name": data.get("name") or "TeleAgent 登录器",
        "plan": data.get("plan") or "",
    }


def _freebuff_balance():
    token_file = _ROOT / "sidecars" / "freebuff" / "freebuff-token.txt"
    if not token_file.exists():
        raise RuntimeError("尚未登录 Freebuff，请先通过登录器授权")
    token = token_file.read_text(encoding="utf-8").strip()
    if not token:
        raise RuntimeError("Freebuff 登录状态为空")
    try:
        data = _get_json(
            "https://www.codebuff.com/api/v1/freebuff/session",
            {
                "authorization": "Bearer " + token,
                "user-agent": _FREEBUFF_UA,
                "x-freebuff-client": "cli",
                "x-freebuff-client-version": "0.2.39",
                "accept": "application/json, text/event-stream",
            },
            timeout=20,
        )
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise RuntimeError("Freebuff 登录已过期，请点击「登录器」重新授权") from exc
        raise
    freebucks = data.get("freebucks") if isinstance(data, dict) else {}
    freebucks = freebucks if isinstance(freebucks, dict) else {}
    daily = freebucks.get("daily") if isinstance(freebucks.get("daily"), dict) else {}
    remain = daily.get("remaining")
    if remain is None:
        remain = freebucks.get("balance") or 0
    total = daily.get("limit") or 0
    used = daily.get("spent")
    remain, total, used = _normalize_usage(remain, total, used)
    if total <= 0:
        total = remain
    return {"remain": remain, "total": total, "used": used, "unit": "Freebucks", "name": "Freebuff 登录器"}


_LOCAL_READERS = {"teleagent": _teleagent_balance, "freebuff": _freebuff_balance}


def local_provider_balances(provider):
    cfg = mp.channel_cfg(provider)
    accounts = [row for row in (cfg.get("accounts") or []) if isinstance(row, dict) and row.get("enabled", True)]
    account = accounts[0] if accounts else {}
    account_id = account.get("id") or (provider + "-local")
    try:
        info = _LOCAL_READERS[provider]()
        row = {"id": account_id, "name": info.get("name") or account.get("name") or provider, **info, "ok": True}
        return {
            "id": provider,
            "name": _NAMES.get(provider, provider),
            "ok": True,
            "remain": info["remain"],
            "total": info["total"],
            "used": info["used"],
            "unit": info["unit"],
            "accounts": [row],
            "records": [],
            "plan": info.get("plan") or "",
        }
    except Exception as exc:
        return {
            "id": provider,
            "name": _NAMES.get(provider, provider),
            "ok": False,
            "error": str(exc),
            "accounts": [],
            "records": [],
        }


_READERS = {"trae": _trae_balance, "loomy": _loomy_balance, "minimax": _minimax_balance}


def _cached(provider, account):
    key = (provider, str(account.get("id") or ""))
    now = time.time()
    with _LOCK:
        hit = _CACHE.get(key)
        if hit and now - hit[0] < _TTL:
            return hit[1]
    try:
        value = {"ok": True, **_READERS[provider](account)}
    except Exception as exc:
        value = {"ok": False, "error": str(exc)}
    with _LOCK:
        _CACHE[key] = (now, value)
    return value


def provider_balances(provider, label=None):
    cfg = mp.channel_cfg(provider)
    accounts = cfg.get("accounts") or []
    rows = []
    have_data = False
    for account in accounts:
        if not isinstance(account, dict) or not account.get("enabled", True):
            continue
        result = _cached(provider, account)
        row = {
            "id": account.get("id"),
            "name": account.get("name") or account.get("id"),
            **result,
        }
        if result.get("ok"):
            have_data = True
        rows.append(row)
    ok_rows = []
    for row in rows:
        if row.get("ok"):
            remain, total, used = _normalize_usage(row.get("remain"), row.get("total"), row.get("used"))
            row.update({"remain": remain, "total": total, "used": used})
            ok_rows.append(row)
    remain = sum(float(row.get("remain") or 0) for row in ok_rows)
    total = sum(float(row.get("total") or 0) for row in ok_rows)
    used = sum(float(row.get("used") or 0) for row in ok_rows)
    remain, total, used = _normalize_usage(remain, total, used)
    return {
        "id": provider,
        "name": label or _NAMES.get(provider, provider),
        "ok": have_data or not rows,
        "accounts": rows,
        "remain": remain,
        "total": total,
        "used": used,
        "unit": "积分",
    }


def all_balances():
    return [provider_balances(provider) for provider in ("trae", "loomy", "minimax")] + [
        local_provider_balances(provider) for provider in ("teleagent", "freebuff")
    ]


def clear_cache():
    with _LOCK:
        _CACHE.clear()
