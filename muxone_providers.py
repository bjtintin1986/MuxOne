#!/usr/bin/env python3
"""Multi-provider adapters for MuxOne.

The original SCNet gateway stayed in scnet_proxy.py.  This module adds the
channels that share the same local OpenAI-compatible gateway:

* loomy   - XiFei Loomy, OpenAI-compatible, token auth
* minimax - MiniMax Code, Anthropic Messages wire under /mavis
* trae    - ByteDance TRAE (the user's "tera"), SOLO wire

Only Python's standard library is used.  Credentials are kept in
accounts/muxone-channels.json and never leave the local machine.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import trae_agent_v3 as trae_v3

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36"
)

PROVIDER_META = {
    "loomy": {
        "name": "Loomy",
        "vendor": "讯飞",
        "tagline": "微信扫码，或短信验证码备用",
        "icon": "LO",
        "color": "#2563eb",
        "loginHint": "粘贴 Loomy 登录后的 access token，或使用 OFM 导入的 token",
    },
    "minimax": {
        "name": "MiniMax Code",
        "vendor": "MiniMax · minimax.cn",
        "tagline": "国内站点：设备码 + PKCE，每日签到",
        "icon": "MM",
        "color": "#ec4899",
        "loginHint": "使用 MiniMax Code 访问令牌，或直接在下方发起设备码登录",
    },
    "trae": {
        "name": "TRAE",
        "vendor": "字节 · trae.cn",
        "tagline": "字节账号池，支持模型级冷却与切换",
        "icon": "TR",
        "color": "#111827",
        "loginHint": "粘贴 TRAE 登录后的 access token（refresh token 可一并填写）",
    },
    "autoclaw": {
        "name": "AutoClaw",
        "vendor": "Zhipu AI",
        "tagline": "OpenClaw desktop proxy (GLM models)",
        "icon": "AC",
        "color": "#7c3aed",
        "loginHint": "Paste AutoClaw access token from the desktop app",
    },
    "quwork": {
        "name": "QuWork",
        "vendor": "QuWork",
        "tagline": "QuWork desktop cloud models (Anthropic Messages)",
        "icon": "QW",
        "color": "#0f766e",
        "loginHint": "Paste QuWork llm token (sk-...) from the desktop session",
    },
    "codearts": {
        "name": "CodeArts",
        "vendor": "Huawei · CodeArts Agent",
        "tagline": "Huawei CodeArts Agent cloud models",
        "icon": "CA",
        "color": "#c7000b",
        "loginHint": "Use browser authorization to sign in to CodeArts Agent",
    },
    "lobsterai": {
        "name": "LobsterAI",
        "vendor": "NetEase Youdao · LobsterAI",
        "tagline": "LobsterAI desktop subscription models",
        "icon": "LA",
        "color": "#ef4444",
        "loginHint": "Use an active LobsterAI desktop access token",
    },
    "officeace": {
        "name": "OfficeAce",
        "vendor": "华为云 · OfficeAce",
        "tagline": "OfficeAce desktop cloud models",
        "icon": "OA",
        "color": "#f97316",
        "loginHint": "Use an active OfficeAce desktop authorization header",
    },
    "teleagent": {
        "name": "TeleAgent",
        "vendor": "中国电信 · TeleAgent",
        "tagline": "本地 sidecar · 复用桌面登录态",
        "icon": "TA",
        "color": "#0ea5e9",
        "loginHint": "本地 sidecar 自动读取 TeleAgent 登录态，无需填写 token",
        "baseUrl": "http://127.0.0.1:8788/v1",
        "local": True,
    },
}

FALLBACK_MODELS = {
    "loomy": [
        {"id": "deepseek-v4-flash-0731", "name": "DeepSeek V4 Flash 0731", "contextWindow": 1048576},
        {"id": "MiniMax-M3", "name": "MiniMax M3", "contextWindow": 1048576},
        {"id": "Kimi-k2.6", "name": "Kimi k2.6", "contextWindow": 262144},
        {"id": "qwen-3.8-max", "name": "Qwen 3.8 Max", "contextWindow": 1000000},
        {"id": "GLM-5.3-Flash", "name": "GLM 5.3 Flash", "contextWindow": 1048576},
        {"id": "qwen3.8-flash", "name": "qwen 3.8 flash", "contextWindow": 1000000},
        {"id": "spark-x", "name": "Spark X2.5", "contextWindow": 1048576},
        {"id": "mimo-v2.5", "name": "MiMo V2.5", "contextWindow": 1048576},
    ],
    "minimax": [
        {"id": "MiniMax-M3.1-Flash-Preview", "name": "M3.1-Flash-Preview", "contextWindow": 1000000, "maxTokens": 128000},
        {"id": "MiniMax-M3", "name": "M3", "contextWindow": 1000000, "maxTokens": 128000},
        {"id": "MiniMax-M2.7-highspeed", "name": "M2.7-highspeed", "contextWindow": 200000, "maxTokens": 128000},
        {"id": "MiniMax-M2.7", "name": "M2.7", "contextWindow": 200000, "maxTokens": 128000},
    ],
    "trae": [
        {"id": "qwen4-max", "name": "Qwen4-Max (Pro+)"},
        {"id": "qwen3.8-max", "name": "Qwen3.8-Max"},
        {"id": "glm-5.4", "name": "GLM-5.4"},
        {"id": "glm-5.3-flashx", "name": "GLM-5.3-FlashX · x0.31"},
        {"id": "glm-5.3", "name": "GLM-5.3 · x0.78"},
        {"id": "glm-5.3-flash", "name": "GLM-5.3-Flash · x0.08"},
        {"id": "kimi-k3.1-pro", "name": "Kimi-K3.1-Pro"},
        {"id": "kimi-k3.1-pro-highspeed", "name": "Kimi-K3.1-Highspeed"},
        {"id": "kimi-k2.8-preview", "name": "Kimi-K2.8-Preview"},
        {"id": "mimo-v2.6-pro", "name": "MiMo-V2.6-Pro"},
        {"id": "mimo-v2.6-flash", "name": "MiMo-V2.6-Flash"},
        {"id": "minimax-m3.1-flash", "name": "MiniMax-M3.1-Flash"},
        {"id": "step-5-preview", "name": "Step-5-Preview"},
        {"id": "deepseek-v4.1-flash-1214", "name": "DeepSeek-V4.1-Flash-1214 · x0.12→x0.06"},
        {"id": "deepseek-v4.1-flash", "name": "DeepSeek-V4.1-Flash · x0.12→x0.06"},
        {"id": "DeepSeek-V4-Flash-Official", "name": "DeepSeek V4 Flash Official", "contextWindow": 200000},
        {"id": "Doubao-Seed-2.1-Pro", "name": "Doubao Seed 2.1 Pro", "contextWindow": 200000},
        {"id": "seed-code-pro-0430", "name": "Seed Code Pro 0430", "contextWindow": 200000},
        {"id": "Doubao-Seed-2.1-Turbo", "name": "Doubao Seed 2.1 Turbo", "contextWindow": 200000},
        {"id": "Doubao-Seed-2.0-Code", "name": "Doubao Seed 2.0 Code", "contextWindow": 200000},
        {"id": "glm-5.2", "name": "GLM-5.2", "contextWindow": 200000},
        {"id": "glm-5", "name": "GLM-5", "contextWindow": 200000},
        {"id": "DeepSeek-V4-Pro", "name": "DeepSeek-V4-Pro · x0.72", "contextWindow": 200000},
        {"id": "DeepSeek-V4-Flash", "name": "DeepSeek V4 Flash", "contextWindow": 200000},
        {"id": "kimi-k3", "name": "Kimi K3", "contextWindow": 200000},
        {"id": "kimi-k2.7-code", "name": "Kimi K2.7 Code", "contextWindow": 200000},
        {"id": "minimax-m3", "name": "MiniMax M3", "contextWindow": 200000},
        {"id": "qwen-3.7-plus", "name": "Qwen 3.7 Plus", "contextWindow": 200000},
    ],
    "autoclaw": [
        {"id": "zai_auto", "name": "Auto", "contextWindow": 1048576, "maxTokens": 131072},
        {"id": "zai_auto-fast", "name": "Auto-Fast", "contextWindow": 1048576, "maxTokens": 131072},
        {"id": "zai_glm-5.4", "name": "GLM-5.4", "contextWindow": 1048576, "maxTokens": 131072},
        {"id": "zaicoding_glm-5.3", "name": "GLM-5.3", "contextWindow": 1048576, "maxTokens": 131072},
        {"id": "zai_glm-5.3-flash", "name": "GLM-5.3-Flash", "contextWindow": 1048576, "maxTokens": 131072},
        {"id": "zai_glm-5.3-flashx", "name": "GLM-5.3-FlashX", "contextWindow": 1048576, "maxTokens": 131072},
        {"id": "zai_glm-5.3-flashx-legal", "name": "GLM-5.3-FlashX-Legal", "contextWindow": 1048576, "maxTokens": 131072},
    ],
    "quwork": [
        {"id": "deepseek-flash", "name": "DeepSeek-V4.1-Flash", "contextWindow": 1000000, "maxTokens": 384000},
        {"id": "deepseek-v4-pro", "name": "DeepSeek-V4-Pro", "contextWindow": 1000000, "maxTokens": 384000},
        {"id": "qwen3.8-flash", "name": "Qwen3.8-Flash", "contextWindow": 1000000, "maxTokens": 128000},
        {"id": "glm-5.3-flash", "name": "GLM-5.3 Flash", "contextWindow": 1000000, "maxTokens": 128000},
        {"id": "qwen3.7-plus", "name": "Qwen3.7-Plus", "contextWindow": 1000000, "maxTokens": 128000},
        {"id": "qwen3.8-max", "name": "Qwen3.8-Max", "contextWindow": 1000000, "maxTokens": 128000},
        {"id": "glm-5.4", "name": "GLM-5.4", "contextWindow": 1000000, "maxTokens": 128000},
        {"id": "MiniMax-M4", "name": "MiniMax-M4", "contextWindow": 1000000, "maxTokens": 32768},
    ],
    "teleagent": [
        {"id": "chat-pro", "name": "TeleAgent 智能", "contextWindow": 400000, "maxTokens": 65536},
        {"id": "chat-lite", "name": "TeleAgent 轻量", "contextWindow": 400000, "maxTokens": 65536},
        {"id": "chat-flash", "name": "TeleAgent 极速", "contextWindow": 400000, "maxTokens": 65536},
    ],
}

TRAE_CHANNELS = [
    "personal_assistant", "assistant", "solo_agent", "solo_agent_lite", "solo_coder",
    "solo_agent_remote", "solo_work_lite", "solo_work_remote", "solo_design_lite",
    "solo_design_remote", "builder",
]

TRAE_API = "https://trae-api-cn.mchost.guru"
TRAE_OAUTH = "https://api.trae.com.cn"
TRAE_OAUTH_EXCHANGE = "/cloudide/api/v3/trae/oauth/ExchangeToken"
TRAE_CLIENT_ID = "en1oxy7wnw8j9n"
TRAE_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) TraeCN/1.107.1 Chrome/142.0.7444.235 Electron/39.2.7 Safari/537.36"
TRAE_APP_ID = "6eefa01c-1036-4c7e-9ca5-d891f63bfcd8"
TRAE_IDE_VERSION = "3.4.46"
TRAE_IDE_VERSION_CODE = "3446"
TRAE_PACKAGE_TYPE = "stable_cn"
TRAE_LSCBD_AID = "787976"
TRAE_LSCBD_PLATFORM = "windows"
TRAE_CHAT_REFERER = "https://www.trae.cn/"
TRAE_PLUGIN_CONTEXT = '{"version":1,"product_name":"ide","package_type":"stable","client_version":"3.4.46","os":"windows"}'
AUTOCLAW_API = "https://autoglm-acceleration-api.zhipuai.cn"
FALLBACK_MODELS["codearts"] = [
    {"id": "deepseek-v4.1-flash-1017", "name": "DeepSeek V4.1 Flash 1017", "contextWindow": 1048576, "maxTokens": 65536},
    {"id": "deepseek-v4.1-flash", "name": "DeepSeek V4.1 Flash", "contextWindow": 1048576, "maxTokens": 65536},
    {"id": "glm-5.3-flash", "name": "GLM-5.3 Flash", "contextWindow": 1048576, "maxTokens": 65536},
    {"id": "kimi-k3.1-pro", "name": "Kimi K3.1 Pro", "contextWindow": 262144, "maxTokens": 65536},
    {"id": "kimi-k3", "name": "Kimi K3", "contextWindow": 262144, "maxTokens": 65536},
]
CODEARTS_SNAP_HOST = "https://snap-access.cn-north-4.myhuaweicloud.com"
CODEARTS_CHAT_API = CODEARTS_SNAP_HOST + "/api/v2/chat/completions"
CODEARTS_MODELS_API = CODEARTS_SNAP_HOST + "/v1/model/builtin"
CODEARTS_USER_AGENT = "ai-sdk/provider-utils/4.0.21 runtime/bun/1.4.4"
CODEARTS_SNAP_HEADERS = {"Agent-Type": "PromptCenter", "X-Language": "zh-cn", "lang": "en"}
FALLBACK_MODELS["lobsterai"] = [
    {"id": "yd-fast", "name": "极速", "contextWindow": 200000, "maxTokens": 32768},
    {"id": "deepseek-flash", "name": "DeepSeek-V4.1-Flash", "contextWindow": 200000, "maxTokens": 32768},
    {"id": "deepseek-v4-pro", "name": "DeepSeek-V4-Pro", "contextWindow": 200000, "maxTokens": 32768},
    {"id": "glm-5.3-flashx", "name": "GLM-5.3-FlashX", "contextWindow": 200000, "maxTokens": 32768},
    {"id": "glm-5.3-flash", "name": "GLM-5.3-Flash", "contextWindow": 200000, "maxTokens": 32768},
    {"id": "MiniMax-M3", "name": "MiniMax-M3", "contextWindow": 200000, "maxTokens": 32768},
    {"id": "deepseek-v4-flash-vision-exp", "name": "DeepSeek-V4-Flash-Vision-Exp", "contextWindow": 200000, "maxTokens": 32768},
    {"id": "deepseek-v4-flash", "name": "DeepSeek-V4-Flash", "contextWindow": 200000, "maxTokens": 32768},
]
LOBSTERAI_API_BASE = "https://lobsterai-server.youdao.com"
LOBSTERAI_PROXY_API = LOBSTERAI_API_BASE + "/api/proxy/v1"
LOBSTERAI_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36"
OFFICEACE_MODEL_IDS = [
    "kimi-k3.1-pro-highspeed", "kimi-k3", "glm-5.2-router", "glm-5.3-router", "kimi-k3-test-1009",
    "glm-5.4", "kimi-k3.1-pro", "qwen3-32b", "glm-5.2", "deepseek-v4.1-flash-0930", "glm-5.3",
    "deepseek-v4.1-flash-qianfan", "deepseek-v4-pro", "glm-5.2-a3", "deepseek-v4-flash",
    "deepseek-v4.1-flash-bnt", "deepseek-v4.1-flash", "GLM-5.4", "glm-x-preview-1224",
    "openpangu-2.1-pro", "glm-5.2-harmony", "deepseek-v4.1-flash-1017-host", "glm-5.3-officemate",
    "glm-5.3-flash", "deepseek-v4-flash-0731", "kimi-k3-1019", "glm.5.2-arkts-spark",
    "deepseek-v4.1-flash-1214", "deepseek-v4.1-flash-1017", "glm-5.3-test",
]
FALLBACK_MODELS["officeace"] = [
    {"id": mid, "name": mid, "contextWindow": 1048576, "maxTokens": 65536}
    for mid in OFFICEACE_MODEL_IDS
]
OFFICEACE_API_BASE = "https://modelgw-0011.officeace.cn-southwest-2.huaweicloud-agentarts.com/v2"
OFFICEACE_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36"
AUTOCLAW_PROXY_BASE = AUTOCLAW_API + "/autoclaw-proxy/proxy/autoclaw"
AUTOCLAW_MODEL_CONFIG = AUTOCLAW_API + "/autoclaw-proxy/proxy/autoclaw-model-config"
AUTOCLAW_APP_ID = "100003"
AUTOCLAW_APP_KEY = "38d2391985e2369a5fb8227d8e6cd5e5"
AUTOCLAW_VERSION = "2.10.0"
AUTOCLAW_USER_AGENT = "AutoClaw/2.10.0 (win-x64)"
AUTOCLAW_IDENTITY_PREFIX = (
    "You are a personal assistant running inside OpenClaw.\n\n"
    "## Tooling\n"
    "Available tools are policy-filtered. Names are case-sensitive; call exactly as listed.\n"
)
AUTOCLAW_ROUTE_PREFIXES = ("zaicoding_", "zai_")
AUTOCLAW_REASONING_KEYS = ("reasoning_content", "reasoningContent", "reasoning")
QUWORK_API = "https://llm.quwork.cn/v1"
QUWORK_ACCOUNT_API = "https://llm.rrzu.com"
QUWORK_VERSION = "2.1.3"
QUWORK_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) QuWork/2.1.3 Chrome"

_channel_lock = threading.RLock()
_channels_path = None
_channels_cache = None
_model_cache = {}
_model_cache_ttl = 30
_pending_login = {}
_pending_lock = threading.RLock()


def configure(accounts_dir):
    global _channels_path, _channels_cache
    _channels_path = Path(accounts_dir) / "muxone-channels.json"
    _channels_cache = None


def _load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            return json.load(fh)
    except Exception:
        return default


def _save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    tmp.replace(path)


def load_channels():
    global _channels_cache
    if _channels_cache is not None:
        return _channels_cache
    if _channels_path is None:
        raise RuntimeError("muxone_providers.configure() was not called")
    data = _load_json(_channels_path, {})
    if not isinstance(data, dict):
        data = {}
    for pid in PROVIDER_META:
        cfg = data.get(pid)
        if not isinstance(cfg, dict):
            cfg = {}
        cfg.setdefault("enabled", True)
        cfg.setdefault("rotation", "priority")
        cfg.setdefault("accounts", [])
        if not isinstance(cfg["accounts"], list):
            cfg["accounts"] = []
        if PROVIDER_META[pid].get("local") and not any(isinstance(a, dict) and a.get("token") for a in cfg["accounts"]):
            cfg["accounts"] = [{"id": f"{pid}-local", "name": "本地 sidecar", "token": "local", "enabled": True}]
        for index, account in enumerate(cfg["accounts"]):
            if not isinstance(account, dict):
                cfg["accounts"][index] = {}
                account = cfg["accounts"][index]
            account.setdefault("id", f"{pid}-{int(time.time() * 1000)}-{index}")
            account.setdefault("name", account.get("id"))
            account.setdefault("enabled", True)
            account.setdefault("token", "")
            account.setdefault("requests", 0)
            account.setdefault("lastUsedAt", 0)
            account.setdefault("lastError", "")
            account.setdefault("coolingUntil", 0)
            account.setdefault("modelRateLimits", {})
            cfg["accounts"][index] = account
        data[pid] = cfg
    _channels_cache = data
    return data


def save_channels(data=None):
    global _channels_cache
    if data is not None:
        _channels_cache = data
    if _channels_path is None:
        raise RuntimeError("muxone_providers.configure() was not called")
    _save_json(_channels_path, _channels_cache or {})


def channel_cfg(provider):
    return load_channels()[provider]


def account_view(provider, account):
    now = int(time.time() * 1000)
    limits = account.get("modelRateLimits") or {}
    cooling = bool(account.get("coolingUntil", 0) > now or any(v > now for v in limits.values()))
    return {
        "id": account.get("id"),
        "provider": provider,
        "name": account.get("name") or account.get("id"),
        "enabled": bool(account.get("enabled", True)),
        "connected": bool(account.get("token") or account.get("access_key_id")),
        "requests": int(account.get("requests") or 0),
        "coolingDown": cooling,
        "coolingUntil": int(account.get("coolingUntil") or 0),
        "modelRateLimits": {k: v for k, v in limits.items() if v > now},
        "lastError": account.get("lastError") or "",
        "lastUsedAt": int(account.get("lastUsedAt") or 0),
    }


def account_summaries(provider):
    cfg = channel_cfg(provider)
    accounts = cfg.get("accounts") or []
    return [account_view(provider, a) for a in accounts]


def add_account(provider, token, name="", refresh_token="", extra=None):
    token = str(token or "").strip()
    if provider not in PROVIDER_META:
        raise ValueError("未知渠道")
    if not token:
        raise ValueError("access token 不能为空")
    data = load_channels()
    cfg = data[provider]
    for account in cfg["accounts"]:
        if account.get("token") == token:
            if name:
                account["name"] = name
            if refresh_token:
                account["refreshToken"] = refresh_token
            if isinstance(extra, dict):
                for key, value in extra.items():
                    if key not in ("token", "id", "requests"):
                        account[key] = value
            save_channels(data)
            return account_view(provider, account)
    account = {
        "id": f"{provider}-{int(time.time() * 1000)}",
        "name": name or f"{PROVIDER_META[provider]['name']} 账号",
        "token": token,
        "enabled": True,
        "requests": 0,
        "lastUsedAt": 0,
        "lastError": "",
        "coolingUntil": 0,
        "modelRateLimits": {},
    }
    if refresh_token:
        account["refreshToken"] = refresh_token
    if isinstance(extra, dict):
        for key, value in extra.items():
            if key not in ("token", "id", "requests"):
                account[key] = value
    cfg["accounts"].append(account)
    save_channels(data)
    return account_view(provider, account)


def remove_account(provider, account_id):
    data = load_channels()
    cfg = data[provider]
    before = len(cfg["accounts"])
    cfg["accounts"] = [a for a in cfg["accounts"] if a.get("id") != account_id]
    if len(cfg["accounts"]) == before:
        return False
    save_channels(data)
    return True


def toggle_account(provider, account_id):
    data = load_channels()
    for account in data[provider]["accounts"]:
        if account.get("id") == account_id:
            account["enabled"] = not bool(account.get("enabled", True))
            save_channels(data)
            return account_view(provider, account)
    return None


def set_channel_enabled(provider, enabled):
    data = load_channels()
    data[provider]["enabled"] = bool(enabled)
    save_channels(data)


def _mark_success(account):
    account["requests"] = int(account.get("requests") or 0) + 1
    account["lastUsedAt"] = int(time.time() * 1000)
    account["lastError"] = ""
    save_channels()


def _mark_failure(account, message, model="", kind="", retry_after_ms=0):
    now = int(time.time() * 1000)
    account["lastError"] = str(message or kind or "")[:200]
    if kind == "auth":
        account["coolingUntil"] = now + 6 * 3600 * 1000
    elif kind == "quota":
        limits = account.setdefault("modelRateLimits", {})
        limits[model or ""] = now + 60 * 60 * 1000
    elif kind == "rate":
        wait = retry_after_ms if retry_after_ms > 0 else 60 * 1000
        account["coolingUntil"] = now + max(15000, min(wait, 10 * 60 * 1000))
    save_channels()


def _account_usable(account, model):
    if not account.get("enabled", True) or not (account.get("token") or account.get("access_key_id") or account.get("authorization")):
        return False
    now = int(time.time() * 1000)
    if int(account.get("coolingUntil") or 0) > now:
        return False
    limits = account.get("modelRateLimits") or {}
    return int(limits.get(model) or 0) <= now


def select_account(provider, model, exclude=None):
    exclude = exclude or set()
    cfg = channel_cfg(provider)
    pool = [a for a in cfg.get("accounts", []) if a.get("id") not in exclude]
    candidates = [a for a in pool if _account_usable(a, model)]
    if not candidates:
        return None
    rotation = cfg.get("rotation") or "priority"
    if rotation == "fill-first" or rotation == "priority":
        return candidates[0]
    if rotation == "least-used":
        return sorted(candidates, key=lambda a: int(a.get("requests") or 0))[0]
    # The provider config doesn't keep a cursor; rotate by request count so a
    # multi-account pool spreads load without extra state.
    return min(candidates, key=lambda a: (int(a.get("requests") or 0), int(a.get("lastUsedAt") or 0)))


def _parse_sse(response):
    event = ""
    data = []
    buf = b""
    while True:
        chunk = response.read(4096)
        if not chunk:
            break
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            line = line.rstrip(b"\r").decode("utf-8", "replace")
            if line == "":
                if data:
                    yield event, "\n".join(data)
                event = ""
                data = []
            elif line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].lstrip())
    if data:
        yield event, "\n".join(data)


def _sse(obj):
    return ("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8")


def _json_req(url, method="GET", headers=None, data=None, timeout=30):
    body = None
    if data is not None:
        if isinstance(data, (dict, list)):
            body = json.dumps(data).encode("utf-8")
            headers = dict(headers or {})
            headers.setdefault("Content-Type", "application/json")
        elif isinstance(data, str):
            body = data.encode("utf-8")
        else:
            body = data
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    ctx = ssl.create_default_context()
    return urllib.request.urlopen(req, timeout=timeout, context=ctx)


def _safe_json(resp):
    try:
        return json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:
        return None


def _error_text(exc):
    try:
        raw = exc.read().decode("utf-8", "replace")
    except Exception:
        raw = ""
    if raw:
        return raw[:1000]
    return str(exc)


def _openai_error_obj(message, err_type="server_error"):
    return {"error": {"message": str(message), "type": err_type, "param": None, "code": None}}


# ---------------------------------------------------------------------------
# Loomy
# ---------------------------------------------------------------------------

def _loomy_models_from_payload(payload):
    rows = payload
    if isinstance(payload, dict):
        rows = payload.get("data")
        if isinstance(rows, dict):
            rows = rows.get("data") or rows.get("list")
    if not isinstance(rows, list):
        return []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        kind = row.get("type")
        if kind is not None and kind != "chat":
            continue
        mid = row.get("id")
        if not mid:
            continue
        raw_name = row.get("name") or mid
        limit = row.get("limit") if isinstance(row.get("limit"), dict) else {}
        context = row.get("context_window") or row.get("context_length") or limit.get("context")
        try:
            context = int(context) if context else None
        except Exception:
            context = None
        out.append({"id": str(mid), "name": str(raw_name), "contextWindow": context})
    return out


def _loomy_list_models(account):
    token = account.get("token") or ""
    if not token:
        return []
    req = urllib.request.Request(
        "https://loomyad.xunfei.cn/api/v1/models",
        headers={"Accept": "application/json", "token": token, "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(req, timeout=10, context=ssl.create_default_context()) as resp:
        payload = _safe_json(resp)
    return _loomy_models_from_payload(payload)


def _loomy_openai_response(account, payload, model=None):
    token = account.get("token") or ""
    stream = bool(payload.get("stream"))
    headers = {
        "Authorization": "Bearer " + token,
        "token": token,
        "Content-Type": "application/json;charset=utf-8",
        "Accept": "text/event-stream" if stream else "application/json",
        "User-Agent": USER_AGENT,
    }
    body = dict(payload)
    if model:
        body["model"] = model
    req = urllib.request.Request(
        "https://loomyad.xunfei.cn/api/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=600, context=ssl.create_default_context())


# ---------------------------------------------------------------------------
# MiniMax Code (Anthropic Messages wire)
# ---------------------------------------------------------------------------

def _data_url_to_image(value):
    if not isinstance(value, str):
        return None
    if value.startswith("data:") and ";base64," in value:
        head, data = value.split(",", 1)
        media = head[5:].split(";", 1)[0] or "image/png"
        return {"type": "image", "source": {"type": "base64", "media_type": media, "data": data}}
    if value.startswith("http://") or value.startswith("https://"):
        return {"type": "image", "source": {"type": "url", "url": value}}
    return None


def _content_to_anthropic(content):
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    if not isinstance(content, list):
        return []
    blocks = []
    for item in content:
        if isinstance(item, str):
            blocks.append({"type": "text", "text": item})
            continue
        if not isinstance(item, dict):
            continue
        kind = item.get("type")
        if kind == "text":
            blocks.append({"type": "text", "text": str(item.get("text") or "")})
        elif kind in ("image_url", "input_image"):
            image = item.get("image_url")
            url = image.get("url") if isinstance(image, dict) else image
            block = _data_url_to_image(url)
            if block:
                blocks.append(block)
        else:
            if "text" in item:
                blocks.append({"type": "text", "text": str(item.get("text") or "")})
    return blocks


def _openai_to_anthropic(payload, model):
    system_parts = []
    out = []
    for message in payload.get("messages") or []:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        if role == "system":
            content = message.get("content")
            if isinstance(content, str):
                system_parts.append(content)
            elif isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        system_parts.append(str(block.get("text") or ""))
            continue
        if role == "assistant":
            blocks = _content_to_anthropic(message.get("content"))
            for call in message.get("tool_calls") or []:
                if not isinstance(call, dict):
                    continue
                fn = call.get("function") or {}
                args = fn.get("arguments")
                if isinstance(args, str):
                    try:
                        args = json.loads(args or "{}")
                    except Exception:
                        args = {"raw": args}
                blocks.append({
                    "type": "tool_use",
                    "id": call.get("id") or "call_" + secrets.token_hex(4),
                    "name": fn.get("name") or "tool",
                    "input": args if isinstance(args, dict) else {},
                })
            if blocks:
                out.append({"role": "assistant", "content": blocks})
            continue
        if role == "tool":
            blocks = [{
                "type": "tool_result",
                "tool_use_id": message.get("tool_call_id") or "",
                "content": message.get("content") if isinstance(message.get("content"), str) else json.dumps(message.get("content"), ensure_ascii=False),
            }]
            if out and out[-1].get("role") == "user":
                out[-1]["content"].extend(blocks)
            else:
                out.append({"role": "user", "content": blocks})
            continue
        blocks = _content_to_anthropic(message.get("content"))
        if blocks:
            if out and out[-1].get("role") == "user":
                out[-1]["content"].extend(blocks)
            else:
                out.append({"role": "user", "content": blocks})
    if not out:
        out = [{"role": "user", "content": [{"type": "text", "text": ""}]}]
    body = {
        "model": model,
        "messages": out,
        "stream": True,
        "max_tokens": int(payload.get("max_tokens") or payload.get("max_completion_tokens") or 8192),
    }
    if system_parts:
        body["system"] = "\n\n".join(system_parts)
    if payload.get("temperature") is not None:
        body["temperature"] = payload.get("temperature")
    if payload.get("top_p") is not None:
        body["top_p"] = payload.get("top_p")
    if payload.get("stop") is not None:
        stop = payload.get("stop")
        body["stop_sequences"] = stop if isinstance(stop, list) else [stop]
    tools = payload.get("tools")
    if isinstance(tools, list) and tools:
        mapped = []
        for tool in tools:
            if not isinstance(tool, dict):
                continue
            fn = tool.get("function") if tool.get("type") == "function" else tool
            if not isinstance(fn, dict):
                continue
            mapped.append({
                "name": fn.get("name") or "tool",
                "description": fn.get("description") or "",
                "input_schema": fn.get("parameters") or {"type": "object", "properties": {}},
            })
        if mapped:
            body["tools"] = mapped
    if str(model).startswith("MiniMax-M3.1"):
        body["thinking"] = {"type": "adaptive"}
    if payload.get("reasoning_effort"):
        effort = payload.get("reasoning_effort")
        if effort not in ("none", "on"):
            body["output_config"] = {"effort": effort}
    return body


def _minimax_openai_response(account, payload, model):
    body = _openai_to_anthropic(payload, model)
    headers = {
        "Authorization": "Bearer " + (account.get("token") or ""),
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "anthropic-version": "2023-06-01",
        "User-Agent": USER_AGENT,
    }
    req = urllib.request.Request(
        "https://agent.minimax.cn/mavis/api/v1/llm/v1/messages",
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=600, context=ssl.create_default_context())


def _minimax_stream_lines(response):
    for event, data in _parse_sse(response):
        if not data:
            continue
        try:
            payload = json.loads(data)
        except Exception:
            continue
        yield event, payload


def _minimax_translate(response, model, want_usage=True):
    cid = "chatcmpl-" + secrets.token_hex(8)
    created = int(time.time())
    yielded_role = False
    tool_indexes = {}
    finish = "stop"
    usage = {}

    def chunk(delta, finish_reason=None, usage_obj=None):
        obj = {
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        if usage_obj is not None:
            obj["usage"] = usage_obj
        return _sse(obj)

    for event, payload in _minimax_stream_lines(response):
        if event == "message_start":
            msg = payload.get("message") or {}
            u = msg.get("usage") or {}
            if isinstance(u, dict):
                if u.get("input_tokens") is not None:
                    usage["prompt_tokens"] = int(u.get("input_tokens") or 0)
                if u.get("output_tokens") is not None:
                    usage["completion_tokens"] = int(u.get("output_tokens") or 0)
            if not yielded_role:
                yielded_role = True
                yield chunk({"role": "assistant"})
        elif event == "content_block_start":
            block = payload.get("content_block") or {}
            idx = int(payload.get("index") or 0)
            if block.get("type") == "tool_use":
                tool_indexes[idx] = block.get("id") or ("call_" + secrets.token_hex(4))
                yield chunk({"tool_calls": [{
                    "index": idx,
                    "id": tool_indexes[idx],
                    "type": "function",
                    "function": {"name": block.get("name") or "tool", "arguments": ""},
                }]})
        elif event == "content_block_delta":
            delta = payload.get("delta") or {}
            kind = delta.get("type")
            if kind == "text_delta":
                yield chunk({"content": delta.get("text") or ""})
            elif kind == "thinking_delta":
                yield chunk({"reasoning_content": delta.get("thinking") or ""})
            elif kind == "input_json_delta":
                idx = int(payload.get("index") or 0)
                piece = delta.get("partial_json") or ""
                if piece:
                    yield chunk({"tool_calls": [{"index": idx, "function": {"arguments": piece}}]})
        elif event == "message_delta":
            delta = payload.get("delta") or {}
            if delta.get("stop_reason"):
                finish = "tool_calls" if tool_indexes else ("length" if delta.get("stop_reason") == "max_tokens" else "stop")
            u = payload.get("usage") or {}
            if isinstance(u, dict) and u.get("output_tokens") is not None:
                usage["completion_tokens"] = int(u.get("output_tokens") or 0)
        elif event == "message_stop":
            break
        elif event == "error":
            err = payload.get("error") if isinstance(payload.get("error"), dict) else payload
            yield chunk({"content": ""})
            yield _sse(_openai_error_obj(err.get("message") if isinstance(err, dict) else str(err)))
            yield b"data: [DONE]\n\n"
            return
    if tool_indexes:
        finish = "tool_calls"
    if usage:
        usage.setdefault("total_tokens", int(usage.get("prompt_tokens", 0)) + int(usage.get("completion_tokens", 0)))
    yield chunk({}, finish, usage if want_usage and usage else None)
    yield b"data: [DONE]\n\n"


def _minimax_collect(response, model):
    text = []
    reasoning = []
    tool_calls = {}
    usage = {}
    finish = "stop"
    for event, payload in _minimax_stream_lines(response):
        if event == "message_start":
            u = ((payload.get("message") or {}).get("usage") or {})
            if isinstance(u, dict) and u.get("input_tokens") is not None:
                usage["prompt_tokens"] = int(u.get("input_tokens") or 0)
        elif event == "content_block_start":
            block = payload.get("content_block") or {}
            idx = int(payload.get("index") or 0)
            if block.get("type") == "tool_use":
                tool_calls[idx] = {
                    "id": block.get("id") or ("call_" + secrets.token_hex(4)),
                    "type": "function",
                    "function": {"name": block.get("name") or "tool", "arguments": ""},
                }
        elif event == "content_block_delta":
            delta = payload.get("delta") or {}
            kind = delta.get("type")
            if kind == "text_delta":
                text.append(delta.get("text") or "")
            elif kind == "thinking_delta":
                reasoning.append(delta.get("thinking") or "")
            elif kind == "input_json_delta":
                idx = int(payload.get("index") or 0)
                if idx in tool_calls:
                    tool_calls[idx]["function"]["arguments"] += delta.get("partial_json") or ""
                elif idx not in tool_calls:
                    tool_calls[idx] = {"id": "call_" + secrets.token_hex(4), "type": "function", "function": {"name": "tool", "arguments": ""}}
        elif event == "message_delta":
            delta = payload.get("delta") or {}
            if delta.get("stop_reason") == "max_tokens":
                finish = "length"
            elif delta.get("stop_reason") == "tool_use":
                finish = "tool_calls"
            u = payload.get("usage") or {}
            if isinstance(u, dict) and u.get("output_tokens") is not None:
                usage["completion_tokens"] = int(u.get("output_tokens") or 0)
        elif event == "message_stop":
            break
    if tool_calls:
        finish = "tool_calls"
    if usage:
        usage.setdefault("total_tokens", int(usage.get("prompt_tokens", 0)) + int(usage.get("completion_tokens", 0)))
    msg = {"role": "assistant", "content": "".join(text)}
    if reasoning:
        msg["reasoning_content"] = "".join(reasoning)
    if tool_calls:
        msg["tool_calls"] = [tool_calls[k] for k in sorted(tool_calls)]
    return {
        "id": "chatcmpl-" + secrets.token_hex(8),
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
        "usage": usage,
    }


def _minimax_refresh(account):
    token = account.get("refreshToken")
    if not token:
        return False
    body = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": token,
        "client_id": "mcode-public",
        "scope": "agent.default",
        "audience": "agent-backend",
    }).encode()
    req = urllib.request.Request(
        "https://account.minimax.cn/oauth2/token",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as resp:
            data = _safe_json(resp) or {}
    except Exception:
        return False
    access = data.get("access_token")
    if not access:
        return False
    account["token"] = access
    if data.get("refresh_token"):
        account["refreshToken"] = data["refresh_token"]
    if data.get("expires_in"):
        account["expiresAt"] = int(time.time() * 1000) + int(data["expires_in"]) * 1000
    save_channels()
    return True


# ---------------------------------------------------------------------------
# TRAE ("tera")
# ---------------------------------------------------------------------------

def _to_solo_body(body, function_name=None):
    out = dict(body)
    out["stream"] = True
    out["function"] = function_name or "solo_work_lite"
    model = body.get("model")
    if isinstance(model, str):
        clean = model[:-5] if model.endswith("__dev") else model
        out["model"] = clean
        out["config_name"] = clean
    if isinstance(out.get("tools"), list):
        tools = []
        for tool in out["tools"]:
            if not isinstance(tool, dict) or tool.get("type") != "function":
                tools.append(tool)
                continue
            fn = tool.get("function") or {}
            params = fn.get("parameters")
            next_fn = dict(fn)
            next_fn["parameters"] = params if isinstance(params, str) else json.dumps(params or {})
            next_tool = dict(tool)
            next_tool["function"] = next_fn
            tools.append(next_tool)
        out["tools"] = tools
    if isinstance(out.get("messages"), list):
        msgs = []
        for message in out["messages"]:
            if not isinstance(message, dict):
                continue
            nxt = dict(message)
            content = nxt.get("content")
            if isinstance(content, str):
                nxt["content"] = [{"type": "text", "text": content}]
            elif isinstance(content, list):
                blocks = []
                for part in content:
                    if isinstance(part, str):
                        blocks.append({"type": "text", "text": part})
                    elif isinstance(part, dict) and isinstance(part.get("type"), str):
                        blocks.append(part)
                    elif isinstance(part, dict):
                        blocks.append({"type": "text", "text": json.dumps(part, ensure_ascii=False)})
                nxt["content"] = blocks
            elif isinstance(content, dict):
                nxt["content"] = [content] if isinstance(content.get("type"), str) else [{"type": "text", "text": json.dumps(content, ensure_ascii=False)}]
            if nxt.get("role") == "assistant":
                tcs = nxt.get("tool_calls")
                if isinstance(tcs, list) and tcs:
                    calls = []
                    for call in tcs:
                        fn = call.get("function") if isinstance(call, dict) else {}
                        fn = fn if isinstance(fn, dict) else {}
                        if fn.get("name"):
                            calls.append({"name": fn.get("name"), "arguments": fn.get("arguments")})
                    if calls:
                        nxt["function_call"] = calls
                    nxt.pop("tool_calls", None)
            msgs.append(nxt)
        out["messages"] = msgs
    return out


def _trae_seeded_digits(length, seed, salt):
    prefix = (salt + ":" + seed).encode("utf-8")
    digits = []
    counter = 0
    while len(digits) < length:
        digest = hashlib.sha256(prefix + counter.to_bytes(4, "big")).digest()
        for byte in digest:
            digits.append(str(byte % 10))
            if len(digits) >= length:
                break
        counter += 1
    return "".join(digits)


def _trae_identity(account):
    uid = str(account.get("uid") or "").strip()
    if uid:
        return uid
    return str(account.get("name") or account.get("id") or account.get("token") or "trae")


def _trae_headers(account, stream=False, referer=None):
    token = account.get("token") or ""
    uid = _trae_identity(account)
    machine_id = str(account.get("machineId") or account.get("machine_id") or "").strip().lower()
    if not (len(machine_id) == 64 and all(ch in "0123456789abcdef" for ch in machine_id)):
        machine_id = hashlib.sha256(("trae-chat-machine:" + uid).encode("utf-8")).hexdigest()
    device_id = str(account.get("deviceId") or account.get("device_id") or "").strip()
    if not (len(device_id) == 15 and device_id.isdigit()):
        device_id = _trae_seeded_digits(15, uid, "devid")
    try:
        import trae_fingerprint as _fp
        device_brand = _fp.trae_device_brand() or "Default string"
        os_version = _fp.trae_os_version() or "Windows 11"
    except Exception:
        device_brand, os_version = "Default string", "Windows 11"
    return {
        "Content-Type": "application/json",
        "Accept": "text/event-stream" if stream else "application/json",
        "User-Agent": TRAE_USER_AGENT,
        "Authorization": "Cloud-IDE-JWT " + token,
        "X-Ide-Token": token,
        "X-Preferenced-Language": "zh-cn",
        "X-Trae-Client-Type": "ide",
        "X-Trae-Plugin-Context": TRAE_PLUGIN_CONTEXT,
        "X-Trae-User-Timezone": "Asia/Shanghai",
        "X-App-Id": TRAE_APP_ID,
        "X-App-Version": TRAE_IDE_VERSION,
        "App-Version": TRAE_IDE_VERSION,
        "app-version": TRAE_IDE_VERSION,
        "x-app-version": TRAE_IDE_VERSION,
        "X-App-Version-Code": TRAE_IDE_VERSION_CODE,
        "X-Ide-Version": TRAE_IDE_VERSION,
        "X-Ide-Version-Code": TRAE_IDE_VERSION_CODE,
        "X-Ide-Version-Type": "stable",
        "Package-Type": TRAE_PACKAGE_TYPE,
        "X-Bridge-Transport": "aha",
        "X-Harness": "1",
        "X-Agent-Host-Type": "0",
        "X-Lgw-Req-Sdk-Type": "3",
        "X-Lscbd-Aid": TRAE_LSCBD_AID,
        "X-Lscbd-Platform": TRAE_LSCBD_PLATFORM,
        "X-Device-Cpu": "Intel",
        "X-Device-Type": "windows",
        "X-OS-Version": os_version,
        "X-Device-Brand": device_brand,
        "X-Machine-Id": machine_id,
        "X-Device-Id": device_id,
        "Request-Traffic-Type": "prod",
        "X-Plugin-Channel": "icube-ai",
        "X-User-Region": "CN",
        "X-Request-ID": "req_" + str(uuid.uuid4()),
        "Referer": referer or TRAE_CHAT_REFERER,
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "cross-site",
    }


def _trae_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("1", "true", "yes", "on"):
            return True
        if text in ("0", "false", "no", "off", ""):
            return False
    return None


def _trae_number(value):
    try:
        number = float(value)
    except Exception:
        return None
    return number


def _trae_json_object(value):
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value:
        try:
            parsed = json.loads(value)
        except Exception:
            return None
        return parsed if isinstance(parsed, dict) else None
    return None


def _trae_credit_info(entry):
    raw = entry.get("display_contact_config")
    if raw is None:
        raw = entry.get("DisplayContactConfig")
    config = _trae_json_object(raw)
    if not isinstance(config, dict):
        return None, None
    rate_record = config.get("consumption_rate")
    if rate_record is None:
        rate_record = config.get("ConsumptionRate")
    if not isinstance(rate_record, dict) or _trae_bool(rate_record.get("enable") if "enable" in rate_record else rate_record.get("Enable")) is False:
        return None, None
    data = rate_record.get("data")
    if data is None:
        data = rate_record.get("Data")
    if not isinstance(data, dict):
        return None, None
    rate = _trae_number(data.get("rate") if "rate" in data else data.get("Rate"))
    if rate is None or rate < 0:
        return None, None
    original = None
    discount = config.get("activity_discount")
    if discount is None:
        discount = config.get("ActivityDiscount")
    if isinstance(discount, dict) and _trae_bool(discount.get("enable") if "enable" in discount else discount.get("Enable")) is not False:
        discount_data = discount.get("data")
        if discount_data is None:
            discount_data = discount.get("Data")
        if isinstance(discount_data, dict):
            current = discount_data.get("current")
            if current is None:
                current = discount_data.get("Current")
            if isinstance(current, dict):
                kind = str(current.get("discount_type") or current.get("discountType") or "").strip().lower()
                if kind and kind != "none":
                    before = _trae_number(current.get("before_consumption_rate") if "before_consumption_rate" in current else current.get("beforeConsumptionRate"))
                    after = current.get("consumption_rate") if "consumption_rate" in current else current.get("consumptionRate")
                    after = _trae_number(after)
                    if after is None:
                        after = rate
                    if before is not None and before > 0 and before > after:
                        ends = None
                        for value in discount_data.values():
                            if isinstance(value, dict):
                                end = value.get("end_at") if "end_at" in value else value.get("endAt")
                                end = _trae_number(end)
                                if end is not None and end > 0:
                                    ends = end
                                    break
                        if ends is None or ends > time.time():
                            original = before
    return rate, original


def _trae_model_display_name(entry, name):
    rate, original = _trae_credit_info(entry)
    if rate is None:
        return name
    current = "免费" if rate == 0 else "x%s" % ("%g" % rate)
    if original is not None and original > rate:
        return "%s · x%s→%s" % (name, "%g" % original, current)
    return "%s · %s" % (name, current)


def _trae_model_catalog(account):
    token = account.get("token") or ""
    if not token:
        return []
    body = {
        "functions": TRAE_CHANNELS,
        "agent_type": "",
        "current_config_info": {"config_name": "", "is_custom_model": False},
        "mode_type": 0,
        "access_type": 1,
        "ab_force_vids": "",
        "ab_autotest_advanced_mode": 0,
    }
    url = TRAE_API + "/api/ide/v1/batch_get_detail_param"
    payload = {}
    for attempt in range(2):
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=_trae_headers(account, stream=False, referer=url),
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
                payload = _safe_json(resp) or {}
            break
        except urllib.error.HTTPError as exc:
            if exc.code == 401 and attempt == 0 and _trae_refresh(account):
                continue
            return []
        except Exception:
            return []
    groups = payload.get("function_configs") if isinstance(payload, dict) else None
    if not isinstance(groups, list) and isinstance(payload, dict):
        data = payload.get("data")
        groups = data.get("function_configs") if isinstance(data, dict) else None
    if not isinstance(groups, list):
        return []
    out = {}
    for group in groups:
        if not isinstance(group, dict):
            continue
        fn = group.get("function") or group.get("Function") or ""
        rows = group.get("config_info_list") or group.get("ConfigInfoList") or []
        for row in rows:
            if not isinstance(row, dict):
                continue
            mid = row.get("config_name") or row.get("ConfigName")
            if not mid:
                continue
            if row.get("usage") is not None and row.get("usage") != "chat_completion":
                continue
            if row.get("config_switch") is False or row.get("is_invisible_to_user") is True:
                continue
            display = row.get("display_config") if isinstance(row.get("display_config"), dict) else {}
            base_name = str(display.get("display_name") or mid)
            rate, original = _trae_credit_info(row)
            context = row.get("context_window")
            try:
                context = int(context) if context else None
            except Exception:
                context = None
            item = {
                "id": str(mid),
                "name": _trae_model_display_name(row, base_name),
                "contextWindow": min(context, 200000) if context else None,
                "function": fn or "solo_work_lite",
            }
            if rate is not None:
                item["creditsRate"] = rate
            if original is not None:
                item["originalCreditsRate"] = original
            existing = out.get(str(mid))
            if existing is None or (not existing.get("function") and fn):
                out[str(mid)] = item
    return list(out.values())


MINIMAX_SIGN_SECRET = "I*7Cf%WZ#S&%1RlZJ&C2"
MINIMAX_WEB_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"
MINIMAX_CHECKIN_QUERY = [
    ("device_platform", "web"), ("is_desktop", "1"), ("desktop_version", "0.6.12"),
    ("client", "web"), ("os_name", "macOS"), ("browser_name", "Chrome"),
    ("device_memory", "16"), ("cpu_core_num", "4"), ("browser_language", "zh-CN"),
    ("browser_platform", "MacIntel"), ("screen_width", "1680"), ("screen_height", "1050"),
]


def _minimax_signed_json(account, path, method, body=None, user_id="0"):
    token = account.get("token") or ""
    now_ms = int(time.time() * 1000)
    timestamp = now_ms // 1000
    params = [
        ("device_platform", "mcode"), ("biz_id", "3"), ("app_id", "3001"),
        ("version_code", "22201"), ("unix", str(now_ms)),
        ("timezone_offset", str(-time.timezone)), ("sys_language", "zh"), ("lang", "zh"),
        ("device_id", "0"), ("os_name", "win32"), ("browser_name", "mcode"),
        ("user_id", user_id or "0"), ("client", "mcode"),
    ]
    params.extend(MINIMAX_CHECKIN_QUERY)
    identity = "user:" + user_id if user_id and user_id != "0" else "token:" + token
    digest = hashlib.sha256(("minimax-checkin:minimax:" + identity).encode("utf-8")).digest()
    mut = bytearray(digest)
    mut[6] = (mut[6] & 15) | 128
    mut[8] = (mut[8] & 63) | 128
    hex16 = bytes(mut[:16]).hex()
    uuid_value = "-".join([hex16[:8], hex16[8:12], hex16[12:16], hex16[16:20], hex16[20:]])
    device_id = str(10000000 + int.from_bytes(mut[16:20], "big") % 90000000)
    params.extend([("uuid", uuid_value), ("device_id", device_id), ("timezone_id", "Asia/Shanghai")])
    query = urllib.parse.urlencode(params)
    path_q = path + "?" + query
    encoded = urllib.parse.quote(path_q, safe="~()*!.'-")
    body_text = body if body is not None else ""
    body_for_digest = body if body is not None else "{}"
    md5_ms = hashlib.md5(str(now_ms).encode("utf-8")).hexdigest()
    yy = hashlib.md5((encoded + "_" + body_for_digest + md5_ms + "ooui").encode("utf-8")).hexdigest()
    signature = hashlib.md5((str(timestamp) + MINIMAX_SIGN_SECRET + body_text).encode("utf-8")).hexdigest()
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": MINIMAX_WEB_UA,
        "Authorization": "Bearer " + token,
        "yy": yy,
        "x-timestamp": str(timestamp),
        "x-signature": signature,
    }
    req = urllib.request.Request(
        "https://agent.minimax.cn" + path_q,
        data=body_text.encode("utf-8") if method == "POST" else None,
        headers=headers,
        method=method,
    )
    with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
        return _safe_json(resp) or {}


def _minimax_checkin_account(account):
    payload = _minimax_signed_json(account, "/minimax-cloud/api/v1/signin/status", "GET")
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    days = data.get("days") if isinstance(data.get("days"), list) else []
    today = next((row for row in days if isinstance(row, dict) and row.get("is_today") is True), {})
    if today.get("status") == 3:
        return {"kind": "already", "message": "今日已签到"}
    if today.get("status") != 2:
        return {"kind": "failed", "message": "今日暂不可签到"}
    result = _minimax_signed_json(account, "/minimax-cloud/api/v1/signin/claim", "POST", "{}")
    result_data = result.get("data") if isinstance(result.get("data"), dict) else {}
    claim_result = result_data.get("claim_result")
    if claim_result == 2:
        return {"kind": "already", "message": "今日已签到"}
    if claim_result != 1:
        return {"kind": "failed", "message": "签到响应缺少结果"}
    return {"kind": "claimed", "credit": result_data.get("points") or today.get("points") or 0, "message": "签到成功"}


def _trae_checkin_account(account):
    headers = _trae_headers(account, stream=False, referer="https://www.trae.cn/")
    headers["Accept"] = "application/json"
    headers["User-Agent"] = "VSCode 1.107.1 (Trae CN)"
    body = json.dumps({"req_source": 1}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.trae.cn/trae/api/v2/ug/checkin_credits/status",
        data=body,
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
        status = _safe_json(resp) or {}
    if status.get("checked_in") is True:
        return {"kind": "already", "message": "今日已签到"}
    if status.get("enable") is not True:
        return {"kind": "failed", "message": "当前套餐不支持签到"}
    req = urllib.request.Request(
        "https://api.trae.cn/trae/api/v2/ug/checkin_credits/claim",
        data=body,
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
        claimed = _safe_json(resp) or {}
    if int(claimed.get("code") or 0) != 0:
        return {"kind": "failed", "message": str(claimed.get("message") or "签到失败")}
    credit = claimed.get("credits") or claimed.get("extra_credits") or status.get("credits") or 0
    return {"kind": "claimed", "credit": credit, "message": "签到成功"}


def _loomy_beijing_day():
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + 8 * 3600))


def _loomy_checkin_account(account):
    token = str(account.get("token") or "").strip()
    if not token:
        return {"kind": "failed", "message": "Loomy 账号缺少令牌"}
    today = _loomy_beijing_day()
    headers = {
        "Authorization": "Bearer " + token,
        "token": token,
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
    }
    req = urllib.request.Request(
        "https://loomy.xunfei.cn/api/workspace/auth/points-summary",
        headers=headers,
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
        summary = _safe_json(resp) or {}
    data = summary.get("data") if isinstance(summary.get("data"), dict) else {}
    check = data.get("dailyCheckIn") if isinstance(data.get("dailyCheckIn"), dict) else {}
    status = check.get("status")
    if status == "claimed" and str(check.get("businessDate") or "") == today:
        return {"kind": "already", "credit": check.get("amount") or 0, "message": "今日已领取"}
    if status == "inactive":
        return {"kind": "failed", "message": "当前账号不参与 Loomy 每日积分活动"}
    if status != "available":
        return {"kind": "failed", "message": "Loomy 当前暂不可领取：" + str(status or "未知状态")}
    req = urllib.request.Request(
        "https://loomy.xunfei.cn/api/workspace/points/daily-check-in",
        data=json.dumps({"businessDate": today}).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
            result = _safe_json(resp) or {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            payload = json.loads(raw)
        except Exception:
            payload = {}
        if exc.code == 409 or str(payload.get("code") or "") == "FREE_REWARD_VERIFICATION_REQUIRED":
            return {"kind": "failed", "message": "Loomy 要求人机安全验证，请在 Loomy 客户端或网页完成今日签到"}
        return {"kind": "failed", "message": str(payload.get("error") or payload.get("message") or raw[:200] or ("HTTP %s" % exc.code))}
    result_data = result.get("data") if isinstance(result.get("data"), dict) else {}
    claimed = result_data.get("dailyCheckIn") if isinstance(result_data.get("dailyCheckIn"), dict) else {}
    if result.get("success") and claimed.get("status") == "claimed":
        return {"kind": "claimed", "credit": claimed.get("amount") or check.get("amount") or 0, "message": "领取成功"}
    return {"kind": "failed", "message": str(result.get("error") or result.get("message") or "Loomy 签到失败")}


def claim_checkin(provider):
    if provider not in ("minimax", "trae", "loomy"):
        return {"ok": False, "error": "当前渠道暂不支持一键领取"}
    accounts = [a for a in channel_cfg(provider).get("accounts", []) if isinstance(a, dict) and a.get("enabled", True) and a.get("token")]
    if not accounts:
        return {"ok": False, "error": "当前渠道没有可用账号"}
    results = []
    for account in accounts:
        try:
            if provider == "minimax":
                row = _minimax_checkin_account(account)
            elif provider == "trae":
                row = _trae_checkin_account(account)
            else:
                row = _loomy_checkin_account(account)
        except Exception as exc:
            row = {"kind": "failed", "message": str(exc)}
        results.append({"id": account.get("id"), "name": account.get("name") or account.get("id"), **row})
    return {
        "ok": True,
        "provider": provider,
        "claimed": sum(1 for r in results if r.get("kind") == "claimed"),
        "already": sum(1 for r in results if r.get("kind") == "already"),
        "failed": sum(1 for r in results if r.get("kind") == "failed"),
        "results": results,
    }


def _trae_refresh(account):
    refresh_token = account.get("refreshToken")
    if not refresh_token:
        return False
    body = json.dumps({
        "ClientID": TRAE_CLIENT_ID,
        "RefreshToken": refresh_token,
        "ClientSecret": "-",
        "UserID": "",
    }).encode("utf-8")
    req = urllib.request.Request(
        TRAE_OAUTH + TRAE_OAUTH_EXCHANGE,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": TRAE_USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as resp:
            payload = _safe_json(resp) or {}
    except Exception:
        return False
    result = payload.get("Result") or payload.get("result") or payload
    if not isinstance(result, dict):
        return False
    token = result.get("Token") or result.get("token") or result.get("accessToken")
    if not token:
        return False
    account["token"] = token
    if result.get("RefreshToken") or result.get("refreshToken"):
        account["refreshToken"] = result.get("RefreshToken") or result.get("refreshToken")
    save_channels()
    return True


TRAE_REMOTE_BASE = TRAE_API + "/api/remote/v1"
TRAE_REMOTE_AGENT = "cloud_assistant"
TRAE_REMOTE_SESSION_TYPE = "assistant_chat"


def _trae_remote_headers(account, stream=False):
    base = _trae_headers(account, stream=stream)
    return {
        "Accept": "text/event-stream" if stream else "application/json",
        "Content-Type": "application/json",
        "Authorization": base["Authorization"],
        "sec-ch-ua-platform": '"Windows"',
        "x-device-id": base["X-Device-Id"],
        "sec-ch-ua": '"Not_A Brand";v="99", "Chromium";v="142"',
        "sec-ch-ua-mobile": "?0",
        "app-version": TRAE_IDE_VERSION,
        "x-device-type": "windows",
        "x-device-brand": base["X-Device-Brand"],
        "X-Trae-User-Timezone": "Asia/Shanghai",
        "x-os-version": base["X-OS-Version"],
        "Referer": "",
        "X-Trae-Client-Type": "ide",
        "X-Preferenced-Language": "zh-cn",
        "X-Trae-Plugin-Context": TRAE_PLUGIN_CONTEXT,
        "x-app-version": TRAE_IDE_VERSION,
        "User-Agent": TRAE_USER_AGENT,
        "X-User-Region": "CN",
    }


def _trae_remote_common_params(account):
    base = _trae_headers(account, stream=False)
    uid = str(account.get("uid") or _trae_identity(account)).strip()
    return {
        "icube_uid": uid,
        "user_id": uid,
        "biz_user_id": uid,
        "user_is_login": True,
        "user_unique_id": base["X-Device-Id"],
        "device_id": base["X-Device-Id"],
        "is_special_uuid": False,
        "machine_id": base["X-Machine-Id"],
        "arch": "x64",
        "system": "win32",
        "scope": "marscode",
        "organization": "",
        "build_version": "2.3.127174",
        "vscode_version": "1.107.1",
        "tenant": "marscode",
        "region": "CN",
        "aiRegion": "CN",
        "quality": "stable",
        "build_time": "2026-12-28T17:42:34.956Z",
        "window_id": 1,
        "window_type": "Agent",
        "app_version": TRAE_IDE_VERSION,
        "os_name": "windows",
        "platform": "electron",
        "cpu": "Intel",
        "language": "zh-cn",
        "app_language": "zh-cn",
        "chat_mode": 1,
        "identity": "0",
        "identity_str": "Free",
        "channel_name": "common",
        "privacy_mode": "off",
        "workspace_status": "multi_root",
        "workspace_root_count": 1,
        "product_code": "TRAE",
        "ai_chat_version": "v2",
        "ai_chat_version_source": "dynamic_config",
        "agent_runtime_implementation": "harness",
        "solo_lite_app_slim_enabled": "1",
        "app_is_solo_mode": "1",
        "solo_chat_mode": "code",
        "message_source": "manual",
    }


def _trae_remote_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return None
    parts = []
    for item in content:
        if isinstance(item, str):
            parts.append(item)
            continue
        if not isinstance(item, dict):
            return None
        if item.get("type") not in ("text", "input_text"):
            return None
        text = item.get("text")
        if not isinstance(text, str):
            return None
        parts.append(text)
    return "".join(parts)


def _trae_remote_applicable(payload):
    messages = payload.get("messages")
    if not isinstance(messages, list) or not messages:
        return False
    if payload.get("tools") or payload.get("functions") or payload.get("tool_choice") not in (None, "none", "auto"):
        return False
    has_text = False
    for message in messages:
        if not isinstance(message, dict):
            return False
        role = str(message.get("role") or "").strip().lower()
        if role not in ("system", "developer", "user", "assistant"):
            return False
        if message.get("tool_calls") or message.get("function_call"):
            return False
        text = _trae_remote_text(message.get("content"))
        if text is None:
            return False
        if text.strip():
            has_text = True
    return has_text


def _trae_remote_transcript(payload):
    parts = []
    for message in payload.get("messages") or []:
        if not isinstance(message, dict):
            continue
        role = str(message.get("role") or "").strip().lower()
        text = _trae_remote_text(message.get("content"))
        if text is None or not text.strip():
            continue
        if role in ("system", "developer"):
            parts.append("[System]\n" + text)
        elif role == "assistant":
            parts.append("[Assistant]\n" + text)
        else:
            parts.append(text)
    return "\n\n".join(parts)


def _trae_remote_create_session(account, payload, model):
    query = json.dumps(
        [{"type": "text", "data": {"content": _trae_remote_transcript(payload)}}],
        ensure_ascii=False,
    )
    model_name = str(model or payload.get("model") or "").strip()
    body = {
        "mode": "code",
        "environment_id": "default",
        "initial_message": {
            "chat_session_id": "",
            "content": [],
            "query": query,
            "model_name": model_name,
            "agent_type": TRAE_REMOTE_AGENT,
            "agent_id": TRAE_REMOTE_AGENT,
            "model_selection_strategy": "manual",
            "custom_model": {"config_name": model_name, "is_custom_model": False},
            "common_params": json.dumps(_trae_remote_common_params(account), ensure_ascii=False),
            "session_type": TRAE_REMOTE_SESSION_TYPE,
        },
        "env": "remote",
        "auto_create_project": False,
        "origin": "web",
        "session_type": TRAE_REMOTE_SESSION_TYPE,
    }
    req = urllib.request.Request(
        TRAE_REMOTE_BASE + "/chat_sessions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=_trae_remote_headers(account, stream=False),
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45, context=ssl.create_default_context()) as resp:
        raw = resp.read().decode("utf-8", "replace")
    try:
        obj = json.loads(raw)
    except Exception as exc:
        raise ProviderError(502, raw[:1000] or "TRAE session response was not JSON", "server") from exc
    if str(obj.get("code")) not in ("0", "None") and obj.get("code") not in (0, "0"):
        raise ProviderError(502, str(obj.get("message") or raw[:1000] or "TRAE session rejected"), "server")
    data = obj.get("data") if isinstance(obj, dict) else None
    if not isinstance(data, dict):
        raise ProviderError(502, raw[:1000] or "TRAE session response was empty", "server")
    session_id = str(data.get("chat_session_id") or "").strip()
    message_id = str(data.get("message_id") or "").strip()
    if not session_id or not message_id:
        raise ProviderError(502, raw[:1000] or "TRAE session response was missing ids", "server")
    return session_id, message_id


def _trae_remote_open(account, payload, model):
    session_id, message_id = _trae_remote_create_session(account, payload, model)
    url = (
        TRAE_REMOTE_BASE
        + "/chat_sessions/"
        + urllib.parse.quote(session_id, safe="")
        + "/events?reply_to_message_id="
        + urllib.parse.quote(message_id, safe="")
    )
    req = urllib.request.Request(url, headers=_trae_remote_headers(account, stream=True), method="GET")
    return urllib.request.urlopen(req, timeout=600, context=ssl.create_default_context())


def _trae_remote_plan_state():
    return {"thoughts": {}, "answers": {}, "thought_order": [], "answer_order": []}


def _trae_remote_delta(state, kind, item_id, text):
    if not item_id or not text:
        return ""
    bucket = state[kind]
    order = state[kind.replace("thoughts", "thought_order").replace("answers", "answer_order")]
    if item_id not in bucket:
        order.append(item_id)
        bucket[item_id] = ""
    previous = bucket.get(item_id) or ""
    if len(text) <= len(previous):
        return ""
    bucket[item_id] = text
    return text[len(previous):]


def _trae_remote_plan_answer(obj):
    if not isinstance(obj, dict):
        return None, None
    item_id = str(obj.get("id") or "")
    tool = obj.get("tool_call_info") if isinstance(obj.get("tool_call_info"), dict) else {}
    params = tool.get("params") if isinstance(tool.get("params"), dict) else {}
    message = params.get("message")
    if tool.get("name") == "ReplyUser" and isinstance(message, str):
        return item_id, message
    return item_id, None


def _trae_remote_stream_response(resp, model):
    cid = "chatcmpl-" + secrets.token_hex(8)
    created = int(time.time())
    state = _trae_remote_plan_state()
    seen_role = False
    finish = "stop"
    last_usage = {}

    def chunk(delta, finish_reason=None, usage=None):
        obj = {
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        if usage is not None:
            obj["usage"] = usage
        return _sse(obj)

    def emit(delta):
        nonlocal seen_role
        if not delta:
            return None
        if not seen_role:
            seen_role = True
            first = dict(delta)
            first["role"] = "assistant"
            return chunk(first)
        return chunk(delta)

    for event, data in _parse_sse(resp):
        if not data:
            continue
        try:
            obj = json.loads(data)
        except Exception:
            obj = None
        if event == "error":
            message = ""
            if isinstance(obj, dict):
                message = str(obj.get("message") or obj.get("msg") or "")
            yield _sse(_openai_error_obj(message or "TRAE remote session error"))
            yield b"data: [DONE]\n\n"
            return
        if event == "done":
            if isinstance(obj, dict) and obj.get("status") and obj.get("status") != "completed":
                finish = "stop"
            break
        if event == "token_usage":
            raw = obj if isinstance(obj, dict) else {}
            mapped = _openai_usage(raw)
            if mapped:
                last_usage = mapped
            continue
        if event == "plan_item" and isinstance(obj, dict):
            item_id = str(obj.get("id") or "")
            thought = obj.get("thought")
            if isinstance(thought, str):
                delta = _trae_remote_delta(state, "thoughts", item_id, thought)
                if delta:
                    out = emit({"reasoning_content": delta})
                    if out:
                        yield out
            _, answer = _trae_remote_plan_answer(obj)
            if isinstance(answer, str):
                delta = _trae_remote_delta(state, "answers", item_id, answer)
                if delta:
                    out = emit({"content": delta})
                    if out:
                        yield out
    if not state["answers"]:
        reasoning = "".join(state["thoughts"].get(item, "") for item in state["thought_order"])
        if reasoning:
            out = emit({"content": reasoning})
            if out:
                yield out
    if not seen_role:
        out = chunk({"role": "assistant", "content": ""})
        yield out
    if last_usage:
        yield chunk({}, None, last_usage)
    yield chunk({}, finish)
    yield b"data: [DONE]\n\n"


def _trae_remote_collect_response(resp, model):
    state = _trae_remote_plan_state()
    usage = {}
    for event, data in _parse_sse(resp):
        if not data:
            continue
        try:
            obj = json.loads(data)
        except Exception:
            continue
        if event == "error":
            message = obj.get("message") if isinstance(obj, dict) else ""
            raise ProviderError(502, str(message or "TRAE remote session error"), "server")
        if event == "token_usage" and isinstance(obj, dict):
            mapped = _openai_usage(obj)
            if mapped:
                usage = mapped
            continue
        if event == "plan_item" and isinstance(obj, dict):
            item_id = str(obj.get("id") or "")
            thought = obj.get("thought")
            if isinstance(thought, str):
                _trae_remote_delta(state, "thoughts", item_id, thought)
            _, answer = _trae_remote_plan_answer(obj)
            if isinstance(answer, str):
                _trae_remote_delta(state, "answers", item_id, answer)
    content = "".join(state["answers"].get(item, "") for item in state["answer_order"])
    reasoning = "".join(state["thoughts"].get(item, "") for item in state["thought_order"])
    if not content and reasoning:
        content = reasoning
    message = {"role": "assistant", "content": content}
    if reasoning and content != reasoning:
        message["reasoning_content"] = reasoning
    obj = {
        "id": "chatcmpl-" + secrets.token_hex(8),
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
    }
    if usage:
        obj["usage"] = usage
    return obj


def _trae_openai_response(account, payload, model, function_name=None):
    messages = []
    for message in payload.get("messages") or []:
        if isinstance(message, dict):
            messages.append(message)
    tokens = int(payload.get("max_tokens") or payload.get("max_completion_tokens") or 32000)
    max_tokens = min(max(tokens, 1), 32000)
    chat_body = {
        "model": model,
        "messages": messages,
        "stream": True,
        "max_tokens": max_tokens,
        "context_window_size": 200000,
        "prompt_max_tokens": 200000 - max_tokens,
    }
    for key in ("temperature", "top_p", "stop", "tools", "tool_choice", "reasoning_effort"):
        if payload.get(key) is not None:
            chat_body[key] = payload.get(key)
    raw_channel = function_name or "solo_work_lite"
    solo = _to_solo_body(chat_body, raw_channel)
    raw_model = model if str(model).endswith("__dev") else str(model) + "__dev"
    solo["model_name"] = raw_model
    solo["config_source"] = 1
    headers = _trae_headers(account, stream=True)
    headers["X-App-Function"] = raw_channel
    headers["X-Ide-Function"] = raw_channel
    headers["X-Plugin-Channel"] = "desktop"
    req = urllib.request.Request(
        TRAE_API + "/api/ide/v2/llm_raw_chat",
        data=json.dumps(solo).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=600, context=ssl.create_default_context())


def _trae_stream_response(resp, model):
    cid = "chatcmpl-" + secrets.token_hex(8)
    created = int(time.time())
    saw_usage = False
    seen_role = False
    delivered = False
    finish = "stop"

    def chunk(delta, finish_reason=None, usage=None):
        obj = {
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        if usage is not None:
            obj["usage"] = usage
        return _sse(obj)

    for event, data in _parse_sse(resp):
        if not data:
            continue
        try:
            payload_obj = json.loads(data)
        except Exception:
            continue
        if event == "error" or (isinstance(payload_obj, dict) and (payload_obj.get("error") not in (None, "") or payload_obj.get("code") is not None)):
            err = payload_obj.get("error") if isinstance(payload_obj, dict) else payload_obj
            msg = payload_obj.get("message") if isinstance(payload_obj, dict) else ""
            if not msg and isinstance(err, dict):
                msg = err.get("message")
            if not msg:
                msg = str(err or "")
            code = str(payload_obj.get("code") or "") if isinstance(payload_obj, dict) else ""
            if not delivered and event == "error":
                # Let the outer request return a clean provider error before
                # any bytes have been sent to the client.
                if code == "4011" or "rate limit" in msg.lower() or "access_rejected" in msg.lower():
                    raise ProviderError(429, msg or "TRAE rate limited", "rate")
                raise ProviderError(200, msg or "TRAE in-band error")
            yield _sse(_openai_error_obj(msg or "TRAE in-band error"))
            yield b"data: [DONE]\n\n"
            return
        if event == "done":
            if isinstance(payload_obj, dict) and payload_obj.get("finish_reason"):
                finish = str(payload_obj["finish_reason"])
            break
        if event == "token_usage":
            usage = payload_obj.get("usage") if isinstance(payload_obj, dict) and isinstance(payload_obj.get("usage"), dict) else payload_obj
            if isinstance(usage, dict):
                yield chunk({}, None, _openai_usage(usage))
                saw_usage = True
            continue
        if not isinstance(payload_obj, dict):
            continue
        choice = (payload_obj.get("choices") or [{}])[0]
        piece = choice.get("delta") if isinstance(choice, dict) else None
        if piece is None and isinstance(payload_obj.get("delta"), dict):
            piece = payload_obj["delta"]
        if isinstance(piece, dict):
            if not seen_role:
                seen_role = True
                delta = dict(piece)
                delta["role"] = "assistant"
                yield chunk(delta)
            else:
                yield chunk(piece)
            if piece.get("content") or piece.get("reasoning_content") or piece.get("tool_calls"):
                delivered = True
        if isinstance(choice, dict) and choice.get("finish_reason"):
            finish = str(choice["finish_reason"])
        usage_obj = payload_obj.get("usage")
        if isinstance(usage_obj, dict) and not saw_usage:
            yield chunk({}, None, _openai_usage(usage_obj))
            saw_usage = True
    yield chunk({}, finish)
    yield b"data: [DONE]\n\n"


def _trae_collect_response(resp, model):
    text = []
    reasoning = []
    tool_calls = {}
    usage = {}
    finish = "stop"
    for event, data in _parse_sse(resp):
        if not data:
            continue
        try:
            obj = json.loads(data)
        except Exception:
            continue
        if event == "error" or (isinstance(obj, dict) and (obj.get("error") not in (None, "") or obj.get("code") is not None)):
            err = obj.get("error") if isinstance(obj, dict) else obj
            msg = obj.get("message") if isinstance(obj, dict) else ""
            if not msg and isinstance(err, dict):
                msg = err.get("message")
            if not msg:
                msg = str(err or "")
            code = str(obj.get("code") or "") if isinstance(obj, dict) else ""
            if code == "4011" or "rate limit" in msg.lower() or "access_rejected" in msg.lower():
                raise ProviderError(429, msg or "TRAE rate limited", "rate")
            raise ProviderError(200, msg or "TRAE in-band error")
        if event == "done":
            if isinstance(obj, dict) and obj.get("finish_reason"):
                finish = str(obj["finish_reason"])
            break
        if event == "token_usage":
            usage_obj = obj.get("usage") if isinstance(obj, dict) and isinstance(obj.get("usage"), dict) else obj
            if isinstance(usage_obj, dict):
                usage = _openai_usage(usage_obj)
            continue
        if not isinstance(obj, dict):
            continue
        choice = (obj.get("choices") or [{}])[0]
        piece = choice.get("delta") if isinstance(choice, dict) else None
        if isinstance(piece, dict):
            if piece.get("content"):
                text.append(str(piece["content"]))
            if piece.get("reasoning_content"):
                reasoning.append(str(piece["reasoning_content"]))
            for call in piece.get("tool_calls") or []:
                if not isinstance(call, dict):
                    continue
                idx = int(call.get("index") or 0)
                slot = tool_calls.setdefault(idx, {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                if call.get("id"):
                    slot["id"] = call["id"]
                fn = call.get("function") or {}
                if fn.get("name"):
                    slot["function"]["name"] = fn["name"]
                if fn.get("arguments"):
                    slot["function"]["arguments"] += str(fn["arguments"])
        if isinstance(choice, dict) and choice.get("finish_reason"):
            finish = str(choice["finish_reason"])
        if isinstance(obj.get("usage"), dict) and not usage:
            usage = _openai_usage(obj["usage"])
    msg = {"role": "assistant", "content": "".join(text)}
    if reasoning:
        msg["reasoning_content"] = "".join(reasoning)
    if tool_calls:
        msg["tool_calls"] = [tool_calls[i] for i in sorted(tool_calls)]
        finish = "tool_calls" if finish == "stop" else finish
    return {
        "id": "chatcmpl-" + secrets.token_hex(8),
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
        "usage": usage,
    }


def _openai_usage(raw):
    if not isinstance(raw, dict):
        return {}
    prompt = raw.get("prompt_tokens")
    completion = raw.get("completion_tokens")
    if prompt is None and raw.get("input_tokens") is not None:
        prompt = raw.get("input_tokens")
    if completion is None and raw.get("output_tokens") is not None:
        completion = raw.get("output_tokens")
    total = raw.get("total_tokens")
    if total is None and (prompt is not None or completion is not None):
        total = int(prompt or 0) + int(completion or 0)
    out = {}
    if prompt is not None:
        out["prompt_tokens"] = int(prompt)
    if completion is not None:
        out["completion_tokens"] = int(completion)
    if total is not None:
        out["total_tokens"] = int(total)
    return out


# ---------------------------------------------------------------------------
# Provider results and selection
# ---------------------------------------------------------------------------

class ProviderError(Exception):
    def __init__(self, status, body="", kind=""):
        super().__init__(body or f"HTTP {status}")
        self.status = int(status or 500)
        self.body = body or ""
        self.kind = kind


class ProviderResult:
    def __init__(self, status, content_type, body, account_name=""):
        self.status = int(status)
        self.content_type = content_type
        self.body = body
        self.account_name = account_name


def _classify_status(status, body, provider):
    if status in (401, 403):
        return "auth"
    if status == 402:
        return "quota"
    if status == 429:
        return "rate"
    if status >= 500:
        return "server"
    if status == 404:
        return "client"
    if status >= 400:
        if "counter" in body.lower() or "quota" in body.lower():
            return "quota"
        return "client"
    return ""


def _iter_loomy_body(resp):
    while True:
        chunk = resp.read(8192)
        if not chunk:
            break
        yield chunk


def _to_bytes_json(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def _autoclaw_bearer(token):
    value = str(token or "").strip()
    if not value:
        return ""
    return value if value.lower().startswith("bearer ") else "Bearer " + value


def _autoclaw_strip_route_prefix(route_id):
    for prefix in AUTOCLAW_ROUTE_PREFIXES:
        if route_id.startswith(prefix):
            return route_id[len(prefix):]
    return route_id


def _autoclaw_account_headers(account):
    ts = str(int(time.time()))
    sign = hashlib.md5((AUTOCLAW_APP_ID + "&" + ts + "&" + AUTOCLAW_APP_KEY).encode("utf-8")).hexdigest()
    token = _autoclaw_bearer(account.get("token"))
    headers = {
        "X-Version": AUTOCLAW_VERSION,
        "X-Tm": "win",
        "X-Product": "autoclaw",
        "X-Auth-Appid": AUTOCLAW_APP_ID,
        "X-Auth-TimeStamp": ts,
        "X-Auth-Sign": sign,
        "X-Lang": "zh-CN",
        "X-Channel": "official",
        "Accept": "*/*",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) AutoClaw/2.10.0 Chrome/152.0.7977.130 Electron/44.7.0 Safari/537.36",
    }
    if token:
        headers["Authorization"] = token
    return headers


def _autoclaw_list_models(account):
    req = urllib.request.Request(AUTOCLAW_MODEL_CONFIG, headers=_autoclaw_account_headers(account))
    with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
        payload = _safe_json(resp) or {}
    rows = payload.get("models") if isinstance(payload, dict) else []
    out = []
    for item in rows or []:
        if isinstance(item, str):
            item = {"id": item}
        if not isinstance(item, dict):
            continue
        route_id = str(item.get("id") or "").strip()
        if not route_id:
            continue
        out.append({
            "id": route_id,
            "name": str(item.get("name") or _autoclaw_strip_route_prefix(route_id)).strip(),
            "contextWindow": item.get("contextWindow") or item.get("context"),
            "maxTokens": item.get("maxTokens") or item.get("output"),
        })
    return out


def _autoclaw_openai_response(account, payload, model):
    body = json.loads(json.dumps(payload, ensure_ascii=False))
    body["model"] = _autoclaw_strip_route_prefix(str(model or ""))
    n = body.get("max_tokens")
    if isinstance(n, int) and 0 < n < 10000:
        body["max_tokens"] = 10000
    messages = body.get("messages")
    if isinstance(messages, list):
        for message in messages:
            if isinstance(message, dict):
                for key in AUTOCLAW_REASONING_KEYS:
                    message.pop(key, None)
        if not messages or not isinstance(messages[0], dict) or messages[0].get("role") not in ("system", "developer"):
            messages.insert(0, {"role": "system", "content": AUTOCLAW_IDENTITY_PREFIX})
        else:
            first = messages[0]
            content = first.get("content")
            identity = "You are a personal assistant running inside OpenClaw."
            if isinstance(content, str):
                if not content.startswith(identity):
                    first["content"] = AUTOCLAW_IDENTITY_PREFIX + ("\n" + content if content else "")
            elif isinstance(content, list):
                index = next((i for i, part in enumerate(content) if isinstance(part, dict) and isinstance(part.get("text"), str)), -1)
                if index < 0:
                    content.insert(0, {"type": "text", "text": AUTOCLAW_IDENTITY_PREFIX})
                else:
                    text = content[index]["text"]
                    if not text.startswith(identity):
                        content[index]["text"] = AUTOCLAW_IDENTITY_PREFIX + ("\n" + text if text else "")
            else:
                first["content"] = AUTOCLAW_IDENTITY_PREFIX
    else:
        body["messages"] = [{"role": "system", "content": AUTOCLAW_IDENTITY_PREFIX}]
    stream = bool(body.get("stream"))
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream" if stream else "*/*",
        "X-Product": "autoclaw",
        "X-Client-Type": "pc",
        "X-Tm": "win",
        "X-Version": AUTOCLAW_VERSION,
        "X-Lang": "zh-CN",
        "X-Channel": "official",
        "x_trace_id": "autoclaw-desktop",
        "X-Authorization": _autoclaw_bearer(account.get("token")),
        "X-Request-Id": str(uuid.uuid4()),
        "X-Request-Model": str(model or ""),
        "User-Agent": AUTOCLAW_USER_AGENT,
    }
    req = urllib.request.Request(
        AUTOCLAW_PROXY_BASE + "/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=600, context=ssl.create_default_context())


def _chat_autoclaw(account, payload, model):
    try:
        resp = _autoclaw_openai_response(account, payload, model)
    except urllib.error.HTTPError as exc:
        body = _error_text(exc)
        raise ProviderError(exc.code, body, _classify_status(exc.code, body, "autoclaw")) from exc
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    ctype = resp.headers.get("content-type") or ("text/event-stream" if payload.get("stream") else "application/json")
    return ProviderResult(200, ctype, resp, account.get("name") or "")


def _quwork_token(account):
    return str(account.get("token") or "").strip()


def _quwork_list_models(account):
    token = _quwork_token(account)
    if not token:
        return []
    headers = {
        "Accept": "application/json",
        "x-api-key": token,
        "anthropic-version": "2023-06-01",
        "User-Agent": QUWORK_USER_AGENT,
    }
    req = urllib.request.Request(QUWORK_API + "/models", headers=headers)
    with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
        payload = _safe_json(resp) or {}
    rows = payload.get("data") if isinstance(payload, dict) else []
    out = []
    for item in rows or []:
        if isinstance(item, str):
            item = {"id": item}
        if not isinstance(item, dict):
            continue
        mid = str(item.get("id") or "").strip()
        if not mid:
            continue
        out.append({"id": mid, "name": str(item.get("display_name") or item.get("name") or mid).strip()})
    return out


def _quwork_openai_response(account, payload, model):
    body = _openai_to_anthropic(payload, model)
    body["stream"] = True
    token = _quwork_token(account)
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "anthropic-version": "2023-06-01",
        "x-api-key": token,
        "User-Agent": QUWORK_USER_AGENT,
    }
    req = urllib.request.Request(
        QUWORK_API + "/messages",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=600, context=ssl.create_default_context())


def _chat_quwork(account, payload, model):
    stream = bool(payload.get("stream"))
    try:
        resp = _quwork_openai_response(account, payload, model)
    except urllib.error.HTTPError as exc:
        body = _error_text(exc)
        raise ProviderError(exc.code, body, _classify_status(exc.code, body, "quwork")) from exc
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    if stream:
        return ProviderResult(200, "text/event-stream", _minimax_translate(resp, model), account.get("name") or "")
    try:
        obj = _minimax_collect(resp, model)
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    return ProviderResult(200, "application/json", _to_bytes_json(obj), account.get("name") or "")


def _codearts_value(account, key):
    value = account.get(key)
    if value is None and isinstance(account.get("cred"), dict):
        value = account["cred"].get(key)
    return value


def _codearts_rfc3986(text):
    return urllib.parse.quote(str(text), safe="-_.~")


def _codearts_session_id(account):
    seed = _codearts_value(account, "session_id") or _codearts_value(account, "access_key_id") or ""
    return hashlib.sha256(("codearts-session:" + str(seed)).encode("utf-8")).hexdigest()[:32]


def _codearts_signed_headers(account, method, url, body=b"", extra_headers=None):
    parsed = urllib.parse.urlparse(url)
    uri = parsed.path or "/"
    if not uri.endswith("/"):
        uri += "/"
    query_pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    query_pairs.sort(key=lambda kv: (kv[0], kv[1]))
    canonical_query = "&".join(
        _codearts_rfc3986(k) + "=" + _codearts_rfc3986(v) for k, v in query_pairs
    )
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    payload_hash = hashlib.sha256(body or b"").hexdigest()
    headers = {
        "host": parsed.netloc,
        "x-sdk-date": stamp,
        "x-sdk-content-sha256": payload_hash,
    }
    security_token = str(_codearts_value(account, "security_token") or "").strip()
    if security_token:
        headers["x-security-token"] = security_token
    for key, value in (extra_headers or {}).items():
        headers[str(key).lower()] = str(value).strip()
    if str(method).upper() != "GET" and "content-type" not in headers:
        headers["content-type"] = "application/json"
    keys = sorted(headers)
    lines = [key + ":" + headers[key] for key in keys]
    canonical = "\n".join([
        str(method).upper(),
        uri,
        canonical_query,
        "\n".join(lines),
        "",
        ";".join(keys),
        payload_hash,
    ])
    canonical_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    string_to_sign = "SDK-HMAC-SHA256\n" + stamp + "\n" + canonical_hash
    secret = str(_codearts_value(account, "secret_access_key") or "").strip()
    signature = hmac.new(secret.encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    access = str(_codearts_value(account, "access_key_id") or "").strip()
    headers["Authorization"] = "SDK-HMAC-SHA256 Access=%s,SignedHeaders=%s,Signature=%s" % (
        access,
        ";".join(keys),
        signature,
    )
    return headers


def _codearts_request(account, method, url, body=None, extra_headers=None, timeout=600):
    raw = b"" if body is None else (body if isinstance(body, (bytes, bytearray)) else json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    signed = _codearts_signed_headers(account, method, url, raw, extra_headers)
    sent = {key: value for key, value in signed.items() if key != "host"}
    sent["User-Agent"] = CODEARTS_USER_AGENT
    data = None if str(method).upper() == "GET" else raw
    req = urllib.request.Request(url, data=data, headers=sent, method=str(method).upper())
    session_id = _codearts_session_id(account)
    if session_id:
        req.add_header("x-ot-session-id", session_id)
    return urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context())


def _codearts_list_models(account):
    extra = dict(CODEARTS_SNAP_HEADERS)
    extra["Content-Type"] = "application/json"
    extra["Accept"] = "application/json"
    req_headers = _codearts_signed_headers(account, "GET", CODEARTS_MODELS_API, b"", extra)
    sent = {key: value for key, value in req_headers.items() if key != "host"}
    sent["User-Agent"] = CODEARTS_USER_AGENT
    req = urllib.request.Request(CODEARTS_MODELS_API, headers=sent, method="GET")
    resp = urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context())
    payload = _safe_json(resp) or {}
    rows = payload.get("builtinModels")
    if not isinstance(rows, list):
        rows = payload.get("models")
    if not isinstance(rows, list):
        rows = (payload.get("data") or {}).get("models") or []
    out = []
    for item in rows or []:
        if not isinstance(item, dict):
            continue
        mid = str(item.get("modelId") or item.get("model_id") or item.get("id") or "").strip()
        if not mid:
            continue
        name = str(item.get("modelName") or item.get("name") or mid).strip()
        row = {"id": mid, "name": name}
        context = item.get("context_window") or item.get("contextWindow")
        if context:
            row["contextWindow"] = int(context)
        max_tokens = item.get("max_tokens") or item.get("maxTokens")
        if max_tokens:
            row["maxTokens"] = int(max_tokens)
        out.append(row)
    return out


def _codearts_prepare_chat_body(payload, model):
    body = dict(payload or {})
    body["model"] = model
    effort = str(body.get("reasoning_effort") or "").strip().lower()
    if effort:
        body.pop("reasoning_effort", None)
        if body.get("thinking") is None:
            body["thinking"] = {"type": "disabled" if effort in ("none", "off", "disabled") else "enabled"}
    elif body.get("thinking") is None:
        body["thinking"] = {"type": "enabled"}
    if isinstance(body.get("thinking"), str):
        body["thinking"] = {"type": body["thinking"]}
    for key in ("max_tokens", "max_completion_tokens"):
        value = body.get(key)
        if isinstance(value, (int, float)) and value > 65536:
            body[key] = 65536
    if isinstance(body.get("max_completion_tokens"), (int, float)):
        if not isinstance(body.get("max_tokens"), (int, float)):
            body["max_tokens"] = int(body["max_completion_tokens"])
        body.pop("max_completion_tokens", None)
    body.pop("stop", None)
    tools = body.get("tools")
    if isinstance(tools, list) and tools and body.get("tool_stream") is None and "glm" in model.lower():
        body["tool_stream"] = True
    body["stream"] = True
    return body


def _codearts_openai_response(account, payload, model):
    body = _codearts_prepare_chat_body(payload, model)
    raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    extra = dict(CODEARTS_SNAP_HEADERS)
    extra["Content-Type"] = "application/json"
    extra["Accept"] = "text/event-stream"
    return _codearts_request(account, "POST", CODEARTS_CHAT_API, raw, extra, timeout=600)


def _codearts_collect(resp, model, label="CodeArts"):
    raw = resp.read()
    text = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
    answer = ""
    tool_calls = []
    usage = None
    finish = "stop"
    saw_finish = False
    for line in text.replace("\r\n", "\n").split("\n"):
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data:
            continue
        if data == "[DONE]":
            break
        try:
            event = json.loads(data)
        except Exception:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("error_code") or event.get("error_msg"):
            raise ProviderError(502, json.dumps(event, ensure_ascii=False), "server")
        if isinstance(event.get("usage"), dict):
            usage = event["usage"]
        choices = event.get("choices")
        if not isinstance(choices, list) or not choices:
            continue
        choice = choices[0] or {}
        delta = choice.get("delta") or {}
        if isinstance(delta.get("content"), str):
            answer += delta["content"]
        for tc in delta.get("tool_calls") or []:
            if not isinstance(tc, dict):
                continue
            index = tc.get("index")
            if not isinstance(index, int) or index < 0:
                index = len(tool_calls)
            while len(tool_calls) <= index:
                tool_calls.append({"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
            cur = tool_calls[index]
            if tc.get("id"):
                cur["id"] = tc["id"]
            fn = tc.get("function") or {}
            if fn.get("name"):
                cur["function"]["name"] += fn["name"]
            if fn.get("arguments"):
                cur["function"]["arguments"] += fn["arguments"]
        if choice.get("finish_reason"):
            finish = choice["finish_reason"]
            saw_finish = True
    if not answer and not tool_calls:
        raise ProviderError(502, label + " returned an empty response", "server")
    if not saw_finish and tool_calls:
        finish = "tool_calls"
    message = {"role": "assistant", "content": answer}
    if tool_calls:
        message["tool_calls"] = [tc for tc in tool_calls if tc]
    result = {
        "id": "chatcmpl-" + secrets.token_hex(8),
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": message, "finish_reason": finish}],
    }
    if usage:
        result["usage"] = usage
    return result


def _chat_codearts(account, payload, model):
    stream = bool(payload.get("stream"))
    try:
        resp = _codearts_openai_response(account, payload, model)
    except urllib.error.HTTPError as exc:
        body = _error_text(exc)
        raise ProviderError(exc.code, body, _classify_status(exc.code, body, "codearts")) from exc
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    if stream:
        return ProviderResult(200, "text/event-stream", resp, account.get("name") or "")
    try:
        obj = _codearts_collect(resp, model)
    except ProviderError:
        raise
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    return ProviderResult(200, "application/json", _to_bytes_json(obj), account.get("name") or "")


def _lobsterai_list_models(account):
    device_id = str(account.get("device_id") or "").strip()
    if not device_id:
        return []
    headers = {
        "Authorization": "Bearer " + str(account.get("token") or "").strip(),
        "Accept": "application/json",
        "User-Agent": LOBSTERAI_USER_AGENT,
    }
    for field, header in (
        ("device_credential", "x-remote-device-credential"),
        ("remote_data_space_id", "x-remote-data-space-id"),
        ("remote_data_generation", "x-remote-data-generation"),
        ("remote_projection_version", "x-remote-projection-version"),
        ("remote_sync_diagnostics", "x-remote-sync-diagnostics"),
    ):
        value = account.get(field)
        if value:
            headers[header] = str(value)
    url = LOBSTERAI_API_BASE + "/api/remote/v1/devices/" + urllib.parse.quote(device_id) + "/models"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
        payload = _safe_json(resp) or {}
    data = payload.get("data") if isinstance(payload, dict) else {}
    rows = data.get("items") if isinstance(data, dict) else []
    out = []
    for item in rows or []:
        if not isinstance(item, dict) or item.get("available") is False:
            continue
        mid = str(item.get("modelId") or item.get("id") or "").strip()
        if not mid:
            continue
        out.append({"id": mid, "name": str(item.get("displayName") or mid).strip()})
    return out


def _lobsterai_openai_response(account, payload, model):
    body = dict(payload or {})
    body["model"] = model
    body["stream"] = True
    raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    token = str(account.get("token") or "").strip()
    headers = {
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "User-Agent": LOBSTERAI_USER_AGENT,
    }
    req = urllib.request.Request(
        LOBSTERAI_PROXY_API + "/chat/completions",
        data=raw,
        headers=headers,
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=600, context=ssl.create_default_context())


def _chat_lobsterai(account, payload, model):
    stream = bool(payload.get("stream"))
    try:
        resp = _lobsterai_openai_response(account, payload, model)
    except urllib.error.HTTPError as exc:
        body = _error_text(exc)
        raise ProviderError(exc.code, body, _classify_status(exc.code, body, "lobsterai")) from exc
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    if stream:
        return ProviderResult(200, "text/event-stream", resp, account.get("name") or "")
    try:
        obj = _codearts_collect(resp, model, "LobsterAI")
    except ProviderError:
        raise
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    return ProviderResult(200, "application/json", _to_bytes_json(obj), account.get("name") or "")


def _officeace_headers(account):
    headers = {
        "Authorization": str(account.get("authorization") or "").strip(),
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "User-Agent": OFFICEACE_USER_AGENT,
        "x-officeace-client": "pc",
    }
    return headers


def _officeace_list_models(account):
    headers = _officeace_headers(account)
    headers["Accept"] = "application/json"
    req = urllib.request.Request(OFFICEACE_API_BASE + "/models", headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
        payload = _safe_json(resp) or {}
    rows = payload.get("data") if isinstance(payload, dict) else []
    out = []
    for item in rows or []:
        if not isinstance(item, dict):
            continue
        mid = str(item.get("id") or "").strip()
        if mid:
            out.append({"id": mid, "name": str(item.get("name") or mid).strip()})
    return out


def _officeace_openai_response(account, payload, model):
    body = dict(payload or {})
    body["model"] = model
    body["stream"] = True
    raw = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(
        OFFICEACE_API_BASE + "/chat/completions",
        data=raw,
        headers=_officeace_headers(account),
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=600, context=ssl.create_default_context())


def _chat_officeace(account, payload, model):
    stream = bool(payload.get("stream"))
    try:
        resp = _officeace_openai_response(account, payload, model)
    except urllib.error.HTTPError as exc:
        body = _error_text(exc)
        raise ProviderError(exc.code, body, _classify_status(exc.code, body, "officeace")) from exc
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    if stream:
        return ProviderResult(200, "text/event-stream", resp, account.get("name") or "")
    try:
        obj = _codearts_collect(resp, model, "OfficeAce")
    except ProviderError:
        raise
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    return ProviderResult(200, "application/json", _to_bytes_json(obj), account.get("name") or "")


def _chat_loomy(account, payload, model):
    try:
        resp = _loomy_openai_response(account, payload, model)
    except urllib.error.HTTPError as exc:
        body = _error_text(exc)
        raise ProviderError(exc.code, body, _classify_status(exc.code, body, "loomy")) from exc
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    # The response is already OpenAI-compatible.  The request handler owns
    # the stream lifetime, so we return the response object directly.
    return ProviderResult(200, resp.headers.get("content-type") or "application/json", resp, account.get("name") or "")


def _chat_minimax(account, payload, model):
    stream = bool(payload.get("stream"))
    try:
        resp = _minimax_openai_response(account, payload, model)
    except urllib.error.HTTPError as exc:
        body = _error_text(exc)
        if exc.code in (401, 403):
            if _minimax_refresh(account):
                try:
                    resp = _minimax_openai_response(account, payload, model)
                except urllib.error.HTTPError as exc2:
                    body2 = _error_text(exc2)
                    raise ProviderError(exc2.code, body2, _classify_status(exc2.code, body2, "minimax")) from exc2
                except Exception as exc2:
                    raise ProviderError(502, str(exc2), "server") from exc2
            else:
                raise ProviderError(exc.code, body, "auth") from exc
        else:
            raise ProviderError(exc.code, body, _classify_status(exc.code, body, "minimax")) from exc
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    if stream:
        return ProviderResult(200, "text/event-stream", _minimax_translate(resp, model), account.get("name") or "")
    try:
        obj = _minimax_collect(resp, model)
    except ProviderError:
        raise
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    return ProviderResult(200, "application/json", _to_bytes_json(obj), account.get("name") or "")


def _trae_v3_account(account):
    view = dict(account)
    view["realm"] = "cn"
    view["device_id"] = account.get("deviceId") or account.get("device_id") or ""
    view["machine_id"] = account.get("machineId") or account.get("machine_id") or ""
    return view


def _trae_v3_open(account, payload, model):
    view = _trae_v3_account(account)
    body = trae_v3.build_task_body(view, payload, model)
    names = list(body.get("available_tool_list") or [])
    existing = set(names)
    i = 0
    while len(names) < 16:
        name = "client_tool_%d" % i
        i += 1
        if name not in existing:
            names.append(name)
    body["available_tool_list"] = names
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    enc = trae_v3.encrypt_payload(data)
    headers = trae_v3.build_headers(view, enc["request_pin"], enc["requested_at"])
    headers["X-Helios"] = "1:abc:def"
    headers["X-Medusa"] = "mabc"
    url = trae_v3._origin(view, None) + trae_v3.TASK_PATH
    req = urllib.request.Request(
        url,
        data=enc["body"].encode("ascii"),
        headers=headers,
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=600, context=ssl.create_default_context())


def _trae_v3_stream(resp, model):
    cid = "chatcmpl-" + secrets.token_hex(8)
    created = int(time.time())
    seen_role = False
    finish = "stop"
    usage_sent = False

    def chunk(delta, finish_reason=None, usage=None):
        obj = {
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        if usage is not None:
            obj["usage"] = usage
        return _sse(obj)

    try:
        for delta, reason, counts in trae_v3.iter_deltas(resp):
            if delta:
                if not seen_role:
                    seen_role = True
                    first = dict(delta)
                    first["role"] = "assistant"
                    yield chunk(first)
                else:
                    yield chunk(delta)
            if counts and not usage_sent:
                yield chunk({}, None, _openai_usage(counts))
                usage_sent = True
            if reason:
                finish = str(reason)
    except trae_v3.AgentV3RemoteError as exc:
        msg = getattr(exc, "message", None) or str(exc)
        yield _sse(_openai_error_obj(msg))
        yield b"data: [DONE]\n\n"
        return
    except trae_v3.AgentV3EmptyResponse as exc:
        yield _sse(_openai_error_obj(str(exc) or "TRAE returned an empty response"))
        yield b"data: [DONE]\n\n"
        return
    yield chunk({}, finish)
    yield b"data: [DONE]\n\n"


def _trae_v3_collect_response(resp, model):
    try:
        result = trae_v3.collect_chat(resp)
    except trae_v3.AgentV3RemoteError as exc:
        msg = getattr(exc, "message", None) or str(exc)
        raise ProviderError(429 if str(getattr(exc, "code", "")) == "4011" else 502, msg, "rate") from exc
    except trae_v3.AgentV3EmptyResponse as exc:
        raise ProviderError(502, str(exc) or "TRAE returned an empty response", "server") from exc
    msg = {"role": "assistant", "content": result.get("content") or ""}
    if result.get("reasoning"):
        msg["reasoning_content"] = result["reasoning"]
    if result.get("tool_calls"):
        msg["tool_calls"] = result["tool_calls"]
    finish = result.get("finish_reason") or "stop"
    if msg.get("tool_calls") and finish == "stop":
        finish = "tool_calls"
    obj = {
        "id": "chatcmpl-" + secrets.token_hex(8),
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
    }
    usage = result.get("usage")
    if isinstance(usage, dict) and usage:
        obj["usage"] = _openai_usage(usage)
    return obj


def _chat_trae(account, payload, model, function_name=None):
    stream = bool(payload.get("stream"))
    if _trae_remote_applicable(payload):
        try:
            resp = _trae_remote_open(account, payload, model)
        except ProviderError:
            raise
        except urllib.error.HTTPError as exc:
            body = _error_text(exc)
            status = 429 if "4011" in body or "access_rejected" in body else exc.code
            raise ProviderError(status, body, _classify_status(status, body, "trae")) from exc
        except Exception as exc:
            raise ProviderError(502, str(exc), "server") from exc
        if stream:
            return ProviderResult(200, "text/event-stream", _trae_remote_stream_response(resp, model), account.get("name") or "")
        try:
            obj = _trae_remote_collect_response(resp, model)
            return ProviderResult(200, "application/json", _to_bytes_json(obj), account.get("name") or "")
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(502, str(exc), "server") from exc
    try:
        resp = _trae_v3_open(account, payload, model)
    except urllib.error.HTTPError as exc:
        body = _error_text(exc)
        status = 429 if "4011" in body or "access_rejected" in body else exc.code
        raise ProviderError(status, body, _classify_status(status, body, "trae")) from exc
    except trae_v3.AgentV3Error as exc:
        raise ProviderError(400, str(exc), "client") from exc
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    if stream:
        return ProviderResult(200, "text/event-stream", _trae_v3_stream(resp, model), account.get("name") or "")
    try:
        obj = _trae_v3_collect_response(resp, model)
        return ProviderResult(200, "application/json", _to_bytes_json(obj), account.get("name") or "")
    except ProviderError:
        raise
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc


def _get_model_entry(provider, model):
    for item in FALLBACK_MODELS.get(provider, []):
        if item.get("id") == model:
            return item
    for item in _model_cache.get(provider, {}).get("items", []):
        raw = item.get("raw_id") or item.get("id")
        if raw == model:
            return item
    return None


def _stale_model_entry(provider, model):
    return _get_model_entry(provider, model) or {}


def forward(provider, payload, model=None):
    """Run a chat completion against a new provider.

    Returns a ProviderResult.  The caller must iterate ``result.body`` when it
    is a generator or an upstream response object.
    """
    if provider not in PROVIDER_META:
        raise ProviderError(400, f"unknown provider {provider}", "client")
    original_model = model or payload.get("model") or ""
    if original_model.startswith(provider + "/"):
        model = original_model[len(provider) + 1:]
    else:
        model = original_model
    cfg = channel_cfg(provider)
    if not cfg.get("enabled", True):
        raise ProviderError(503, f"channel {provider} is disabled", "client")
    tried = set()
    last_error = None
    for _ in range(max(1, len(cfg.get("accounts") or []))):
        account = select_account(provider, model, tried)
        if not account:
            break
        tried.add(account.get("id"))
        try:
            if provider == "loomy":
                result = _chat_loomy(account, payload, model)
            elif provider == "minimax":
                result = _chat_minimax(account, payload, model)
            elif provider == "trae":
                entry = _get_model_entry("trae", model)
                result = _chat_trae(account, payload, model, entry.get("function") if isinstance(entry, dict) else None)
            elif provider == "teleagent":
                result = _chat_local_sidecar(provider, payload, model)
            elif provider == "autoclaw":
                result = _chat_autoclaw(account, payload, model)
            elif provider == "quwork":
                result = _chat_quwork(account, payload, model)
            elif provider == "codearts":
                result = _chat_codearts(account, payload, model)
            elif provider == "lobsterai":
                result = _chat_lobsterai(account, payload, model)
            elif provider == "officeace":
                result = _chat_officeace(account, payload, model)
            else:
                raise ProviderError(400, "unsupported provider", "client")
        except ProviderError as exc:
            last_error = exc
            if exc.kind in ("auth", "quota", "rate", "server"):
                _mark_failure(account, exc.body, model, exc.kind, 0)
                continue
            raise
        _mark_success(account)
        return result
    if last_error is not None:
        raise last_error
    raise ProviderError(503, f"No available account for {provider}", "quota")


# ---------------------------------------------------------------------------
# Model catalog
# ---------------------------------------------------------------------------

def _cache_slots(provider):
    slot = _model_cache.setdefault(provider, {})
    return slot


def _set_cache(provider, items):
    slot = _cache_slots(provider)
    slot["at"] = time.time()
    slot["items"] = items


def _get_cache(provider, ttl=_model_cache_ttl):
    slot = _cache_slots(provider)
    if slot.get("items") and time.time() - slot.get("at", 0) < ttl:
        return slot["items"]
    return None


def _first_account(provider):
    cfg = channel_cfg(provider)
    for account in cfg.get("accounts", []):
        if account.get("enabled", True) and (account.get("token") or account.get("access_key_id")):
            return account
    return None


def _minimax_models_from_payload(payload):
    out = []
    if not isinstance(payload, dict):
        return out
    providers = payload.get("providers")
    if isinstance(providers, list):
        for provider in providers:
            if not isinstance(provider, dict):
                continue
            config = provider.get("config") if isinstance(provider.get("config"), dict) else {}
            models = config.get("models")
            if not isinstance(models, dict):
                continue
            for mid, row in models.items():
                if not row or not isinstance(row, dict):
                    continue
                limit = row.get("limit") if isinstance(row.get("limit"), dict) else {}
                options = row.get("context_window_options")
                contexts = [int(v) for v in options if isinstance(v, (int, float)) and v > 0] if isinstance(options, list) else []
                context = max(contexts) if contexts else limit.get("context")
                try:
                    context = int(context) if context else None
                except Exception:
                    context = None
                out.append({
                    "id": str(mid),
                    "name": str(row.get("name") or mid),
                    "contextWindow": context,
                    "maxTokens": limit.get("output"),
                })
        if out:
            return out
    rows = payload.get("data") if isinstance(payload, dict) else payload
    if isinstance(rows, dict):
        rows = rows.get("models") or rows.get("data") or []
    if not isinstance(rows, list):
        return out
    for row in rows:
        if not isinstance(row, dict):
            continue
        mid = row.get("id") or row.get("model")
        if not mid:
            continue
        limit = row.get("limit") if isinstance(row.get("limit"), dict) else {}
        ctx = row.get("context_window") or row.get("contextWindow") or limit.get("context")
        try:
            ctx = int(ctx) if ctx else None
        except Exception:
            ctx = None
        out.append({"id": str(mid), "name": str(row.get("name") or mid), "contextWindow": ctx, "maxTokens": row.get("max_tokens")})
    return out


def _local_sidecar_models(provider):
    meta = PROVIDER_META.get(provider) or {}
    base = str(meta.get("baseUrl") or "").rstrip("/")
    if not base:
        return []
    try:
        resp = _json_req(base + "/models", "GET", {"Accept": "application/json"}, timeout=10)
        payload = _safe_json(resp) or {}
    except Exception:
        return []
    rows = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        return []
    fallback = {item.get("id"): item for item in FALLBACK_MODELS.get(provider, [])}
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        mid = row.get("id") or row.get("model")
        if not mid:
            continue
        if provider == "teleagent" and not str(mid).startswith("chat-"):
            continue
        known = fallback.get(mid) or {}
        out.append({
            "id": str(mid),
            "name": row.get("name") or known.get("name") or str(mid),
            "contextWindow": row.get("context_window") or known.get("contextWindow"),
            "maxTokens": row.get("max_output_tokens") or known.get("maxTokens"),
        })
    return out


def _collect_sidecar_sse(text, model):
    content = []
    reasoning = []
    usage = None
    ident = "chatcmpl-sidecar"
    upstream_model = model
    for line in text.splitlines():
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if not data or data == "[DONE]":
            continue
        try:
            obj = json.loads(data)
        except Exception:
            continue
        if obj.get("id"):
            ident = obj["id"]
        if obj.get("model"):
            upstream_model = obj["model"]
        if isinstance(obj.get("usage"), dict):
            usage = obj["usage"]
        choices = obj.get("choices") or []
        if not choices:
            continue
        choice = choices[0] if isinstance(choices[0], dict) else {}
        delta = choice.get("delta") if isinstance(choice.get("delta"), dict) else {}
        message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
        for key, bucket in (("content", content), ("reasoning_content", reasoning)):
            if delta.get(key):
                bucket.append(str(delta[key]))
            if message.get(key):
                bucket.append(str(message[key]))
    message = {"role": "assistant", "content": "".join(content)}
    if reasoning:
        message["reasoning_content"] = "".join(reasoning)
    return {
        "id": ident,
        "object": "chat.completion",
        "created": int(time.time()),
        "model": upstream_model,
        "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
        "usage": usage or {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


def _stream_sidecar_body(resp):
    while True:
        chunk = resp.read(4096)
        if not chunk:
            break
        yield chunk


def _chat_local_sidecar(provider, payload, model):
    meta = PROVIDER_META.get(provider) or {}
    base = str(meta.get("baseUrl") or "").rstrip("/")
    if not base:
        raise ProviderError(503, f"missing local sidecar URL for {provider}", "server")
    body = dict(payload)
    body["model"] = model
    stream = bool(body.get("stream"))
    try:
        resp = _json_req(
            base + "/chat/completions",
            "POST",
            {"Accept": "text/event-stream, application/json"},
            body,
            timeout=300,
        )
    except urllib.error.HTTPError as exc:
        raw = _error_text(exc)
        kind = "server" if exc.code >= 500 else "client"
        raise ProviderError(exc.code, raw, kind) from exc
    except Exception as exc:
        raise ProviderError(502, str(exc), "server") from exc
    ctype = str(resp.headers.get("Content-Type") or "")
    if stream:
        return ProviderResult(200, "text/event-stream" if "event-stream" in ctype else ctype or "text/event-stream", _stream_sidecar_body(resp), "local")
    raw = resp.read()
    text = raw.decode("utf-8", "replace")
    if "event-stream" in ctype or text.lstrip().startswith("data:"):
        obj = _collect_sidecar_sse(text, model)
        return ProviderResult(200, "application/json", _to_bytes_json(obj), "local")
    try:
        obj = json.loads(text)
        return ProviderResult(200, "application/json", _to_bytes_json(obj), "local")
    except Exception:
        return ProviderResult(200, "application/json", raw, "local")


def fetch_remote_models(provider):
    if (PROVIDER_META.get(provider) or {}).get("local"):
        return _local_sidecar_models(provider)
    account = _first_account(provider)
    if not account:
        return []
    if provider == "loomy":
        try:
            return _loomy_list_models(account)
        except Exception:
            return []
    if provider == "minimax":
        token = account.get("token") or ""
        req = urllib.request.Request(
            "https://agent.minimax.cn/mavis/api/v1/models?region=cn&buildEnv=prod",
            headers={"Authorization": "Bearer " + token, "Accept": "application/json", "User-Agent": USER_AGENT},
        )
        try:
            with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
                payload = _safe_json(resp) or {}
        except Exception:
            return []
        return _minimax_models_from_payload(payload)
    if provider == "trae":
        return _trae_model_catalog(account)
    if provider == "autoclaw":
        try:
            return _autoclaw_list_models(account)
        except Exception:
            return []
    if provider == "quwork":
        try:
            return _quwork_list_models(account)
        except Exception:
            return []
    if provider == "codearts":
        try:
            return _codearts_list_models(account)
        except Exception:
            return []
    if provider == "lobsterai":
        try:
            return _lobsterai_list_models(account)
        except Exception:
            return []
    if provider == "officeace":
        try:
            return _officeace_list_models(account)
        except Exception:
            return []
    return []


def provider_models(provider, fetch=False):
    if fetch:
        cached = _get_cache(provider)
        if cached is not None:
            return cached
        rows = fetch_remote_models(provider)
        if not rows:
            rows = FALLBACK_MODELS.get(provider, [])
        _set_cache(provider, rows)
        return rows
    slot = _model_cache.get(provider) or {}
    return slot.get("items") or FALLBACK_MODELS.get(provider, [])


def model_count(provider):
    items = provider_models(provider, fetch=False)
    return len(items)


def build_models(include_unconnected=False):
    out = []
    for provider in ("loomy", "minimax", "trae", "teleagent", "autoclaw", "quwork", "codearts", "lobsterai", "officeace"):
        cfg = channel_cfg(provider)
        if not cfg.get("enabled", True):
            continue
        has_account = any(a.get("enabled", True) and (a.get("token") or a.get("access_key_id") or a.get("authorization")) for a in cfg.get("accounts") or [])
        if not include_unconnected and not has_account:
            continue
        items = provider_models(provider, fetch=True)
        for item in items:
            raw = item.get("id")
            if not raw:
                continue
            entry = {
                "id": f"{provider}/{raw}",
                "object": "model",
                "owned_by": PROVIDER_META[provider]["name"],
                "provider": provider,
                "raw_id": raw,
                "name": item.get("name") or raw,
            }
            if item.get("contextWindow"):
                entry["context_length"] = int(item["contextWindow"])
            if item.get("maxTokens"):
                entry["max_output_tokens"] = int(item["maxTokens"])
            out.append(entry)
    return out


def channel_summaries():
    out = []
    for provider, meta in PROVIDER_META.items():
        cfg = channel_cfg(provider)
        accounts = cfg.get("accounts") or []
        connected = sum(1 for a in accounts if a.get("enabled", True) and (a.get("token") or a.get("access_key_id") or a.get("authorization")))
        if meta.get("local"):
            connected = 1 if _local_sidecar_models(provider) else 0
        model_items = provider_models(provider, fetch=True)
        out.append({
            "id": provider,
            "name": meta["name"],
            "vendor": meta["vendor"],
            "tagline": meta["tagline"],
            "icon": meta["icon"],
            "color": meta["color"],
            "loginHint": meta["loginHint"],
            "local": bool(meta.get("local")),
            "enabled": bool(cfg.get("enabled", True)),
            "connected": connected > 0,
            "accounts": len(accounts),
            "connectedAccounts": connected,
            "models": len(model_items),
            "modelsTotal": len(model_items),
            "rotation": cfg.get("rotation") or "priority",
        })
    return out


# ---------------------------------------------------------------------------
# MiniMax device-code login (OAuth 2.0 device authorization + PKCE)
# ---------------------------------------------------------------------------

def _b64url(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _minimax_device_login_worker(pending):
    provider = "minimax"
    deadline = time.time() + pending.get("expiresInSec", 600)
    interval = max(1, pending.get("intervalSec", 5))
    try:
        while time.time() < deadline:
            time.sleep(interval)
            if pending.get("cancelled"):
                return
            body = urllib.parse.urlencode({
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                **({"user_code": pending["userCode"]} if pending.get("pollByUserCode") else {"device_code": pending["deviceCode"]}),
                "client_id": "mcode-public",
                "code_verifier": pending["codeVerifier"],
            }).encode()
            req = urllib.request.Request(
                "https://account.minimax.cn/oauth2/token",
                data=body,
                headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json", "User-Agent": USER_AGENT},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as resp:
                    payload = _safe_json(resp) or {}
            except urllib.error.HTTPError as exc:
                payload = _safe_json(exc) or {}
                if payload.get("error") == "authorization_pending":
                    continue
                if payload.get("error") in ("slow_down", "authorization_pending"):
                    interval += 1
                    continue
                pending["error"] = payload.get("error_description") or payload.get("error") or str(exc)
                pending["state"] = "error"
                return
            except Exception as exc:
                pending["error"] = str(exc)
                continue
            if payload.get("status") == "pending" or payload.get("error") == "authorization_pending":
                continue
            if payload.get("access_token"):
                account = add_account(provider, payload["access_token"], "", payload.get("refresh_token") or "", {
                    "expiresAt": int(time.time() * 1000) + int(payload.get("expires_in") or 0) * 1000,
                    "scope": payload.get("scope") or "",
                })
                pending["state"] = "done"
                pending["account"] = account
                pending["accessToken"] = False
                return
            if payload.get("error"):
                pending["error"] = payload.get("error_description") or payload["error"]
                pending["state"] = "error"
                return
        pending["error"] = "设备码已过期，请重新登录"
        pending["state"] = "error"
    except Exception as exc:
        pending["error"] = str(exc)
        pending["state"] = "error"


def start_minimax_device_login():
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    body = urllib.parse.urlencode({
        "client_id": "mcode-public",
        "scope": "agent.default",
        "audience": "agent-backend",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }).encode()
    req = urllib.request.Request(
        "https://account.minimax.cn/oauth2/device/code",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()) as resp:
        data = _safe_json(resp) or {}
    device_code = data.get("device_code")
    user_code = data.get("user_code")
    verify_uri = data.get("verification_uri_complete") or data.get("verification_uri") or data.get("verification_url")
    if not user_code or not verify_uri:
        raise ProviderError(502, "MiniMax 设备码响应缺少 user_code 或 verification_uri", "server")
    pending = {
        "state": "pending",
        "deviceCode": device_code or user_code,
        "userCode": user_code,
        "pollByUserCode": not bool(device_code),
        "codeVerifier": verifier,
        "verificationUri": verify_uri,
        "expiresInSec": int(data.get("expires_in") or 600),
        "intervalSec": int(data.get("interval") or 5),
        "startedAt": int(time.time() * 1000),
    }
    with _pending_lock:
        _pending_login["minimax"] = pending
    threading.Thread(target=_minimax_device_login_worker, args=(pending,), daemon=True).start()
    return {
        "provider": "minimax",
        "state": "pending",
        "userCode": user_code,
        "verificationUri": verify_uri,
        "expiresInSec": pending["expiresInSec"],
    }


def login_status(provider):
    with _pending_lock:
        pending = _pending_login.get(provider)
    if pending is None:
        return {"state": "idle"}
    out = {k: v for k, v in pending.items() if k not in ("codeVerifier", "deviceCode", "accessToken")}
    if pending.get("state") == "done":
        out.pop("account", None)
        out["account"] = pending.get("account")
    return out
