#!/usr/bin/env python3
"""Kushagra OS K-AI Wayland Side Drawer Qt6/QML Application.

Features:
- Live Model Tier Badge from `/usr/bin/k-ai-detect --json`
- Live engine status & idle RAM (`0 MB`) from `http://127.0.0.1:11435/v1/status`
- Offline Hindi/Hinglish Voice STT + Kokoro TTS client (`k-ai-voice` on `127.0.0.1:11436`)
- Privacy-first Local Document RAG client (`k-ai-ragd` on `127.0.0.1:11437`) with
  toggleable "Ask My Docs" context injection & page-cited chips (`filename.pdf · p.N`)
- Multilingual Hindi / Hinglish / English UI & conversation support
- Interactive Action Confirmation Cards validated read-only against
  `/usr/share/kushagra-os/kai/actions.json`, executed ONLY on explicit user
  button click via `/usr/libexec/k-ai-broker --approved`
- Explicit user-triggered Screen OCR (`k-ai-ocr --json`) & KWallet API Key dialog
"""

from __future__ import annotations

import argparse
import configparser
import json
import math
import os
import re
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from PyQt6.QtCore import (
    QObject,
    QResource,
    QSize,
    QSocketNotifier,
    QThread,
    QTimer,
    QUrl,
    pyqtProperty,
    pyqtSignal,
    pyqtSlot,
)
from PyQt6.QtGui import QFont, QGuiApplication, QIcon, QWindow
from PyQt6.QtQml import QQmlApplicationEngine

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
os.environ.setdefault("QML_DISK_CACHE", "aot,qmlc-read")

try:
    from PyQt6 import sip as _pyqt_sip
except ImportError:
    _pyqt_sip = None

ENGINE_BASE_URL = os.environ.get("K_AI_ENGINE_URL", "http://127.0.0.1:11435").rstrip("/")
VOICE_BASE_URL = os.environ.get("K_AI_VOICE_URL", "http://127.0.0.1:11436").rstrip("/")
RAG_BASE_URL = os.environ.get("K_AI_RAG_URL", "http://127.0.0.1:11437").rstrip("/")
ACTIONS_JSON_PATH = Path("/usr/share/kushagra-os/kai/actions.json")
STUDY_MODE_PATHS = (
    Path("/usr/share/kushagra-os/kai/modes/socratic-tutor.md"),
    Path(__file__).resolve().parent / "modes" / "socratic-tutor.md",
)
MAX_HISTORY_TURNS = 12
PTT_MAX_SECONDS = 45.0

ACTION_PRESETS = {
    "translate": (
        "Translate the following context cleanly. If it is in English, translate to natural "
        "Hindi (Devanagari). If it is in Hindi or Hinglish, translate to clear English."
    ),
    "summarize": "Provide a concise bulleted summary of the following context.",
    "fix_grammar": (
        "Fix grammar, spelling, and clarity in the following text, then briefly list the key fixes."
    ),
    "explain_code": (
        "Explain clearly step-by-step what the following code, command, or error means and how to handle it."
    ),
}

SLASH_ALIAS_HINTS = {
    "dns": ("kavach_dns", "dns", "set_dns"),
    "glass": ("glass_toggle", "glass", "kwin_glass"),
    "layout": ("layout_switch", "layout", "desktop_layout"),
    "scan": ("kavach_scan", "scan", "clamscan"),
    "convert": ("resolve_convert", "convert", "doc_convert"),
    "health": ("health_report", "health", "health_check"),
    "windows": ("reboot_windows", "windows", "winrun"),
    "rag": ("rag_reindex",),
    "reindex": ("rag_reindex",),
    "rag-reindex": ("rag_reindex",),
    "voice": ("voice_model_pull",),
    "voice-pull": ("voice_model_pull",),
    "voice-models": ("voice_model_pull",),
    "win11": ("layout_switch",),
    "macglass": ("layout_switch",),
}

SUPPORTED_DOC_EXTS = frozenset({".pdf", ".docx", ".md", ".txt", ".rst", ".org", ".py", ".json"})
TEXT_DOC_EXTS = frozenset({".md", ".txt", ".rst", ".org", ".py", ".json"})


def _xdg_config_dir() -> Path:
    raw = os.environ.get("XDG_CONFIG_HOME", "").strip()
    return Path(raw) if raw else (Path.home() / ".config")


def _read_ini_key(path: Path, section: str, key: str, default: str = "") -> str:
    if not path.is_file():
        return default
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    try:
        cp.read(path, encoding="utf-8")
        if cp.has_section(section) and cp.has_option(section, key):
            return cp.get(section, key).strip()
    except Exception:
        pass
    return default


def detect_ui_theme() -> tuple[bool, bool]:
    """Return (is_light, is_high_contrast) matching Control Center & desktop preferences."""
    cfg = _xdg_config_dir()
    pref_path = cfg / "kushagra" / "ui-appearance.conf"
    mica_pref = _read_ini_key(pref_path, "Appearance", "MicaTheme", "").lower()

    scheme = _read_ini_key(cfg / "kdeglobals", "General", "ColorScheme", "")
    if not scheme:
        scheme = _read_ini_key(Path("/etc/xdg/kdeglobals"), "General", "ColorScheme", "KushagraLight")

    is_hc = ("hc" in scheme.lower()) or (
        _read_ini_key(cfg / "kdeglobals", "KDE", "contrast", "") == "7"
    )
    if mica_pref in ("light", "dark"):
        is_light = mica_pref == "light"
    else:
        is_light = "light" in scheme.lower()
    return is_light, is_hc


def read_persisted_hindi() -> bool:
    """Read shared EN/HI UI language preference safely."""
    pref_path = _xdg_config_dir() / "kushagra" / "ui-appearance.conf"
    lang = _read_ini_key(pref_path, "Appearance", "Language", "").lower()
    if lang == "hi":
        return True
    if lang == "en":
        return False
    return os.environ.get("LANG", "").lower().startswith("hi")


def write_persisted_hindi(is_hindi: bool) -> None:
    """Persist shared EN/HI UI language preference safely without dropping sibling keys."""
    pref_path = _xdg_config_dir() / "kushagra" / "ui-appearance.conf"
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    try:
        pref_path.parent.mkdir(parents=True, exist_ok=True)
        if pref_path.is_file():
            cp.read(pref_path, encoding="utf-8")
        if not cp.has_section("Appearance"):
            cp.add_section("Appearance")
        cp.set("Appearance", "Language", "hi" if is_hindi else "en")
        with open(pref_path, "w", encoding="utf-8") as fp:
            cp.write(fp)
    except OSError:
        pass


def scan_local_docs(query: str = "", preview_mode: bool = False, limit: int = 8) -> list[dict[str, str]]:
    """List user-owned documents under ~/Documents and ~/Notes safely."""
    q = query.strip().lower()
    if preview_mode:
        samples = [
            {"name": "kushagra-notes.pdf", "path": "~/Documents/kushagra-notes.pdf", "rel": "Documents/kushagra-notes.pdf"},
            {"name": "roadmap.md", "path": "~/Notes/roadmap.md", "rel": "Notes/roadmap.md"},
            {"name": "gst-checklist.txt", "path": "~/Documents/gst-checklist.txt", "rel": "Documents/gst-checklist.txt"},
        ]
        filtered = [s for s in samples if not q or q in s["name"].lower() or q in s["rel"].lower()]
        return filtered[:limit]

    home_real = os.path.realpath(str(Path.home()))
    hits: list[tuple[float, dict[str, str]]] = []
    for root_name in ("Documents", "Notes"):
        base = Path.home() / root_name
        if not base.is_dir():
            continue
        for cur_root, dirs, files in os.walk(base, followlinks=False):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for fn in files:
                if fn.startswith("."):
                    continue
                cand = Path(cur_root) / fn
                if cand.suffix.lower() not in SUPPORTED_DOC_EXTS:
                    continue
                try:
                    real_p = os.path.realpath(str(cand))
                    if os.path.commonpath([home_real, real_p]) != home_real:
                        continue
                    rel_p = os.path.relpath(real_p, home_real)
                    if q and q not in fn.lower() and q not in rel_p.lower():
                        continue
                    mtime = os.path.getmtime(real_p)
                    hits.append((mtime, {"name": fn, "path": real_p, "rel": rel_p}))
                except OSError:
                    continue
                if len(hits) >= 60:
                    break
    hits.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in hits[:limit]]


def load_actions_registry(path: Path = ACTIONS_JSON_PATH) -> tuple[dict[str, dict[str, Any]], str]:
    """Read /usr/share/kushagra-os/kai/actions.json read-only into a canonical map."""
    if not path.is_file():
        return {}, f"Action registry not found at {path}"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {}, f"Failed to parse {path}: {exc}"

    entries: dict[str, dict[str, Any]] = {}
    if isinstance(raw, dict):
        container = raw.get("actions", raw)
        if isinstance(container, dict):
            for key, val in container.items():
                if key in ("version", "schema", "$schema", "description") and not isinstance(val, dict):
                    continue
                if isinstance(val, dict):
                    spec = dict(val)
                    spec.setdefault("id", str(key))
                    entries[str(key)] = spec
        elif isinstance(container, list):
            for item in container:
                if isinstance(item, dict):
                    aid = str(item.get("id") or item.get("name") or item.get("action") or "").strip()
                    if aid:
                        spec = dict(item)
                        spec.setdefault("id", aid)
                        entries[aid] = spec
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                aid = str(item.get("id") or item.get("name") or item.get("action") or "").strip()
                if aid:
                    spec = dict(item)
                    spec.setdefault("id", aid)
                    entries[aid] = spec

    return entries, ""


def _resolve_registry_action(name: str, registry: dict[str, dict[str, Any]]) -> tuple[str, dict[str, Any]] | None:
    """Resolve an action name or slash command strictly against loaded registry."""
    if not registry:
        return None
    needle = name.strip().lstrip("/").lower()
    if not needle:
        return None

    # 1. Exact ID match (case-insensitive)
    for aid, spec in registry.items():
        if aid.lower() == needle:
            return aid, spec

    # 2. Match explicit slash/aliases metadata declared in actions.json
    for aid, spec in registry.items():
        slash = str(spec.get("slash") or spec.get("command") or "").strip().lstrip("/").lower()
        if slash == needle:
            return aid, spec
        aliases = spec.get("aliases") or []
        if isinstance(aliases, list):
            if any(str(a).strip().lstrip("/").lower() == needle for a in aliases):
                return aid, spec

    # 3. Well-known slash hint match ONLY if that key actually exists in registry
    for candidate in SLASH_ALIAS_HINTS.get(needle, ()):
        for aid, spec in registry.items():
            if aid.lower() == candidate:
                return aid, spec

    return None


def _extract_param_names(spec: dict[str, Any]) -> list[str]:
    """Determine declared parameter names from an actions.json entry."""
    for key in ("args", "params", "parameters", "arguments", "arg_schema"):
        val = spec.get(key)
        if isinstance(val, dict):
            props = val.get("properties") if isinstance(val.get("properties"), dict) else val
            return [str(k) for k in props.keys()]
        if isinstance(val, list):
            names = []
            for item in val:
                if isinstance(item, str):
                    names.append(item)
                elif isinstance(item, dict) and item.get("name"):
                    names.append(str(item["name"]))
            if names:
                return names
    return []


def validate_action_request(
    raw_name: str,
    args_dict: dict[str, Any] | None,
    raw_tokens: list[str] | None,
    registry: dict[str, dict[str, Any]],
) -> tuple[bool, str, dict[str, Any], dict[str, Any], str]:
    """Validate an action request strictly against actions.json.

    Returns (valid, canonical_id, normalized_args, spec, error_message).
    """
    resolved = _resolve_registry_action(raw_name, registry)
    if resolved is None:
        available = ", ".join(sorted(registry.keys())) if registry else "none loaded"
        return (
            False,
            raw_name,
            {},
            {},
            f"Action '{raw_name}' is not permitted by {ACTIONS_JSON_PATH}. Allowed: {available}",
        )

    aid, spec = resolved
    normalized: dict[str, Any] = dict(args_dict) if isinstance(args_dict, dict) else {}
    arg_schema_top = spec.get("args") if isinstance(spec.get("args"), dict) else {}

    # Bind flag, key=value, and positional tokens from slash commands cleanly
    if raw_tokens:
        positional: list[str] = []
        for tok in raw_tokens:
            if tok.startswith("--") and len(tok) > 2:
                flag_name = tok[2:].replace("-", "_")
                if flag_name in arg_schema_top:
                    normalized[flag_name] = True
                    continue
            if "=" in tok and not tok.startswith(("/", "-")):
                k, v = tok.split("=", 1)
                k_clean = k.strip().replace("-", "_")
                if k_clean:
                    normalized[k_clean] = v.strip()
                    continue
            positional.append(tok)

        if positional:
            # Prefer non-boolean parameters when binding positional arguments
            all_params = _extract_param_names(spec)
            non_bool_params = [
                p
                for p in all_params
                if not (
                    isinstance(arg_schema_top.get(p), dict)
                    and arg_schema_top[p].get("type") == "bool_optional"
                )
            ]
            target_params = non_bool_params or all_params
            if len(target_params) == 1 and target_params[0] not in normalized:
                normalized[target_params[0]] = " ".join(positional)
            elif target_params:
                for idx, val in enumerate(positional):
                    if idx < len(target_params):
                        normalized.setdefault(target_params[idx], val)
            else:
                return (
                    False,
                    aid,
                    {},
                    spec,
                    f"Action '{aid}' does not accept extra arguments: {' '.join(positional)}",
                )

    # Validate against actions.json schema (values/enum/bool_optional/home_realpath/required)
    for key in ("args", "params", "parameters", "arguments", "arg_schema"):
        schema = spec.get(key)
        if not isinstance(schema, dict):
            continue
        req_list = schema.get("required") if isinstance(schema.get("required"), list) else []
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else schema

        if props:
            unknown = sorted(k for k in normalized.keys() if k not in props)
            if unknown:
                return (
                    False,
                    aid,
                    normalized,
                    spec,
                    f"Unknown argument(s) for '{aid}': {', '.join(unknown)}",
                )

        for req_name in req_list:
            if not str(normalized.get(req_name, "")).strip():
                return False, aid, normalized, spec, f"Missing required argument '{req_name}' for {aid}"

        if isinstance(props, dict):
            for pname, pspec in props.items():
                if not isinstance(pspec, dict):
                    continue
                if pspec.get("required") and (
                    pname not in normalized or not str(normalized.get(pname, "")).strip()
                ):
                    return False, aid, normalized, spec, f"Missing required argument '{pname}' for {aid}"
                if pname not in normalized:
                    continue

                ptype = str(pspec.get("type") or "")
                if ptype == "bool_optional":
                    raw_b = normalized[pname]
                    if isinstance(raw_b, bool):
                        pass
                    elif isinstance(raw_b, str) and raw_b.lower() in ("true", "1", "yes", "on"):
                        normalized[pname] = True
                    elif isinstance(raw_b, str) and raw_b.lower() in ("false", "0", "no", "off"):
                        normalized[pname] = False
                    else:
                        return (
                            False,
                            aid,
                            normalized,
                            spec,
                            f"Argument '{pname}' must be true or false for {aid}",
                        )
                elif ptype == "home_realpath":
                    if not isinstance(normalized[pname], str) or not normalized[pname].strip():
                        return False, aid, normalized, spec, f"Path argument '{pname}' cannot be empty."

                choices = pspec.get("values") or pspec.get("enum") or pspec.get("choices") or pspec.get("allowed")
                if isinstance(choices, list):
                    val_str = str(normalized[pname])
                    if val_str not in [str(c) for c in choices]:
                        return (
                            False,
                            aid,
                            normalized,
                            spec,
                            f"Invalid value '{val_str}' for '{pname}'. Allowed: {', '.join(str(c) for c in choices)}",
                        )

    return True, aid, normalized, spec, ""


def parse_slash_command(text: str) -> tuple[str, list[str]]:
    """Parse `/cmd arg1 arg2` safely without invoking a shell."""
    stripped = text.strip()
    if not stripped.startswith("/"):
        return "", []
    try:
        tokens = shlex.split(stripped)
    except ValueError:
        tokens = stripped.split()
    if not tokens:
        return "", []
    return tokens[0].lstrip("/"), tokens[1:]


def extract_k_ai_actions(text: str) -> list[dict[str, Any]]:
    """Extract all valid JSON objects containing `k_ai_action` from assistant output."""
    decoder = json.JSONDecoder()
    results: list[dict[str, Any]] = []
    idx = 0
    length = len(text)
    while idx < length:
        pos = text.find("{", idx)
        if pos == -1:
            break
        try:
            obj, end_pos = decoder.raw_decode(text, pos)
            if isinstance(obj, dict) and isinstance(obj.get("k_ai_action"), str):
                results.append(obj)
            idx = max(pos + 1, end_pos)
        except json.JSONDecodeError:
            idx = pos + 1
    return results


def normalize_tier_info(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize hardware/tier output from `/usr/bin/k-ai-detect --json`."""
    if not raw:
        return {
            "tierNum": 0,
            "tierBadge": "Tier: Detecting...",
            "tierBadgeHi": "टियर: जांच जारी...",
            "tierDetail": "Hardware profile unavailable",
            "recommendedModel": "",
        }

    raw_tier = raw.get("tier") if raw.get("tier") is not None else raw.get("tier_id", 0)
    tier_num = 0
    if isinstance(raw_tier, int):
        tier_num = raw_tier
    elif isinstance(raw_tier, str):
        low = raw_tier.lower()
        if "1" in low or "cloud" in low:
            tier_num = 1
        elif "2" in low or "3b" in low or "4b" in low:
            tier_num = 2
        elif "3" in low or "hybrid" in low:
            tier_num = 3

    default_labels = {
        1: ("Tier 1 • Cloud", "टियर 1 • क्लाउड"),
        2: ("Tier 2 • Local 3B–4B", "टियर 2 • लोकल 3B–4B"),
        3: ("Tier 3 • Local / Hybrid", "टियर 3 • लोकल / हाइब्रिड"),
    }
    en_label, hi_label = default_labels.get(
        tier_num,
        (
            str(raw.get("tier_label") or raw.get("label") or f"Tier {raw_tier}"),
            str(raw.get("tier_label") or raw.get("label") or f"टियर {raw_tier}"),
        ),
    )

    ram_gb = raw.get("ram_gib") or raw.get("ram_gb") or raw.get("total_ram_gb") or ""
    vram_gb = raw.get("vram_gib") or raw.get("vram_gb") or 0
    backend = raw.get("gpu_backend") or raw.get("backend") or raw.get("gpu") or ""
    model = str(raw.get("recommended_model") or raw.get("model") or "")
    detail_parts = []
    if ram_gb:
        detail_parts.append(f"{ram_gb} GiB RAM")
    if vram_gb:
        detail_parts.append(f"{vram_gb} GiB VRAM")
    if backend and str(backend) != "none":
        detail_parts.append(str(backend))
    if model:
        detail_parts.append(model)

    return {
        "tierNum": tier_num,
        "tierBadge": en_label,
        "tierBadgeHi": hi_label,
        "tierDetail": " • ".join(detail_parts) if detail_parts else str(raw.get("message") or raw.get("reason") or ""),
        "recommendedModel": model,
    }


def normalize_status_info(raw: dict[str, Any] | None, online: bool) -> dict[str, Any]:
    """Normalize engine status from `http://127.0.0.1:11435/v1/status`."""
    if not online or raw is None:
        return {
            "online": False,
            "state": "offline",
            "ramMb": 0,
            "ramText": "Engine Offline • Idle 0 MB",
            "ramTextHi": "इंजन ऑफ़लाइन • 0 MB RAM",
            "model": "",
            "provider": "",
            "cloudConfigured": False,
            "modelsCount": 0,
            "modelsDir": "",
        }

    model_loaded = bool(raw.get("model_loaded", False))
    model = str(raw.get("loaded_model") or raw.get("active_model") or raw.get("model") or "")
    backend = str(raw.get("backend") or "").lower()
    provider = str(raw.get("cloud_provider") or raw.get("provider") or "")
    cloud_ok = bool(
        raw.get("cloud_configured")
        or raw.get("api_key_configured")
        or raw.get("has_api_key")
        or False
    )
    avail = raw.get("available_models")
    try:
        models_count = int(raw.get("models_count") if raw.get("models_count") is not None else (len(avail) if isinstance(avail, list) else 0))
    except (TypeError, ValueError):
        models_count = 0
    models_dir = str(raw.get("models_dir") or "")
    local_enabled = bool(raw.get("local_enabled", True))

    ram_val = raw.get("rss_mb")
    if ram_val is None:
        ram_val = raw.get("ram_mb", raw.get("memory_mb", raw.get("idle_ram_mb", 0)))
    try:
        ram_mb = int(round(float(ram_val or 0)))
    except (TypeError, ValueError):
        ram_mb = 0

    state = "loaded" if model_loaded else ("cloud" if backend.startswith("cloud:") else "idle")
    if not model_loaded and ram_mb == 0:
        if cloud_ok and provider:
            en_txt = f"Cloud Ready ({provider}) • 0 MB"
            hi_txt = f"क्लाउड तैयार ({provider}) • 0 MB"
        elif local_enabled and models_count == 0:
            en_txt = "Idle • 0 MB (No GGUF model)"
            hi_txt = "आइडल • 0 MB (GGUF मॉडल नहीं)"
        else:
            en_txt = "Idle • 0 MB RAM"
            hi_txt = "आइडल • 0 MB RAM"
    elif model_loaded and model:
        en_txt = f"Loaded • {model} • {ram_mb} MB"
        hi_txt = f"लोड • {model} • {ram_mb} MB"
    else:
        en_txt = f"{state.title()} • {ram_mb} MB RAM"
        hi_txt = f"{state.title()} • {ram_mb} MB RAM"

    return {
        "online": True,
        "state": state,
        "ramMb": ram_mb,
        "ramText": en_txt,
        "ramTextHi": hi_txt,
        "model": model,
        "provider": provider,
        "cloudConfigured": cloud_ok,
        "modelsCount": models_count,
        "modelsDir": models_dir,
    }


def normalize_voice_info(
    http_raw: dict[str, Any] | None,
    cli_raw: dict[str, Any] | None,
    *,
    online: bool,
    socket_active: bool = False,
) -> dict[str, Any]:
    """Normalize voice status from `k-ai-voice` `/v1/voice/status` and `kushagra-voice-models`."""
    installed = []
    if isinstance(http_raw, dict) and isinstance(http_raw.get("installed_models"), list):
        installed = http_raw["installed_models"]
    elif isinstance(cli_raw, dict) and isinstance(cli_raw.get("installed_models"), list):
        installed = cli_raw["installed_models"]

    asr_ready = any(isinstance(m, dict) and m.get("role") == "asr" for m in installed)
    tts_ready = any(isinstance(m, dict) and m.get("role") == "tts" for m in installed)
    models_loaded = bool(http_raw.get("models_loaded", False)) if isinstance(http_raw, dict) else False
    try:
        rss_mb = int(round(float((http_raw or {}).get("rss_mb", 0) or 0)))
    except (TypeError, ValueError):
        rss_mb = 0

    available = online or socket_active
    if not available and not installed:
        return {
            "online": False,
            "asrReady": False,
            "ttsReady": False,
            "textEn": "Voice: Offline",
            "textHi": "वॉइस: ऑफ़लाइन",
        }

    if models_loaded and rss_mb > 0:
        stage = str((http_raw or {}).get("active_stage") or "active").upper()
        return {
            "online": True,
            "asrReady": asr_ready,
            "ttsReady": tts_ready,
            "textEn": f"Voice: {stage} · {rss_mb} MB",
            "textHi": f"वॉइस: {stage} · {rss_mb} MB",
        }

    if not asr_ready and not tts_ready:
        return {
            "online": available,
            "asrReady": False,
            "ttsReady": False,
            "textEn": "Voice: No model (0 MB)",
            "textHi": "वॉइस: मॉडल नहीं (0 MB)",
        }

    caps = "+".join(part for part, ok in (("STT", asr_ready), ("TTS", tts_ready)) if ok)
    return {
        "online": available,
        "asrReady": asr_ready,
        "ttsReady": tts_ready,
        "textEn": f"Voice: {caps} Idle (0 MB)",
        "textHi": f"वॉइस: {caps} तैयार (0 MB)",
    }


def normalize_rag_info(raw: dict[str, Any] | None, online: bool) -> dict[str, Any]:
    """Normalize local RAG daemon status from `http://127.0.0.1:11437/v1/status`."""
    if not online or raw is None:
        return {
            "online": False,
            "docsCount": 0,
            "chunksCount": 0,
            "vectorReady": False,
            "indexingActive": False,
            "indexingPaused": False,
            "textEn": "Docs: Offline",
            "textHi": "डॉक्यूमेंट्स: ऑफ़लाइन",
        }

    docs_cnt = int(raw.get("documents_count") or 0)
    chunks_cnt = int(raw.get("chunks_count") or 0)
    vec_ready = bool(raw.get("vector_ready", False))
    idx_active = bool(raw.get("indexing_active", False))
    idx_paused = bool(raw.get("indexing_paused", False))

    if idx_active:
        en_txt = f"Docs: Indexing ({docs_cnt})"
        hi_txt = f"डॉक्यूमेंट्स: इंडेक्सिंग ({docs_cnt})"
    elif idx_paused:
        en_txt = f"Docs: {docs_cnt} (Battery paused)"
        hi_txt = f"डॉक्यूमेंट्स: {docs_cnt} (बैटरी पर रुका)"
    elif docs_cnt == 0:
        en_txt = "Docs: 0 indexed"
        hi_txt = "डॉक्यूमेंट्स: 0 इंडेक्स"
    else:
        mode = "Hybrid" if vec_ready else "FTS5"
        en_txt = f"Docs: {docs_cnt} ({mode})"
        hi_txt = f"डॉक्यूमेंट्स: {docs_cnt} ({mode})"

    return {
        "online": True,
        "docsCount": docs_cnt,
        "chunksCount": chunks_cnt,
        "vectorReady": vec_ready,
        "indexingActive": idx_active,
        "indexingPaused": idx_paused,
        "textEn": en_txt,
        "textHi": hi_txt,
    }


def _http_get_json(url: str, timeout: float = 2.5) -> tuple[bool, dict[str, Any] | None]:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return False, None
            body = resp.read().decode("utf-8", errors="replace")
            data = json.loads(body) if body.strip() else {}
            return True, data if isinstance(data, dict) else {}
    except Exception:
        return False, None


def _http_post_json(
    url: str,
    payload: dict[str, Any],
    timeout: float = 30.0,
) -> tuple[int, dict[str, Any] | None, str]:
    """POST JSON payload and return `(http_status, parsed_dict, err_msg)` cleanly."""
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(raw) if raw.strip() else {}
            return int(resp.status), parsed if isinstance(parsed, dict) else {}, ""
    except urllib.error.HTTPError as exc:
        err_body = ""
        parsed_err: dict[str, Any] | None = None
        try:
            err_body = exc.read().decode("utf-8", errors="replace").strip()
            if err_body:
                obj = json.loads(err_body)
                if isinstance(obj, dict):
                    parsed_err = obj
        except Exception:
            pass
        msg = (
            str(parsed_err.get("error"))
            if parsed_err and parsed_err.get("error")
            else (err_body or f"HTTP {exc.code}: {exc.reason}")
        )
        return int(exc.code), parsed_err, msg
    except (urllib.error.URLError, ConnectionRefusedError, OSError) as exc:
        return 0, None, str(exc)
    except Exception as exc:
        return -1, None, str(exc)


def _try_start_user_unit(unit_name: str) -> bool:
    """Best-effort non-shell systemd user unit activation."""
    if not shutil.which("systemctl"):
        return False
    try:
        res = subprocess.run(
            ["systemctl", "--user", "start", unit_name],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=4,
            check=False,
        )
        return res.returncode == 0
    except Exception:
        return False


def _is_user_unit_active(unit_name: str) -> bool:
    if not shutil.which("systemctl"):
        return False
    try:
        res = subprocess.run(
            ["systemctl", "--user", "is-active", "--quiet", unit_name],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
            check=False,
        )
        return res.returncode == 0
    except Exception:
        return False


def _clean_text_for_tts(text: str) -> str:
    """Strip action JSON blocks and markdown formatting noise before Kokoro TTS."""
    cleaned = re.sub(r"\{[^{}]*\"k_ai_action\"[^{}]*\}", "", text)
    cleaned = re.sub(r"```[\s\S]*?```", "", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:1600]


def _detect_tts_lang(text: str, prefer_hindi: bool) -> str:
    """Return 'hi' when Devanagari text is present or Hindi is preferred with non-ASCII text."""
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "hi"
    return "hi" if (prefer_hindi and not text.isascii()) else "en"


def load_study_mode_prompt() -> str:
    """Load byte-stable offline Socratic Tutor (Study Mode) system prompt without frontmatter."""
    for cand in STUDY_MODE_PATHS:
        if not cand.is_file():
            continue
        try:
            raw = cand.read_text(encoding="utf-8").replace("\r\n", "\n")
        except OSError:
            continue
        if raw.startswith("---\n"):
            end_idx = raw.find("\n---\n", 4)
            if end_idx != -1:
                raw = raw[end_idx + 5 :]
        body = raw.strip()
        if body:
            return body
    return (
        "You are Ai साथी (SATHI) running in Kushagra OS Offline Study Mode (Socratic Tutor). "
        "Teach via one focused Socratic question at a time, run a 3-5 question diagnostic, "
        "track a 0-5 ASCII skill map, and never give away answers prematurely."
    )


def _build_system_prompt(
    is_hindi: bool,
    registry: dict[str, dict[str, Any]],
    *,
    has_rag_sources: bool = False,
    study_mode: bool = False,
    study_prompt: str = "",
) -> str:
    actions_desc = ", ".join(f"{aid}" for aid in sorted(registry.keys())) or "none"
    lang_hint = (
        "Prefer clear Hindi (Devanagari) unless the user writes in English or Hinglish."
        if is_hindi
        else "Respond in the same language/script as the user (English, Hindi Devanagari, or Hinglish)."
    )
    rag_hint = (
        " Local document excerpts from ~/Documents and ~/Notes are provided below; ground answers in them "
        "and cite supporting passages inline using [filename · p.N]."
        if has_rag_sources
        else ""
    )
    if study_mode:
        # Keep the Socratic Tutor Study Mode prompt strictly first as a byte-stable KV-cache prefix
        # for llama.cpp --cache-reuse 256; append variable runtime hints only after the separator.
        stable_prefix = (study_prompt or load_study_mode_prompt()).strip()
        runtime_tail = (
            f"{lang_hint}{rag_hint} "
            f"Allowed system actions in registry ({ACTIONS_JSON_PATH}): [{actions_desc}]. "
            "If the user explicitly requests a system action from that registry, propose it ONLY as a JSON object "
            'like {"k_ai_action": "<action_id>", "args": {...}} and wait for explicit user approval. '
            "Never claim an action has already run."
        )
        return f"{stable_prefix}\n\n---\nRuntime Context:\n{runtime_tail}"
    return (
        "You are Ai साथी, the privacy-first desktop assistant of Kushagra OS (Fedora Atomic Kinoite 45, "
        "KDE Plasma 6 Wayland). "
        f"{lang_hint} Be concise, truthful, and technically accurate.{rag_hint} "
        "NEVER fabricate file paths, package names, or command outputs. "
        f"Allowed system actions in registry ({ACTIONS_JSON_PATH}): [{actions_desc}]. "
        "If the user asks to perform a system action from that registry, propose it ONLY as a JSON object "
        'like {"k_ai_action": "<action_id>", "args": {...}} and wait for explicit user approval. '
        "Never claim an action has already run."
    )


class StatusWorker(QThread):
    """Non-blocking poller for k-ai-detect, k-ai-engine, k-ai-voice, and k-ai-ragd."""

    statusReady = pyqtSignal(dict, dict, dict, dict)

    def __init__(
        self,
        preview_mode: bool = False,
        include_voice_http: bool = False,
        allow_autostart: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.preview_mode = preview_mode
        self.include_voice_http = include_voice_http
        self.allow_autostart = allow_autostart

    def run(self) -> None:
        if self.preview_mode:
            tier = normalize_tier_info(
                {
                    "tier": 2,
                    "ram_gb": 8,
                    "backend": "Vulkan",
                    "recommended_model": "qwen2.5-3b-instruct",
                }
            )
            status = normalize_status_info(
                {"state": "idle", "ram_mb": 0, "model_loaded": False, "cloud_configured": False},
                online=True,
            )
            voice = normalize_voice_info(
                {
                    "models_loaded": False,
                    "rss_mb": 0.0,
                    "installed_models": [
                        {"id": "whisper-hindi-small-ft", "role": "asr"},
                        {"id": "kokoro-82m-q8-onnx", "role": "tts"},
                    ],
                },
                None,
                online=True,
                socket_active=True,
            )
            rag = normalize_rag_info(
                {
                    "status": "ok",
                    "documents_count": 3,
                    "chunks_count": 24,
                    "vector_ready": True,
                    "indexing_active": False,
                    "indexing_paused": False,
                },
                online=True,
            )
            self.statusReady.emit(tier, status, voice, rag)
            return

        raw_detect = None
        detect_bin = "/usr/bin/k-ai-detect"
        if not os.path.exists(detect_bin):
            detect_bin = shutil.which("k-ai-detect") or ""
        if detect_bin:
            try:
                res = subprocess.run(
                    [detect_bin, "--json"],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=4,
                    check=False,
                )
                if res.returncode == 0 and res.stdout.strip():
                    parsed = json.loads(res.stdout)
                    if isinstance(parsed, dict):
                        raw_detect = parsed
            except Exception:
                pass

        # Engine status: query HTTP only when k-ai-engine.service is already running;
        # otherwise use zero-wakeup CLI status so polling never wakes 127.0.0.1:11435.
        engine_sock_active = _is_user_unit_active("k-ai-engine.socket")
        engine_svc_active = _is_user_unit_active("k-ai-engine.service")
        if not engine_sock_active and self.allow_autostart:
            if _try_start_user_unit("k-ai-engine.socket"):
                engine_sock_active = _is_user_unit_active("k-ai-engine.socket")

        online = False
        raw_status = None
        if engine_svc_active:
            online, raw_status = _http_get_json(f"{ENGINE_BASE_URL}/v1/status", timeout=2.5)
        if raw_status is None:
            engine_bin = "/usr/bin/k-ai-engine"
            if not os.path.exists(engine_bin):
                engine_bin = shutil.which("k-ai-engine") or ""
            if engine_bin:
                try:
                    eres = subprocess.run(
                        [engine_bin, "status", "--json"],
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        text=True,
                        timeout=4,
                        check=False,
                    )
                    if eres.returncode == 0 and eres.stdout.strip():
                        parsed_e = json.loads(eres.stdout)
                        if isinstance(parsed_e, dict):
                            raw_status = parsed_e
                            online = bool(engine_svc_active or engine_sock_active)
                except Exception:
                    pass

        # RAG daemon status: keep 0 MB idle via CLI --status unless k-ai-ragd.service is active
        rag_sock_active = _is_user_unit_active("k-ai-ragd.socket")
        rag_svc_active = _is_user_unit_active("k-ai-ragd.service")
        if not rag_sock_active and self.allow_autostart:
            if _try_start_user_unit("k-ai-ragd.socket"):
                rag_sock_active = _is_user_unit_active("k-ai-ragd.socket")

        rag_online = False
        raw_rag = None
        if rag_svc_active:
            rag_online, raw_rag = _http_get_json(f"{RAG_BASE_URL}/v1/status", timeout=2.0)
            if not rag_online:
                rag_online, raw_rag = _http_get_json(f"{RAG_BASE_URL}/health", timeout=1.5)
        if raw_rag is None:
            rag_bin = "/usr/libexec/k-ai-ragd"
            if not os.path.exists(rag_bin):
                rag_bin = shutil.which("k-ai-ragd") or ""
            if rag_bin:
                try:
                    rres = subprocess.run(
                        [rag_bin, "--status", "--json"],
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        text=True,
                        timeout=4,
                        check=False,
                    )
                    if rres.returncode == 0 and rres.stdout.strip():
                        parsed_r = json.loads(rres.stdout)
                        if isinstance(parsed_r, dict):
                            raw_rag = parsed_r
                            rag_online = bool(rag_svc_active or rag_sock_active)
                except Exception:
                    pass

        # Voice status: avoid waking socket-activated 0 MB k-ai-voice.service unless
        # already active or no systemd socket is managing it.
        cli_voice = None
        vmod_bin = "/usr/bin/kushagra-voice-models"
        if not os.path.exists(vmod_bin):
            vmod_bin = shutil.which("kushagra-voice-models") or ""
        if vmod_bin:
            try:
                vres = subprocess.run(
                    [vmod_bin, "status", "--json"],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=3,
                    check=False,
                )
                if vres.returncode == 0 and vres.stdout.strip():
                    parsed_v = json.loads(vres.stdout)
                    if isinstance(parsed_v, dict):
                        cli_voice = parsed_v
            except Exception:
                pass

        socket_active = _is_user_unit_active("k-ai-voice.socket")
        service_active = _is_user_unit_active("k-ai-voice.service")
        if not socket_active and self.allow_autostart:
            if _try_start_user_unit("k-ai-voice.socket"):
                socket_active = _is_user_unit_active("k-ai-voice.socket")

        voice_online = False
        raw_voice = None
        if service_active or (not socket_active and self.include_voice_http):
            voice_online, raw_voice = _http_get_json(f"{VOICE_BASE_URL}/v1/voice/status", timeout=2.0)
            if not voice_online:
                voice_online, raw_voice = _http_get_json(f"{VOICE_BASE_URL}/health", timeout=1.5)

        self.statusReady.emit(
            normalize_tier_info(raw_detect),
            normalize_status_info(raw_status, online),
            normalize_voice_info(raw_voice, cli_voice, online=voice_online, socket_active=socket_active),
            normalize_rag_info(raw_rag, rag_online),
        )


class VoiceCaptureWorker(QThread):
    """Non-blocking Push-to-Talk microphone capture + `k-ai-voice` STT worker."""

    liveStatus = pyqtSignal(str)
    levelReady = pyqtSignal(float)
    transcriptReady = pyqtSignal(bool, str, str, str)  # ok, text, err_code, err_msg

    def __init__(self, lang: str = "auto", preview_mode: bool = False, parent=None):
        super().__init__(parent)
        self.lang = lang
        self.preview_mode = preview_mode
        self._stop_event = threading.Event()

    def stop_capture(self) -> None:
        self._stop_event.set()

    def _call_stt(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any] | None, str]:
        code, data, err = _http_post_json(f"{VOICE_BASE_URL}/v1/voice/stt", payload, timeout=180.0)
        if code == 0 and _try_start_user_unit("k-ai-voice.socket"):
            self.msleep(350)
            code, data, err = _http_post_json(f"{VOICE_BASE_URL}/v1/voice/stt", payload, timeout=180.0)
        return code, data, err

    def run(self) -> None:
        if self.preview_mode:
            t0 = time.monotonic()
            while not self._stop_event.wait(timeout=0.09):
                el = time.monotonic() - t0
                self.levelReady.emit(round(0.28 + 0.56 * abs(math.sin(el * 5.2)), 3))
                self.liveStatus.emit(f"Listening (Preview · {self.lang}) {el:.1f}s...")
                if el >= 3.0:
                    break
            self.levelReady.emit(0.0)
            self.liveStatus.emit("Transcribing Hindi/Hinglish (Preview)...")
            self.msleep(250)
            self.transcriptReady.emit(True, "मेरा सिस्टम हेल्थ और नेटवर्क जांचें", "", "")
            return

        pw_record = shutil.which("pw-record") or "/usr/bin/pw-record"
        has_pw_record = os.path.isfile(pw_record) and os.access(pw_record, os.X_OK)

        if not has_pw_record:
            self.liveStatus.emit("Capturing 5s audio via k-ai-voice...")
            code, data, err = self._call_stt({"record_seconds": 5.0, "lang": self.lang})
            if code == 200 and data and data.get("ok"):
                self.transcriptReady.emit(True, str(data.get("text", "")).strip(), "", "")
            else:
                err_code = str((data or {}).get("code") or ("voice_offline" if code == 0 else "voice_error"))
                self.transcriptReady.emit(False, "", err_code, err or "Voice STT failed.")
            return

        tmp_dir = Path(tempfile.mkdtemp(prefix="k-ai-ptt-"))
        proc: subprocess.Popen[bytes] | None = None
        try:
            os.chmod(tmp_dir, 0o700)
            wav_path = tmp_dir / "ptt_16k.wav"
            proc = subprocess.Popen(
                [pw_record, "--format", "s16", "--rate", "16000", "--channels", "1", str(wav_path)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )

            t0 = time.monotonic()
            prev_size = 44
            while not self._stop_event.wait(timeout=0.09):
                if proc.poll() is not None:
                    stderr_txt = ""
                    if proc.stderr is not None:
                        stderr_txt = proc.stderr.read().decode("utf-8", errors="replace").strip()
                    self.transcriptReady.emit(
                        False,
                        "",
                        "capture_failed",
                        stderr_txt or f"pw-record exited early (code {proc.returncode})",
                    )
                    return

                elapsed = time.monotonic() - t0
                speech_hint = ""
                lvl = 0.08
                try:
                    if wav_path.is_file():
                        sz = wav_path.stat().st_size
                        if sz > prev_size + 512:
                            with open(wav_path, "rb") as wf:
                                wf.seek(max(44, sz - 4096))
                                raw = wf.read(4096)
                            cnt = len(raw) // 2
                            if cnt > 0:
                                samples = struct.unpack(f"<{cnt}h", raw[: cnt * 2])
                                peak = max(abs(s) for s in samples)
                                lvl = min(1.0, max(0.08, peak / 9000.0))
                                if peak >= 450:
                                    speech_hint = " · Voice active"
                        prev_size = sz
                except OSError:
                    pass

                self.levelReady.emit(lvl)
                self.liveStatus.emit(f"Listening ({self.lang}) · {elapsed:.1f}s{speech_hint}")
                if elapsed >= PTT_MAX_SECONDS:
                    break

            self.levelReady.emit(0.0)

            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
                try:
                    proc.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                    try:
                        proc.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=1.0)

            if not wav_path.is_file() or wav_path.stat().st_size <= 44:
                self.transcriptReady.emit(False, "", "empty_audio", "No microphone audio captured.")
                return

            self.liveStatus.emit("Transcribing Hindi / Hinglish...")
            code, data, err = self._call_stt({"audio_path": str(wav_path), "lang": self.lang})
            if code == 200 and data and data.get("ok"):
                self.transcriptReady.emit(True, str(data.get("text", "")).strip(), "", "")
            else:
                err_code = str((data or {}).get("code") or ("voice_offline" if code == 0 else "voice_error"))
                self.transcriptReady.emit(False, "", err_code, err or "Voice transcription failed.")
        except Exception as exc:
            self.transcriptReady.emit(False, "", "voice_error", str(exc))
        finally:
            if proc is not None:
                if proc.poll() is None:
                    proc.kill()
                    try:
                        proc.wait(timeout=1.0)
                    except Exception:
                        pass
                if proc.stderr is not None:
                    try:
                        proc.stderr.close()
                    except Exception:
                        pass
            shutil.rmtree(tmp_dir, ignore_errors=True)


class VoiceTtsWorker(QThread):
    """Non-blocking Kokoro / Indic Parler TTS playback worker via `k-ai-voice`."""

    finishedTts = pyqtSignal(bool, str, str)  # ok, err_code, err_msg

    def __init__(self, text: str, lang: str = "en", preview_mode: bool = False, parent=None):
        super().__init__(parent)
        self.text = text
        self.lang = lang if lang in ("en", "hi") else "en"
        self.preview_mode = preview_mode

    def run(self) -> None:
        if self.preview_mode:
            self.msleep(300)
            self.finishedTts.emit(True, "", "")
            return

        payload = {
            "text": self.text,
            "lang": self.lang,
            "voice": "kokoro",
            "play": True,
        }
        code, data, err = _http_post_json(f"{VOICE_BASE_URL}/v1/voice/tts", payload, timeout=120.0)
        if code == 0 and _try_start_user_unit("k-ai-voice.socket"):
            self.msleep(350)
            code, data, err = _http_post_json(f"{VOICE_BASE_URL}/v1/voice/tts", payload, timeout=120.0)

        if code == 200 and data and data.get("ok"):
            self.finishedTts.emit(True, "", "")
        else:
            err_code = str((data or {}).get("code") or ("voice_offline" if code == 0 else "tts_error"))
            self.finishedTts.emit(False, err_code, err or "Voice TTS failed.")


class ChatWorker(QThread):
    """Non-blocking streaming/non-streaming client for local k-ai-engine (+ optional RAG)."""

    ragSourcesReady = pyqtSignal(str, list, str)  # msg_id, citations, notice
    chunkReceived = pyqtSignal(str, str)  # msg_id, delta_text
    finishedReply = pyqtSignal(str, str, bool, str)  # msg_id, full_text, ok, err

    def __init__(
        self,
        msg_id: str,
        messages: list[dict[str, str]],
        model_hint: str = "",
        ask_my_docs: bool = False,
        rag_query: str = "",
        is_hindi: bool = False,
        actions_registry: dict[str, dict[str, Any]] | None = None,
        attached_doc_paths: list[str] | None = None,
        study_mode: bool = False,
        study_prompt: str = "",
        preview_mode: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.msg_id = msg_id
        self.messages = [dict(m) for m in messages]
        self.model_hint = model_hint
        self.ask_my_docs = ask_my_docs
        self.rag_query = rag_query.strip()
        self.is_hindi = is_hindi
        self.actions_registry = actions_registry or {}
        self.attached_doc_paths = list(attached_doc_paths or [])
        self.study_mode = study_mode
        self.study_prompt = study_prompt
        self.preview_mode = preview_mode
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def _query_rag(self) -> tuple[list[dict[str, Any]], str]:
        if self.preview_mode:
            demo_cites = [
                {
                    "filename": "kushagra-notes.pdf",
                    "page": 2,
                    "path": "~/Documents/kushagra-notes.pdf",
                    "snippet": "Sample verified excerpt from Kushagra OS local document RAG store.",
                    "score": 0.032,
                    "label": "kushagra-notes.pdf · p.2",
                }
            ]
            return demo_cites, ""

        payload = {"query": self.rag_query, "top_k": 4}
        code, data, err = _http_post_json(f"{RAG_BASE_URL}/v1/query", payload, timeout=20.0)
        if code == 0 and (_try_start_user_unit("k-ai-ragd.socket") or _try_start_user_unit("k-ai-ragd.service")):
            self.msleep(600)
            code, data, err = _http_post_json(f"{RAG_BASE_URL}/v1/query", payload, timeout=20.0)

        if code != 200 or not isinstance(data, dict):
            return [], f"Local Docs RAG unavailable ({err or 'offline'}); answering without local docs."

        raw_results = data.get("results") or []
        citations: list[dict[str, Any]] = []
        seen_keys: set[tuple[str, int]] = set()
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            fpath = str(item.get("path") or "")
            fname = str(item.get("filename") or (Path(fpath).name if fpath else "doc"))
            try:
                page = int(item.get("page") or 1)
            except (TypeError, ValueError):
                page = 1
            snippet = str(item.get("snippet") or "").strip()
            key = (fpath or fname, page)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            citations.append(
                {
                    "filename": fname,
                    "page": page,
                    "path": fpath,
                    "snippet": snippet,
                    "score": item.get("score", 0.0),
                    "label": f"{fname} · p.{page}",
                }
            )

        if not citations:
            return [], "No matching passages in indexed ~/Documents or ~/Notes (try /rag_reindex incremental)."
        return citations, ""

    def _post_chat(self, url: str, payload: dict[str, Any]) -> tuple[str, str]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "Accept": "text/event-stream, application/json"},
            method="POST",
        )
        full_parts: list[str] = []
        with urllib.request.urlopen(req, timeout=120) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/event-stream" in ctype:
                while not self._cancelled:
                    raw_line = resp.readline()
                    if not raw_line:
                        break
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line or line.startswith(":"):
                        continue
                    if line.startswith("data:"):
                        chunk_str = line[5:].strip()
                        if chunk_str == "[DONE]":
                            break
                        try:
                            chunk_obj = json.loads(chunk_str)
                        except json.JSONDecodeError:
                            continue
                        delta = ""
                        choices = chunk_obj.get("choices")
                        if isinstance(choices, list) and choices:
                            c0 = choices[0] if isinstance(choices[0], dict) else {}
                            delta_obj = c0.get("delta") or c0.get("message") or {}
                            if isinstance(delta_obj, dict):
                                delta = str(delta_obj.get("content") or "")
                            elif isinstance(c0.get("text"), str):
                                delta = c0["text"]
                        elif isinstance(chunk_obj.get("delta"), str):
                            delta = chunk_obj["delta"]
                        elif isinstance(chunk_obj.get("content"), str):
                            delta = chunk_obj["content"]
                        if delta:
                            full_parts.append(delta)
                            self.chunkReceived.emit(self.msg_id, delta)
                return "".join(full_parts), ""

            body = resp.read().decode("utf-8", errors="replace")
            obj = json.loads(body) if body.strip() else {}
            text = ""
            if isinstance(obj, dict):
                choices = obj.get("choices")
                if isinstance(choices, list) and choices and isinstance(choices[0], dict):
                    msg = choices[0].get("message") or {}
                    text = str(msg.get("content") or choices[0].get("text") or "")
                if not text:
                    text = str(
                        obj.get("reply")
                        or obj.get("content")
                        or obj.get("response")
                        or obj.get("text")
                        or ""
                    )
            if text:
                self.chunkReceived.emit(self.msg_id, text)
            return text, ""

    def _read_attached_docs(self) -> list[dict[str, Any]]:
        if not self.attached_doc_paths:
            return []
        if self.preview_mode:
            return [
                {
                    "filename": Path(p.lstrip("~/")).name or p,
                    "page": 1,
                    "path": p,
                    "snippet": f"Preview excerpt attached from {p}.",
                    "score": 1.0,
                    "label": f"{Path(p.lstrip('~/')).name or p} · @doc",
                }
                for p in self.attached_doc_paths
            ]
        home_real = os.path.realpath(str(Path.home()))
        cites: list[dict[str, Any]] = []
        for raw_p in self.attached_doc_paths[:4]:
            try:
                real_p = os.path.realpath(raw_p)
                if os.path.commonpath([home_real, real_p]) != home_real or not os.path.isfile(real_p):
                    continue
                p_obj = Path(real_p)
                excerpt = ""
                if p_obj.suffix.lower() in TEXT_DOC_EXTS:
                    excerpt = p_obj.read_text(encoding="utf-8", errors="replace")[:1800].strip()
                else:
                    try:
                        import rag_parsers  # type: ignore[import-not-found]
                        pages = rag_parsers.extract_document(p_obj)
                        if pages:
                            excerpt = "\n".join(pg[1] for pg in pages[:2])[:1800].strip()
                    except Exception:
                        excerpt = f"(Attached file: {p_obj.name}; enable Ask My Docs / reindex for full PDF/DOCX parsing.)"
                cites.append({
                    "filename": p_obj.name,
                    "page": 1,
                    "path": real_p,
                    "snippet": excerpt or f"Attached file: {p_obj.name}",
                    "score": 1.0,
                    "label": f"{p_obj.name} · @doc",
                })
            except OSError:
                continue
        return cites

    def run(self) -> None:
        citations: list[dict[str, Any]] = []
        attached_cites = self._read_attached_docs()
        if attached_cites:
            citations.extend(attached_cites)
        if self.ask_my_docs and self.rag_query:
            rag_cites, rag_notice = self._query_rag()
            citations.extend(rag_cites)
            if citations:
                self.ragSourcesReady.emit(self.msg_id, citations, rag_notice)
            elif rag_notice:
                self.ragSourcesReady.emit(self.msg_id, [], rag_notice)
        elif citations:
            self.ragSourcesReady.emit(self.msg_id, citations, "")

        if citations and not self.preview_mode:
            excerpts = "\n\n".join(
                f"[{idx}] {c['filename']} · p.{c['page']} ({c['path']}):\n{c['snippet']}"
                for idx, c in enumerate(citations, start=1)
            )
            if self.messages and self.messages[0].get("role") == "system":
                self.messages[0]["content"] = _build_system_prompt(
                    self.is_hindi,
                    self.actions_registry,
                    has_rag_sources=True,
                    study_mode=self.study_mode,
                    study_prompt=self.study_prompt,
                )
            if self.messages and self.messages[-1].get("role") == "user":
                orig_q = self.messages[-1]["content"]
                self.messages[-1]["content"] = (
                    f"Local Document Excerpts (~/Documents & ~/Notes):\n{excerpts}\n\n"
                    f"User Question: {orig_q}"
                )

        if self.preview_mode:
            mode_prefix = (
                "Study Mode (Socratic Tutor) preview active: "
                if self.study_mode
                else "Preview mode active (local k-ai-engine not queried). "
            )
            demo = (
                mode_prefix
                + (
                    "Grounded with preview local document citation [kushagra-notes.pdf · p.2]. "
                    if citations
                    else ""
                )
                + (
                    "Want a quick answer, or should I actually teach you this properly?"
                    if self.study_mode
                    else "Try `/health`, `/study`, `/rag_reindex incremental`, `/voice_model_pull recommended`, or Push-to-Talk Mic."
                )
            )
            self.chunkReceived.emit(self.msg_id, demo)
            self.finishedReply.emit(self.msg_id, demo, True, "")
            return

        payload: dict[str, Any] = {"messages": self.messages, "stream": True}
        if self.model_hint:
            payload["model"] = self.model_hint

        last_err = ""
        for attempt in range(2):
            try:
                text, _ = self._post_chat(f"{ENGINE_BASE_URL}/v1/chat/completions", payload)
                if self._cancelled:
                    self.finishedReply.emit(self.msg_id, text, False, "Cancelled")
                else:
                    self.finishedReply.emit(self.msg_id, text, True, "")
                return
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    try:
                        text, _ = self._post_chat(f"{ENGINE_BASE_URL}/v1/chat", payload)
                        self.finishedReply.emit(self.msg_id, text, True, "")
                        return
                    except Exception as inner_exc:
                        last_err = str(inner_exc)
                        break
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="replace").strip()
                except Exception:
                    pass
                last_err = f"Engine HTTP {exc.code}: {err_body or exc.reason}"
                break
            except (urllib.error.URLError, ConnectionRefusedError, OSError) as exc:
                last_err = f"K-AI engine offline on 127.0.0.1:11435 ({exc})"
                if attempt == 0:
                    _try_start_user_unit("k-ai-engine.service")
                    self.msleep(600)
                    continue
            except Exception as exc:
                last_err = str(exc)
                break

        self.finishedReply.emit(self.msg_id, "", False, last_err)


class BrokerWorker(QThread):
    """Non-blocking executor running `k-ai-broker --approved` ONLY after click."""

    finishedAction = pyqtSignal(str, bool, str)

    def __init__(
        self,
        card_id: str,
        action_id: str,
        args_dict: dict[str, Any],
        preview_mode: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.card_id = card_id
        self.action_id = action_id
        self.args_dict = args_dict
        self.preview_mode = preview_mode

    def run(self) -> None:
        if self.preview_mode:
            self.msleep(350)
            self.finishedAction.emit(
                self.card_id,
                True,
                f"[Preview] Would invoke: k-ai-broker --approved for '{self.action_id}' with {json.dumps(self.args_dict)}",
            )
            return

        broker_bin = "/usr/libexec/k-ai-broker"
        if not os.path.exists(broker_bin):
            broker_bin = shutil.which("k-ai-broker") or ""
        if not broker_bin:
            self.finishedAction.emit(
                self.card_id, False, "Missing executable: /usr/libexec/k-ai-broker"
            )
            return

        help_txt = ""
        try:
            hres = subprocess.run(
                [broker_bin, "--help"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            help_txt = (hres.stdout or "") + "\n" + (hres.stderr or "")
        except Exception:
            pass

        use_args_json = ("--args-json" in help_txt) or ("--args " not in help_txt and "--args\n" not in help_txt)
        cmd = [
            broker_bin,
            "--approved",
            "--action",
            self.action_id,
            "--args-json" if use_args_json else "--args",
            json.dumps(self.args_dict, ensure_ascii=False),
        ]

        try:
            res = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=600,
                check=False,
            )
            raw_stdout = (res.stdout or "").strip()
            raw_stderr = (res.stderr or "").strip()
            display_parts: list[str] = []
            if raw_stdout:
                try:
                    parsed = json.loads(raw_stdout)
                    if isinstance(parsed, dict):
                        if parsed.get("stdout"):
                            display_parts.append(str(parsed["stdout"]).strip())
                        if parsed.get("stderr"):
                            display_parts.append(str(parsed["stderr"]).strip())
                        if parsed.get("error"):
                            display_parts.append(str(parsed["error"]).strip())
                        if not display_parts and parsed.get("status"):
                            display_parts.append(f"status: {parsed['status']}")
                    else:
                        display_parts.append(raw_stdout)
                except json.JSONDecodeError:
                    display_parts.append(raw_stdout)
            if raw_stderr:
                display_parts.append(raw_stderr)

            combined = "\n".join(part for part in display_parts if part)
            if res.returncode == 0:
                self.finishedAction.emit(
                    self.card_id, True, combined or f"Action '{self.action_id}' succeeded."
                )
            else:
                self.finishedAction.emit(
                    self.card_id,
                    False,
                    combined or f"k-ai-broker exited with code {res.returncode}",
                )
        except subprocess.TimeoutExpired:
            self.finishedAction.emit(self.card_id, False, "Action timed out after 600s.")
        except OSError as exc:
            self.finishedAction.emit(self.card_id, False, f"Broker launch failed: {exc}")


class OcrWorker(QThread):
    """Non-blocking worker invoking on-demand `k-ai-ocr --json` ONLY on click."""

    finishedOcr = pyqtSignal(bool, str, bool, str)  # ok, text, cancelled, err

    def __init__(self, preview_mode: bool = False, parent=None):
        super().__init__(parent)
        self.preview_mode = preview_mode

    def run(self) -> None:
        if self.preview_mode:
            self.msleep(300)
            self.finishedOcr.emit(True, "[Preview OCR] Sample text captured safely.", False, "")
            return

        ocr_bin = "/usr/bin/k-ai-ocr"
        if not os.path.exists(ocr_bin):
            ocr_bin = shutil.which("k-ai-ocr") or ""
        if not ocr_bin:
            self.finishedOcr.emit(False, "", False, "Missing executable: /usr/bin/k-ai-ocr")
            return

        try:
            res = subprocess.run(
                [ocr_bin, "--json"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=70,
                check=False,
            )
            raw_out = (res.stdout or "").strip()
            if raw_out:
                data = json.loads(raw_out)
                if data.get("ok"):
                    self.finishedOcr.emit(True, str(data.get("text", "")), False, "")
                else:
                    self.finishedOcr.emit(
                        False,
                        "",
                        bool(data.get("cancelled", False)),
                        str(data.get("error", "OCR failed")),
                    )
                return
            err = (res.stderr or f"OCR exited with code {res.returncode}").strip()
            self.finishedOcr.emit(False, "", False, err)
        except Exception as exc:
            self.finishedOcr.emit(False, "", False, str(exc))


class KeySaveWorker(QThread):
    """Store Cloud API Key securely in KWallet via `k-ai-engine set-key`."""

    finishedSave = pyqtSignal(bool, str)

    def __init__(
        self,
        provider: str,
        api_key: str,
        base_url: str = "",
        cloud_model: str = "",
        preview_mode: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.provider = provider
        self._api_key = api_key
        self.base_url = base_url.strip()
        self.cloud_model = cloud_model.strip()
        self.preview_mode = preview_mode

    def run(self) -> None:
        key_val = self._api_key
        self._api_key = ""
        try:
            if self.preview_mode:
                self.msleep(250)
                self.finishedSave.emit(
                    True, f"[Preview] API key for '{self.provider}' routed to KWallet."
                )
                return

            engine_bin = "/usr/bin/k-ai-engine"
            if not os.path.exists(engine_bin):
                engine_bin = shutil.which("k-ai-engine") or ""
            if not engine_bin:
                self.finishedSave.emit(False, "Missing executable: /usr/bin/k-ai-engine")
                return

            cmd = [engine_bin, "set-key", "--provider", self.provider]
            if self.base_url:
                cmd.extend(["--base-url", self.base_url])
            if self.cloud_model:
                cmd.extend(["--model", self.cloud_model])

            res = subprocess.run(
                cmd,
                input=key_val + "\n",
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if res.returncode == 0:
                self.finishedSave.emit(
                    True,
                    (res.stdout or "").strip() or f"Saved {self.provider} key into KWallet.",
                )
            else:
                msg = (res.stderr or res.stdout or f"exit code {res.returncode}").strip()
                self.finishedSave.emit(False, msg)
        except Exception as exc:
            self.finishedSave.emit(False, str(exc))
        finally:
            key_val = ""


class KaiBackend(QObject):
    """Main QML backend orchestrating tier detection, chat, voice, RAG, OCR, and broker actions."""

    tierChanged = pyqtSignal()
    statusChanged = pyqtSignal()
    voiceChanged = pyqtSignal()
    voiceLevelChanged = pyqtSignal()
    ragChanged = pyqtSignal()
    busyChanged = pyqtSignal()
    contextChanged = pyqtSignal()
    attachedDocsChanged = pyqtSignal()
    themeChanged = pyqtSignal()
    showTriggered = pyqtSignal()
    keyFeedbackChanged = pyqtSignal()
    languageChanged = pyqtSignal()
    studyModeChanged = pyqtSignal()

    messageAdded = pyqtSignal(dict)
    messageUpdated = pyqtSignal(str, str, bool)
    messageCitationsUpdated = pyqtSignal(str, str)
    actionCardUpdated = pyqtSignal(str, str, str, bool)
    messagesCleared = pyqtSignal()
    voiceTranscriptReady = pyqtSignal(str)

    def __init__(self, preview_mode: bool = False, initial_hindi: bool = False, parent=None):
        super().__init__(parent)
        self._preview_mode = preview_mode
        self._is_hindi = initial_hindi
        self._is_light_theme, self._is_high_contrast = detect_ui_theme()
        self._actions_registry, self._registry_error = load_actions_registry()

        self._tier = normalize_tier_info(None)
        self._status = normalize_status_info(None, False)
        self._voice = normalize_voice_info(None, None, online=False, socket_active=False)
        self._rag = normalize_rag_info(None, False)

        self._chat_busy = False
        self._ocr_busy = False
        self._key_busy = False
        self._voice_recording = False
        self._voice_busy = False
        self._voice_level = 0.0
        self._voice_transcript_preview = ""
        self._voice_lang = "hi" if initial_hindi else "auto"
        self._tts_auto_read = False
        self._tts_speaking = False
        self._ask_my_docs = False
        self._study_mode = False
        self._study_prompt_cache = ""

        self._attached_context = ""
        self._attached_docs: list[dict[str, str]] = []
        self._key_feedback = ""
        self._key_feedback_ok = True

        self._history: list[dict[str, str]] = []
        self._pending_cards: dict[str, dict[str, Any]] = {}
        self._active_workers: list[QThread] = []
        self._shutting_down = False
        self._chat_worker: ChatWorker | None = None
        self._status_worker: StatusWorker | None = None
        self._voice_capture_worker: VoiceCaptureWorker | None = None
        self._voice_tts_worker: VoiceTtsWorker | None = None
        self._initial_status_done = False

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(10000)
        self._poll_timer.timeout.connect(self._poll_tick)
        self._poll_timer.start()

    @pyqtProperty(bool, notify=themeChanged)
    def isLightTheme(self) -> bool:
        return self._is_light_theme

    @pyqtProperty(bool, notify=themeChanged)
    def isHighContrast(self) -> bool:
        return self._is_high_contrast

    @pyqtProperty(bool, notify=languageChanged)
    def isHindi(self) -> bool:
        return self._is_hindi

    @pyqtSlot(bool)
    def setHindi(self, val: bool) -> None:
        if self._is_hindi != bool(val):
            self._is_hindi = bool(val)
            write_persisted_hindi(self._is_hindi)
            self.languageChanged.emit()
            self.tierChanged.emit()
            self.statusChanged.emit()
            self.voiceChanged.emit()
            self.ragChanged.emit()

    @pyqtProperty(float, notify=voiceLevelChanged)
    def voiceLevel(self) -> float:
        return float(self._voice_level)

    @pyqtProperty("QVariantList", notify=attachedDocsChanged)
    def attachedDocs(self) -> list[dict[str, str]]:
        return list(self._attached_docs)

    @pyqtSlot(str, result="QVariantList")
    def listLocalDocs(self, query: str = "") -> list[dict[str, str]]:
        return scan_local_docs(query=query, preview_mode=self._preview_mode)

    @pyqtSlot(str, result=bool)
    def attachDocument(self, file_path: str) -> bool:
        clean = file_path.strip()
        if not clean:
            return False
        if any(d["path"] == clean for d in self._attached_docs):
            return True
        if self._preview_mode:
            name = Path(clean.lstrip("~/")).name or clean
            self._attached_docs.append({"name": name, "path": clean, "rel": clean})
            self.attachedDocsChanged.emit()
            return True
        home_real = os.path.realpath(str(Path.home()))
        real_p = os.path.realpath(clean)
        if os.path.commonpath([home_real, real_p]) != home_real or not os.path.isfile(real_p):
            return False
        self._attached_docs.append({
            "name": Path(real_p).name,
            "path": real_p,
            "rel": os.path.relpath(real_p, home_real),
        })
        self.attachedDocsChanged.emit()
        return True

    @pyqtSlot(str)
    def removeAttachedDoc(self, file_path: str) -> None:
        before = len(self._attached_docs)
        self._attached_docs = [d for d in self._attached_docs if d["path"] != file_path]
        if len(self._attached_docs) != before:
            self.attachedDocsChanged.emit()

    @pyqtSlot(str, result=bool)
    def copyToClipboard(self, text: str) -> bool:
        cb = QGuiApplication.clipboard()
        if cb is None:
            return False
        cb.setText(str(text))
        return True

    @pyqtProperty(int, notify=tierChanged)
    def tierNum(self) -> int:
        return int(self._tier["tierNum"])

    @pyqtProperty(str, notify=tierChanged)
    def tierBadge(self) -> str:
        return self._tier["tierBadgeHi"] if self._is_hindi else self._tier["tierBadge"]

    @pyqtProperty(str, notify=tierChanged)
    def tierDetail(self) -> str:
        return str(self._tier["tierDetail"])

    @pyqtProperty(bool, notify=statusChanged)
    def engineOnline(self) -> bool:
        return bool(self._status["online"])

    @pyqtProperty(str, notify=statusChanged)
    def engineStatusText(self) -> str:
        return self._status["ramTextHi"] if self._is_hindi else self._status["ramText"]

    @pyqtProperty(bool, notify=statusChanged)
    def cloudConfigured(self) -> bool:
        return bool(self._status["cloudConfigured"])

    @pyqtProperty(bool, notify=voiceChanged)
    def voiceOnline(self) -> bool:
        return bool(self._voice["online"])

    @pyqtProperty(bool, notify=voiceChanged)
    def voiceAsrReady(self) -> bool:
        return bool(self._voice["asrReady"])

    @pyqtProperty(bool, notify=voiceChanged)
    def voiceTtsReady(self) -> bool:
        return bool(self._voice["ttsReady"])

    @pyqtProperty(str, notify=voiceChanged)
    def voiceStatusText(self) -> str:
        return self._voice["textHi"] if self._is_hindi else self._voice["textEn"]

    @pyqtProperty(bool, notify=voiceChanged)
    def voiceRecording(self) -> bool:
        return self._voice_recording

    @pyqtProperty(bool, notify=voiceChanged)
    def voiceBusy(self) -> bool:
        return self._voice_busy

    @pyqtProperty(str, notify=voiceChanged)
    def voiceTranscriptPreview(self) -> str:
        return self._voice_transcript_preview

    @pyqtProperty(str, notify=voiceChanged)
    def voiceLang(self) -> str:
        return self._voice_lang

    @pyqtProperty(bool, notify=voiceChanged)
    def ttsAutoRead(self) -> bool:
        return self._tts_auto_read

    @pyqtSlot(bool)
    def setTtsAutoRead(self, val: bool) -> None:
        if self._tts_auto_read != bool(val):
            self._tts_auto_read = bool(val)
            self.voiceChanged.emit()

    @pyqtProperty(bool, notify=voiceChanged)
    def ttsSpeaking(self) -> bool:
        return self._tts_speaking

    @pyqtProperty(bool, notify=ragChanged)
    def ragOnline(self) -> bool:
        return bool(self._rag["online"])

    @pyqtProperty(int, notify=ragChanged)
    def ragDocsCount(self) -> int:
        return int(self._rag["docsCount"])

    @pyqtProperty(bool, notify=ragChanged)
    def ragVectorReady(self) -> bool:
        return bool(self._rag["vectorReady"])

    @pyqtProperty(str, notify=ragChanged)
    def ragStatusText(self) -> str:
        return self._rag["textHi"] if self._is_hindi else self._rag["textEn"]

    @pyqtProperty(bool, notify=ragChanged)
    def askMyDocs(self) -> bool:
        return self._ask_my_docs

    @pyqtSlot(bool)
    def setAskMyDocs(self, val: bool) -> None:
        if self._ask_my_docs != bool(val):
            self._ask_my_docs = bool(val)
            self.ragChanged.emit()

    @pyqtProperty(bool, notify=studyModeChanged)
    def studyMode(self) -> bool:
        return self._study_mode

    @pyqtSlot(bool)
    def setStudyMode(self, val: bool) -> None:
        target = bool(val)
        if self._study_mode != target:
            self._study_mode = target
            if target and not self._study_prompt_cache:
                self._study_prompt_cache = load_study_mode_prompt()
            self.studyModeChanged.emit()

    @pyqtProperty(bool, notify=busyChanged)
    def chatBusy(self) -> bool:
        return self._chat_busy

    @pyqtProperty(bool, notify=busyChanged)
    def ocrBusy(self) -> bool:
        return self._ocr_busy

    @pyqtProperty(bool, notify=busyChanged)
    def keyBusy(self) -> bool:
        return self._key_busy

    @pyqtProperty(str, notify=contextChanged)
    def attachedContext(self) -> str:
        return self._attached_context

    @pyqtProperty(str, notify=keyFeedbackChanged)
    def keyFeedback(self) -> str:
        return self._key_feedback

    @pyqtProperty(bool, notify=keyFeedbackChanged)
    def keyFeedbackOk(self) -> bool:
        return self._key_feedback_ok

    @staticmethod
    def _is_worker_running(worker: QThread | None) -> bool:
        if worker is None:
            return False
        if _pyqt_sip is not None:
            try:
                if _pyqt_sip.isdeleted(worker):
                    return False
            except Exception:
                return False
        try:
            return bool(worker.isRunning())
        except RuntimeError:
            return False

    def _track_worker(self, worker: QThread) -> None:
        self._active_workers.append(worker)

        def _cleanup() -> None:
            if worker in self._active_workers:
                self._active_workers.remove(worker)
            if self._status_worker is worker:
                self._status_worker = None
            if self._chat_worker is worker:
                self._chat_worker = None
            if self._voice_capture_worker is worker:
                self._voice_capture_worker = None
            if self._voice_tts_worker is worker:
                self._voice_tts_worker = None

        worker.finished.connect(_cleanup)
        worker.finished.connect(worker.deleteLater)

    def shutdownWorkers(self) -> None:
        """Stop timers, interrupt workers, and wait cleanly before exit."""
        self._shutting_down = True
        self._poll_timer.stop()
        if self._is_worker_running(self._chat_worker):
            self._chat_worker.cancel()
        if self._is_worker_running(self._voice_capture_worker):
            self._voice_capture_worker.stop_capture()

        workers = list(self._active_workers)
        for worker in workers:
            if _pyqt_sip is not None and _pyqt_sip.isdeleted(worker):
                continue
            try:
                worker.requestInterruption()
                if hasattr(worker, "cancel"):
                    worker.cancel()
                worker.quit()
            except Exception:
                pass

        deadline = time.monotonic() + 0.6
        for worker in workers:
            if self._is_worker_running(worker):
                try:
                    rem_ms = max(50, int((deadline - time.monotonic()) * 1000))
                    worker.wait(rem_ms)
                except RuntimeError:
                    pass

        for worker in workers:
            if self._is_worker_running(worker):
                try:
                    worker.terminate()
                    worker.wait(400)
                except RuntimeError:
                    pass

        for worker in workers:
            try:
                if not self._is_worker_running(worker):
                    if worker in self._active_workers:
                        self._active_workers.remove(worker)
                    worker.setParent(None)
                    worker.deleteLater()
            except Exception:
                pass

    def _emit_message(
        self,
        *,
        msg_id: str | None = None,
        role: str,
        msg_type: str,
        text: str = "",
        streaming: bool = False,
        action_id: str = "",
        action_title: str = "",
        action_desc: str = "",
        args_pretty: str = "",
        requires_polkit: bool = False,
        card_status: str = "",
        card_output: str = "",
        card_ok: bool = True,
        citations_json: str = "[]",
    ) -> str:
        mid = msg_id or uuid.uuid4().hex[:12]
        self.messageAdded.emit(
            {
                "msgId": mid,
                "role": role,
                "msgType": msg_type,
                "text": text,
                "streaming": streaming,
                "actionId": action_id,
                "actionTitle": action_title,
                "actionDesc": action_desc,
                "argsPretty": args_pretty,
                "requiresPolkit": requires_polkit,
                "cardStatus": card_status,
                "cardOutput": card_output,
                "cardOk": card_ok,
                "citationsJson": citations_json,
            }
        )
        return mid

    def _start_status_poll(self, *, include_voice_http: bool, allow_autostart: bool) -> None:
        if self._is_worker_running(self._status_worker):
            return
        worker = StatusWorker(
            preview_mode=self._preview_mode,
            include_voice_http=include_voice_http,
            allow_autostart=allow_autostart,
            parent=self,
        )
        self._status_worker = worker
        worker.statusReady.connect(self._on_status_ready)
        self._track_worker(worker)
        worker.start()

    def _poll_tick(self) -> None:
        self._start_status_poll(include_voice_http=False, allow_autostart=False)

    @pyqtSlot()
    def refreshStatus(self) -> None:
        first_run = not self._initial_status_done
        self._initial_status_done = True
        self._start_status_poll(include_voice_http=True, allow_autostart=first_run)

    def _on_status_ready(self, tier_data: dict, status_data: dict, voice_data: dict, rag_data: dict) -> None:
        self._tier = tier_data
        self._status = status_data
        self._voice = voice_data
        self._rag = rag_data
        is_light, is_hc = detect_ui_theme()
        if is_light != self._is_light_theme or is_hc != self._is_high_contrast:
            self._is_light_theme = is_light
            self._is_high_contrast = is_hc
            self.themeChanged.emit()
        self.tierChanged.emit()
        self.statusChanged.emit()
        self.voiceChanged.emit()
        self.ragChanged.emit()

    @pyqtSlot()
    def startEngineService(self) -> None:
        if not shutil.which("systemctl"):
            self._emit_message(
                role="system",
                msg_type="notice",
                text="systemctl unavailable; start k-ai-engine manually.",
                card_ok=False,
            )
            return
        try:
            subprocess.Popen(
                ["systemctl", "--user", "start", "k-ai-engine.service"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            QTimer.singleShot(900, self.refreshStatus)
        except OSError as exc:
            self._emit_message(
                role="system",
                msg_type="notice",
                text=f"Unable to start engine service: {exc}",
                card_ok=False,
            )

    @pyqtSlot()
    def cycleVoiceLang(self) -> None:
        order = ["auto", "hi", "hinglish", "en"]
        try:
            idx = order.index(self._voice_lang)
        except ValueError:
            idx = 0
        self._voice_lang = order[(idx + 1) % len(order)]
        self.voiceChanged.emit()

    @pyqtSlot()
    def clearVoicePreview(self) -> None:
        if self._voice_transcript_preview:
            self._voice_transcript_preview = ""
            self.voiceChanged.emit()

    @pyqtSlot()
    def toggleVoiceRecording(self) -> None:
        if self._voice_recording and self._is_worker_running(self._voice_capture_worker):
            self._voice_recording = False
            self._voice_busy = True
            self._voice_transcript_preview = (
                "हिन्दी / Hinglish अनुलेखन जारी..."
                if self._is_hindi
                else "Transcribing Hindi / Hinglish..."
            )
            self.voiceChanged.emit()
            self._voice_capture_worker.stop_capture()
            return

        if self._voice_busy:
            return

        self._voice_recording = True
        self._voice_busy = False
        self._voice_transcript_preview = (
            f"सुन रहा हूँ ({self._voice_lang}) — रोकने के लिए फिर दबाएं..."
            if self._is_hindi
            else f"Listening ({self._voice_lang}) — click Mic to stop..."
        )
        self.voiceChanged.emit()

        worker = VoiceCaptureWorker(
            lang=self._voice_lang,
            preview_mode=self._preview_mode,
            parent=self,
        )
        self._voice_capture_worker = worker
        worker.liveStatus.connect(self._on_voice_live_status)
        worker.levelReady.connect(self._on_voice_level)
        worker.transcriptReady.connect(self._on_voice_transcript_ready)
        self._track_worker(worker)
        worker.start()

    def _on_voice_level(self, lvl: float) -> None:
        self._voice_level = max(0.0, min(1.0, float(lvl)))
        self.voiceLevelChanged.emit()

    def _on_voice_live_status(self, status_txt: str) -> None:
        self._voice_transcript_preview = status_txt
        self.voiceChanged.emit()

    def _on_voice_transcript_ready(self, ok: bool, text: str, err_code: str, err_msg: str) -> None:
        self._voice_recording = False
        self._voice_busy = False
        self._voice_level = 0.0
        self.voiceLevelChanged.emit()
        self._voice_capture_worker = None
        if ok:
            if text:
                self._voice_transcript_preview = text
                self.voiceTranscriptReady.emit(text)
            else:
                self._voice_transcript_preview = (
                    "कोई स्पष्ट आवाज़ नहीं मिली।" if self._is_hindi else "No speech detected in capture."
                )
        else:
            self._voice_transcript_preview = ""
            if err_code == "model_not_installed":
                notice = (
                    "ऑफ़लाइन वॉइस मॉडल इंस्टॉल नहीं है। नीचे `/voice_model_pull recommended` चिप से डाउनलोड करें।"
                    if self._is_hindi
                    else "No offline voice model installed yet. Use the `/voice_model_pull recommended` quick chip or run `kushagra-voice-models pull`."
                )
            else:
                notice = f"Voice STT error: {err_msg}"
            self._emit_message(
                role="system",
                msg_type="notice",
                text=notice,
                card_ok=False,
            )
        self.voiceChanged.emit()
        QTimer.singleShot(400, self.refreshStatus)

    @pyqtSlot(str)
    def speakText(self, text: str) -> None:
        speakable = _clean_text_for_tts(text)
        if not speakable or self._tts_speaking:
            return
        self._tts_speaking = True
        self.voiceChanged.emit()
        tts_lang = _detect_tts_lang(speakable, self._is_hindi)
        worker = VoiceTtsWorker(
            text=speakable,
            lang=tts_lang,
            preview_mode=self._preview_mode,
            parent=self,
        )
        self._voice_tts_worker = worker
        worker.finishedTts.connect(self._on_tts_finished)
        self._track_worker(worker)
        worker.start()

    def _on_tts_finished(self, ok: bool, err_code: str, err_msg: str) -> None:
        self._tts_speaking = False
        self._voice_tts_worker = None
        if not ok:
            if err_code == "model_not_installed":
                if self._tts_auto_read:
                    self._tts_auto_read = False
                notice = (
                    "TTS मॉडल इंस्टॉल नहीं है — `/voice_model_pull recommended` चलाएं।"
                    if self._is_hindi
                    else "Offline TTS model not installed — run `/voice_model_pull recommended`."
                )
            else:
                notice = f"TTS error: {err_msg}"
            self._emit_message(
                role="system",
                msg_type="notice",
                text=notice,
                card_ok=False,
            )
        self.voiceChanged.emit()

    @pyqtSlot(str)
    def openRagSource(self, file_path: str) -> None:
        """Open a cited local RAG document safely inside $HOME via xdg-open."""
        raw = (file_path or "").strip()
        if not raw or "\x00" in raw:
            return
        if self._preview_mode:
            self._emit_message(
                role="system",
                msg_type="notice",
                text=f"[Preview] Would open cited document: {raw}",
                card_ok=True,
            )
            return

        home_real = os.path.realpath(os.path.expanduser("~"))
        expanded = os.path.expanduser(raw)
        target_real = os.path.realpath(expanded)
        try:
            if os.path.commonpath([home_real, target_real]) != home_real:
                self._emit_message(
                    role="system",
                    msg_type="notice",
                    text=f"Blocked opening path outside $HOME: {raw}",
                    card_ok=False,
                )
                return
        except ValueError:
            return

        if not os.path.isfile(target_real):
            self._emit_message(
                role="system",
                msg_type="notice",
                text=f"Cited document no longer exists: {raw}",
                card_ok=False,
            )
            return

        opener = shutil.which("xdg-open")
        if opener:
            try:
                subprocess.Popen(
                    [opener, target_real],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            except OSError as exc:
                self._emit_message(
                    role="system",
                    msg_type="notice",
                    text=f"Failed to open {Path(target_real).name}: {exc}",
                    card_ok=False,
                )

    @pyqtSlot()
    def clearContext(self) -> None:
        if self._attached_context:
            self._attached_context = ""
            self.contextChanged.emit()

    @pyqtSlot()
    def clearChat(self) -> None:
        self._history.clear()
        self._pending_cards.clear()
        self.messagesCleared.emit()

    @pyqtSlot()
    def stopGeneration(self) -> None:
        if self._is_worker_running(self._chat_worker):
            self._chat_worker.cancel()

    def _propose_action_card(
        self, raw_name: str, args_dict: dict[str, Any] | None, raw_tokens: list[str] | None
    ) -> None:
        # Reload read-only registry so updates on disk are always respected
        self._actions_registry, reg_err = load_actions_registry()
        if reg_err and not self._actions_registry:
            self._emit_message(
                role="system",
                msg_type="notice",
                text=reg_err,
                card_ok=False,
            )
            return

        valid, aid, norm_args, spec, err_msg = validate_action_request(
            raw_name, args_dict, raw_tokens, self._actions_registry
        )
        if not valid:
            self._emit_message(
                role="system",
                msg_type="notice",
                text=err_msg,
                card_ok=False,
            )
            return

        card_id = f"card_{uuid.uuid4().hex[:10]}"
        self._pending_cards[card_id] = {
            "action_id": aid,
            "args": norm_args,
            "status": "pending",
        }
        title = str(spec.get("title") or spec.get("name") or aid)
        desc = str(spec.get("description") or f"Execute whitelisted K-AI action '{aid}'")
        requires_polkit = bool(spec.get("polkit") or spec.get("privileged") or spec.get("requires_polkit"))
        priv_when_not = spec.get("privileged_when_not")
        if isinstance(priv_when_not, str):
            requires_polkit = norm_args.get("action") != priv_when_not
        args_pretty = (
            json.dumps(norm_args, ensure_ascii=False, indent=2) if norm_args else "{}"
        )

        self._emit_message(
            msg_id=card_id,
            role="system",
            msg_type="action_card",
            action_id=aid,
            action_title=title,
            action_desc=desc,
            args_pretty=args_pretty,
            requires_polkit=requires_polkit,
            card_status="pending",
            card_output="",
            card_ok=True,
        )

    @pyqtSlot(str)
    def submitMessage(self, raw_text: str) -> None:
        text = raw_text.strip()
        if not text and not self._attached_context and not self._attached_docs:
            return
        if self._chat_busy:
            return

        if self._voice_transcript_preview:
            self._voice_transcript_preview = ""
            self.voiceChanged.emit()

        # 1. Intercept slash commands deterministically before LLM chat
        if text.startswith("/"):
            self._emit_message(role="user", msg_type="chat", text=text)
            cmd, tokens = parse_slash_command(text)
            lc = cmd.lower()
            if lc == "glass" and not tokens:
                self._propose_action_card("glass_toggle", {"action": "status"}, None)
                return
            if lc == "win11":
                self._propose_action_card("layout_switch", {"layout": "windows-11"}, None)
                return
            if lc == "macglass":
                self._propose_action_card("layout_switch", {"layout": "mac-glass"}, None)
                return
            if lc == "docs":
                if tokens and tokens[0].lower() == "reindex":
                    mode_arg = tokens[1] if len(tokens) > 1 else "incremental"
                    self._propose_action_card("rag_reindex", {"mode": mode_arg}, None)
                    return
                self.setAskMyDocs(True)
                docs = scan_local_docs(preview_mode=self._preview_mode)
                doc_names = ", ".join(d["name"] for d in docs) if docs else "(none found in ~/Documents or ~/Notes)"
                msg_txt = (
                    f"Ask My Docs चालू है। उपलब्ध दस्तावेज़: {doc_names} (चैट में `@` टाइप करके फ़ाइल जोड़ें या `/docs reindex` चलाएं)"
                    if self._is_hindi
                    else f"Ask My Docs enabled. Discovered local docs: {doc_names} (type `@` to attach a doc, or run `/docs reindex`)"
                )
                self._emit_message(role="system", msg_type="notice", text=msg_txt, card_ok=True)
                return
            if lc == "study":
                arg = tokens[0].lower() if tokens else "toggle"
                if arg in ("on", "enable", "start"):
                    self.setStudyMode(True)
                elif arg in ("off", "disable", "stop"):
                    self.setStudyMode(False)
                elif arg != "status":
                    self.setStudyMode(not self._study_mode)
                msg_txt = (
                    (
                        "अध्ययन मोड (Socratic Tutor) चालू है — विषय लिखें (जैसे 'teach me Rust ownership')।"
                        if self._study_mode
                        else "अध्ययन मोड बंद है (सामान्य Ai साथी मोड सक्रिय)।"
                    )
                    if self._is_hindi
                    else (
                        "Study Mode (Offline Socratic Tutor) enabled — tell me what topic you want to master."
                        if self._study_mode
                        else "Study Mode disabled — returned to standard Ai साथी mode."
                    )
                )
                self._emit_message(role="system", msg_type="notice", text=msg_txt, card_ok=True)
                return
            self._propose_action_card(cmd, {}, tokens)
            return

        display_text = text
        ctx = self._attached_context.strip()
        llm_user_text = text
        doc_paths = [d["path"] for d in self._attached_docs]
        if doc_paths:
            self._attached_docs = []
            self.attachedDocsChanged.emit()
            if not display_text:
                display_text = "Summarize attached local document(s)" if not self._is_hindi else "संलग्न दस्तावेज़ का सारांश दें"
        if ctx:
            if not display_text:
                display_text = "Analyze attached context"
            llm_user_text = f"Context:\n```\n{ctx}\n```\n\n{display_text}"
            self._attached_context = ""
            self.contextChanged.emit()

        self._emit_message(role="user", msg_type="chat", text=display_text)
        self._history.append({"role": "user", "content": llm_user_text})
        if len(self._history) > MAX_HISTORY_TURNS * 2:
            self._history = self._history[-(MAX_HISTORY_TURNS * 2) :]

        # Also check if user literally pasted an action JSON directly
        direct_actions = extract_k_ai_actions(text)
        if direct_actions:
            names = []
            for act in direct_actions:
                act_name = str(act.get("k_ai_action", ""))
                names.append(act_name)
                self._propose_action_card(
                    act_name,
                    act.get("args") if isinstance(act.get("args"), dict) else {},
                    None,
                )
            self._history.append({"role": "assistant", "content": "Proposed action(s): " + ", ".join(names)})
            return

        assistant_id = self._emit_message(
            role="assistant", msg_type="chat", text="", streaming=True
        )
        self._chat_busy = True
        self.busyChanged.emit()

        study_prompt = ""
        if self._study_mode:
            if not self._study_prompt_cache:
                self._study_prompt_cache = load_study_mode_prompt()
            study_prompt = self._study_prompt_cache
        sys_prompt = _build_system_prompt(
            self._is_hindi,
            self._actions_registry,
            study_mode=self._study_mode,
            study_prompt=study_prompt,
        )
        messages = [{"role": "system", "content": sys_prompt}, *self._history]
        model_hint = str(self._status.get("model") or self._tier.get("recommendedModel") or "")

        worker = ChatWorker(
            msg_id=assistant_id,
            messages=messages,
            model_hint=model_hint,
            ask_my_docs=self._ask_my_docs,
            rag_query=display_text,
            is_hindi=self._is_hindi,
            actions_registry=self._actions_registry,
            attached_doc_paths=doc_paths,
            study_mode=self._study_mode,
            study_prompt=study_prompt,
            preview_mode=self._preview_mode,
            parent=self,
        )
        self._chat_worker = worker
        self._stream_buffers = getattr(self, "_stream_buffers", {})
        self._stream_buffers[assistant_id] = []

        worker.ragSourcesReady.connect(self._on_rag_sources_ready)
        worker.chunkReceived.connect(self._on_chat_chunk)
        worker.finishedReply.connect(self._on_chat_finished)
        self._track_worker(worker)
        worker.start()

    def _on_rag_sources_ready(self, msg_id: str, citations: list, notice: str) -> None:
        if citations:
            self.messageCitationsUpdated.emit(msg_id, json.dumps(citations, ensure_ascii=False))
        elif notice:
            self._emit_message(
                role="system",
                msg_type="notice",
                text=notice,
                card_ok=True,
            )

    def _on_chat_chunk(self, msg_id: str, delta: str) -> None:
        buf = self._stream_buffers.setdefault(msg_id, [])
        buf.append(delta)
        self.messageUpdated.emit(msg_id, "".join(buf), True)

    def _on_chat_finished(self, msg_id: str, full_text: str, ok: bool, err: str) -> None:
        self._chat_busy = False
        self.busyChanged.emit()
        buf_text = "".join(self._stream_buffers.pop(msg_id, []))
        final_text = full_text or buf_text

        if ok:
            self.messageUpdated.emit(msg_id, final_text, False)
            if final_text:
                self._history.append({"role": "assistant", "content": final_text})
                for act in extract_k_ai_actions(final_text):
                    self._propose_action_card(
                        str(act.get("k_ai_action", "")),
                        act.get("args") if isinstance(act.get("args"), dict) else {},
                        None,
                    )
                if self._tts_auto_read:
                    self.speakText(final_text)
        else:
            fallback_msg = final_text.strip()
            notice = f"{fallback_msg}\n\n[{err}]" if fallback_msg else err
            self.messageUpdated.emit(msg_id, notice, False)

    @pyqtSlot(str)
    def approveAction(self, card_id: str) -> None:
        card = self._pending_cards.get(card_id)
        if not card or card.get("status") != "pending":
            return
        card["status"] = "running"
        self.actionCardUpdated.emit(card_id, "running", "", True)

        worker = BrokerWorker(
            card_id=card_id,
            action_id=str(card["action_id"]),
            args_dict=dict(card.get("args") or {}),
            preview_mode=self._preview_mode,
            parent=self,
        )
        worker.finishedAction.connect(self._on_broker_finished)
        self._track_worker(worker)
        worker.start()

    def _on_broker_finished(self, card_id: str, ok: bool, output: str) -> None:
        card = self._pending_cards.get(card_id)
        action_id = str((card or {}).get("action_id") or "")
        if card:
            card["status"] = "completed" if ok else "failed"
        self.actionCardUpdated.emit(
            card_id, "completed" if ok else "failed", output, ok
        )
        if ok and action_id in ("rag_reindex", "voice_model_pull"):
            QTimer.singleShot(300, self.refreshStatus)

    @pyqtSlot(str)
    def cancelAction(self, card_id: str) -> None:
        card = self._pending_cards.get(card_id)
        if not card or card.get("status") != "pending":
            return
        card["status"] = "cancelled"
        self.actionCardUpdated.emit(
            card_id, "cancelled", "Cancelled by user (not executed).", True
        )

    @pyqtSlot()
    def triggerOcr(self) -> None:
        if self._ocr_busy:
            return
        self._ocr_busy = True
        self.busyChanged.emit()

        worker = OcrWorker(preview_mode=self._preview_mode, parent=self)
        worker.finishedOcr.connect(self._on_ocr_finished)
        self._track_worker(worker)
        worker.start()

    def _on_ocr_finished(self, ok: bool, text: str, cancelled: bool, err: str) -> None:
        self._ocr_busy = False
        self.busyChanged.emit()
        if ok:
            cleaned = text.strip()
            if cleaned:
                self._attached_context = cleaned
                self.contextChanged.emit()
                self._emit_message(
                    role="system",
                    msg_type="notice",
                    text=f"Screen OCR attached ({len(cleaned)} chars). Temp screenshot shredded.",
                    card_ok=True,
                )
            else:
                self._emit_message(
                    role="system",
                    msg_type="notice",
                    text="Screen OCR completed: no readable text found. Temp screenshot shredded.",
                    card_ok=True,
                )
        elif cancelled:
            self._emit_message(
                role="system",
                msg_type="notice",
                text="Screen OCR cancelled.",
                card_ok=True,
            )
        else:
            self._emit_message(
                role="system",
                msg_type="notice",
                text=f"Screen OCR failed: {err}",
                card_ok=False,
            )

    @pyqtSlot(str, str, str, str)
    def saveApiKey(self, provider: str, api_key: str, base_url: str = "", cloud_model: str = "") -> None:
        cleaned = api_key.strip()
        if not cleaned:
            self._key_feedback = "Please enter a non-empty API key."
            self._key_feedback_ok = False
            self.keyFeedbackChanged.emit()
            return
        if self._key_busy:
            return

        self._key_busy = True
        self._key_feedback = "Saving to KWallet..."
        self._key_feedback_ok = True
        self.busyChanged.emit()
        self.keyFeedbackChanged.emit()

        worker = KeySaveWorker(
            provider=provider.strip().lower() or "openai",
            api_key=cleaned,
            base_url=base_url,
            cloud_model=cloud_model,
            preview_mode=self._preview_mode,
            parent=self,
        )
        cleaned = ""
        worker.finishedSave.connect(self._on_key_saved)
        self._track_worker(worker)
        worker.start()

    def _on_key_saved(self, ok: bool, msg: str) -> None:
        self._key_busy = False
        self._key_feedback = msg
        self._key_feedback_ok = ok
        self.busyChanged.emit()
        self.keyFeedbackChanged.emit()
        if ok:
            QTimer.singleShot(300, self.refreshStatus)

    def apply_cli_launch(self, prompt: str, context: str, action: str) -> None:
        """Apply incoming CLI flags or IPC invocation cleanly."""
        if context.strip():
            self._attached_context = context.strip()
            self.contextChanged.emit()

        effective_prompt = prompt.strip()
        preset = ACTION_PRESETS.get(action.strip().lower(), "")
        if preset:
            effective_prompt = f"{preset}\n\n{effective_prompt}".strip() if effective_prompt else preset

        if effective_prompt:
            self.submitMessage(effective_prompt)


def _position_drawer(app: QGuiApplication, win: QWindow) -> None:
    """Position frosted-glass drawer on right edge of active QScreen safely."""
    screen = app.primaryScreen()
    if not screen and app.screens():
        screen = app.screens()[0]
    if not screen:
        return
    geo = screen.availableGeometry()
    if geo.width() <= 0 or geo.height() <= 0:
        geo = screen.geometry()
    if geo.width() <= 0 or geo.height() <= 0:
        return

    drawer_w = min(460, max(360, int(geo.width() * 0.30)))
    drawer_h = max(480, geo.height() - 24)
    pos_x = geo.x() + max(0, geo.width() - drawer_w - 12)
    pos_y = geo.y() + 12

    win.setMinimumSize(QSize(340, 440))
    win.setScreen(screen)
    win.setGeometry(pos_x, pos_y, drawer_w, drawer_h)


def _install_signal_handlers(app: QGuiApplication) -> None:
    state = {"quit": False}

    def _on_sig(_signum=None, _frame=None):
        state["quit"] = True

    for sig_name in ("SIGTERM", "SIGHUP", "SIGINT"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            signal.signal(sig, _on_sig)

    timer = QTimer(app)
    timer.setInterval(150)
    timer.timeout.connect(lambda: app.quit() if state["quit"] else None)
    timer.start()


def _ipc_socket_path() -> Path | None:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "").strip()
    if not runtime_dir:
        return None
    return Path(runtime_dir) / "k-ai-drawer.sock"


def _try_forward_to_existing(payload: dict[str, str]) -> bool:
    sock_path = _ipc_socket_path()
    if sock_path is None or not sock_path.exists():
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as cli:
            cli.settimeout(1.0)
            cli.connect(str(sock_path))
            cli.sendall(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        return True
    except OSError:
        try:
            sock_path.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def _start_ipc_server(app: QGuiApplication, win: QWindow | None, backend: KaiBackend) -> socket.socket | None:
    sock_path = _ipc_socket_path()
    if sock_path is None:
        return None
    try:
        sock_path.unlink(missing_ok=True)
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        os.umask(0o077)
        srv.bind(str(sock_path))
        os.chmod(sock_path, 0o600)
        srv.listen(4)
        srv.setblocking(False)
    except OSError:
        return None

    notifier = QSocketNotifier(srv.fileno(), QSocketNotifier.Type.Read, app)

    def _accept() -> None:
        try:
            conn, _ = srv.accept()
        except OSError:
            return
        with conn:
            try:
                conn.settimeout(0.5)
                chunks = []
                while True:
                    buf = conn.recv(65536)
                    if not buf:
                        break
                    chunks.append(buf)
                    if sum(len(c) for c in chunks) > 524288:
                        break
                raw = b"".join(chunks).decode("utf-8", errors="replace").strip()
                if raw:
                    data = json.loads(raw)
                    if isinstance(data, dict):
                        backend.apply_cli_launch(
                            str(data.get("prompt", "")),
                            str(data.get("context", "")),
                            str(data.get("action", "")),
                        )
            except Exception:
                pass
        if win is not None:
            backend.showTriggered.emit()
            win.show()
            win.raise_()
            win.requestActivate()

    notifier.activated.connect(_accept)
    app.aboutToQuit.connect(lambda: (srv.close(), sock_path.unlink(missing_ok=True)))
    return srv


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="k-ai-drawer",
        description="Kushagra OS K-AI Frosted-Glass Wayland Side Drawer.",
    )
    parser.add_argument("--prompt", default="", help="Initial prompt or slash command")
    parser.add_argument("--context", default="", help="Context text snippet to attach")
    parser.add_argument(
        "--context-file",
        default="",
        help="Private transient file containing large context (read and removed)",
    )
    parser.add_argument(
        "--action",
        default="",
        choices=["", "translate", "summarize", "fix_grammar", "explain_code"],
        help="Quick action preset mode",
    )
    parser.add_argument("--lang", default="", choices=["", "en", "hi"], help="UI language")
    parser.add_argument("--preview", action="store_true", help="Run in offline preview mode")
    return parser.parse_args(argv)


def _read_context_args(args: argparse.Namespace) -> str:
    context = args.context or ""
    if args.context_file:
        cpath = Path(args.context_file)
        try:
            if cpath.is_file():
                context = cpath.read_text(encoding="utf-8", errors="replace")
        finally:
            try:
                cpath.unlink(missing_ok=True)
            except OSError:
                pass
    return context


def main() -> int:
    args = parse_args(sys.argv[1:])
    context_text = _read_context_args(args)

    if not args.preview:
        if _try_forward_to_existing(
            {
                "prompt": args.prompt,
                "context": context_text,
                "action": args.action,
            }
        ):
            return 0

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
    os.environ.setdefault("QML_DISK_CACHE", "aot,qmlc-read")

    app = QGuiApplication(sys.argv)
    app.setApplicationName("Ai साथी")
    app.setOrganizationName("Kushagra OS")
    app.setDesktopFileName("k-ai-drawer")
    base_font = QFont("Inter", 10)
    app.setFont(base_font)
    _install_signal_handlers(app)

    initial_hindi = (args.lang == "hi") if args.lang else read_persisted_hindi()
    engine = QQmlApplicationEngine()
    base_dir = Path(__file__).resolve().parent
    rcc_path = base_dir / "kai.rcc"
    for import_path in (
        "/usr/lib64/qt6/qml",
        "/usr/lib/qt6/qml",
        "qrc:/kushagra-os/ui",
        "qrc:/kushagra-os",
        str(base_dir.parent / "ui"),
        str(base_dir.parent),
    ):
        if import_path.startswith("qrc:") or os.path.isdir(import_path):
            engine.addImportPath(import_path)

    backend = KaiBackend(preview_mode=args.preview, initial_hindi=initial_hindi, parent=app)

    logo_path = Path("/usr/share/kushagra-os/branding/logo-symbol.svg")
    if not logo_path.exists():
        logo_path = base_dir.parent / "branding" / "logo-symbol.svg"
    if logo_path.exists():
        app.setWindowIcon(QIcon(str(logo_path)))

    ctx = engine.rootContext()
    ctx.setContextProperty("kaiBackend", backend)
    ctx.setContextProperty("kushagraLogoUrl", QUrl.fromLocalFile(str(logo_path)))
    ctx.setContextProperty("isPreviewMode", args.preview)

    qml_path = base_dir / "Main.qml"
    loaded_from_rcc = False
    if rcc_path.is_file() and QResource.registerResource(str(rcc_path)):
        engine.load(QUrl("qrc:/kushagra-os/kai/Main.qml"))
        loaded_from_rcc = bool(engine.rootObjects())
    if not loaded_from_rcc:
        engine.load(QUrl.fromLocalFile(str(qml_path)))
    if not engine.rootObjects():
        return 1

    win = engine.rootObjects()[0]
    if isinstance(win, QWindow):
        _position_drawer(app, win)
        win.show()

    if not args.preview:
        _start_ipc_server(app, win if isinstance(win, QWindow) else None, backend)

    app.aboutToQuit.connect(backend.shutdownWorkers)
    QTimer.singleShot(50, backend.refreshStatus)
    if args.prompt or context_text or args.action:
        QTimer.singleShot(
            180,
            lambda: backend.apply_cli_launch(args.prompt, context_text, args.action),
        )

    try:
        return int(app.exec())
    finally:
        backend.shutdownWorkers()
        del engine
        if _pyqt_sip is None or not _pyqt_sip.isdeleted(backend):
            backend.setParent(None)


if __name__ == "__main__":
    sys.exit(main())
