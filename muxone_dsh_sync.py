import json
import re
import sys
import urllib.request
from pathlib import Path

PROVIDER_DISPLAY = {
    "trae": "TRAE (MuxOne)",
    "loomy": "Loomy (MuxOne)",
    "minimax": "MiniMax Code (MuxOne)",
    "scnet": "曙光 (MuxOne)",
    "dumate": "DuMate (MuxOne)",
    "teleagent": "TeleAgent (MuxOne)",
    "autoclaw": "AutoClaw (MuxOne)",
    "quwork": "QuWork (MuxOne)",
    "codearts": "CodeArts (MuxOne)",
    "lobsterai": "LobsterAI (MuxOne)",
    "officeace": "OfficeAce (MuxOne)",
}

DEFAULT_LIMITS = {
    "trae": (200000, 32768),
    "loomy": (200000, 32768),
    "minimax": (200000, 32768),
    "scnet": (1000000, 131072),
    "dumate": (192000, 128000),
    "teleagent": (400000, 65536),
    "autoclaw": (1048576, 131072),
    "quwork": (1000000, 384000),
    "codearts": (1048576, 131072),
    "lobsterai": (200000, 32768),
    "officeace": (1048576, 65536),
}


REMOVED_PROVIDERS = ("freebuff",)


def _remove_provider_block(lines, provider):
    key = "muxone-" + provider
    start = None
    indent = 0
    for index, line in enumerate(lines):
        if line.strip().startswith(key + ":"):
            start = index
            indent = len(line) - len(line.lstrip())
            break
    if start is None:
        return lines, False
    end = len(lines)
    for pos in range(start + 1, len(lines)):
        if not lines[pos].strip():
            continue
        leading = len(lines[pos]) - len(lines[pos].lstrip())
        if leading <= indent:
            end = pos
            break
    return lines[:start] + lines[end:], True


def _remove_agent_default_for(lines, provider):
    start = None
    for index, line in enumerate(lines):
        if re.match(r"^-\s*id:\s*agent-default-model\s*$", line):
            start = index
            break
    if start is None:
        return lines, False
    end = len(lines)
    for pos in range(start + 1, len(lines)):
        if lines[pos].startswith("- "):
            end = pos
            break
    block = "\n".join(lines[start:end])
    if ("muxone-" + provider) in block or (provider + "/") in block:
        return lines[:start] + lines[end:], True
    return lines, False


def _quote(value):
    return json.dumps(str(value), ensure_ascii=False)


def _config_paths(explicit=None):
    if explicit:
        return [Path(explicit)]
    base = Path.home() / ".dsh" / "profiles"
    paths = []
    for name in ("desktop", "headless", "web"):
        candidate = base / name / "cordis.patch.yml"
        if candidate.exists():
            paths.append(candidate)
    return paths


def _replace_provider_models(lines, display_name, models, provider):
    for index, line in enumerate(lines):
        if "displayName:" in line and display_name in line:
            break
    else:
        return lines, False
    models_index = None
    indent = ""
    for pos in range(index, len(lines)):
        match = re.match(r"^(\s*)models:\s*$", lines[pos])
        if match:
            models_index = pos
            indent = match.group(1)
            break
    if models_index is None:
        return lines, False
    end = len(lines)
    for pos in range(models_index + 1, len(lines)):
        stripped = lines[pos].strip()
        if not stripped:
            continue
        leading = len(lines[pos]) - len(lines[pos].lstrip())
        if leading <= len(indent):
            end = pos
            break
    context, max_tokens = DEFAULT_LIMITS.get(provider, (200000, 32768))
    replacement = [indent + "models:"]
    for item in models:
        model_id = item.get("id") or item.get("raw_id")
        if not model_id:
            continue
        name = item.get("name") or model_id
        replacement.append(indent + "  - id: " + _quote(model_id))
        replacement.append(indent + "    name: " + _quote(name))
        replacement.append(indent + "    contextWindow: %d" % int(item.get("contextWindow") or item.get("context_length") or context))
        replacement.append(indent + "    maxTokens: %d" % int(item.get("maxTokens") or item.get("max_output_tokens") or max_tokens))
    return lines[:models_index] + replacement + lines[end:], True


def _render_models(indent, models, provider):
    context, max_tokens = DEFAULT_LIMITS.get(provider, (200000, 32768))
    out = [indent + "models:"]
    for item in models:
        model_id = item.get("id") or item.get("raw_id")
        if not model_id:
            continue
        name = item.get("name") or model_id
        out.append(indent + "  - id: " + _quote(model_id))
        out.append(indent + "    name: " + _quote(name))
        out.append(indent + "    contextWindow: %d" % int(item.get("contextWindow") or item.get("context_length") or context))
        out.append(indent + "    maxTokens: %d" % int(item.get("maxTokens") or item.get("max_output_tokens") or max_tokens))
    return out


def _insert_provider_block(lines, provider, display_name, models):
    key = "muxone-" + provider
    for line in lines:
        if line.strip().startswith(key + ":") or (display_name in line and "displayName:" in line):
            return lines, False
    providers_index = None
    for index, line in enumerate(lines):
        if line.strip() == "providers:":
            providers_index = index
            break
    if providers_index is None:
        return lines, False
    provider_indent = None
    for line in lines[providers_index + 1:]:
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        if indent > len(lines[providers_index]) - len(lines[providers_index].lstrip()):
            provider_indent = " " * indent
            break
    if provider_indent is None:
        provider_indent = " " * (len(lines[providers_index]) - len(lines[providers_index].lstrip()) + 2)
    end = len(lines)
    base_indent = len(provider_indent)
    for index in range(providers_index + 1, len(lines)):
        stripped = lines[index].strip()
        if not stripped:
            continue
        indent = len(lines[index]) - len(lines[index].lstrip())
        if indent <= base_indent - 2 and stripped != "providers:":
            end = index
            break
    block = [
        provider_indent + key + ":",
        provider_indent + "  displayName: " + display_name,
        provider_indent + "  apiKeyEnv: MUXONE_API_KEY",
        provider_indent + "  api: openai-completions",
        provider_indent + "  baseURL: http://127.0.0.1:8792/v1",
        provider_indent + "  compat:",
        provider_indent + "    supportsDeveloperRole: false",
        provider_indent + "    supportsStore: false",
    ]
    block.extend(_render_models(provider_indent + "  ", models, provider))
    return lines[:end] + block + lines[end:], True


def sync_models(models, config_path=None):
    by_provider = {}
    for item in models:
        provider = str(item.get("provider") or "").strip()
        if provider not in PROVIDER_DISPLAY:
            continue
        raw_id = item.get("id") or ""
        prefix = provider + "/"
        if raw_id.startswith(prefix):
            model_id = raw_id
        else:
            model_id = prefix + str(item.get("raw_id") or raw_id)
        row = dict(item)
        row["id"] = model_id
        by_provider.setdefault(provider, []).append(row)
    changed_paths = []
    for path in _config_paths(config_path):
        if not path.exists():
            continue
        raw = path.read_text(encoding="utf-8")
        newline = "\r\n" if "\r\n" in raw else "\n"
        lines = raw.splitlines()
        changed = False
        for provider, display_name in PROVIDER_DISPLAY.items():
            if provider not in by_provider:
                continue
            lines, did = _replace_provider_models(lines, display_name, by_provider[provider], provider)
            if not did:
                lines, did = _insert_provider_block(lines, provider, display_name, by_provider[provider])
            changed = changed or did
        for provider in REMOVED_PROVIDERS:
            lines, did = _remove_provider_block(lines, provider)
            changed = changed or did
            lines, did = _remove_agent_default_for(lines, provider)
            changed = changed or did
        if changed:
            path.write_text(newline.join(lines) + newline, encoding="utf-8", newline="")
            changed_paths.append(str(path))
    return changed_paths


def fetch_models(port=8792, host="127.0.0.1"):
    url = "http://%s:%s/v1/models" % (host, port)
    with urllib.request.urlopen(url, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload.get("data") or []


def main():
    port = 8792
    config_path = None
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--port" and i + 1 < len(args):
            port = int(args[i + 1])
            i += 2
        elif args[i] == "--config" and i + 1 < len(args):
            config_path = args[i + 1]
            i += 2
        else:
            i += 1
    paths = sync_models(fetch_models(port), config_path)
    print("synced: " + (", ".join(paths) if paths else "nothing"))


if __name__ == "__main__":
    main()
