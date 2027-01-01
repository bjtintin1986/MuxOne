#!/usr/bin/env python3
"""MuxOne - an independent OpenAI-compatible multi-channel gateway.

MuxOne is a standalone project.  It shares no process, storage or backend
with scnet2api-hub or dsh-scnet-gateway.
"""
import argparse
import base64
import email.utils
import hashlib
import hmac
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import muxone_providers as mp
import muxone_updater as updater
import muxone_usage as usage_stats
import muxone_balances as balances

VERSION = "1.5.7"
ROOT = Path(__file__).resolve().parent
ACCOUNTS_DIR = ROOT / "accounts"
SCNET_PATH = ACCOUNTS_DIR / "scnet-keys.json"
SCNET_BASE = "https://api.scnet.cn/api/llm/v1"
DEFAULT_PORT = 8792
LOOMY_ACCOUNT_BASE = "https://account.xfinfr.com"
LOOMY_ACCESS_KEY_ID = "2thryby66wxi53sk"
LOOMY_ACCESS_KEY_SECRET = "zsak6eadrbawz683wf5r3m2snrwj868r"
LOOMY_APP_ID = "GM3LOOMY"
DUMATE_CONFIG_PATH = ACCOUNTS_DIR / "muxone-dumate.json"
DUMATE_FALLBACK_PORT = 52643
DUMATE_DEFAULT_MODEL = "glm-5"
DUMATE_MODEL_NAMES = {
    "model-text": "自动路由 (默认)",
    "glm-5": "GLM-5",
    "glm-53": "GLM-5.3",
    "glm-53-flash": "GLM-5.3 Flash",
    "dm-auto-model/text.L0": "自动·文本 L0",
    "dm-auto-model/text.L1": "自动·文本 L1",
    "dm-auto-model/text.L2": "自动·文本 L2",
    "dm-auto-model/mm.L0": "自动·多模态 L0",
    "dm-auto-model/mm.L1": "自动·多模态 L1",
    "dm-auto-model/mm.L2": "自动·多模态 L2",
    "deepseek-v41-flash": "DeepSeek-V4.1 Flash",
    "deepseek-v4-pro": "DeepSeek-V4 Pro",
    "deepseek-v4-flash-0731": "DeepSeek-V4-Flash-0731",
    "kimi-k31": "Kimi K3.1 Pro",
    "kimi-k3": "Kimi K3",
    "doubao-seed-2-0-pro": "豆包 Seed 2.0 Pro",
    "doubao-seed-2-1-lite": "豆包 Seed 2.1 Lite",
    "ernie-v55-flash-preview": "文心 ERNIE-5.5 Flash",
    "qwen2.5-vl-32b-instruct": "Qwen2.5-VL-32B",
    "qwen3.5-27b": "Qwen3.5-27B",
    "qwen3.5-35b-a3b": "Qwen3.5-35B-A3B",
    "qwen3.5-397b-a17b": "Qwen3.5-397B-A17B",
    "qwen3.8-max": "Qwen3.8-Max",
    "qwen38-flash": "Qwen3.8-Flash",
    "qwen4-max": "Qwen4-Max",
}
DUMATE_MODELS = [
    {"id": "model-text", "name": "自动路由 (默认)", "contextWindow": 1000000, "maxTokens": 128000},
    {"id": "glm-5", "name": "GLM-5", "contextWindow": 1000000, "maxTokens": 128000},
]
_dumate_cache = {"at": 0.0, "port": 0, "connected": False}
_dumate_model_cache = {"path": "", "mtime": 0.0, "models": []}
_dumate_balance_cache = {"at": 0.0, "data": None}
_dumate_token_cache = {"token": "", "at": 0.0}

SCNET_FALLBACK = [
    ("SCNet-Max", 1048576, 131072),
    ("GLM-5.4", 1048576, 131072),
    ("DeepSeek-V4.1-Flash-261214", 1048576, 131072),
    ("Qwen4-Max", 1048576, 131072),
    ("Kimi-K3", 1048576, 65536),
    ("MiniMax-M4", 1048576, 65536),
]

_state_lock = threading.RLock()
_scnet_cache = {"at": 0.0, "models": None}
_scnet_cursor = [0]
server_port = [DEFAULT_PORT]


def now_ms():
    return int(time.time() * 1000)


def _read_json(path, default=None):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except Exception:
        return default


def _write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    tmp.replace(path)


def load_scnet():
    data = _read_json(SCNET_PATH, None)
    if not isinstance(data, dict):
        data = {}
    data.setdefault("enabled", True)
    data.setdefault("rotation", "round-robin")
    if not isinstance(data.get("keys"), list):
        data["keys"] = []
    return data


def save_scnet(cfg):
    _write_json(SCNET_PATH, cfg)


def load_dumate():
    data = _read_json(DUMATE_CONFIG_PATH, None)
    if not isinstance(data, dict):
        data = {}
    data.setdefault("enabled", True)
    return data


def save_dumate(cfg):
    _write_json(DUMATE_CONFIG_PATH, cfg)


def _discover_dumate_port():
    env_port = os.environ.get("MUXONE_DUMATE_PORT") or os.environ.get("DUMATE_MAIN_PORT")
    if env_port and str(env_port).isdigit():
        return int(env_port)
    try:
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    """(Get-CimInstance Win32_Process -Filter "Name='dumate-main-server.exe'").CommandLine""",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=creationflags,
            )
            match = re.search(r"--port=(\d+)", proc.stdout or "")
            if match:
                return int(match.group(1))
        else:
            proc = subprocess.run(
                ["ps", "-eo", "args"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            match = re.search(r"dumate-main-server[^\n]*--port=(\d+)", proc.stdout or "")
            if match:
                return int(match.group(1))
    except Exception:
        pass
    return 0


def _dumate_status(force=False):
    now = time.time()
    cache = _dumate_cache
    if not force and now - cache.get("at", 0.0) < 10:
        return cache.get("port") or DUMATE_FALLBACK_PORT, bool(cache.get("connected"))
    port = _discover_dumate_port() or DUMATE_FALLBACK_PORT
    connected = False
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.6):
            connected = True
    except Exception:
        connected = False
    cache.update({"at": now, "port": port, "connected": connected})
    return port, connected


def _dumate_user_data_dir():
    override = os.environ.get("DUMATE_USER_DATA_DIR") or os.environ.get("MUXONE_DUMATE_DATA_DIR")
    if override:
        return Path(override)
    if os.name == "nt":
        appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(appdata) / "qianfan-desktop-app"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "qianfan-desktop-app"
    return Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "qianfan-desktop-app"


def _dumate_opencode_path():
    override = os.environ.get("DUMATE_OPENCODE_CONFIG")
    if override:
        path = Path(override)
        if path.is_file():
            return path
    data_dir = _dumate_user_data_dir()
    account_id = ""
    try:
        auth = _read_json(data_dir / "auth.json", {})
        if isinstance(auth, dict):
            profiles = auth.get("accountProfiles")
            active_id = auth.get("activeProfileId")
            if isinstance(profiles, list):
                for profile in profiles:
                    if isinstance(profile, dict) and profile.get("profileId") == active_id and profile.get("bceAccountId"):
                        account_id = str(profile["bceAccountId"])
                        break
                if not account_id:
                    for profile in profiles:
                        if isinstance(profile, dict) and profile.get("bceAccountId"):
                            account_id = str(profile["bceAccountId"])
                            break
    except Exception:
        pass
    root = data_dir / "qianfan_desk_xdg"
    candidates = []
    if account_id:
        candidates.append(root / account_id / "config" / "opencode" / "opencode.json")
    try:
        dirs = [item for item in root.iterdir() if item.is_dir()]
        for item in dirs:
            candidates.append(item / "config" / "opencode" / "opencode.json")
    except Exception:
        pass
    for path in candidates:
        if path.is_file():
            return path
    return None


def _dumate_models_from_config(data):
    if not isinstance(data, dict):
        return []
    providers = data.get("provider")
    if not isinstance(providers, dict):
        return []
    models_map = None
    preferred = providers.get("QianfanPersonalQuota")
    if isinstance(preferred, dict) and isinstance(preferred.get("models"), dict):
        models_map = preferred["models"]
    if not models_map:
        for provider in providers.values():
            if isinstance(provider, dict) and isinstance(provider.get("models"), dict):
                models_map = provider["models"]
                break
    if not isinstance(models_map, dict):
        return []
    out = []
    seen = set()
    for key, item in models_map.items():
        if not isinstance(item, dict):
            continue
        key = str(key).strip()
        raw_id = str(item.get("id") or key).strip()
        if not key or not raw_id:
            continue
        if key.startswith("model-") and key != "model-text":
            continue
        if re.search(r"embedding|reranker|ocr|dumate-image", key, re.I):
            continue
        if key in seen:
            continue
        limit = item.get("limit") if isinstance(item.get("limit"), dict) else {}
        context = limit.get("context") or limit.get("input") or item.get("contextWindow")
        max_tokens = limit.get("output") or item.get("maxTokens")
        try:
            context = int(context)
            max_tokens = int(max_tokens)
        except Exception:
            continue
        if context <= 0 or max_tokens <= 0:
            continue
        name = DUMATE_MODEL_NAMES.get(key) or DUMATE_MODEL_NAMES.get(raw_id)
        if not name and isinstance(item.get("name"), str) and item.get("name").strip():
            name = item["name"].strip()
        out.append({
            "id": key,
            "name": name or key,
            "contextWindow": context,
            "maxTokens": max_tokens,
        })
        seen.add(key)
    return out


def _dumate_models_from_gateway():
    payload = _dumate_cloud("models")
    if not payload.get("ok"):
        return []
    items = payload.get("models") or []
    models_map = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        mid = str(item.get("id") or "").strip()
        if not mid:
            continue
        models_map[mid] = {
            "id": mid,
            "limit": item.get("limit") if isinstance(item.get("limit"), dict) else {},
            "modalities": item.get("modalities") if isinstance(item.get("modalities"), dict) else {},
        }
    if not models_map:
        return []
    return _dumate_models_from_config({"provider": {"QianfanPersonalQuota": {"models": models_map}}})


def dumate_models():
    path = _dumate_opencode_path()
    if path:
        try:
            mtime = path.stat().st_mtime
            cache = _dumate_model_cache
            if cache.get("path") == str(path) and cache.get("mtime") == mtime and cache.get("models"):
                return list(cache["models"])
            data = _read_json(path, {})
            models = _dumate_models_from_config(data)
            if models:
                _dumate_model_cache.update({"path": str(path), "mtime": mtime, "models": models})
                return list(models)
        except Exception:
            pass
    cache = _dumate_model_cache
    now = time.time()
    if cache.get("path") == "gateway" and now - cache.get("mtime", 0.0) < 300 and cache.get("models"):
        return list(cache["models"])
    models = _dumate_models_from_gateway()
    if models:
        _dumate_model_cache.update({"path": "gateway", "mtime": now, "models": models})
        return list(models)
    return list(DUMATE_MODELS)


def scnet_keys(cfg):
    return [k for k in cfg.get("keys", []) if k.get("enabled", True) and k.get("apiKey")]


def pick_scnet_key(cfg):
    keys = scnet_keys(cfg)
    if not keys:
        return None
    with _state_lock:
        index = _scnet_cursor[0] % len(keys)
        _scnet_cursor[0] += 1
    return keys[index]


def scnet_models(force=False):
    cfg = load_scnet()
    cache = _scnet_cache
    if not force and cache["models"] and time.time() - cache["at"] < 60:
        return cache["models"]
    ids = []
    for key in scnet_keys(cfg)[:4]:
        req = urllib.request.Request(
            SCNET_BASE + "/models",
            headers={"Authorization": "Bearer " + key["apiKey"], "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8", "replace"))
            ids = [str(x.get("id")) for x in payload.get("data", []) if x.get("id")]
            if ids:
                break
        except Exception:
            continue
    if not ids:
        ids = [item[0] for item in SCNET_FALLBACK]
    fallback = {item[0]: (item[1], item[2]) for item in SCNET_FALLBACK}
    models = []
    for mid in ids:
        ctx, out = fallback.get(mid, (1048576, 32768))
        models.append({"id": mid, "name": mid, "contextWindow": ctx, "maxTokens": out})
    cache["at"] = time.time()
    cache["models"] = models
    return models


def scnet_summary():
    cfg = load_scnet()
    keys = scnet_keys(cfg)
    models = scnet_models()
    return {
        "id": "scnet",
        "name": "SCNet",
        "vendor": "超算互联网",
        "tagline": "曙光智算 · 独立 API Key 池",
        "icon": "SC",
        "color": "#0f766e",
        "loginHint": "在控制台粘贴 SCNet API Key；MuxOne 只调用 api.scnet.cn。",
        "enabled": bool(cfg.get("enabled", True)),
        "connected": len(keys) > 0,
        "accounts": len(cfg.get("keys", [])),
        "connectedAccounts": len(keys),
        "models": len(models),
        "modelsTotal": len(models),
        "rotation": cfg.get("rotation", "round-robin"),
    }


def dumate_summary():
    cfg = load_dumate()
    port, connected = _dumate_status()
    connected = bool(connected or _dumate_credentials_available())
    models = dumate_models()
    return {
        "id": "dumate",
        "name": "DuMate",
        "vendor": "百度千帆 · 本机/浏览器登录",
        "tagline": "本地或浏览器登录 · 真实模型 · 每日签到",
        "icon": "DM",
        "color": "#1d4ed8",
        "loginHint": "使用本机 DuMate 客户端，或通过「浏览器登录」保存百度账号会话。",
        "enabled": bool(cfg.get("enabled", True)),
        "connected": connected,
        "accounts": 1 if connected else 0,
        "connectedAccounts": 1 if connected else 0,
        "models": len(models),
        "modelsTotal": len(models),
        "rotation": "local",
    }


def _dumate_legacy_user_data_dir():
    return _dumate_user_data_dir()


def _dumate_cloud(action, timeout=25):
    node = shutil.which("node") or shutil.which("node.exe")
    if not node:
        for candidate in (
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs" / "node.exe",
            Path.home() / "AppData" / "Local" / "Programs" / "nodejs" / "node.exe",
        ):
            if candidate.is_file():
                node = str(candidate)
                break
    if not node:
        return {"ok": False, "error": "未找到 Node.js，无法读取 DuMate 积分"}
    script = ROOT / "muxone_dumate_cloud.js"
    if not script.is_file():
        return {"ok": False, "error": "缺少 DuMate 云端辅助脚本"}
    env = dict(os.environ)
    env.setdefault("DUMATE_CLIENT_VERSION", "1.0.105")
    try:
        proc = subprocess.run(
            [node, str(script), action],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            encoding="utf-8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    for line in reversed((proc.stdout or "").splitlines()):
        try:
            data = json.loads(line)
            if isinstance(data, dict):
                return data
        except Exception:
            continue
    message = (proc.stderr or proc.stdout or "DuMate 辅助脚本执行失败").strip()
    return {"ok": False, "error": message[:300]}


def _dumate_session_path():
    return Path.home() / ".dsh" / "muxone-dumate-session.json"


def _dumate_credentials_available():
    session = _dumate_session_path()
    try:
        if session.is_file() and session.stat().st_size > 2:
            return True
    except Exception:
        pass
    data_dir = _dumate_user_data_dir()
    return (data_dir / "auth.json").is_file() and (data_dir / ".cookie-key").is_file()


def dumate_balance():
    now = time.time()
    cache = _dumate_balance_cache
    if cache.get("data") is not None and now - cache.get("at", 0.0) < 15:
        return cache["data"]
    if not _dumate_credentials_available():
        result = {"id": "dumate", "name": "DuMate", "ok": False, "error": "未找到 DuMate 桌面端登录态", "accounts": []}
    else:
        payload = _dumate_cloud("quota")
        if payload.get("ok"):
            remain = float(payload.get("remain") or 0)
            total = float(payload.get("total") or 0)
            used = float(payload.get("used") or 0)
            result = {
                "id": "dumate",
                "name": "DuMate",
                "ok": True,
                "remain": remain,
                "total": total,
                "used": used,
                "unit": "积分",
                "accounts": [
                    {
                        "id": "dumate-desktop",
                        "name": "DuMate 桌面端",
                        "ok": True,
                        "remain": remain,
                        "total": total,
                        "used": used,
                        "unit": "积分",
                    }
                ],
                "records": payload.get("records") or [],
            }
        else:
            result = {"id": "dumate", "name": "DuMate", "ok": False, "error": payload.get("error") or "积分读取失败", "accounts": []}
    cache.update({"at": now, "data": result})
    return result


def _dumate_gateway_token(force=False):
    now = time.time()
    cache = _dumate_token_cache
    if not force and cache.get("token") and now - cache.get("at", 0.0) < 1800:
        return cache["token"]
    payload = _dumate_cloud("token")
    token = str(payload.get("token") or "")
    if not payload.get("ok") or not token:
        return ""
    cache.update({"token": token, "at": now})
    return token


def dumate_claim():
    if not _dumate_credentials_available():
        return {"ok": False, "error": "未找到 DuMate 桌面端登录态"}
    payload = _dumate_cloud("checkin")
    _dumate_balance_cache.update({"at": 0.0, "data": None})
    if not payload.get("ok"):
        return {"ok": False, "error": payload.get("error") or "DuMate 签到失败"}
    claimed = 1 if payload.get("claimed") else 0
    already = 1 if payload.get("already") else 0
    kind = "claimed" if claimed else "already"
    return {
        "ok": True,
        "provider": "dumate",
        "claimed": claimed,
        "already": already,
        "failed": 0,
        "results": [
            {
                "id": "dumate-desktop",
                "name": "DuMate",
                "kind": kind,
                "message": payload.get("message") or ("领取成功" if claimed else "今日已领取"),
            }
        ],
    }


def channel_list():
    return [scnet_summary(), dumate_summary()] + mp.channel_summaries()


SCNET_CONSOLE = "https://www.scnet.cn"
SCNET_SESSION_PATH = Path.home() / ".dsh" / "muxone-scnet-session.json"
SCNET_CONSOLE_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36"


def _console_list(data):
    if isinstance(data, list):
        return data
    if not isinstance(data, dict):
        return []
    for name in ("records", "list", "data", "rows", "items"):
        if isinstance(data.get(name), list):
            return data[name]
    return []


def _console_request(cookie, method, path, body=None):
    headers = {
        "User-Agent": SCNET_CONSOLE_UA,
        "Accept": "application/json, text/plain, */*",
        "Referer": SCNET_CONSOLE + "/ui/console/index.html",
        "version": "2.9.2",
        "Cookie": cookie,
    }
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(SCNET_CONSOLE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8", "replace"))
    if isinstance(payload, dict):
        code = payload.get("code")
        if code is not None and str(code) not in ("0", "200"):
            error = RuntimeError(str(payload.get("msg") or ("SCNet code=" + str(code))))
            error.code = str(code)
            raise error
    if isinstance(payload, dict) and "data" in payload and ("code" in payload or "msg" in payload):
        return payload["data"]
    return payload


def scnet_quota():
    session = _read_json(SCNET_SESSION_PATH, {})
    cookie = (session or {}).get("cookie") if isinstance(session, dict) else ""
    if not cookie:
        return {"ok": False, "error": "尚未绑定 SCNet 控制台会话，请先在 DSH 面板完成浏览器登录"}
    try:
        info = _console_request(cookie, "GET", "/acx/user/accounts/account-user-info")
        rows = _console_list(info)
        account = None
        for row in rows:
            if isinstance(row, dict) and str(row.get("acctRole") or "").lower() == "leader" and (row.get("acctId") or row.get("accountId")):
                account = row
                break
        if account is None:
            for row in rows:
                if isinstance(row, dict) and (row.get("acctId") or row.get("accountId")):
                    account = row
                    break
        acct_id = str(account.get("acctId") or account.get("accountId") or "") if account else ""
        if not acct_id:
            return {"ok": False, "error": "未找到平台账户 ID"}
        data = _console_request(cookie, "POST", "/acx/charge/account/llmapi/resource/list/statistics", {"accountId": acct_id, "page": 1, "size": 100})
        records = _console_list(data)
        active = [row for row in records if isinstance(row, dict) and (not row.get("status") or row.get("status") == "enable")]
        remain = float(data.get("totalBalance") or 0) if isinstance(data, dict) else 0
        if remain <= 0:
            remain = sum(float(row.get("balance") or row.get("remain") or 0) for row in active)
        total = float(data.get("totalPurchaseCount") or 0) if isinstance(data, dict) else 0
        if total <= 0:
            total = sum(float(row.get("purchaseCount") or row.get("total") or 0) for row in active)
        used = float(data.get("totalUsed") or 0) if isinstance(data, dict) else 0
        if used <= 0:
            used = max(0.0, total - remain)
        return {
            "ok": True,
            "remain": remain,
            "total": total,
            "used": used,
            "accountId": acct_id,
            "records": [
                {
                    "model": str(row.get("resourceId") or row.get("model") or ""),
                    "total": float(row.get("purchaseCount") or row.get("total") or 0),
                    "remain": float(row.get("balance") or row.get("remain") or 0),
                    "expireTime": row.get("expireTime") or "",
                }
                for row in active
                if row.get("resourceId") or row.get("model")
            ],
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


SCNET_CHECKIN_ACTIVITY = "8pL1aTrZ"


def _scnet_pick_daily_activity(rows):
    if not isinstance(rows, list):
        return None
    for row in rows:
        if isinstance(row, dict) and str(row.get("marketActivityId") or "") == SCNET_CHECKIN_ACTIVITY:
            return row

    def label(row):
        return "%s %s" % (row.get("activityName") or "", row.get("activityGoals") or "")

    for row in rows:
        if isinstance(row, dict):
            text = label(row)
            if "每日" in text and "token" in text.lower():
                return row
    for row in rows:
        if isinstance(row, dict) and "3000" in label(row):
            return row
    return None


def _scnet_checkin(cookie):
    data = _console_request(
        cookie,
        "POST",
        "/acx/operation/market/activity/published/list",
        {"activityType": "clientActivity", "status": "enable", "page": 1, "size": 20},
    )
    activity = _scnet_pick_daily_activity(_console_list(data))
    if not activity:
        return {"kind": "failed", "message": "未找到可领取的每日 Token 活动"}
    activity_code = str(activity.get("marketActivityId") or "")
    activity_name = str(activity.get("activityName") or "")
    status = None
    try:
        info = _console_request(
            cookie,
            "POST",
            "/acx/market/coupon/redeem-status",
            {"activityCode": activity_code},
        )
        if isinstance(info, dict):
            status = info.get("status")
    except Exception:
        status = None
    if str(status) == "20":
        return {"kind": "already", "message": "今日已领取", "activity": activity_name}
    try:
        _console_request(
            cookie,
            "POST",
            "/acx/market/coupon/claim-and-redeem",
            {"activityCode": activity_code},
        )
        return {"kind": "claimed", "message": "领取成功", "activity": activity_name}
    except Exception as exc:
        message = str(exc)
        if getattr(exc, "code", None) == "1001" or any(word in message for word in ("已领", "已试用", "已领取")):
            return {"kind": "already", "message": "今日已领取", "activity": activity_name}
        return {"kind": "failed", "message": message}


def scnet_claim():
    session = _read_json(SCNET_SESSION_PATH, {})
    cookie = (session or {}).get("cookie") if isinstance(session, dict) else ""
    if not cookie:
        return {"ok": False, "error": "尚未绑定 SCNet 控制台会话，请先在 DSH 面板完成浏览器登录"}
    try:
        row = _scnet_checkin(cookie)
    except Exception as exc:
        row = {"kind": "failed", "message": str(exc)}
    kind = row.get("kind")
    if kind == "failed":
        return {"ok": False, "error": row.get("message") or "SCNet 领取失败"}
    return {
        "ok": True,
        "provider": "scnet",
        "claimed": 1 if kind == "claimed" else 0,
        "already": 1 if kind == "already" else 0,
        "failed": 0,
        "results": [
            {
                "id": "scnet-session",
                "name": "SCNet",
                "kind": kind,
                "message": row.get("message") or "",
                "activity": row.get("activity") or "",
            }
        ],
    }


def scnet_model_list():
    return [
        {
            "id": "scnet/" + item["id"],
            "object": "model",
            "owned_by": "SCNet",
            "provider": "scnet",
            "raw_id": item["id"],
            "context_length": item.get("contextWindow", 1048576),
            "max_output_tokens": item.get("maxTokens", 32768),
        }
        for item in scnet_models()
    ]


def dumate_model_list():
    return [
        {
            "id": "dumate/" + item["id"],
            "object": "model",
            "owned_by": "DuMate",
            "provider": "dumate",
            "raw_id": item["id"],
            "name": item.get("name") or item["id"],
            "context_length": item.get("contextWindow", 192000),
            "max_output_tokens": item.get("maxTokens", 128000),
        }
        for item in dumate_models()
    ]


def all_models():
    models = []
    try:
        models.extend(mp.build_models(include_unconnected=True))
    except Exception:
        pass
    models.extend(scnet_model_list())
    try:
        if load_dumate().get("enabled", True):
            models.extend(dumate_model_list())
    except Exception:
        pass
    return models


def _loomy_account_post(path, param):
    body = {
        "base": {
            "appid": LOOMY_APP_ID,
            "modelid": "Web",
            "version": "1.0.0",
            "devid": "web",
            "ua": "Loomy|Desktop|Electron|macOS",
            "traceid": uuid.uuid4().hex,
        },
        "param": param,
    }
    serialized = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    date = email.utils.formatdate(usegmt=True)
    nonce = str(uuid.uuid4())
    content_type = "application/json"
    md5 = base64.b64encode(hashlib.md5(serialized.encode("utf-8")).digest()).decode()
    string_to_sign = "\n".join(["POST", path, "", md5, content_type, date, nonce, "", ""])
    signature = base64.b64encode(hmac.new(LOOMY_ACCESS_KEY_SECRET.encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha1).digest()).decode()
    req = urllib.request.Request(
        LOOMY_ACCOUNT_BASE + path,
        data=serialized.encode("utf-8"),
        headers={
            "Authorization": "account %s:%s" % (LOOMY_ACCESS_KEY_ID, signature),
            "Date": date,
            "Nonce": nonce,
            "Content-Type": content_type,
            "Content-MD5": md5,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8", "replace"))
    if str(payload.get("code") or "") != "000000":
        raise RuntimeError(str(payload.get("desc") or payload.get("message") or "Loomy 账号请求失败"))
    return payload.get("data")


def _loomy_login_page():
    return """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Loomy 登录 - MuxOne</title>
<style>
body{margin:0;background:#f3f6fb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#0f172a}
main{max-width:420px;margin:60px auto;background:#fff;border:1px solid #e2e8f0;border-radius:16px;padding:28px;box-shadow:0 18px 50px rgba(15,23,42,.08)}
h1{margin:0 0 8px;font-size:20px}p{margin:0 0 22px;color:#64748b;font-size:13px;line-height:1.6}
label{display:block;font-size:12px;color:#64748b;margin:14px 0 6px}
input{width:100%;box-sizing:border-box;border:1px solid #cbd5e1;border-radius:8px;padding:11px 12px;font-size:15px;outline:none}
input:focus{border-color:#38bdf8;box-shadow:0 0 0 3px rgba(56,189,248,.16)}
button{width:100%;margin-top:18px;border:0;border-radius:8px;padding:11px;font-size:14px;font-weight:700;cursor:pointer;background:#0ea5e9;color:#fff}
button:disabled{opacity:.55;cursor:default}.row{display:flex;gap:10px}.row input{flex:1}.row button{flex:0 0 108px;margin-top:0}
#msg{margin-top:14px;font-size:13px;color:#64748b;min-height:18px}#msg.ok{color:#16a34a}#msg.err{color:#dc2626}
</style></head><body><main>
<h1>Loomy 浏览登录</h1><p>输入手机号获取验证码，登录成功后会自动把账号加入 MuxOne。</p>
<div id="phoneStep">
  <label for="phone">手机号</label>
  <div class="row"><input id="phone" inputmode="numeric" placeholder="11 位手机号" maxlength="11"><button id="send" onclick="sendCode()">获取验证码</button></div>
</div>
<div id="codeStep" style="display:none">
  <label for="code">验证码</label>
  <div class="row"><input id="code" inputmode="numeric" placeholder="6 位验证码" maxlength="6"><button id="login" onclick="verifyCode()">登录</button></div>
</div>
<div id="msg"></div>
</main><script>
let msgid='';
function say(t,ok){const m=document.getElementById('msg');m.textContent=t;m.className=ok===true?'ok':ok===false?'err':''}
async function post(path,body){const r=await fetch(path,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});return r.json().catch(()=>({}))}
async function sendCode(){const phone=document.getElementById('phone').value.trim();if(!/^1\\d{10}$/.test(phone)){say('请输入 11 位手机号',false);return}const btn=document.getElementById('send');btn.disabled=true;say('正在发送验证码…');try{const r=await post('/api/channels/login/loomy/send',{phone});if(!r.ok)throw new Error(r.error||'发送失败');msgid=r.msgid||'';document.getElementById('codeStep').style.display='block';say('验证码已发送，请查看手机短信',true)}catch(e){say(e.message,false)}finally{btn.disabled=false}}
async function verifyCode(){const phone=document.getElementById('phone').value.trim();const code=document.getElementById('code').value.trim();if(!/^\\d{4,8}$/.test(code)){say('请输入验证码',false);return}const btn=document.getElementById('login');btn.disabled=true;say('正在登录…');try{const r=await post('/api/channels/login/loomy/verify',{phone,code,msgid});if(!r.ok)throw new Error(r.error||'登录失败');say('登录成功，可以关闭此页面并返回 DSH',true)}catch(e){say(e.message,false)}finally{btn.disabled=false}}
</script></body></html>"""


def split_model(model):
    if isinstance(model, str) and "/" in model:
        provider, submodel = model.split("/", 1)
        if provider in ("scnet", "dumate", "trae", "loomy", "minimax", "teleagent", "freebuff") and submodel:
            return provider, submodel
    return "scnet", model


def _normalize_usage(raw):
    if not isinstance(raw, dict):
        return None
    prompt = int(raw.get("prompt_tokens") or raw.get("input_tokens") or 0)
    completion = int(raw.get("completion_tokens") or raw.get("output_tokens") or 0)
    total = int(raw.get("total_tokens") or (prompt + completion))
    if not prompt and not completion and not total:
        return None
    return {"promptTokens": prompt, "completionTokens": completion, "totalTokens": total}


class _UsageScanner:
    def __init__(self):
        self.buf = b""
        self.usage = None
        self.saw_usage = False

    def feed(self, chunk):
        if isinstance(chunk, str):
            chunk = chunk.encode("utf-8")
        self.buf += bytes(chunk)
        if len(self.buf) > 2_000_000:
            self.buf = self.buf[-1_000_000:]
        self._drain(False)

    def _drain(self, final):
        while True:
            index = self.buf.find(b"\n")
            if index == -1:
                break
            line = self.buf[:index]
            self.buf = self.buf[index + 1:]
            self._line(line)
        if final and self.buf:
            self._line(self.buf)
            self.buf = b""

    def _line(self, line):
        text = line.strip()
        if not text:
            return
        if text.startswith(b"data:"):
            text = text[5:].strip()
        if not text or text == b"[DONE]":
            return
        try:
            obj = json.loads(text.decode("utf-8", "replace"))
        except Exception:
            return
        if isinstance(obj, dict):
            found = _normalize_usage(obj.get("usage"))
            if found:
                self.usage = found
                self.saw_usage = True

    def finish(self):
        if not self.saw_usage and self.buf:
            try:
                obj = json.loads(self.buf.decode("utf-8", "replace"))
                if isinstance(obj, dict):
                    found = _normalize_usage(obj.get("usage"))
                    if found:
                        self.usage = found
            except Exception:
                pass
        self._drain(True)
        return self.usage


def _restart_self():
    args = [sys.executable, str(Path(__file__).resolve()), "--port", str(server_port[0])]
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    log_path = ROOT / ".muxone-restart.log"
    with open(log_path, "ab") as log:
        subprocess.Popen(
            args,
            cwd=str(ROOT),
            creationflags=flags,
            close_fds=True,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
        )
    os._exit(0)


def schedule_restart(delay=1.5):
    threading.Timer(delay, _restart_self).start()


def auto_update_loop():
    if os.environ.get("MUXONE_AUTO_UPDATE", "1") in ("0", "false", "False"):
        return
    while True:
        try:
            result = updater.check_update(VERSION)
            if result.get("updateAvailable"):
                updater.apply_update(result["manifest"], VERSION)
                schedule_restart(2.0)
                return
        except Exception:
            pass
        time.sleep(6 * 3600)


class Handler(BaseHTTPRequestHandler):
    server_version = "MuxOne/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (time.strftime("%H:%M:%S"), fmt % args))

    def send_json(self, status, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def send_html(self, html):
        data = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b""
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            return None

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        if path == "/":
            return self.send_html((ROOT / "dashboard.html").read_text(encoding="utf-8"))
        if path == "/health":
            return self.send_json(200, {"ok": True, "version": VERSION, "endpoint": "http://127.0.0.1:%s/v1" % server_port[0]})
        if path == "/api/update/check":
            try:
                result = updater.check_update(VERSION)
                result["ok"] = True
                return self.send_json(200, result)
            except Exception as exc:
                return self.send_json(502, {"ok": False, "error": str(exc)})
        if path in ("/v1/models", "/models"):
            return self.send_json(200, {"object": "list", "data": all_models()})
        if path == "/api/channels":
            return self.send_json(200, {"ok": True, "channels": channel_list()})
        if path == "/api/channels/models":
            provider = (query.get("provider") or [""])[0]
            if provider == "scnet":
                models = [
                    {"id": m.get("raw_id") or m["id"], "name": m.get("raw_id") or m["id"],
                     "contextWindow": m.get("context_length"), "maxTokens": m.get("max_output_tokens")}
                    for m in scnet_model_list()
                ]
            elif provider == "dumate":
                models = [
                    {"id": m.get("raw_id") or m["id"], "name": m.get("name") or m.get("raw_id") or m["id"],
                     "contextWindow": m.get("context_length"), "maxTokens": m.get("max_output_tokens")}
                    for m in dumate_model_list()
                ]
            elif provider in mp.PROVIDER_META:
                models = [
                    {"id": m.get("raw_id") or m["id"], "name": m.get("name") or m.get("raw_id") or m["id"],
                     "contextWindow": m.get("context_length"), "maxTokens": m.get("max_output_tokens")}
                    for m in mp.build_models(include_unconnected=True)
                    if m.get("provider") == provider
                ]
            else:
                return self.send_json(404, {"ok": False, "error": "未知渠道"})
            return self.send_json(200, {"ok": True, "provider": provider, "models": models})
        if path == "/api/channels/accounts":
            provider = (query.get("provider") or [""])[0]
            if provider == "scnet":
                cfg = load_scnet()
                rows = [
                    {"id": k.get("id"), "name": k.get("name") or "SCNet", "enabled": k.get("enabled", True),
                     "apiKey": (str(k.get("apiKey") or "")[:6] + "…") if k.get("apiKey") else ""}
                    for k in cfg.get("keys", [])
                ]
                return self.send_json(200, {"ok": True, "provider": provider, "accounts": rows})
            if provider == "dumate":
                report = dumate_balance()
                accounts = []
                if report.get("ok"):
                    accounts.append({
                        "id": "dumate-desktop",
                        "provider": "dumate",
                        "name": "DuMate 登录器",
                        "enabled": True,
                        "connected": True,
                        "requests": 0,
                        "coolingDown": False,
                        "lastError": "",
                        "lastUsedAt": 0,
                    })
                return self.send_json(200, {"ok": True, "provider": provider, "accounts": accounts})
            if provider in mp.PROVIDER_META:
                return self.send_json(200, {"ok": True, "provider": provider, "accounts": mp.account_summaries(provider)})
            return self.send_json(404, {"ok": False, "error": "未知渠道"})
        if path == "/api/channels/login/status":
            provider = (query.get("provider") or [""])[0]
            if provider == "minimax":
                return self.send_json(200, {"ok": True, **mp.login_status("minimax")})
            if provider in ("teleagent", "freebuff"):
                return self.send_json(200, local_login_status(provider))
            return self.send_json(404, {"ok": False, "error": "该渠道不支持设备码登录"})
        if path == "/api/usage":
            result = usage_stats.summary()
            result["ok"] = True
            return self.send_json(200, result)
        if path == "/api/quota":
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            provider = (query.get("provider") or ["scnet"])[0]
            if provider != "scnet":
                return self.send_json(400, {"ok": False, "error": "该渠道暂不提供额度接口"})
            return self.send_json(200, scnet_quota())
        if path == "/api/balances":
            if (query.get("refresh") or [""])[0].lower() in ("1", "true", "yes"):
                balances.clear_cache()
                _dumate_balance_cache.update({"at": 0.0, "data": None})
            providers = []
            scnet_data = scnet_quota()
            if scnet_data.get("ok"):
                providers.append({
                    "id": "scnet",
                    "name": "SCNet",
                    "ok": True,
                    "remain": scnet_data.get("remain", 0),
                    "total": scnet_data.get("total", 0),
                    "used": scnet_data.get("used", 0),
                    "unit": "Token",
                    "accounts": [],
                    "records": scnet_data.get("records", []),
                })
            else:
                providers.append({"id": "scnet", "name": "SCNet", "ok": False, "error": scnet_data.get("error", "额度读取失败"), "accounts": []})
            providers.append(dumate_balance())
            providers.extend(balances.all_balances())
            return self.send_json(200, {"ok": True, "providers": providers, "updatedAt": int(time.time() * 1000)})
        if path == "/api/state":
            return self.send_json(200, {"ok": True, "version": VERSION, "endpoint": "http://127.0.0.1:%s/v1" % server_port[0],
                                        "channels": channel_list(), "models": all_models()})
        if path == "/api/logs":
            return self.send_json(200, {"ok": True, "logs": [], "count": 0})
        if path == "/loomy/login":
            html = _loomy_login_page().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(html)
            return
        return self.send_json(404, {"error": {"message": "not found"}})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self.read_body()
        if body is None:
            return self.send_json(400, {"error": {"message": "Invalid JSON"}})
        if path in ("/v1/chat/completions", "/chat/completions"):
            return self.chat(body)
        if path == "/api/update/apply":
            try:
                info = updater.check_update(VERSION)
                if not info.get("updateAvailable"):
                    return self.send_json(200, {"ok": True, "updated": False, "current": VERSION, "latest": info.get("latest")})
                applied = updater.apply_update(info["manifest"], VERSION)
                schedule_restart(1.5)
                return self.send_json(200, {"ok": True, **applied, "restart": True})
            except Exception as exc:
                return self.send_json(502, {"ok": False, "error": str(exc)})
        if path == "/api/channels/accounts":
            return self.channels_account(body)
        if path == "/api/channels/settings":
            return self.channels_settings(body)
        if path == "/api/channels/claim":
            provider = body.get("provider")
            if provider == "dumate":
                result = dumate_claim()
            else:
                result = scnet_claim() if provider == "scnet" else mp.claim_checkin(provider)
            return self.send_json(200 if result.get("ok") else 400, result)
        if path == "/api/channels/login/start":
            provider = body.get("provider")
            if provider == "minimax":
                try:
                    started = mp.start_minimax_device_login()
                except Exception as exc:
                    return self.send_json(500, {"ok": False, "error": str(exc)})
                return self.send_json(200, {"ok": True, **started})
            if provider in ("teleagent", "freebuff"):
                result = start_local_login(provider)
                return self.send_json(200 if result.get("ok") else 400, result)
            return self.send_json(400, {"ok": False, "error": "这个渠道暂不支持设备码登录，请粘贴 access token"})
        if path == "/api/channels/login/trae/complete":
            try:
                refresh_token = str(body.get("refreshToken") or "").strip()
                access_token = str(body.get("accessToken") or "").strip()
                extra = {key: str(body.get(key) or "") for key in ("uid", "machineId", "deviceId") if body.get(key)}
                if refresh_token:
                    probe = {"refreshToken": refresh_token, **extra}
                    if mp._trae_refresh(probe):
                        access_token = str(probe.get("token") or "") or access_token
                if not access_token:
                    return self.send_json(400, {"ok": False, "error": "TRAE 登录未返回可用凭据"})
                mp.add_account("trae", access_token, str(body.get("name") or ""), refresh_token, extra)
                return self.send_json(200, {"ok": True})
            except Exception as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
        if path == "/api/channels/login/loomy/complete":
            try:
                token = str(body.get("token") or "").strip()
                if not token:
                    return self.send_json(400, {"ok": False, "error": "未找到 Loomy 登录令牌"})
                balances._loomy_balance({"token": token})
                mp.add_account("loomy", token, str(body.get("name") or "Loomy"))
                return self.send_json(200, {"ok": True})
            except Exception as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
        if path == "/api/channels/login/loomy/send":
            try:
                phone = str(body.get("phone") or "").strip()
                if not re.fullmatch(r"1\d{10}", phone):
                    return self.send_json(400, {"ok": False, "error": "请输入 11 位手机号"})
                data = _loomy_account_post("/login/phone/sendMsgCode", {"ccode": "86", "phone": phone, "expire": 300})
                msgid = str((data or {}).get("msgid") or "")
                if not msgid:
                    return self.send_json(400, {"ok": False, "error": "Loomy 未返回短信 msgid"})
                return self.send_json(200, {"ok": True, "msgid": msgid})
            except Exception as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
        if path == "/api/channels/login/loomy/verify":
            try:
                phone = str(body.get("phone") or "").strip()
                code = str(body.get("code") or "").strip()
                msgid = str(body.get("msgid") or "").strip()
                if not phone or not code or not msgid:
                    return self.send_json(400, {"ok": False, "error": "手机号、验证码或 msgid 缺失"})
                data = _loomy_account_post("/login/phone/checkCode", {
                    "ccode": "86", "phone": phone, "mcode": code, "msgid": msgid, "expire": 1209600,
                })
                session = str((data or {}).get("session") or "")
                if not session:
                    return self.send_json(400, {"ok": False, "error": "Loomy 登录响应缺少 session"})
                mp.add_account("loomy", session, "Loomy")
                return self.send_json(200, {"ok": True})
            except Exception as exc:
                return self.send_json(400, {"ok": False, "error": str(exc)})
        if path == "/api/logs/clear":
            return self.send_json(200, {"ok": True})
        if path == "/api/shutdown":
            self.send_json(200, {"ok": True})
            threading.Thread(target=server_ref[0].shutdown, daemon=True).start()
            return
        return self.send_json(404, {"error": {"message": "not found"}})

    def channels_settings(self, body):
        provider = body.get("provider")
        if provider == "dumate":
            cfg = load_dumate()
            if "enabled" in body:
                cfg["enabled"] = bool(body.get("enabled"))
            save_dumate(cfg)
            return self.send_json(200, {"ok": True, "channels": channel_list()})
        if provider == "scnet":
            cfg = load_scnet()
            if "enabled" in body:
                cfg["enabled"] = bool(body.get("enabled"))
            if body.get("rotation") in ("round-robin", "priority"):
                cfg["rotation"] = body["rotation"]
            save_scnet(cfg)
            return self.send_json(200, {"ok": True, "channels": channel_list()})
        if provider not in mp.PROVIDER_META:
            return self.send_json(400, {"ok": False, "error": "未知渠道"})
        data = mp.load_channels()
        if "enabled" in body:
            data[provider]["enabled"] = bool(body.get("enabled"))
        rotation = body.get("rotation")
        if rotation in ("priority", "fill-first", "least-used", "round-robin"):
            data[provider]["rotation"] = rotation
        mp.save_channels(data)
        return self.send_json(200, {"ok": True, "channels": channel_list()})

    def channels_account(self, body):
        provider = body.get("provider")
        action = body.get("action")
        if provider == "dumate":
            return self.send_json(400, {"ok": False, "error": "DuMate 为桌面端渠道，无需添加账号"})
        if provider == "scnet":
            cfg = load_scnet()
            if action == "add":
                token = str(body.get("token") or "").strip()
                if not token:
                    return self.send_json(400, {"ok": False, "error": "API Key 不能为空"})
                existing = next((k for k in cfg["keys"] if k.get("apiKey") == token), None)
                if not existing:
                    cfg["keys"].append({"id": "scnet-%s" % now_ms(), "name": str(body.get("name") or "SCNet"),
                                        "apiKey": token, "enabled": True})
                    save_scnet(cfg)
                return self.send_json(200, {"ok": True, "channels": channel_list()})
            if action == "remove":
                cfg["keys"] = [k for k in cfg["keys"] if k.get("id") != body.get("id")]
                save_scnet(cfg)
                return self.send_json(200, {"ok": True, "channels": channel_list()})
            if action == "toggle":
                key = next((k for k in cfg["keys"] if k.get("id") == body.get("id")), None)
                if not key:
                    return self.send_json(404, {"ok": False, "error": "找不到账号"})
                key["enabled"] = not bool(key.get("enabled", True))
                save_scnet(cfg)
                return self.send_json(200, {"ok": True, "channels": channel_list()})
            if action == "move":
                keys = cfg.get("keys") or []
                index = next((i for i, k in enumerate(keys) if k.get("id") == body.get("id")), -1)
                target = index - 1 if body.get("direction") == "up" else index + 1
                if index >= 0 and 0 <= target < len(keys):
                    keys[index], keys[target] = keys[target], keys[index]
                    save_scnet(cfg)
                return self.send_json(200, {"ok": True, "channels": channel_list()})
            return self.send_json(400, {"ok": False, "error": "未知操作"})
        if provider not in mp.PROVIDER_META:
            return self.send_json(400, {"ok": False, "error": "未知渠道"})
        try:
            if action == "add":
                mp.add_account(provider, body.get("token"), body.get("name") or "", body.get("refreshToken") or "")
            elif action == "remove":
                mp.remove_account(provider, str(body.get("id") or ""))
            elif action == "toggle":
                mp.toggle_account(provider, str(body.get("id") or ""))
            elif action == "move":
                data = mp.load_channels()
                accounts = data[provider].get("accounts") or []
                index = next((i for i, account in enumerate(accounts) if account.get("id") == body.get("id")), -1)
                target = index - 1 if body.get("direction") == "up" else index + 1
                if index >= 0 and 0 <= target < len(accounts):
                    accounts[index], accounts[target] = accounts[target], accounts[index]
                    mp.save_channels(data)
            else:
                return self.send_json(400, {"ok": False, "error": "未知操作"})
        except Exception as exc:
            return self.send_json(400, {"ok": False, "error": str(exc)})
        return self.send_json(200, {"ok": True, "channels": channel_list()})

    def chat(self, payload):
        model = payload.get("model") or ""
        provider, submodel = split_model(model)
        if provider == "scnet":
            return self.scnet_chat(payload, submodel)
        if provider == "dumate":
            return self.dumate_chat(payload, submodel)
        return self.provider_chat(provider, submodel, payload)

    def provider_chat(self, provider, model, payload):
        started = time.time()
        try:
            result = mp.forward(provider, payload, model)
        except mp.ProviderError as exc:
            usage_stats.record(provider, model, False, exc.status, latency_ms=int((time.time() - started) * 1000))
            try:
                obj = json.loads(exc.body)
            except Exception:
                obj = {"error": {"message": exc.body or str(exc), "type": "upstream_error"}}
            return self.send_json(exc.status if exc.status >= 400 else 502, obj)
        ctype = result.content_type or "application/json"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        scanner = _UsageScanner()
        try:
            body = result.body
            if isinstance(body, (bytes, bytearray)):
                scanner.feed(body)
                self.wfile.write(bytes(body))
            elif hasattr(body, "read"):
                while True:
                    chunk = body.read(8192)
                    if not chunk:
                        break
                    scanner.feed(chunk)
                    self.wfile.write(chunk)
                    self.wfile.flush()
            else:
                for chunk in body:
                    if isinstance(chunk, str):
                        chunk = chunk.encode("utf-8")
                    scanner.feed(chunk)
                    self.wfile.write(chunk)
                    self.wfile.flush()
        except Exception:
            pass
        finally:
            try:
                result.body.close()
            except Exception:
                pass
        usage_stats.record(provider, model, True, 200, scanner.finish(), int((time.time() - started) * 1000))

    def scnet_error(self, status, body):
        try:
            obj = json.loads(body)
        except Exception:
            obj = {"error": {"message": body[:500] or "SCNet upstream error"}}
        return self.send_json(status, obj)

    def scnet_chat(self, payload, model):
        started = time.time()
        cfg = load_scnet()
        if not cfg.get("enabled", True):
            usage_stats.record("scnet", model, False, 503, latency_ms=int((time.time() - started) * 1000))
            return self.send_json(503, {"error": {"message": "SCNet channel is disabled"}})
        keys = scnet_keys(cfg)
        if not keys:
            usage_stats.record("scnet", model, False, 503, latency_ms=int((time.time() - started) * 1000))
            return self.send_json(503, {"error": {"message": "No available SCNet API key"}})
        stream = bool(payload.get("stream"))
        request_payload = dict(payload)
        request_payload["model"] = model
        data = json.dumps(request_payload, ensure_ascii=False).encode("utf-8")
        last_error = None
        for key in keys:
            req = urllib.request.Request(
                SCNET_BASE + "/chat/completions",
                data=data,
                method="POST",
                headers={
                    "Authorization": "Bearer " + key["apiKey"],
                    "Content-Type": "application/json",
                    "Accept": "text/event-stream" if stream else "application/json",
                },
            )
            try:
                resp = urllib.request.urlopen(req, timeout=600)
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", "replace")
                last_error = (exc.code, body)
                if exc.code in (401, 402, 403, 429):
                    continue
                usage_stats.record("scnet", model, False, exc.code, latency_ms=int((time.time() - started) * 1000))
                return self.scnet_error(exc.code, body)
            except Exception as exc:
                usage_stats.record("scnet", model, False, 502, latency_ms=int((time.time() - started) * 1000))
                return self.send_json(502, {"error": {"message": str(exc)}})
            if stream:
                self.send_response(200)
                self.send_header("Content-Type", resp.headers.get("content-type") or "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                scanner = _UsageScanner()
                try:
                    while True:
                        chunk = resp.read(8192)
                        if not chunk:
                            break
                        scanner.feed(chunk)
                        self.wfile.write(chunk)
                        self.wfile.flush()
                except Exception:
                    pass
                finally:
                    resp.close()
                usage_stats.record("scnet", model, True, 200, scanner.finish(), int((time.time() - started) * 1000))
                return
            data_bytes = resp.read()
            ctype = resp.headers.get("content-type") or "application/json"
            resp.close()
            scanner = _UsageScanner()
            scanner.feed(data_bytes)
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data_bytes)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(data_bytes)
            usage_stats.record("scnet", model, True, 200, scanner.finish(), int((time.time() - started) * 1000))
            return
        if last_error:
            usage_stats.record("scnet", model, False, last_error[0], latency_ms=int((time.time() - started) * 1000))
            return self.scnet_error(last_error[0], last_error[1])
        usage_stats.record("scnet", model, False, 503, latency_ms=int((time.time() - started) * 1000))
        return self.send_json(503, {"error": {"message": "No available SCNet API key"}})

    def dumate_chat(self, payload, model):
        started = time.time()
        model = model or DUMATE_DEFAULT_MODEL
        cfg = load_dumate()
        if not cfg.get("enabled", True):
            usage_stats.record("dumate", model, False, 503, latency_ms=int((time.time() - started) * 1000))
            return self.send_json(503, {"error": {"message": "DuMate channel is disabled"}})
        port, connected = _dumate_status()
        if not connected:
            _dumate_cache["at"] = 0.0
            port, connected = _dumate_status(True)
        if not connected:
            return self.dumate_gateway_chat(payload, model)
        stream = bool(payload.get("stream"))
        request_payload = dict(payload)
        request_payload["model"] = model
        data = json.dumps(request_payload, ensure_ascii=False).encode("utf-8")
        url = "http://127.0.0.1:%s/api/qianfanproxy/v1/chat/completions" % port
        req = urllib.request.Request(
            url,
            data=data,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Accept": "text/event-stream" if stream else "application/json",
            },
        )
        try:
            resp = urllib.request.urlopen(req, timeout=600)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            try:
                obj = json.loads(body)
            except Exception:
                obj = {"error": {"message": body[:500] or "DuMate upstream error"}}
            usage_stats.record("dumate", model, False, exc.code, latency_ms=int((time.time() - started) * 1000))
            return self.send_json(exc.code, obj)
        except Exception as exc:
            _dumate_cache["at"] = 0.0
            usage_stats.record("dumate", model, False, 502, latency_ms=int((time.time() - started) * 1000))
            return self.send_json(502, {"error": {"message": str(exc)}})
        if stream:
            self.send_response(200)
            self.send_header("Content-Type", resp.headers.get("content-type") or "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            scanner = _UsageScanner()
            try:
                while True:
                    chunk = resp.read(8192)
                    if not chunk:
                        break
                    scanner.feed(chunk)
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except Exception:
                pass
            finally:
                resp.close()
            usage_stats.record("dumate", model, True, 200, scanner.finish(), int((time.time() - started) * 1000))
            return
        data_bytes = resp.read()
        ctype = resp.headers.get("content-type") or "application/json"
        resp.close()
        scanner = _UsageScanner()
        scanner.feed(data_bytes)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data_bytes)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data_bytes)
        usage_stats.record("dumate", model, True, 200, scanner.finish(), int((time.time() - started) * 1000))

    def dumate_gateway_chat(self, payload, model):
        started = time.time()
        model = model or DUMATE_DEFAULT_MODEL
        token = _dumate_gateway_token()
        if not token:
            usage_stats.record("dumate", model, False, 503, latency_ms=int((time.time() - started) * 1000))
            return self.send_json(503, {"error": {"message": "DuMate 桌面端未启动，且没有可用的登录态"}})
        stream = bool(payload.get("stream"))
        request_payload = dict(payload)
        request_payload["model"] = model
        data = json.dumps(request_payload, ensure_ascii=False).encode("utf-8")
        url = "https://dumate-svc.baidu.com/gateway/apis/v1/chat/completions"

        def open_upstream(value):
            req = urllib.request.Request(
                url,
                data=data,
                method="POST",
                headers={
                    "Authorization": "Bearer " + value,
                    "Content-Type": "application/json",
                    "Accept": "text/event-stream" if stream else "application/json",
                },
            )
            return urllib.request.urlopen(req, timeout=600)

        def error_payload(exc):
            try:
                body = exc.read().decode("utf-8", "replace")
            except Exception:
                body = ""
            try:
                return json.loads(body)
            except Exception:
                return {"error": {"message": body[:500] or "DuMate upstream error"}}

        try:
            resp = open_upstream(token)
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                token = _dumate_gateway_token(True)
                if token:
                    try:
                        resp = open_upstream(token)
                    except urllib.error.HTTPError as exc2:
                        obj = error_payload(exc2)
                        usage_stats.record("dumate", model, False, exc2.code, latency_ms=int((time.time() - started) * 1000))
                        return self.send_json(exc2.code, obj)
                    except Exception as exc2:
                        usage_stats.record("dumate", model, False, 502, latency_ms=int((time.time() - started) * 1000))
                        return self.send_json(502, {"error": {"message": str(exc2)}})
                else:
                    usage_stats.record("dumate", model, False, 401, latency_ms=int((time.time() - started) * 1000))
                    return self.send_json(401, {"error": {"message": "DuMate 登录态已过期，请重新登录"}})
            else:
                obj = error_payload(exc)
                usage_stats.record("dumate", model, False, exc.code, latency_ms=int((time.time() - started) * 1000))
                return self.send_json(exc.code, obj)
        except Exception as exc:
            usage_stats.record("dumate", model, False, 502, latency_ms=int((time.time() - started) * 1000))
            return self.send_json(502, {"error": {"message": str(exc)}})
        if stream:
            self.send_response(200)
            self.send_header("Content-Type", resp.headers.get("content-type") or "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            scanner = _UsageScanner()
            try:
                while True:
                    chunk = resp.read(8192)
                    if not chunk:
                        break
                    scanner.feed(chunk)
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except Exception:
                pass
            finally:
                resp.close()
            usage_stats.record("dumate", model, True, 200, scanner.finish(), int((time.time() - started) * 1000))
            return
        data_bytes = resp.read()
        ctype = resp.headers.get("content-type") or "application/json"
        resp.close()
        scanner = _UsageScanner()
        scanner.feed(data_bytes)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data_bytes)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data_bytes)
        usage_stats.record("dumate", model, True, 200, scanner.finish(), int((time.time() - started) * 1000))


def _port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            return True
    except OSError:
        return False


def _spawn_sidecar(args, cwd, env):
    kwargs = {
        "cwd": str(cwd),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        subprocess.Popen(args, **kwargs)
        return True
    except Exception:
        return False


def ensure_local_sidecars():
    base = ROOT / "sidecars"
    tele_dir = base / "teleagent"
    tele_exe = tele_dir / "teleagent-shim.exe"
    if tele_exe.exists() and (tele_dir / "token.key").exists() and not _port_open(8788):
        env = os.environ.copy()
        env["TA_PORT"] = "8788"
        _spawn_sidecar([str(tele_exe)], tele_dir, env)
    free_dir = base / "freebuff"
    free_script = free_dir / "freebuff_sidecar.mjs"
    free_token = free_dir / "freebuff-token.txt"
    node = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
    if free_script.exists() and free_token.exists() and os.path.exists(node) and not _port_open(18081):
        env = os.environ.copy()
        env["FREEBUFF_PORT"] = "18081"
        env["FREEBUFF_TOKEN_FILE"] = str(free_token)
        _spawn_sidecar([node, str(free_script)], free_dir, env)


_LOCAL_PORTS = {"teleagent": 8788, "freebuff": 18081}


def _local_sidecar_ready(provider):
    port = _LOCAL_PORTS.get(provider)
    if not port or not _port_open(port):
        return False
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=3) as response:
            return response.status == 200
    except Exception:
        return False


def _find_local_app(provider):
    candidates = []
    if provider == "teleagent":
        candidates = [
            Path(r"C:\Program Files\TeleAgent\TeleAgent.exe"),
            Path(r"C:\Program Files (x86)\TeleAgent\TeleAgent.exe"),
            Path(r"D:\TeleAgent\TeleAgent.exe"),
            Path.home() / "AppData" / "Local" / "Programs" / "TeleAgent" / "TeleAgent.exe",
        ]
    elif provider == "freebuff":
        local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        candidates = [
            Path(local) / "Programs" / "@codebufffreebuff-desktop" / "Freebuff.exe",
            Path(local) / "Programs" / "Freebuff" / "Freebuff.exe",
            Path(r"C:\Program Files\Freebuff\Freebuff.exe"),
        ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _local_setup_token(provider):
    base = ROOT / "sidecars"
    if provider == "teleagent":
        script = base / "teleagent" / "setup-teleagent-sidecar.ps1"
        if not script.exists():
            raise RuntimeError("TeleAgent 登录器脚本缺失")
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
            cwd=str(script.parent),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        key = base / "teleagent" / "token.key"
        if proc.returncode != 0 or not key.exists():
            raise RuntimeError((proc.stderr or proc.stdout or "TeleAgent 尚未登录").strip()[:200])
        return
    if provider == "freebuff":
        script = base / "freebuff" / "setup-freebuff-token.mjs"
        node = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
        if not script.exists() or not os.path.exists(node):
            raise RuntimeError("Freebuff 登录器脚本缺失")
        proc = subprocess.run(
            [node, str(script)],
            cwd=str(script.parent),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        token = base / "freebuff" / "freebuff-token.txt"
        if proc.returncode != 0 or not token.exists():
            raise RuntimeError((proc.stderr or proc.stdout or "Freebuff 尚未登录").strip()[:200])
        return
    raise RuntimeError("未知本地登录渠道")


def _stop_local_sidecar(provider):
    port = _LOCAL_PORTS.get(provider)
    if not port or not _port_open(port):
        return
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True, timeout=8).stdout
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 4 and parts[3].upper() == "LISTENING" and parts[1].endswith(":" + str(port)):
                subprocess.run(
                    ["taskkill", "/PID", parts[-1], "/F"],
                    capture_output=True,
                    timeout=8,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                break
    except Exception:
        pass
    for _ in range(20):
        if not _port_open(port):
            return
        time.sleep(0.15)


_FREEBUFF_LOGIN_BASE = "https://freebuff.com"
_FREEBUFF_LOGIN_LOCK = threading.Lock()
_FREEBUFF_LOGIN = {"run": 0, "state": "idle", "message": ""}


def _freebuff_login_dir():
    return ROOT / "sidecars" / "freebuff"


def _freebuff_fingerprint():
    path = _freebuff_login_dir() / "browser-fingerprint.txt"
    try:
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    except OSError:
        pass
    value = "codebuff-cli-" + uuid.uuid4().hex[:12]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="ascii")
    return value


def _http_json(url, payload=None, timeout=20):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json", "User-Agent": "MuxOne"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read().decode("utf-8", "replace")
    return json.loads(raw) if raw.strip() else {}


def _freebuff_token_problem():
    token_path = _freebuff_login_dir() / "freebuff-token.txt"
    try:
        token = token_path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not token:
        return None
    url = "https://www.codebuff.com/api/v1/freebuff/models"
    headers = {
        "authorization": "Bearer " + token,
        "user-agent": "ai-sdk/openai-compatible/0.0.0-test/codebuff ai-sdk/provider-utils/3.0.25 runtime/browser",
        "x-freebuff-client": "cli",
        "x-freebuff-client-version": "0.2.39",
        "accept": "application/json",
        "x-freebuff-catalog-protocol": "1",
    }
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as response:
            response.read(32)
            return None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")[:500]
        detail = ""
        try:
            parsed = json.loads(raw)
            detail = str(parsed.get("message") or parsed.get("error") or "")
            if parsed.get("error") == "account_suspended":
                return ("Freebuff 账号已被停用：" + detail)[:500]
        except Exception:
            pass
        if exc.code in (401, 403):
            return ("Freebuff 登录或账号不可用（" + str(exc.code) + "）：" + detail)[:500]
        return ("Freebuff 上游返回 HTTP " + str(exc.code) + "：" + detail)[:500]
    except Exception as exc:
        return ("无法连接 Freebuff：" + str(exc)[:200])


def _poll_freebuff_browser_login(run_id, fingerprint_id, fingerprint_hash, expires_at):
    params = urllib.parse.urlencode({
        "fingerprintId": fingerprint_id,
        "fingerprintHash": fingerprint_hash,
        "expiresAt": str(expires_at),
    })
    deadline = time.time() + 900
    try:
        while time.time() < deadline:
            with _FREEBUFF_LOGIN_LOCK:
                if _FREEBUFF_LOGIN.get("run") != run_id:
                    return
            time.sleep(5)
            try:
                data = _http_json(_FREEBUFF_LOGIN_BASE + "/api/auth/cli/status?" + params)
            except urllib.error.HTTPError as exc:
                if exc.code in (400, 401, 403, 404):
                    continue
                raise
            except Exception:
                continue
            user = data.get("user") if isinstance(data, dict) else None
            token = user.get("authToken") if isinstance(user, dict) else None
            if not isinstance(token, str) or not token.strip():
                continue
            free_dir = _freebuff_login_dir()
            free_dir.mkdir(parents=True, exist_ok=True)
            (free_dir / "freebuff-token.txt").write_text(token.strip(), encoding="utf-8")
            _stop_local_sidecar("freebuff")
            ensure_local_sidecars()
            for _ in range(25):
                if _local_sidecar_ready("freebuff"):
                    break
                time.sleep(0.2)
            problem = "" if _local_sidecar_ready("freebuff") else (_freebuff_token_problem() or "Freebuff sidecar 未启动")
            with _FREEBUFF_LOGIN_LOCK:
                if _FREEBUFF_LOGIN.get("run") == run_id:
                    if problem:
                        _FREEBUFF_LOGIN.update({"state": "error", "message": problem})
                    else:
                        _FREEBUFF_LOGIN.update({"state": "done", "message": "Freebuff 登录成功，已同步额度。"})
            return
        with _FREEBUFF_LOGIN_LOCK:
            if _FREEBUFF_LOGIN.get("run") == run_id:
                _FREEBUFF_LOGIN.update({"state": "error", "message": "Freebuff 浏览器登录超时，请重新发起登录。"})
    except Exception as exc:
        with _FREEBUFF_LOGIN_LOCK:
            if _FREEBUFF_LOGIN.get("run") == run_id:
                _FREEBUFF_LOGIN.update({"state": "error", "message": "Freebuff 登录失败：" + str(exc)[:200]})


def _start_freebuff_browser_login():
    with _FREEBUFF_LOGIN_LOCK:
        current = dict(_FREEBUFF_LOGIN)
    if current.get("state") == "waiting" and current.get("loginUrl"):
        return {
            "ok": True,
            "provider": "freebuff",
            "state": "waiting",
            "loginUrl": current["loginUrl"],
            "verificationUri": current["loginUrl"],
            "message": current.get("message") or "请在浏览器中完成 Freebuff 登录。",
        }
    fingerprint_id = _freebuff_fingerprint()
    try:
        code = _http_json(_FREEBUFF_LOGIN_BASE + "/api/auth/cli/code", {"fingerprintId": fingerprint_id}, timeout=30)
    except Exception as exc:
        message = "无法连接 Freebuff 登录服务：" + str(exc)[:200]
        with _FREEBUFF_LOGIN_LOCK:
            _FREEBUFF_LOGIN.update({"run": _FREEBUFF_LOGIN.get("run", 0) + 1, "state": "error", "message": message})
        return {"ok": False, "provider": "freebuff", "state": "error", "error": message}
    login_url = str(code.get("loginUrl") or "").strip()
    fingerprint_hash = str(code.get("fingerprintHash") or "").strip()
    expires_at = code.get("expiresAt")
    if not login_url or not fingerprint_hash or expires_at in (None, ""):
        message = "Freebuff 登录服务返回了无效的登录会话"
        with _FREEBUFF_LOGIN_LOCK:
            _FREEBUFF_LOGIN.update({"run": _FREEBUFF_LOGIN.get("run", 0) + 1, "state": "error", "message": message})
        return {"ok": False, "provider": "freebuff", "state": "error", "error": message}
    with _FREEBUFF_LOGIN_LOCK:
        run_id = _FREEBUFF_LOGIN.get("run", 0) + 1
        _FREEBUFF_LOGIN.update({
            "run": run_id,
            "state": "waiting",
            "message": "已在浏览器打开 Freebuff 登录页，完成登录后会自动同步。",
            "loginUrl": login_url,
            "fingerprintId": fingerprint_id,
            "fingerprintHash": fingerprint_hash,
            "expiresAt": str(expires_at),
        })
    threading.Thread(
        target=_poll_freebuff_browser_login,
        args=(run_id, fingerprint_id, fingerprint_hash, expires_at),
        daemon=True,
    ).start()
    return {
        "ok": True,
        "provider": "freebuff",
        "state": "waiting",
        "loginUrl": login_url,
        "verificationUri": login_url,
        "message": "已在浏览器打开 Freebuff 登录页，完成登录后点击「检查登录状态」。",
    }


def _freebuff_login_state():
    with _FREEBUFF_LOGIN_LOCK:
        return dict(_FREEBUFF_LOGIN)


def start_local_login(provider):
    if provider not in _LOCAL_PORTS:
        return {"ok": False, "error": "未知本地登录渠道"}
    if provider == "freebuff":
        return _start_freebuff_browser_login()
    app = _find_local_app(provider)
    if not app:
        return {"ok": False, "error": f"未找到 {provider} 桌面端登录器，请先安装对应客户端"}
    try:
        subprocess.Popen([str(app)], cwd=str(app.parent), close_fds=True)
    except Exception as exc:
        return {"ok": False, "error": f"无法打开登录器：{exc}"}
    label = "TeleAgent" if provider == "teleagent" else "Freebuff"
    return {
        "ok": True,
        "provider": provider,
        "state": "waiting",
        "message": f"已打开 {label} 登录器，请在客户端完成登录。登录成功后会自动同步本地凭据。",
    }


def local_login_status(provider):
    if _local_sidecar_ready(provider):
        return {"ok": True, "provider": provider, "state": "done"}
    if provider == "freebuff":
        state = _freebuff_login_state()
        if state.get("state") == "waiting":
            return {"ok": True, "provider": provider, "state": "pending", "message": "请在浏览器中完成 Freebuff 登录，完成后自动同步。"}
        if state.get("state") == "error":
            return {"ok": False, "provider": provider, "state": "error", "error": state.get("message") or "Freebuff 登录失败"}
        problem = _freebuff_token_problem()
        if problem:
            return {"ok": False, "provider": provider, "state": "error", "error": problem}
        return {"ok": True, "provider": provider, "state": "idle", "message": "点击「浏览器登录」打开 Freebuff 登录页。"}
    try:
        _local_setup_token(provider)
        _stop_local_sidecar(provider)
        ensure_local_sidecars()
        for _ in range(25):
            if _local_sidecar_ready(provider):
                return {"ok": True, "provider": provider, "state": "done"}
            time.sleep(0.2)
    except Exception:
        pass
    return {
        "ok": True,
        "provider": provider,
        "state": "pending",
        "message": "请在登录器中完成登录，完成后会自动同步凭据。",
    }


def sync_dsh_models():
    try:
        import muxone_dsh_sync
        muxone_dsh_sync.sync_models(all_models())
    except Exception:
        pass

server_ref = [None]


def main():
    parser = argparse.ArgumentParser(description="MuxOne unified gateway")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    ROOT.mkdir(parents=True, exist_ok=True)
    ACCOUNTS_DIR.mkdir(parents=True, exist_ok=True)
    mp.configure(str(ACCOUNTS_DIR))
    ensure_local_sidecars()
    server_port[0] = args.port
    httpd = None
    for _ in range(20):
        try:
            httpd = ThreadingHTTPServer((args.host, args.port), Handler)
            break
        except OSError:
            time.sleep(0.5)
    if httpd is None:
        raise SystemExit("cannot bind http://%s:%s" % (args.host, args.port))
    server_ref[0] = httpd
    threading.Thread(target=auto_update_loop, daemon=True).start()
    threading.Thread(target=sync_dsh_models, daemon=True).start()
    print("MuxOne %s listening on http://%s:%s" % (VERSION, args.host, args.port), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
