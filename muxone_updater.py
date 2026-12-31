"""Update helpers for MuxOne.

Domestic mirrors (CNB, GitCode, Gitee) are checked before GitHub.  Set
MUXONE_UPDATE_BASE to a self-hosted mirror URL to override all sources.
"""
import base64
import json
import os
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GITHUB_RAW = "https://raw.githubusercontent.com/bjtintin1986/MuxOne/main/"
GITHUB_API = "https://api.github.com/repos/bjtintin1986/MuxOne/contents/"
GITCODE_API = "https://api.gitcode.com/api/v5/repos/tintin1986/MuxOne/contents/"
RELEASE_SOURCES = [
    ("CNB", "https://cnb.cool/tintin1986/MuxOne/-/git/raw/main/"),
    ("GitCode", "https://raw.gitcode.com/tintin1986/MuxOne/raw/main/"),
    ("Gitee", "https://gitee.com/tintin1986/MuxOne/raw/main/"),
    ("GitHub", GITHUB_RAW),
]
UA = "MuxOne-updater"


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _decode_content(payload):
    if isinstance(payload, dict) and payload.get("encoding") == "base64":
        return base64.b64decode(payload.get("content") or "")
    raise ValueError("not base64 content")


def _source_url(base, rel):
    url = base + rel
    if "raw.gitcode.com" in base:
        url += "?inline=false"
    return url


def _fetch(rel):
    base = os.environ.get("MUXONE_UPDATE_BASE")
    errors = []
    if base:
        try:
            return _get(base.rstrip("/") + "/" + rel)
        except Exception as exc:
            errors.append("mirror: %s" % exc)
    for name, source in RELEASE_SOURCES:
        try:
            return _get(_source_url(source, rel))
        except Exception as exc:
            errors.append("%s: %s" % (name, exc))
    for name, api in (("GitCode API", GITCODE_API), ("GitHub API", GITHUB_API)):
        try:
            return _decode_content(json.loads(_get(api + rel + "?ref=main").decode("utf-8", "replace")))
        except Exception as exc:
            errors.append("%s: %s" % (name, exc))
    raise RuntimeError("cannot fetch %s: %s" % (rel, "; ".join(errors)))


def _ver_tuple(version):
    parts = []
    for part in str(version).replace("-", ".").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


def is_newer(latest, current):
    return _ver_tuple(latest) > _ver_tuple(current)


def fetch_manifest():
    seen = []
    base = os.environ.get("MUXONE_UPDATE_BASE")
    urls = []
    if base:
        urls.append(("mirror", base.rstrip("/") + "/version.json", False))
    for name, source in RELEASE_SOURCES:
        urls.append((name, _source_url(source, "version.json"), False))
    urls.append(("GitCode API", GITCODE_API + "version.json?ref=main", True))
    urls.append(("GitHub API", GITHUB_API + "version.json?ref=main", True))
    for name, url, encoded in urls:
        try:
            raw = _get(url)
            if encoded:
                raw = _decode_content(json.loads(raw.decode("utf-8", "replace")))
            data = json.loads(raw.decode("utf-8", "replace"))
            if isinstance(data, dict) and data.get("version"):
                return data
        except Exception as exc:
            seen.append("%s: %s" % (name, exc))
    raise RuntimeError("cannot read update manifest: " + "; ".join(seen))


def check_update(current):
    manifest = fetch_manifest()
    return {
        "current": current,
        "latest": manifest.get("version"),
        "updateAvailable": is_newer(manifest.get("version"), current),
        "notes": manifest.get("notes", ""),
        "channel": manifest.get("channel", "release"),
        "manifest": manifest,
    }


def _safe_rel(rel):
    path = Path(str(rel))
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("unsafe update path: %s" % rel)
    return path


def apply_update(manifest, current="unknown"):
    files = manifest.get("files") or []
    if not isinstance(files, list) or not files:
        raise RuntimeError("manifest has no files")
    backup = ROOT / ".update-backup" / ("%s-%s" % (current, int(time.time())))
    downloaded = []
    for rel in files:
        safe = _safe_rel(rel)
        payload = _fetch(rel.replace("\\", "/"))
        if not payload:
            raise RuntimeError("empty update file: %s" % rel)
        downloaded.append((safe, payload))
    for safe, payload in downloaded:
        target = ROOT / safe
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            backup_target = backup / safe
            backup_target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup_target)
        tmp = target.with_suffix(target.suffix + ".update")
        tmp.write_bytes(payload)
        os.replace(tmp, target)
    _install_dsh_plugin(files)
    return {
        "ok": True,
        "updated": manifest.get("version"),
        "files": [str(safe) for safe, _ in downloaded],
        "backup": str(backup),
    }


def _install_dsh_plugin(files):
    dirs = [
        Path.home() / ".dsh" / "profiles" / "desktop" / "vendor" / "dsh-muxone",
        Path.home() / ".dsh" / "profiles" / "desktop" / "node_modules" / "dsh-muxone",
    ]
    for target_dir in dirs:
        if not target_dir.exists():
            continue
        for rel in files:
            if not str(rel).startswith("dsh-plugin/"):
                continue
            src = ROOT / rel
            dst = target_dir / Path(rel).name
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
