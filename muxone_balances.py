"""Per-account credit balance readers for TRAE, Loomy and MiniMax Code."""
import json
import threading
import time
import urllib.error
import urllib.request

import muxone_providers as mp

_CACHE = {}
_LOCK = threading.RLock()
_TTL = 60
_NAMES = {"trae": "TRAE", "loomy": "Loomy", "minimax": "MiniMax Code"}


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
    ok_rows = [row for row in rows if row.get("ok")]
    return {
        "id": provider,
        "name": label or _NAMES.get(provider, provider),
        "ok": have_data or not rows,
        "accounts": rows,
        "remain": sum(float(row.get("remain") or 0) for row in ok_rows),
        "total": sum(float(row.get("total") or 0) for row in ok_rows),
        "used": sum(float(row.get("used") or 0) for row in ok_rows),
        "unit": "积分",
    }


def all_balances():
    return [provider_balances(provider) for provider in ("trae", "loomy", "minimax")]
