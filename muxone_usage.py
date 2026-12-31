"""Persistent request and token usage statistics for MuxOne."""
import json
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PATH = ROOT / "accounts" / "muxone-usage.json"
_LOCK = threading.RLock()
_STATE = None


def _blank():
    return {
        "requests": 0,
        "success": 0,
        "errors": 0,
        "promptTokens": 0,
        "completionTokens": 0,
        "totalTokens": 0,
    }


def _ensure_bucket(container, key):
    if key not in container or not isinstance(container[key], dict):
        container[key] = _blank()
    bucket = container[key]
    for name in _blank():
        bucket[name] = int(bucket.get(name) or 0)
    return bucket


def _load():
    global _STATE
    if _STATE is not None:
        return _STATE
    data = None
    try:
        with open(PATH, encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except Exception:
        data = None
    if not isinstance(data, dict):
        data = {}
    data.setdefault("totals", _blank())
    for name in ("providers", "models", "daily"):
        if not isinstance(data.get(name), dict):
            data[name] = {}
    if not isinstance(data.get("recent"), list):
        data["recent"] = []
    _ensure_bucket(data, "totals")
    _STATE = data
    return _STATE


def _save():
    try:
        PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = PATH.with_suffix(PATH.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(_STATE, fh, ensure_ascii=False, indent=2)
        tmp.replace(PATH)
    except Exception:
        pass


def _add(bucket, success, usage):
    bucket["requests"] += 1
    if success:
        bucket["success"] += 1
    else:
        bucket["errors"] += 1
    if isinstance(usage, dict):
        prompt = int(usage.get("promptTokens") or 0)
        completion = int(usage.get("completionTokens") or 0)
        total = int(usage.get("totalTokens") or (prompt + completion))
        bucket["promptTokens"] += prompt
        bucket["completionTokens"] += completion
        bucket["totalTokens"] += total


def record(provider, model, success, status=200, usage=None, latency_ms=0):
    if not provider:
        provider = "unknown"
    if not model:
        model = "unknown"
    model_id = model if str(model).startswith(str(provider) + "/") else "%s/%s" % (provider, model)
    day = time.strftime("%Y-%m-%d")
    with _LOCK:
        state = _load()
        _add(state["totals"], success, usage)
        _add(_ensure_bucket(state["providers"], provider), success, usage)
        _add(_ensure_bucket(state["models"], model_id), success, usage)
        daily = state["daily"].setdefault(day, _blank())
        for name in _blank():
            daily[name] = int(daily.get(name) or 0)
        _add(daily, success, usage)
        entry = {
            "time": int(time.time() * 1000),
            "provider": provider,
            "model": model_id,
            "success": bool(success),
            "status": int(status or 0),
            "latencyMs": int(latency_ms or 0),
        }
        if isinstance(usage, dict):
            entry["promptTokens"] = int(usage.get("promptTokens") or 0)
            entry["completionTokens"] = int(usage.get("completionTokens") or 0)
            entry["totalTokens"] = int(usage.get("totalTokens") or 0)
        state["recent"].insert(0, entry)
        del state["recent"][60:]
        _save()


def _rows(container, key_name):
    rows = []
    for key, bucket in container.items():
        row = dict(bucket)
        row[key_name] = key
        if key_name == "model":
            row["provider"] = key.split("/", 1)[0]
        rows.append(row)
    rows.sort(key=lambda item: (-int(item.get("requests") or 0), item.get(key_name, "")))
    return rows


def summary():
    day = time.strftime("%Y-%m-%d")
    with _LOCK:
        state = _load()
        daily = []
        for offset in range(13, -1, -1):
            key = time.strftime("%Y-%m-%d", time.localtime(time.time() - offset * 86400))
            bucket = dict(state["daily"].get(key) or _blank())
            for name in _blank():
                bucket[name] = int(bucket.get(name) or 0)
            daily.append({"date": key, **bucket})
        return {
            "totals": dict(state["totals"]),
            "today": dict(state["daily"].get(day) or _blank()),
            "providers": _rows(state["providers"], "provider"),
            "models": _rows(state["models"], "model"),
            "daily": daily,
            "recent": list(state["recent"][:30]),
            "updatedAt": int(time.time() * 1000),
            "storage": str(PATH),
        }
