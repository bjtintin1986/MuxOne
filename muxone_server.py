#!/usr/bin/env python3
"""MuxOne - an independent OpenAI-compatible multi-channel gateway.

MuxOne is a standalone project.  It shares no process, storage or backend
with scnet2api-hub or dsh-scnet-gateway.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import muxone_providers as mp
import muxone_updater as updater
import muxone_usage as usage_stats
import muxone_balances as balances

VERSION = "1.4.2"
ROOT = Path(__file__).resolve().parent
ACCOUNTS_DIR = ROOT / "accounts"
SCNET_PATH = ACCOUNTS_DIR / "scnet-keys.json"
SCNET_BASE = "https://api.scnet.cn/api/llm/v1"
DEFAULT_PORT = 8792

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


def channel_list():
    return [scnet_summary()] + mp.channel_summaries()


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


def all_models():
    models = []
    try:
        models.extend(mp.build_models(include_unconnected=True))
    except Exception:
        pass
    models.extend(scnet_model_list())
    return models


def split_model(model):
    if isinstance(model, str) and "/" in model:
        provider, submodel = model.split("/", 1)
        if provider in ("scnet", "trae", "loomy", "minimax") and submodel:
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
            if provider in mp.PROVIDER_META:
                return self.send_json(200, {"ok": True, "provider": provider, "accounts": mp.account_summaries(provider)})
            return self.send_json(404, {"ok": False, "error": "未知渠道"})
        if path == "/api/channels/login/status":
            provider = (query.get("provider") or [""])[0]
            if provider == "minimax":
                return self.send_json(200, {"ok": True, **mp.login_status("minimax")})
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
            providers.extend(balances.all_balances())
            return self.send_json(200, {"ok": True, "providers": providers, "updatedAt": int(time.time() * 1000)})
        if path == "/api/state":
            return self.send_json(200, {"ok": True, "version": VERSION, "endpoint": "http://127.0.0.1:%s/v1" % server_port[0],
                                        "channels": channel_list(), "models": all_models()})
        if path == "/api/logs":
            return self.send_json(200, {"ok": True, "logs": [], "count": 0})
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
        if path == "/api/channels/login/start":
            provider = body.get("provider")
            if provider == "minimax":
                try:
                    started = mp.start_minimax_device_login()
                except Exception as exc:
                    return self.send_json(500, {"ok": False, "error": str(exc)})
                return self.send_json(200, {"ok": True, **started})
            return self.send_json(400, {"ok": False, "error": "这个渠道暂不支持设备码登录，请粘贴 access token"})
        if path == "/api/logs/clear":
            return self.send_json(200, {"ok": True})
        if path == "/api/shutdown":
            self.send_json(200, {"ok": True})
            threading.Thread(target=server_ref[0].shutdown, daemon=True).start()
            return
        return self.send_json(404, {"error": {"message": "not found"}})

    def channels_settings(self, body):
        provider = body.get("provider")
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


server_ref = [None]


def main():
    parser = argparse.ArgumentParser(description="MuxOne unified gateway")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    ROOT.mkdir(parents=True, exist_ok=True)
    ACCOUNTS_DIR.mkdir(parents=True, exist_ok=True)
    mp.configure(str(ACCOUNTS_DIR))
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
    print("MuxOne %s listening on http://%s:%s" % (VERSION, args.host, args.port), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
