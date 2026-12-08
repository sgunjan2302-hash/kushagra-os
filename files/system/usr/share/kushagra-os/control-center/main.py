#!/usr/bin/env python3
"""Kushagra OS Control Center — Lightweight Qt6 / Kirigami (Breeze) GUI & CLI Readiness Tool."""

from __future__ import annotations

import argparse
import base64
import configparser
import importlib.util
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable
import concurrent.futures

# Enforce Breeze-compatible Qt Quick Controls 2 desktop style (never Union) and precompiled QML bytecode cache.
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
os.environ.setdefault("QML_DISK_CACHE", "aot,qmlc-read")

CONTROL_CENTER_DIR = Path(__file__).resolve().parent
MAIN_QML_PATH = CONTROL_CENTER_DIR / "Main.qml"
RCC_PATH = CONTROL_CENTER_DIR / "control-center.rcc"
UI_MODULE_DIR = CONTROL_CENTER_DIR.parent / "ui"
DEFAULT_ICON_PATH = Path("/usr/share/kushagra-os/branding/logo-symbol.svg")
DEFAULT_DESKTOP_PATH = Path("/usr/share/applications/kushagra-control-center.desktop")
DEFAULT_LAUNCHER_PATH = Path("/usr/bin/kushagra-control-center")
QML_IMPORT_PATHS = ("/usr/lib64/qt6/qml", "/usr/lib/qt6/qml")

VALID_UI_MODES = ("mac-glass", "windows-11")
VALID_WALLPAPERS = ("spatial", "aurora", "sunrise", "forest", "silver")
VALID_MICA_THEMES = ("light", "dark")
VALID_GLASS_TINTS = ("tinted", "clear")
VALID_GLASS_TIERS = ("auto", "tier1", "tier2", "tier3")

CONTROL_CENTER_PAGE_SLUGS: dict[str, int] = {
    "overview": 0,
    "desktop": 1,
    "kai": 2,
    "ai": 2,
    "apps": 3,
    "continuity": 4,
    "phone": 4,
    "india": 5,
    "dpi": 5,
    "containers": 6,
    "system": 7,
    "health": 7,
}

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

PLAY_INTEGRITY_NOTICE = (
    "Honest Compatibility: Android UPI & Indian banking apps (GPay, PhonePe, Paytm, "
    "DigiLocker) require hardware Google Play Integrity (MEETS_STRONG_INTEGRITY) and "
    "CANNOT pass inside Waydroid. Use your phone directly for payments."
)
TALLY_HONEST_NOTE = (
    "Bottles (8 GB Standard) runs offline ledgers, GST JSON export & CUPS printing; "
    "it does NOT support Windows Excel COM or MS Print to PDF + USB DSC signing "
    "(use 'ujust setup-winapps' on 16 GB Pro CA)."
)
OTP_PRIVACY_NOTICE = (
    "Privacy Rule: kushagra-otp-watch inspects KDE Connect SMS notifications strictly "
    "in-memory (32M cap) with ZERO disk logging of SMS contents or OTPs."
)
A11Y_HONEST_NOTICE = (
    "Uses AT-SPI2 on Qt6 / KDE Plasma 6 Wayland today; Kushagra OS does not ship or "
    "depend on the unreleased Newton accessibility protocol."
)

try:
    from PyQt6.QtCore import (  # type: ignore[import-not-found]
        QCoreApplication,
        QObject,
        QResource,
        QThread,
        QTimer,
        QUrl,
        pyqtProperty,
        pyqtSignal,
        pyqtSlot,
    )
    from PyQt6.QtGui import QFont, QGuiApplication, QIcon, QWindow  # type: ignore[import-not-found]
    from PyQt6.QtQml import QQmlApplicationEngine  # type: ignore[import-not-found]
    try:
        from PyQt6 import sip as _pyqt_sip  # type: ignore[import-not-found]
    except ImportError:
        _pyqt_sip = None

    HAS_PYQT6 = True
except ImportError:
    _pyqt_sip = None
    HAS_PYQT6 = False

    class QResource:  # type: ignore[no-redef]
        @staticmethod
        def registerResource(_path: str) -> bool:
            return False

    class QObject:  # type: ignore[no-redef]
        def __init__(self, parent: Any = None) -> None:
            self._parent = parent

    class QThread(QObject):  # type: ignore[no-redef]
        finished: Any = None

        def start(self) -> None:
            self.run()

        def run(self) -> None:
            pass

        def isRunning(self) -> bool:
            return False

        def requestInterruption(self) -> None:
            pass

        def isInterruptionRequested(self) -> bool:
            return False

        def quit(self) -> None:
            pass

        def terminate(self) -> None:
            pass

        def setParent(self, parent: Any) -> None:
            self._parent = parent

        def wait(self, _ms: int = 0) -> bool:
            return True

        def deleteLater(self) -> None:
            pass

    class _DummySignal:
        def __init__(self, *_types: Any) -> None:
            self._callbacks: list[Callable[..., Any]] = []

        def connect(self, cb: Callable[..., Any]) -> None:
            self._callbacks.append(cb)

        def emit(self, *args: Any) -> None:
            for cb in list(self._callbacks):
                cb(*args)

    class _SignalDescriptor:
        def __init__(self, *types: Any) -> None:
            self._types = types
            self._attr = ""

        def __set_name__(self, _owner: Any, name: str) -> None:
            self._attr = f"__sig_{name}"

        def __get__(self, instance: Any, _owner: Any = None) -> Any:
            if instance is None:
                return self
            sig = instance.__dict__.get(self._attr)
            if sig is None:
                sig = _DummySignal(*self._types)
                instance.__dict__[self._attr] = sig
            return sig

    def pyqtSignal(*types: Any) -> Any:  # type: ignore[no-redef]
        return _SignalDescriptor(*types)

    def pyqtSlot(*_args: Any, **_kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:  # type: ignore[no-redef]
        def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            return fn

        return _decorator

    def pyqtProperty(*_args: Any, **_kwargs: Any) -> Callable[[Callable[..., Any]], property]:  # type: ignore[no-redef]
        def _decorator(fn: Callable[..., Any]) -> property:
            return property(fn)

        return _decorator


def strip_ansi(text: str) -> str:
    """Remove ANSI color sequences for clean QML display."""
    return ANSI_ESCAPE_RE.sub("", text or "")


def get_config_dir() -> Path:
    """Return user XDG config directory respecting XDG_CONFIG_HOME / HOME."""
    xdg_cfg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    if xdg_cfg:
        return Path(xdg_cfg)
    return Path(os.path.expanduser("~")) / ".config"


def get_state_dir() -> Path:
    """Return user XDG state directory respecting XDG_STATE_HOME / HOME."""
    xdg_state = os.environ.get("XDG_STATE_HOME", "").strip()
    if xdg_state:
        return Path(xdg_state)
    return Path(os.path.expanduser("~")) / ".local" / "state"


def resolve_repo_system_root() -> Path | None:
    """Return local repo files/system/usr root when running inside source tree."""
    try:
        candidate = CONTROL_CENTER_DIR.parents[2]
        if (candidate / "bin").is_dir() and (candidate / "share").is_dir():
            return candidate
    except IndexError:
        pass
    return None


def resolve_tool(name: str, subdirs: tuple[str, ...] = ("bin", "libexec")) -> str | None:
    """Locate an executable cleanly across PATH, /usr/{bin,libexec}, and repo tree."""
    found = shutil.which(name)
    if found and os.access(found, os.X_OK):
        return found
    for subdir in subdirs:
        sys_cand = Path("/usr") / subdir / name
        if sys_cand.is_file() and os.access(sys_cand, os.X_OK):
            return str(sys_cand)
    repo_usr = resolve_repo_system_root()
    if repo_usr is not None:
        for subdir in subdirs:
            repo_cand = repo_usr / subdir / name
            if repo_cand.is_file():
                return str(repo_cand)
    return None


def resolve_icon_path() -> Path:
    """Resolve Kushagra OS symbol SVG from /usr/share or repo fallback."""
    if DEFAULT_ICON_PATH.is_file():
        return DEFAULT_ICON_PATH
    fallback = CONTROL_CENTER_DIR.parent / "branding" / "logo-symbol.svg"
    return fallback if fallback.is_file() else DEFAULT_ICON_PATH


_WORKER_TLS = threading.local()


def _current_async_worker() -> Any:
    """Return active AsyncTaskWorker if running inside one (or its child pool), else None."""
    tls_worker = getattr(_WORKER_TLS, "worker", None)
    if tls_worker is not None:
        return tls_worker
    if not HAS_PYQT6:
        return None
    try:
        cur = QThread.currentThread()
    except Exception:
        return None
    return cur if isinstance(cur, AsyncTaskWorker) else None


def run_cmd(argv: list[str], timeout: float = 15.0) -> tuple[int, str, str]:
    """Execute a subprocess using strict list-argv (never shell=True)."""
    if not argv:
        return 127, "", "empty command"
    worker = _current_async_worker()
    if worker is not None and worker.isInterruptionRequested():
        return 130, "", "cancelled"
    exec_argv = list(argv)
    target = exec_argv[0]
    if os.path.isfile(target) and not os.access(target, os.X_OK):
        first_line = ""
        try:
            with open(target, "r", encoding="utf-8", errors="ignore") as fp:
                first_line = fp.readline()
        except OSError:
            pass
        if "python" in first_line:
            exec_argv = [sys.executable, *exec_argv]
        else:
            exec_argv = ["bash", *exec_argv]
    proc: subprocess.Popen[str] | None = None
    try:
        proc = subprocess.Popen(
            exec_argv,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if worker is not None:
            worker.track_proc(proc)
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out or "", err or ""
    except FileNotFoundError:
        return 127, "", f"command not found: {argv[0]}"
    except subprocess.TimeoutExpired:
        if proc is not None:
            try:
                proc.kill()
                proc.communicate(timeout=2.0)
            except Exception:
                pass
        return 124, "", f"command timed out after {timeout}s: {' '.join(argv)}"
    except OSError as exc:
        return 126, "", str(exc)
    finally:
        if proc is not None and worker is not None:
            worker.untrack_proc(proc)


def run_json_cmd(argv: list[str], timeout: float = 10.0) -> tuple[int, dict[str, Any] | None, str]:
    """Run a list-argv command and parse JSON stdout safely."""
    rc, out, err = run_cmd(argv, timeout=timeout)
    raw = out.strip()
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return rc, parsed, err.strip()
        except json.JSONDecodeError:
            pass
    return rc, None, (err or out).strip()


def spawn_detached(argv: list[str]) -> tuple[bool, str]:
    """Launch a desktop GUI or utility detached using list-argv."""
    try:
        subprocess.Popen(
            argv,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True, f"Launched: {' '.join(argv)}"
    except OSError as exc:
        return False, str(exc)


def ini_get(path: Path, group: str, key: str, default: str = "") -> str:
    """Read an INI value using kreadconfig6 or Python configparser fallback."""
    if path.is_file():
        kread = resolve_tool("kreadconfig6", ("bin",))
        if kread and Path(kread).is_file():
            rc, out, _ = run_cmd(
                [kread, "--file", str(path), "--group", group, "--key", key, "--default", default],
                timeout=3.0,
            )
            if rc == 0:
                return out.strip()
        cp = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True)
        cp.optionxform = str
        try:
            cp.read(path, encoding="utf-8")
            if cp.has_option(group, key):
                return cp.get(group, key)
        except Exception:
            pass
    return default


def ini_set(path: Path, group: str, key: str, value: str) -> tuple[bool, str]:
    """Write an INI value using kwriteconfig6 or Python configparser fallback."""
    path.parent.mkdir(parents=True, exist_ok=True)
    kwrite = resolve_tool("kwriteconfig6", ("bin",))
    if kwrite and Path(kwrite).is_file():
        rc, out, err = run_cmd(
            [kwrite, "--file", str(path), "--group", group, "--key", key, value],
            timeout=5.0,
        )
        if rc == 0:
            return True, ""
        return False, (err or out).strip()

    cp = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True)
    cp.optionxform = str
    if path.is_file():
        try:
            cp.read(path, encoding="utf-8")
        except Exception:
            pass
    if not cp.has_section(group):
        cp.add_section(group)
    cp.set(group, key, value)
    with open(path, "w", encoding="utf-8", newline="\n") as fp:
        cp.write(fp, space_around_delimiters=False)
    return True, ""


def reconfigure_kwin() -> None:
    """Trigger KWin configuration reload over D-Bus when a Wayland/X11 session exists."""
    if not (os.environ.get("DBUS_SESSION_BUS_ADDRESS") or os.environ.get("WAYLAND_DISPLAY")):
        return
    qdbus_bin = None
    for cand in ("qdbus-qt6", "/usr/lib64/qt6/bin/qdbus", "qdbus6", "qdbus"):
        if os.path.isabs(cand) and os.access(cand, os.X_OK):
            qdbus_bin = cand
            break
        found = shutil.which(cand)
        if found:
            qdbus_bin = found
            break
    if qdbus_bin:
        run_cmd([qdbus_bin, "org.kde.KWin", "/KWin", "reconfigure"], timeout=3.0)


def read_appearance_prefs() -> dict[str, str]:
    """Read persisted UI appearance preferences from ~/.config/kushagra/ui-appearance.conf."""
    pref_path = get_config_dir() / "kushagra" / "ui-appearance.conf"
    return {
        "wallpaper": ini_get(pref_path, "Appearance", "Wallpaper", "spatial"),
        "glass_tint": ini_get(pref_path, "Appearance", "GlassTint", "tinted"),
        "glass_tier": ini_get(pref_path, "Glass", "TierMode", "auto"),
        "mica_theme": ini_get(pref_path, "Appearance", "MicaTheme", ""),
        "circadian": ini_get(pref_path, "Appearance", "CircadianSchedule", "false"),
        "ui_mode": ini_get(pref_path, "Appearance", "UiMode", ""),
        "language": ini_get(pref_path, "Appearance", "Language", ""),
        "sound_muted": ini_get(pref_path, "Sound", "Muted", ""),
    }


def write_appearance_pref(key: str, value: str, group: str = "Appearance") -> None:
    """Persist UI appearance selection cleanly in ~/.config/kushagra/ui-appearance.conf."""
    pref_path = get_config_dir() / "kushagra" / "ui-appearance.conf"
    ini_set(pref_path, group, key, value)


def find_wallpaper_asset(name: str) -> Path | None:
    """Locate a Kushagra wallpaper image or Plasma wallpaper bundle on disk."""
    clean = name.strip().lower()
    if clean in ("spatial", "kushagraspatial", "goldengate"):
        cap_names = ["KushagraSpatial", "kushagra-spatial"]
    else:
        cap = clean.capitalize()
        cap_names = [f"Kushagra{cap}", f"kushagra-{clean}", f"Kushagra-{cap}", cap]
    candidates = [Path("/usr/share/wallpapers") / item for item in cap_names]
    for base in (
        Path(os.environ["KUSHAGRA_WALLPAPER_DIR"]) if os.environ.get("KUSHAGRA_WALLPAPER_DIR") else None,
        Path("/usr/share/kushagra-os/wallpapers"),
        Path("/usr/share/backgrounds/kushagra"),
        CONTROL_CENTER_DIR.parent / "wallpapers",
        CONTROL_CENTER_DIR.parent.parent / "wallpapers",
    ):
        if base is None:
            continue
        for item in cap_names:
            candidates.append(base / item)
        for prefix in cap_names + [clean]:
            for ext in (".png", ".jpg", ".jpeg", ".webp", ".svg"):
                candidates.append(base / f"{prefix}{ext}")
    for cand in candidates:
        if cand.exists():
            return cand
    return None


def has_ui_mode_subcommand(ui_mode_bin: str, subcmd: str) -> bool:
    """Inspect kushagra-ui-mode --help output to verify supported subcommands."""
    rc, out, err = run_cmd([ui_mode_bin, "--help"], timeout=3.0)
    if rc not in (0, 1, 2):
        return False
    combined = (out + "\n" + err).lower()
    return subcmd.lower() in combined


def probe_ui_status() -> dict[str, Any]:
    """Inspect UI mode, Liquid Glass, Mica theme, wallpaper, accessibility, and low-RAM state."""
    cfg = get_config_dir()
    prefs = read_appearance_prefs()

    mode = prefs.get("ui_mode") or "unknown"
    ui_mode_bin = resolve_tool("kushagra-ui-mode", ("bin",))
    if ui_mode_bin and Path(ui_mode_bin).is_file():
        for probe_args in ([ui_mode_bin, "status", "--json"], [ui_mode_bin, "--status", "--json"]):
            rc, parsed, _ = run_json_cmd(probe_args, timeout=4.0)
            if rc == 0 and isinstance(parsed, dict):
                raw_mode = str(parsed.get("mode") or parsed.get("ui_mode") or parsed.get("active_mode") or "")
                if raw_mode in VALID_UI_MODES:
                    mode = raw_mode
                break
        else:
            rc, out, _ = run_cmd([ui_mode_bin, "status"], timeout=4.0)
            if rc == 0:
                low = out.lower()
                if "mac-glass" in low:
                    mode = "mac-glass"
                elif "windows-11" in low:
                    mode = "windows-11"

    if mode not in VALID_UI_MODES:
        mode_file = cfg / "kushagra" / "ui-mode"
        if mode_file.is_file():
            raw = mode_file.read_text(encoding="utf-8", errors="ignore").strip().lower()
            if raw in VALID_UI_MODES:
                mode = raw

    glass_enabled = True
    glass_backend = "stock-blur-fallback"
    glass_tint = prefs.get("glass_tint") if prefs.get("glass_tint") in VALID_GLASS_TINTS else "tinted"
    glass_tier_mode = prefs.get("glass_tier") if prefs.get("glass_tier") in VALID_GLASS_TIERS else "auto"
    glass_tier = "tier2"
    glass_tier_label = "Tier 2 · Balanced Blur"
    reduce_transparency = False
    glass_high_contrast: bool | None = None
    glass_color_scheme = ""
    glass_bin = resolve_tool("kushagra-glass-toggle", ("bin",))
    if glass_bin and Path(glass_bin).is_file():
        rc, gdata, _ = run_json_cmd([glass_bin, "status", "--json"], timeout=4.0)
        if rc == 0 and isinstance(gdata, dict):
            glass_enabled = bool(gdata.get("enabled", True))
            glass_backend = str(gdata.get("backend") or glass_backend)
            raw_tint = str(gdata.get("tint") or "").lower()
            if raw_tint in VALID_GLASS_TINTS:
                glass_tint = raw_tint
            raw_tier_mode = str(gdata.get("tier_mode") or "").lower()
            if raw_tier_mode in VALID_GLASS_TIERS:
                glass_tier_mode = raw_tier_mode
            raw_active_tier = str(gdata.get("active_tier") or "").lower()
            if raw_active_tier in ("tier1", "tier2", "tier3"):
                glass_tier = raw_active_tier
            if gdata.get("tier_label"):
                glass_tier_label = str(gdata.get("tier_label"))
            if "reduce_transparency" in gdata:
                reduce_transparency = bool(gdata.get("reduce_transparency"))
            if "high_contrast" in gdata:
                glass_high_contrast = bool(gdata.get("high_contrast"))
            if gdata.get("color_scheme"):
                glass_color_scheme = str(gdata.get("color_scheme"))

    high_contrast = bool(glass_high_contrast) if glass_high_contrast is not None else False
    magnifier_enabled = False
    screen_reader_enabled = False
    color_scheme = ini_get(cfg / "kdeglobals", "General", "ColorScheme", "") or glass_color_scheme
    a11y_bin = resolve_tool("kushagra-accessibility", ("bin",))
    if a11y_bin and Path(a11y_bin).is_file():
        rc, adata, _ = run_json_cmd([a11y_bin, "status", "--json"], timeout=4.0)
        if rc == 0 and isinstance(adata, dict):
            high_contrast = bool((adata.get("high_contrast") or {}).get("enabled", high_contrast))
            magnifier_enabled = bool((adata.get("magnifier") or {}).get("enabled", False))
            screen_reader_enabled = bool(adata.get("enabled", False))
            cs = (adata.get("high_contrast") or {}).get("color_scheme")
            if cs:
                color_scheme = str(cs)

    if not color_scheme and Path("/etc/xdg/kdeglobals").is_file():
        color_scheme = ini_get(Path("/etc/xdg/kdeglobals"), "General", "ColorScheme", "KushagraLight")

    mica_theme = prefs.get("mica_theme") or (
        "light" if "light" in color_scheme.lower() else "dark"
    )
    circadian_schedule = str(prefs.get("circadian") or "").lower() in ("true", "1", "yes", "on")

    notify_muted_raw = ini_get(cfg / "plasmanotifyrc", "DoNotDisturb", "NotificationSoundsMuted", "").lower()
    if notify_muted_raw in ("true", "1", "yes", "on"):
        sound_muted = True
    elif notify_muted_raw in ("false", "0", "no", "off"):
        sound_muted = False
    else:
        sound_muted = str(prefs.get("sound_muted") or "").lower() in ("true", "1", "yes", "on")

    baloo_idx = ini_get(cfg / "baloofilerc", "Basic Settings", "Indexing-Enabled", "true").lower()
    anim_factor = ini_get(cfg / "kwinrc", "KDE", "AnimationDurationFactor", "") or ini_get(
        cfg / "kwinrc", "KWin", "AnimationDurationFactor", "1.0"
    )
    low_ram_mode = (baloo_idx == "false" and not glass_enabled) or anim_factor == "0.5"

    liquid_glass_level = 50
    lg_file = cfg / "kushagra" / "liquid-glass-level"
    lg_bin = resolve_tool("kushagra-liquid-glass", ("bin",))
    if lg_file.is_file():
        try:
            liquid_glass_level = max(0, min(100, int(lg_file.read_text(encoding="utf-8", errors="ignore").strip())))
        except Exception:
            liquid_glass_level = 50
    elif lg_bin and Path(lg_bin).is_file():
        rc_lg, out_lg, _ = run_cmd([lg_bin, "--get"], timeout=3.0)
        if rc_lg == 0:
            try:
                liquid_glass_level = max(0, min(100, int(out_lg.strip())))
            except Exception:
                liquid_glass_level = 50

    return {
        "mode": mode,
        "wallpaper": prefs.get("wallpaper") or "spatial",
        "mica_theme": mica_theme if mica_theme in VALID_MICA_THEMES else "light",
        "circadian_schedule": circadian_schedule,
        "glass_tint": glass_tint,
        "glass_tier": glass_tier,
        "glass_tier_mode": glass_tier_mode,
        "glass_tier_label": glass_tier_label,
        "liquid_glass_level": liquid_glass_level,
        "glass_enabled": glass_enabled,
        "glass_backend": glass_backend,
        "reduce_transparency": reduce_transparency or (not glass_enabled),
        "high_contrast": high_contrast,
        "magnifier_enabled": magnifier_enabled,
        "screen_reader_enabled": screen_reader_enabled,
        "low_ram_mode": low_ram_mode,
        "sound_muted": sound_muted,
        "color_scheme": color_scheme or "KushagraLight",
        "ui_mode_cli_available": bool(ui_mode_bin and Path(ui_mode_bin).is_file()),
        "summary": f"Mode: {mode} · Theme: {mica_theme} · Glass: {glass_tier}",
    }


def probe_kai_status() -> dict[str, Any]:
    """Query k-ai-detect and k-ai-engine status cleanly."""
    detect_data: dict[str, Any] = {}
    engine_data: dict[str, Any] = {}

    detect_bin = resolve_tool("k-ai-detect", ("bin",))
    if detect_bin:
        _, parsed, _ = run_json_cmd([detect_bin, "--json"], timeout=6.0)
        if parsed:
            detect_data = parsed

    engine_bin = resolve_tool("k-ai-engine", ("bin",))
    if engine_bin:
        _, parsed, _ = run_json_cmd([engine_bin, "status", "--json"], timeout=6.0)
        if parsed:
            engine_data = parsed

    ai_bench_bin = resolve_tool("kushagra-ai-bench", ("bin",))
    voice_bench_bin = resolve_tool("kushagra-voice-bench", ("bin",))
    bench_tool = (
        "kushagra-ai-bench"
        if ai_bench_bin
        else ("kushagra-voice-bench" if voice_bench_bin else "unavailable")
    )

    tier = int(engine_data.get("tier") or detect_data.get("tier") or 1)
    tier_name = str(engine_data.get("tier_name") or detect_data.get("tier_name") or "cloud_only")
    ram_gib = float(engine_data.get("ram_gib") or detect_data.get("ram_gib") or 0.0)
    if ram_gib <= 0.0:
        try:
            for ln in Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                if ln.startswith("MemTotal:"):
                    kb = int(ln.split()[1])
                    ram_gib = round(kb / (1024 * 1024), 1)
                    break
        except Exception:
            pass
    vram_gib = float(detect_data.get("vram_gib") or engine_data.get("vram_gib") or 0.0)
    vulkan_avail = bool(detect_data.get("vulkan_available", detect_data.get("gpu_backend", "") == "vulkan"))
    model_loaded = bool(engine_data.get("model_loaded", False))
    loaded_model = str(engine_data.get("loaded_model") or "None (0 MB idle)")
    rss_mb = float(engine_data.get("rss_mb") or 0.0)

    return {
        "tier": tier,
        "tier_name": tier_name,
        "ram_gib": ram_gib,
        "vram_gib": vram_gib,
        "vulkan_available": vulkan_avail,
        "local_enabled": bool(engine_data.get("local_enabled", detect_data.get("local_enabled", False))),
        "recommended_model": str(engine_data.get("recommended_model") or detect_data.get("recommended_model") or "Cloud API"),
        "models_dir": str(engine_data.get("models_dir") or detect_data.get("models_dir") or "~/.local/share/k-ai/models"),
        "available_models": list(engine_data.get("available_models") or []),
        "model_loaded": model_loaded,
        "loaded_model": loaded_model,
        "rss_mb": rss_mb,
        "backend": str(engine_data.get("backend") or detect_data.get("gpu_backend") or "idle"),
        "supervisor_running": bool(engine_data.get("supervisor_running", False)),
        "cloud_configured": bool(engine_data.get("cloud_configured", False)),
        "cloud_provider": str(engine_data.get("cloud_provider") or "unset"),
        "gpus": list(detect_data.get("gpus") or []),
        "bench_tool": bench_tool,
        "summary": f"Tier {tier} ({tier_name}) · {ram_gib:.1f} GiB RAM · Model RSS: {rss_mb:.1f} MB",
    }


def read_glass_guard_status() -> dict[str, Any]:
    """Read kushagra-glass-guard state file safely without mutating display config."""
    state_file = get_state_dir() / "kushagra-glass-guard.status"
    kv: dict[str, str] = {}
    if state_file.is_file():
        try:
            for ln in state_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = ln.strip()
                if not line or line.startswith("#") or line.startswith("[") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                kv[k.strip()] = v.strip()
        except OSError:
            pass
    sw_raw = (kv.get("software_renderer") or ini_get(state_file, "guard", "software_renderer", "false")).lower()
    reason = kv.get("reason") or ini_get(state_file, "guard", "reason", "")
    return {
        "software_renderer": sw_raw in ("true", "1", "yes"),
        "reason": reason,
    }


def build_recommended_profile(
    kai_data: dict[str, Any],
    _ui_data: dict[str, Any],
    guard_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Derive safe optimal Glass/Tint/RAM/AI profile for detected PC hardware."""
    ginfo = guard_info if guard_info is not None else read_glass_guard_status()
    ram_gib = float(kai_data.get("ram_gib") or 0.0)
    vram_gib = float(kai_data.get("vram_gib") or 0.0)
    tier = int(kai_data.get("tier") or 1)
    tier_name = str(kai_data.get("tier_name") or "")
    vulkan_ok = bool(kai_data.get("vulkan_available", str(kai_data.get("backend", "")).lower() == "vulkan"))
    sw_gpu = bool(ginfo.get("software_renderer", False))

    if tier_name == "probing":
        ram_txt = f"{ram_gib:.1f} GiB RAM · " if ram_gib > 0.0 else ""
        return {
            "profile_id": "probing",
            "tier": tier,
            "ram_gib": ram_gib,
            "vram_gib": vram_gib,
            "software_renderer": sw_gpu,
            "low_ram_mode": False,
            "glass_enabled": True,
            "glass_tint": "tinted",
            "reduce_transparency": False,
            "unload_model": False,
            "title_en": "Detecting hardware profile...",
            "title_hi": "हार्डवेयर प्रोफ़ाइल जांची जा रही है...",
            "summary_en": f"{ram_txt}Checking GPU, VRAM & K-AI runtime tier...",
            "summary_hi": f"{ram_txt}GPU, VRAM और Ai साथी टियर जांचा जा रहा है...",
        }

    if sw_gpu or (0.0 < ram_gib < 3.5) or (not vulkan_ok and 0.0 < ram_gib <= 4.5):
        return {
            "profile_id": "low_ram_safe",
            "tier": tier,
            "ram_gib": ram_gib,
            "vram_gib": vram_gib,
            "software_renderer": sw_gpu,
            "low_ram_mode": True,
            "glass_enabled": False,
            "glass_tint": "clear",
            "reduce_transparency": True,
            "unload_model": True,
            "title_en": "Low-RAM / Safe Performance Profile",
            "title_hi": "लो-रैम / सुरक्षित प्रदर्शन प्रोफ़ाइल",
            "summary_en": f"{ram_gib:.1f} GiB RAM · Glass Off, Reduce Transparency On, Low-RAM On, AI 0 MB Cloud",
            "summary_hi": f"{ram_gib:.1f} GiB RAM · ग्लास बंद, पारदर्शिता कम, लो-रैम चालू, Ai साथी 0 MB क्लाउड",
        }
    if tier <= 1:
        return {
            "profile_id": "tier1_lean",
            "tier": tier,
            "ram_gib": ram_gib,
            "vram_gib": vram_gib,
            "software_renderer": False,
            "low_ram_mode": False,
            "glass_enabled": True,
            "glass_tint": "clear",
            "reduce_transparency": False,
            "unload_model": True,
            "title_en": "Tier 1 Lean Glass & Cloud AI Profile",
            "title_hi": "टियर 1 हल्का ग्लास व क्लाउड AI प्रोफ़ाइल",
            "summary_en": f"{ram_gib:.1f} GiB RAM · Clear Glass On, Low-RAM Off, AI Cloud-Ready (0 MB RAM)",
            "summary_hi": f"{ram_gib:.1f} GiB RAM · साफ़ ग्लास चालू, लो-रैम बंद, क्लाउड Ai साथी (0 MB RAM)",
        }
    if tier == 2:
        return {
            "profile_id": "tier2_standard",
            "tier": tier,
            "ram_gib": ram_gib,
            "vram_gib": vram_gib,
            "software_renderer": False,
            "low_ram_mode": False,
            "glass_enabled": True,
            "glass_tint": "tinted",
            "reduce_transparency": False,
            "unload_model": False,
            "title_en": "Tier 2 Standard Workstation (Tinted Glass + 3B Lazy AI)",
            "title_hi": "टियर 2 मानक वर्कस्टेशन (टिंटेड ग्लास + 3B लेज़ी AI)",
            "summary_en": f"{ram_gib:.1f} GiB RAM / {vram_gib:.1f} GiB VRAM · Tinted Liquid Glass On, Lazy 3B Vulkan AI",
            "summary_hi": f"{ram_gib:.1f} GiB RAM / {vram_gib:.1f} GiB VRAM · टिंटेड ग्लास चालू, लेज़ी 3B Vulkan AI",
        }
    return {
        "profile_id": "tier3_pro",
        "tier": tier,
        "ram_gib": ram_gib,
        "vram_gib": vram_gib,
        "software_renderer": False,
        "low_ram_mode": False,
        "glass_enabled": True,
        "glass_tint": "tinted",
        "reduce_transparency": False,
        "unload_model": False,
        "title_en": "Tier 3 Pro Workstation (Tinted Glass + 7B GPU AI)",
        "title_hi": "टियर 3 प्रो वर्कस्टेशन (टिंटेड ग्लास + 7B GPU AI)",
        "summary_en": f"{ram_gib:.1f} GiB RAM / {vram_gib:.1f} GiB VRAM · Tinted Liquid Glass On, Full Vulkan 7B AI",
        "summary_hi": f"{ram_gib:.1f} GiB RAM / {vram_gib:.1f} GiB VRAM · टिंटेड ग्लास चालू, पूर्ण Vulkan 7B AI",
    }


def probe_flathub_status() -> dict[str, Any]:
    """Inspect Flatpak remotes, Verified vs Unfiltered state, and Bazaar Store presence."""
    flatpak_bin = resolve_tool("flatpak", ("bin",))
    unfiltered_marker = Path("/var/lib/kushagra-flathub-unfiltered").is_file()
    if not flatpak_bin:
        return {
            "flatpak_available": False,
            "bazaar_installed": False,
            "unfiltered": unfiltered_marker,
            "verified_only": not unfiltered_marker,
            "remotes": [],
            "summary": "flatpak CLI unavailable on host",
        }

    rc, out, _ = run_cmd([flatpak_bin, "remotes", "--system", "--columns=name,subset,options"], timeout=5.0)
    remotes: list[dict[str, str]] = []
    flathub_subset = ""
    has_flathub = False
    if rc == 0:
        for line in out.splitlines():
            cols = line.split("\t")
            name = cols[0].strip() if len(cols) > 0 else ""
            subset = cols[1].strip() if len(cols) > 1 else ""
            opts = cols[2].strip() if len(cols) > 2 else ""
            if not name:
                continue
            remotes.append({"name": name, "subset": subset or "all", "options": opts})
            if name == "flathub":
                has_flathub = True
                flathub_subset = subset

    rc_bz, _, _ = run_cmd([flatpak_bin, "info", "io.github.kolunmi.Bazaar"], timeout=5.0)
    bazaar_installed = rc_bz == 0
    verified_only = (flathub_subset == "verified") or (not has_flathub and not unfiltered_marker)
    unfiltered = (has_flathub and flathub_subset != "verified") or unfiltered_marker

    return {
        "flatpak_available": True,
        "bazaar_installed": bazaar_installed,
        "unfiltered": unfiltered,
        "verified_only": verified_only,
        "remotes": remotes,
        "summary": (
            f"Bazaar: {'Installed' if bazaar_installed else 'Pending'} · "
            f"Flathub: {'Unfiltered' if unfiltered else 'Verified-Only'}"
        ),
    }


DEFAULT_CONTINUITY_CONF = Path("/etc/xdg/kdeconnect/kushagra-continuity-defaults.conf")


def _continuity_conf_path() -> Path:
    return get_config_dir() / "kushagra-os" / "continuity.conf"


def read_continuity_prefs() -> dict[str, Any]:
    """Read Android Continuity privacy preferences from continuity.conf + system defaults."""
    prefs: dict[str, Any] = {
        "auto_copy_otp": True,
        "auto_clear_otp_seconds": 60,
        "clipboard_sync": False,
        "pause_continuity": False,
    }
    for path in (DEFAULT_CONTINUITY_CONF, _continuity_conf_path()):
        if not path.is_file():
            continue
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        cp.optionxform = str
        try:
            cp.read(path, encoding="utf-8")
        except Exception:
            continue
        if cp.has_section("Continuity"):
            sec = "Continuity"
            if cp.has_option(sec, "auto_copy_otp"):
                prefs["auto_copy_otp"] = cp.get(sec, "auto_copy_otp").strip().lower() in ("1", "true", "yes", "on")
            if cp.has_option(sec, "clipboard_sync"):
                prefs["clipboard_sync"] = cp.get(sec, "clipboard_sync").strip().lower() in ("1", "true", "yes", "on")
            if cp.has_option(sec, "pause_continuity"):
                prefs["pause_continuity"] = cp.get(sec, "pause_continuity").strip().lower() in ("1", "true", "yes", "on")
            if cp.has_option(sec, "auto_clear_otp_seconds"):
                try:
                    prefs["auto_clear_otp_seconds"] = max(0, int(cp.get(sec, "auto_clear_otp_seconds").strip()))
                except ValueError:
                    pass
    return prefs


def write_continuity_pref(key: str, value: Any) -> dict[str, Any]:
    """Persist a single continuity setting atomically to user continuity.conf and notify OtpBridge."""
    conf = _continuity_conf_path()
    conf.parent.mkdir(parents=True, exist_ok=True)
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    if conf.is_file():
        try:
            cp.read(conf, encoding="utf-8")
        except Exception:
            pass
    if not cp.has_section("Continuity"):
        cp.add_section("Continuity")
    if isinstance(value, bool):
        cp.set("Continuity", key, "true" if value else "false")
    else:
        cp.set("Continuity", key, str(value))
    tmp = conf.with_suffix(".conf.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fp:
        cp.write(fp, space_around_delimiters=False)
    os.replace(tmp, conf)

    if key == "clipboard_sync":
        # Synchronize trusted KDE Connect clipboard plugin preference without enabling auto-copy globally unless opted in
        kdec_dir = get_config_dir() / "kdeconnect"
        val_s = "true" if bool(value) else "false"
        if kdec_dir.is_dir():
            for dev_dir in kdec_dir.iterdir():
                if not dev_dir.is_dir():
                    continue
                cb_conf = dev_dir / "kdeconnect_clipboard" / "config"
                if cb_conf.parent.is_dir() or cb_conf.is_file():
                    ini_set(cb_conf, "General", "autoShare", val_s)
                    ini_set(cb_conf, "General", "shareClipboard", val_s)

    bridge_bin = resolve_tool("kushagra-otp-bridge", ("libexec",))
    if bridge_bin:
        run_cmd([bridge_bin, "--reload", "--json"], timeout=2.0)
    return read_continuity_prefs()


def _parse_kdeconnect_id_name_lines(text: str) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        # Format from `kdeconnect-cli --list-devices --id-name-only`: `<id> <name>`
        parts = line.split(None, 1)
        if len(parts) == 2 and parts[0]:
            items.append((parts[0].strip(), parts[1].strip()))
    return items


def _probe_kdeconnect_device_props(dev_id: str, paired: bool, reachable_ids: set[str]) -> dict[str, Any]:
    battery_pct = -1
    charging = False
    is_reachable = dev_id in reachable_ids
    qdbus_bin = resolve_tool("qdbus-qt6", ("bin",)) or resolve_tool("qdbus6", ("bin",)) or resolve_tool("qdbus", ("bin",))
    if qdbus_bin and re.fullmatch(r"[A-Za-z0-9_]+", dev_id):
        rc_r, out_r, _ = run_cmd([qdbus_bin, "org.kde.kdeconnect", f"/modules/kdeconnect/devices/{dev_id}", "isReachable"], timeout=1.5)
        if rc_r == 0 and out_r.strip().lower() in ("true", "false"):
            is_reachable = out_r.strip().lower() == "true"
        if is_reachable:
            rc_b, out_b, _ = run_cmd([qdbus_bin, "org.kde.kdeconnect", f"/modules/kdeconnect/devices/{dev_id}/battery", "charge"], timeout=1.5)
            if rc_b == 0:
                try:
                    val = int(out_b.strip())
                    if 0 <= val <= 100:
                        battery_pct = val
                except ValueError:
                    pass
            rc_c, out_c, _ = run_cmd([qdbus_bin, "org.kde.kdeconnect", f"/modules/kdeconnect/devices/{dev_id}/battery", "isCharging"], timeout=1.5)
            if rc_c == 0:
                charging = out_c.strip().lower() == "true"
    return {
        "battery_pct": battery_pct,
        "charging": charging,
        "reachable": is_reachable,
        "paired": paired,
    }


def _generate_qr_svg_data_uri(payload: str) -> str:
    """Render an in-memory SVG data URI via qrencode (zero temp files on disk)."""
    qrencode_bin = resolve_tool("qrencode", ("bin",))
    if qrencode_bin:
        try:
            proc = subprocess.run(
                [qrencode_bin, "-t", "SVG", "-l", "M", "-m", "2", "-s", "5", "-o", "-", payload],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=3.0,
                check=False,
            )
            if proc.returncode == 0 and b"<svg" in proc.stdout:
                b64 = base64.b64encode(proc.stdout).decode("ascii")
                return f"data:image/svg+xml;base64,{b64}"
        except Exception:
            pass
    return ""


def _build_pairing_qr_info() -> tuple[str, str]:
    host_name = socket.gethostname() or "kushagra-pc"
    uri = f"kdeconnect://pair?host={host_name}&port=1716&app=kushagra-continuity"
    return uri, _generate_qr_svg_data_uri(uri)


def probe_continuity_status() -> dict[str, Any]:
    """Probe scrcpy, KDE Connect devices/battery, QR pairing URI, and kushagra-otp-watch."""
    mirror_bin = resolve_tool("kushagra-phone-mirror", ("bin",))
    data: dict[str, Any] = {}
    if mirror_bin:
        rc, parsed, _ = run_json_cmd([mirror_bin, "--check", "--json"], timeout=6.0)
        if rc == 0 and parsed:
            data = parsed

    otp_active = str((data.get("kdeconnect") or {}).get("otp_watch_service") or "unknown")
    otp_enabled = "unknown"
    systemctl_bin = resolve_tool("systemctl", ("bin",))
    if systemctl_bin:
        rc_a, out_a, _ = run_cmd([systemctl_bin, "--user", "is-active", "kushagra-otp-watch.service"], timeout=3.0)
        if out_a.strip():
            otp_active = out_a.strip()
        elif rc_a != 0 and otp_active == "unknown":
            otp_active = "inactive"
        _, out_e, _ = run_cmd([systemctl_bin, "--user", "is-enabled", "kushagra-otp-watch.service"], timeout=3.0)
        if out_e.strip():
            otp_enabled = out_e.strip()

    scrcpy_info = data.get("scrcpy") or {}
    adb_info = data.get("adb") or {}
    kdec_info = data.get("kdeconnect") or {}
    kdec_cli = resolve_tool("kdeconnect-cli", ("bin",))

    paired_entries: list[tuple[str, str]] = []
    avail_entries: list[tuple[str, str]] = []
    if kdec_cli:
        rc_p, out_p, _ = run_cmd([kdec_cli, "--list-devices", "--id-name-only"], timeout=3.0)
        if rc_p == 0:
            paired_entries = _parse_kdeconnect_id_name_lines(out_p)
        rc_a, out_a, _ = run_cmd([kdec_cli, "--list-available", "--id-name-only"], timeout=3.0)
        if rc_a == 0:
            avail_entries = _parse_kdeconnect_id_name_lines(out_a)

    avail_ids = {did for did, _ in avail_entries}
    paired_ids = {did for did, _ in paired_entries}
    devices_structured: list[dict[str, Any]] = []
    for did, dname in paired_entries:
        props = _probe_kdeconnect_device_props(did, paired=True, reachable_ids=avail_ids)
        devices_structured.append({
            "id": did,
            "name": dname,
            "paired": True,
            "reachable": props["reachable"],
            "battery_pct": props["battery_pct"],
            "charging": props["charging"],
        })
    nearby_unpaired: list[dict[str, Any]] = []
    for did, dname in avail_entries:
        if did in paired_ids:
            continue
        nearby_unpaired.append({
            "id": did,
            "name": dname,
            "paired": False,
            "reachable": True,
            "battery_pct": -1,
            "charging": False,
        })

    prefs = read_continuity_prefs()
    qr_uri, qr_data_uri = _build_pairing_qr_info()
    paired_count = max(int(kdec_info.get("paired_count") or 0), len(paired_entries))
    reachable_count = max(int(kdec_info.get("reachable_count") or 0), sum(1 for d in devices_structured if d["reachable"]))

    return {
        "scrcpy_installed": bool(scrcpy_info.get("installed", False)),
        "scrcpy_version": str(scrcpy_info.get("version") or "Not installed"),
        "adb_connected": int(adb_info.get("connected_devices") or 0),
        "kdeconnect_available": bool(kdec_info.get("cli_available", False) or kdec_cli),
        "paired_count": paired_count,
        "reachable_count": reachable_count,
        "devices": devices_structured or list(kdec_info.get("devices") or []),
        "nearby_unpaired": nearby_unpaired,
        "otp_watch_status": otp_active,
        "otp_watch_enabled": otp_enabled,
        "auto_copy_otp": bool(prefs["auto_copy_otp"]),
        "auto_clear_otp_seconds": int(prefs["auto_clear_otp_seconds"]),
        "clipboard_sync": bool(prefs["clipboard_sync"]),
        "pause_continuity": bool(prefs["pause_continuity"]),
        "qr_uri": qr_uri,
        "qr_data_uri": qr_data_uri,
        "privacy_rule": OTP_PRIVACY_NOTICE,
        "banking_advisory": str(
            (data.get("banking_advisory") or {}).get("guidance")
            or "Disable Android Developer Options / USB Debugging before opening Indian banking or UPI apps."
        ),
        "summary": (
            f"Continuity: {'Paused' if prefs['pause_continuity'] else ('OTP ' + otp_active)} · "
            f"Paired: {paired_count} ({reachable_count} online) · "
            f"scrcpy: {'Ready' if scrcpy_info.get('installed') else 'Setup Needed'}"
        ),
    }


def probe_dpi_status() -> dict[str, Any]:
    """Probe India DPI PKCS#11 diagnostics and TallyPrime 7.2 Bottles/WinApps tier."""
    doc_data: dict[str, Any] = {}
    tally_data: dict[str, Any] = {}

    doctor_bin = resolve_tool("kushagra-dpi-doctor", ("bin",))
    if doctor_bin:
        _, parsed, _ = run_json_cmd([doctor_bin, "--json"], timeout=8.0)
        if parsed:
            doc_data = parsed

    tally_bin = resolve_tool("kushagra-tally-setup", ("bin",))
    if tally_bin:
        _, parsed, _ = run_json_cmd([tally_bin, "status", "--json"], timeout=8.0)
        if parsed:
            tally_data = parsed

    checks = doc_data.get("checks") or {}
    pcscd = checks.get("pcscd_socket") or {}
    p11 = checks.get("p11_kit_server_socket") or {}
    readers_info = checks.get("opensc_readers") or {}
    opensc_info = checks.get("opensc_pkcs11") or {}
    sidecar_info = checks.get("sidecar") or {}

    hw = tally_data.get("hardware") or {}
    bottles = tally_data.get("bottles") or {}
    cups = tally_data.get("cups") or {}

    overall = str(doc_data.get("overall_status") or "unavailable")
    readers_cnt = int(readers_info.get("readers_detected") or 0)
    tally_status = str(bottles.get("status") or "unknown")

    return {
        "overall_status": overall,
        "pcscd_active": str(pcscd.get("active") or "unknown"),
        "p11_socket_active": str(p11.get("active") or "unknown"),
        "opensc_present": bool(opensc_info.get("exists", False)),
        "readers_detected": readers_cnt,
        "readers": list(readers_info.get("readers") or []),
        "sidecar_state": str(sidecar_info.get("container_state") or "unknown"),
        "tally_ram_tier": str(hw.get("tier_label") or hw.get("ram_tier") or "unknown"),
        "tally_bottles_status": tally_status,
        "tally_cups_status": str(cups.get("status") or "unknown"),
        "winapps_eligible": bool(hw.get("winapps_pro_ca_eligible", False)),
        "play_integrity_notice": PLAY_INTEGRITY_NOTICE,
        "tally_honest_note": TALLY_HONEST_NOTE,
        "raw_doctor": doc_data,
        "summary": f"DPI: {overall} · Readers: {readers_cnt} · Tally Bottles: {tally_status}",
    }


def _count_container_lines(raw_out: str) -> int:
    lines = [
        ln for ln in raw_out.splitlines()
        if ln.strip() and not ln.strip().upper().startswith(("CONTAINER ID", "ID ", "NAME"))
    ]
    return len(lines)


def probe_container_status() -> dict[str, Any]:
    """Inspect Podman, Toolbox, Distrobox, and /usr/libexec/kushagra-podman-compat."""
    podman_bin = resolve_tool("podman", ("bin",))
    toolbox_bin = resolve_tool("toolbox", ("bin",))
    distrobox_bin = resolve_tool("distrobox", ("bin",))
    compat_bin = resolve_tool("kushagra-podman-compat", ("libexec", "bin"))

    podman_version = "Not installed"
    if podman_bin:
        rc, out, _ = run_cmd([podman_bin, "--version"], timeout=4.0)
        if rc == 0 and out.strip():
            podman_version = out.strip()

    toolbox_out = ""
    toolbox_count = 0
    if toolbox_bin:
        rc, out, err = run_cmd([toolbox_bin, "list"], timeout=6.0)
        toolbox_out = (out or err).strip()
        if rc == 0:
            toolbox_count = _count_container_lines(out)

    distrobox_out = ""
    distrobox_count = 0
    if distrobox_bin:
        rc, out, err = run_cmd([distrobox_bin, "list", "--no-color"], timeout=6.0)
        if rc != 0 and "unknown flag" in (err + out).lower():
            rc, out, err = run_cmd([distrobox_bin, "list"], timeout=6.0)
        distrobox_out = (out or err).strip()
        if rc == 0:
            distrobox_count = _count_container_lines(out)

    return {
        "podman_available": bool(podman_bin),
        "podman_version": podman_version,
        "toolbox_available": bool(toolbox_bin),
        "toolbox_count": toolbox_count,
        "toolbox_output": toolbox_out or "toolbox not installed",
        "distrobox_available": bool(distrobox_bin),
        "distrobox_count": distrobox_count,
        "distrobox_output": distrobox_out or "distrobox not installed",
        "podman_compat_available": bool(compat_bin and Path(compat_bin).is_file()),
        "compat_status": "Ready" if compat_bin else "Helper not found",
        "summary": f"Toolbox: {toolbox_count} · Distrobox: {distrobox_count} · Compat: {'Ready' if compat_bin else 'N/A'}",
    }


def _read_os_release() -> tuple[str, str]:
    os_name = "Kushagra OS"
    os_version = "45"
    os_rel = Path("/etc/os-release")
    if os_rel.is_file():
        for line in os_rel.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("PRETTY_NAME="):
                os_name = line.split("=", 1)[1].strip().strip('"')
            elif line.startswith("VERSION_ID="):
                os_version = line.split("=", 1)[1].strip().strip('"')
    return os_name, os_version


def probe_bootc_status() -> dict[str, Any]:
    """Probe bootc deployment status, LiveCD mode, and Windows dual-boot readiness."""
    os_name, os_version = _read_os_release()
    live_session = False
    cmdline = Path("/proc/cmdline")
    if cmdline.is_file():
        live_session = "rd.live.image" in cmdline.read_text(encoding="utf-8", errors="ignore").split()

    bootc_bin = resolve_tool("bootc", ("bin", "sbin"))
    booted_image = "Unavailable (LiveCD / non-bootc host)"
    booted_version = os_version
    booted_digest = "n/a"
    staged_update = "None"
    if bootc_bin:
        rc, bdata, err = run_json_cmd([bootc_bin, "status", "--json"], timeout=6.0)
        if rc == 0 and isinstance(bdata, dict):
            status_obj = bdata.get("status") or {}
            booted = status_obj.get("booted") or {}
            img_wrap = booted.get("image") or {}
            img_ref = img_wrap.get("image") or {}
            if img_ref.get("image"):
                booted_image = str(img_ref["image"])
            if img_wrap.get("version"):
                booted_version = str(img_wrap["version"])
            if img_wrap.get("imageDigest"):
                booted_digest = str(img_wrap["imageDigest"])[:24]
            staged = status_obj.get("staged") or {}
            if staged:
                staged_img = ((staged.get("image") or {}).get("image") or {}).get("image")
                staged_update = str(staged_img or "Staged deployment ready")
        else:
            # bootc status requires root on Fedora 45; fall back to unprivileged rpm-ostree status --json
            ro_bin = resolve_tool("rpm-ostree", ("bin",))
            ro_ok = False
            if ro_bin:
                rc_r, rdata, _ = run_json_cmd([ro_bin, "status", "--json"], timeout=6.0)
                if rc_r == 0 and isinstance(rdata, dict):
                    deps = rdata.get("deployments") or []
                    b_dep = next((d for d in deps if d.get("booted")), None)
                    if b_dep:
                        ro_ok = True
                        ref = str(b_dep.get("container-image-reference") or "")
                        if ":" in ref and ref.startswith("ostree-image"):
                            ref = ref.split(":", 2)[-1].lstrip("/")
                        booted_image = ref or booted_image
                        booted_version = str(b_dep.get("version") or booted_version)
                        dig = str(b_dep.get("base-commit-meta", {}).get("ostree.manifest-digest") or b_dep.get("checksum") or "")
                        if dig:
                            booted_digest = dig[:24]
                        staged_dep = next((d for d in deps if d.get("staged")), None)
                        if staged_dep:
                            staged_update = str(staged_dep.get("version") or "Staged deployment ready")
            if not ro_ok:
                rc_t, out_t, _ = run_cmd([bootc_bin, "status"], timeout=6.0)
                if rc_t == 0 and out_t.strip():
                    booted_image = out_t.splitlines()[0].strip()
                elif err and "root privilege" in err.lower():
                    booted_image = f"{os_name} {os_version} (admin auth required for live bootc write status)"
                elif err:
                    booted_image = err.splitlines()[0].strip()

    windows_detected = False
    windows_bootnum = "none"
    windows_detail = "Windows Boot Manager not detected (single-OS host)"
    win_bin = resolve_tool("kushagra-reboot-windows", ("bin",))
    if win_bin:
        rc_w, out_w, err_w = run_cmd([win_bin, "--check"], timeout=4.0)
        combined_w = (out_w + "\n" + err_w).strip()
        for line in combined_w.splitlines():
            if line.startswith("BootNum:"):
                val = line.split(":", 1)[1].strip()
                windows_bootnum = val
                windows_detected = val.lower() not in ("", "none")
        if windows_detected:
            windows_detail = f"Windows Boot Manager detected (BootNum: {windows_bootnum})"

    return {
        "os_name": os_name,
        "os_version": os_version,
        "bootc_available": bool(bootc_bin),
        "booted_image": booted_image,
        "booted_version": booted_version,
        "booted_digest": booted_digest,
        "staged_update": staged_update,
        "live_session": live_session,
        "windows_detected": windows_detected,
        "windows_bootnum": windows_bootnum,
        "windows_detail": windows_detail,
        "summary": f"{os_name} · Staged: {staged_update}",
    }


def _has_module(mod_name: str) -> bool:
    """Safely check module presence without raising ModuleNotFoundError for missing parents."""
    try:
        return importlib.util.find_spec(mod_name) is not None
    except (ModuleNotFoundError, ImportError, ValueError):
        return False


def collect_cli_readiness() -> dict[str, Any]:
    """Collect headless readiness telemetry for --check --json without requiring Wayland."""
    pyqt6_modules = {
        "PyQt6": _has_module("PyQt6"),
        "PyQt6.QtCore": _has_module("PyQt6.QtCore"),
        "PyQt6.QtGui": _has_module("PyQt6.QtGui"),
        "PyQt6.QtQml": _has_module("PyQt6.QtQml"),
    }
    pyqt6_available = all(pyqt6_modules.values()) and HAS_PYQT6
    existing_import_paths = [p for p in QML_IMPORT_PATHS if os.path.isdir(p)]
    kirigami_available = any(
        os.path.isdir(os.path.join(p, "org", "kde", "kirigami")) for p in existing_import_paths
    )

    icon_path = resolve_icon_path()
    repo_root = resolve_repo_system_root()
    desktop_fallback = (
        repo_root / "share" / "applications" / "kushagra-control-center.desktop"
        if repo_root
        else DEFAULT_DESKTOP_PATH
    )
    launcher_fallback = repo_root / "bin" / "kushagra-control-center" if repo_root else DEFAULT_LAUNCHER_PATH

    tools_spec = (
        ("kushagra-ui-mode", ("bin",)),
        ("kushagra-layout-switch", ("bin",)),
        ("kushagra-glass-toggle", ("bin",)),
        ("kushagra-accessibility", ("bin",)),
        ("k-ai-detect", ("bin",)),
        ("k-ai-engine", ("bin",)),
        ("kushagra-ai-bench", ("bin",)),
        ("kushagra-voice-bench", ("bin",)),
        ("flatpak", ("bin",)),
        ("kushagra-phone-mirror", ("bin",)),
        ("kushagra-otp-watch", ("libexec",)),
        ("kushagra-dpi-doctor", ("bin",)),
        ("kushagra-india-dpi", ("bin",)),
        ("kushagra-tally-setup", ("bin",)),
        ("kushagra-podman-compat", ("libexec", "bin")),
        ("toolbox", ("bin",)),
        ("distrobox", ("bin",)),
        ("bootc", ("bin", "sbin")),
        ("kushagra-health-check", ("bin",)),
        ("kushagra-reboot-windows", ("bin",)),
        ("ujust", ("bin",)),
    )
    backend_clis: dict[str, dict[str, Any]] = {}
    for name, subdirs in tools_spec:
        resolved = resolve_tool(name, subdirs)
        backend_clis[name] = {"available": resolved is not None, "path": resolved}

    qml_exists = MAIN_QML_PATH.is_file()
    qml_valid = True
    qml_errors: list[str] = []
    if qml_exists and pyqt6_available and kirigami_available:
        try:
            from PyQt6.QtQml import QQmlComponent  # type: ignore[import-not-found]

            app = QGuiApplication.instance()
            created_app = False
            if app is None:
                if not os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY"):
                    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
                os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
                app = QGuiApplication([sys.argv[0]])
                created_app = True
            engine = QQmlApplicationEngine()
            for import_path in (
                *QML_IMPORT_PATHS,
                str(UI_MODULE_DIR),
                str(CONTROL_CENTER_DIR.parent),
            ):
                if os.path.isdir(import_path):
                    engine.addImportPath(import_path)
            comp = QQmlComponent(engine, QUrl.fromLocalFile(str(MAIN_QML_PATH)))
            if comp.isError():
                qml_valid = False
                qml_errors = [e.toString() for e in comp.errors()]
            del comp, engine
            if created_app and app is not None:
                app.quit()
        except Exception as exc:
            qml_valid = False
            qml_errors = [str(exc)]

    ready = bool(qml_exists and pyqt6_available and qml_valid)

    return {
        "tool": "kushagra-control-center",
        "status": "ready" if ready else ("missing_runtime" if qml_exists and qml_valid else "broken"),
        "ready": ready,
        "qml_path": str(MAIN_QML_PATH),
        "qml_exists": qml_exists,
        "qml_valid": qml_valid,
        "qml_errors": qml_errors,
        "launcher_exists": DEFAULT_LAUNCHER_PATH.is_file() or launcher_fallback.is_file(),
        "desktop_exists": DEFAULT_DESKTOP_PATH.is_file() or desktop_fallback.is_file(),
        "icon_path": str(icon_path),
        "icon_exists": icon_path.is_file(),
        "pyqt6_available": pyqt6_available,
        "pyqt6_modules": pyqt6_modules,
        "qt_quick_controls_style": os.environ.get("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop"),
        "qml_import_paths": list(QML_IMPORT_PATHS),
        "existing_qml_import_paths": existing_import_paths,
        "kirigami_available": kirigami_available,
        "wayland_display": os.environ.get("WAYLAND_DISPLAY") or None,
        "display": os.environ.get("DISPLAY") or None,
        "backend_clis": backend_clis,
        "honesty_notices": [
            PLAY_INTEGRITY_NOTICE,
            TALLY_HONEST_NOTE,
            OTP_PRIVACY_NOTICE,
            A11Y_HONEST_NOTICE,
        ],
    }


class AsyncTaskWorker(QThread):
    """Non-blocking background worker executing probe or CLI tasks off the GUI thread."""

    taskDone = pyqtSignal(object)

    def __init__(self, fn: Callable[[], Any], parent: Any = None) -> None:
        super().__init__(parent)
        self._fn = fn
        self._procs_lock = threading.Lock()
        self._procs: set[subprocess.Popen[str]] = set()

    def track_proc(self, proc: subprocess.Popen[str]) -> None:
        """Track an active subprocess so shutdown can terminate it cleanly."""
        with self._procs_lock:
            self._procs.add(proc)
            interrupted = self.isInterruptionRequested()
        if interrupted and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass

    def untrack_proc(self, proc: subprocess.Popen[str]) -> None:
        with self._procs_lock:
            self._procs.discard(proc)

    def _signal_children(self, *, force: bool = False) -> None:
        with self._procs_lock:
            procs = list(self._procs)
        for proc in procs:
            try:
                if proc.poll() is None:
                    proc.kill() if force else proc.terminate()
            except OSError:
                pass

    def cancel(self) -> None:
        """Cooperatively interrupt worker execution and stop active child processes."""
        self.requestInterruption()
        self._signal_children(force=False)
        self.quit()

    def force_stop_children(self) -> None:
        self._signal_children(force=True)

    def run(self) -> None:
        try:
            res = self._fn()
            self.taskDone.emit({"ok": True, "result": res, "cancelled": self.isInterruptionRequested()})
        except Exception as exc:
            self.taskDone.emit({"ok": False, "error": str(exc), "cancelled": self.isInterruptionRequested()})


class KushagraControlBackend(QObject):
    """Qt6/QML backend bridge for Kushagra Control Center (strictly list-argv, async QThread)."""

    busyChanged = pyqtSignal()
    activeTaskChanged = pyqtSignal()
    statusBannerChanged = pyqtSignal()
    statusLevelChanged = pyqtSignal()
    liveOutputChanged = pyqtSignal()
    uiStatusChanged = pyqtSignal()
    kaiStatusChanged = pyqtSignal()
    flathubStatusChanged = pyqtSignal()
    continuityStatusChanged = pyqtSignal()
    dpiStatusChanged = pyqtSignal()
    containerStatusChanged = pyqtSignal()
    bootcStatusChanged = pyqtSignal()
    healthCheckUpdated = pyqtSignal()
    aiBenchmarkUpdated = pyqtSignal()
    languageChanged = pyqtSignal()
    recommendedProfileChanged = pyqtSignal()
    actionCompleted = pyqtSignal(str, bool, str, str)

    def __init__(self, parent: Any = None, initial_page: int = 0) -> None:
        super().__init__(parent)
        self._initial_page = max(0, min(7, int(initial_page)))
        self._in_gui_loop = False
        lang_pref = read_appearance_prefs().get("language", "").lower()
        self._is_hindi = (lang_pref == "hi") if lang_pref in ("en", "hi") else os.environ.get("LANG", "").lower().startswith("hi")
        self._busy_count = 0
        self._active_task = ""
        self._status_banner = "तैयार — कुशाग्र नियंत्रण केंद्र" if self._is_hindi else "Ready — Kushagra OS Control Center"
        self._status_level = "info"
        self._live_output = ""
        self._workers: list[AsyncTaskWorker] = []
        self._shutting_down = False

        cfg_dir = get_config_dir()
        prefs = read_appearance_prefs()
        init_mode = prefs.get("ui_mode") or ""
        if init_mode not in VALID_UI_MODES:
            mf = cfg_dir / "kushagra" / "ui-mode"
            if mf.is_file():
                raw_m = mf.read_text(encoding="utf-8", errors="ignore").strip().lower()
                if raw_m in VALID_UI_MODES:
                    init_mode = raw_m
        if init_mode not in VALID_UI_MODES:
            sj = cfg_dir / "kushagra-ui-mode.json"
            if sj.is_file():
                try:
                    raw_m = str(json.loads(sj.read_text(encoding="utf-8", errors="ignore")).get("mode", "")).lower()
                    if raw_m in VALID_UI_MODES:
                        init_mode = raw_m
                except Exception:
                    pass
        if init_mode not in VALID_UI_MODES:
            init_mode = "probing"

        init_scheme = ini_get(cfg_dir / "kdeglobals", "General", "ColorScheme", "") or "KushagraLight"
        init_mica = prefs.get("mica_theme") or ("light" if "light" in init_scheme.lower() else "dark")
        if init_mica not in VALID_MICA_THEMES:
            init_mica = "light"
        init_tint = prefs.get("glass_tint") if prefs.get("glass_tint") in VALID_GLASS_TINTS else "tinted"
        init_tier_mode = prefs.get("glass_tier") if prefs.get("glass_tier") in VALID_GLASS_TIERS else "auto"
        init_circadian = str(prefs.get("circadian") or "").lower() in ("true", "1", "yes", "on")
        init_sound_muted = ini_get(cfg_dir / "plasmanotifyrc", "DoNotDisturb", "NotificationSoundsMuted", "").lower() in ("true", "1", "yes", "on")
        init_lg = 50
        lg_file = cfg_dir / "kushagra" / "liquid-glass-level"
        if lg_file.is_file():
            try:
                init_lg = max(0, min(100, int(lg_file.read_text(encoding="utf-8", errors="ignore").strip())))
            except Exception:
                init_lg = 50

        init_ram = 0.0
        try:
            for ln in Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                if ln.startswith("MemTotal:"):
                    init_ram = round(int(ln.split()[1]) / (1024 * 1024), 1)
                    break
        except Exception:
            pass

        self._ui_status: dict[str, Any] = {
            "mode": init_mode,
            "wallpaper": prefs.get("wallpaper") or "spatial",
            "mica_theme": init_mica,
            "circadian_schedule": init_circadian,
            "glass_tint": init_tint,
            "glass_tier": "tier2",
            "glass_tier_mode": init_tier_mode,
            "glass_tier_label": "Tier 2 · Balanced Blur",
            "liquid_glass_level": init_lg,
            "glass_enabled": True,
            "glass_backend": "stock-blur-fallback",
            "reduce_transparency": False,
            "high_contrast": False,
            "magnifier_enabled": False,
            "screen_reader_enabled": False,
            "low_ram_mode": False,
            "sound_muted": init_sound_muted,
            "color_scheme": init_scheme,
            "summary": "Probing desktop style...",
        }
        self._kai_status: dict[str, Any] = {
            "tier": 1,
            "tier_name": "probing",
            "ram_gib": init_ram,
            "vram_gib": 0.0,
            "local_enabled": False,
            "recommended_model": "Probing...",
            "model_loaded": False,
            "loaded_model": "None (0 MB idle)",
            "rss_mb": 0.0,
            "backend": "idle",
            "bench_tool": "kushagra-ai-bench",
            "summary": "Probing K-AI tier...",
        }
        self._kai_bench_output = "Click 'Run AI Benchmark' to profile local inference/voice latency."
        self._flathub_status: dict[str, Any] = {
            "flatpak_available": False,
            "bazaar_installed": False,
            "unfiltered": False,
            "verified_only": True,
            "remotes": [],
            "summary": "Probing Flathub remotes...",
        }
        init_c_prefs = read_continuity_prefs()
        self._continuity_status: dict[str, Any] = {
            "scrcpy_installed": False,
            "scrcpy_version": "Checking...",
            "adb_connected": 0,
            "kdeconnect_available": False,
            "paired_count": 0,
            "reachable_count": 0,
            "devices": [],
            "nearby_unpaired": [],
            "otp_watch_status": "checking",
            "otp_watch_enabled": "checking",
            "auto_copy_otp": bool(init_c_prefs["auto_copy_otp"]),
            "auto_clear_otp_seconds": int(init_c_prefs["auto_clear_otp_seconds"]),
            "clipboard_sync": bool(init_c_prefs["clipboard_sync"]),
            "pause_continuity": bool(init_c_prefs["pause_continuity"]),
            "qr_uri": "",
            "qr_data_uri": "",
            "privacy_rule": OTP_PRIVACY_NOTICE,
            "banking_advisory": "Disable Developer Options before opening Indian banking/UPI apps.",
            "summary": "Probing continuity services...",
        }
        self._dpi_status: dict[str, Any] = {
            "overall_status": "checking",
            "pcscd_active": "checking",
            "p11_socket_active": "checking",
            "opensc_present": False,
            "readers_detected": 0,
            "readers": [],
            "sidecar_state": "checking",
            "tally_ram_tier": "checking",
            "tally_bottles_status": "checking",
            "tally_cups_status": "checking",
            "winapps_eligible": False,
            "play_integrity_notice": PLAY_INTEGRITY_NOTICE,
            "tally_honest_note": TALLY_HONEST_NOTE,
            "summary": "Probing India DPI & TallyPrime...",
        }
        self._container_status: dict[str, Any] = {
            "podman_available": False,
            "podman_version": "Checking...",
            "toolbox_available": False,
            "toolbox_count": 0,
            "toolbox_output": "",
            "distrobox_available": False,
            "distrobox_count": 0,
            "distrobox_output": "",
            "podman_compat_available": False,
            "compat_status": "Checking...",
            "summary": "Probing Podman / Distrobox...",
        }
        self._bootc_status: dict[str, Any] = {
            "os_name": "Kushagra OS",
            "os_version": "45",
            "bootc_available": False,
            "booted_image": "Checking...",
            "booted_version": "45",
            "booted_digest": "n/a",
            "staged_update": "None",
            "live_session": False,
            "windows_detected": False,
            "windows_bootnum": "none",
            "windows_detail": "Checking dual-boot status...",
            "summary": "Probing bootc deployment...",
        }
        self._health_summary = "Not run yet"
        self._health_pass = 0
        self._health_warn = 0
        self._health_fail = 0
        self._health_log = "Click 'Run Health Check' to inspect all Kushagra OS subsystems."
        self._recommended_profile = build_recommended_profile(self._kai_status, self._ui_status, {})

    def setGuiLoopActive(self, active: bool) -> None:
        self._in_gui_loop = bool(active)

    @pyqtProperty(int, constant=True)
    def initialPage(self) -> int:
        return self._initial_page

    @pyqtProperty(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy_count > 0

    @pyqtProperty(str, notify=activeTaskChanged)
    def activeTask(self) -> str:
        return self._active_task

    @pyqtProperty(str, notify=statusBannerChanged)
    def statusBanner(self) -> str:
        return self._status_banner

    @pyqtProperty(str, notify=statusLevelChanged)
    def statusLevel(self) -> str:
        return self._status_level

    @pyqtProperty(str, notify=liveOutputChanged)
    def liveOutput(self) -> str:
        return self._live_output

    @pyqtProperty("QVariantMap", notify=uiStatusChanged)
    def uiStatus(self) -> dict[str, Any]:
        return dict(self._ui_status)

    @pyqtProperty(bool, notify=uiStatusChanged)
    def highContrastEnabled(self) -> bool:
        return bool(self._ui_status.get("high_contrast", False))

    @pyqtProperty("QVariantMap", notify=kaiStatusChanged)
    def kaiStatus(self) -> dict[str, Any]:
        return dict(self._kai_status)

    @pyqtProperty(str, notify=aiBenchmarkUpdated)
    def kaiBenchOutput(self) -> str:
        return self._kai_bench_output

    @pyqtProperty("QVariantMap", notify=flathubStatusChanged)
    def flathubStatus(self) -> dict[str, Any]:
        return dict(self._flathub_status)

    @pyqtProperty("QVariantMap", notify=continuityStatusChanged)
    def continuityStatus(self) -> dict[str, Any]:
        return dict(self._continuity_status)

    @pyqtProperty("QVariantMap", notify=dpiStatusChanged)
    def dpiStatus(self) -> dict[str, Any]:
        return dict(self._dpi_status)

    @pyqtProperty("QVariantMap", notify=containerStatusChanged)
    def containerStatus(self) -> dict[str, Any]:
        return dict(self._container_status)

    @pyqtProperty("QVariantMap", notify=bootcStatusChanged)
    def bootcStatus(self) -> dict[str, Any]:
        return dict(self._bootc_status)

    @pyqtProperty(str, notify=healthCheckUpdated)
    def healthSummary(self) -> str:
        return self._health_summary

    @pyqtProperty(int, notify=healthCheckUpdated)
    def healthPassCount(self) -> int:
        return self._health_pass

    @pyqtProperty(int, notify=healthCheckUpdated)
    def healthWarnCount(self) -> int:
        return self._health_warn

    @pyqtProperty(int, notify=healthCheckUpdated)
    def healthFailCount(self) -> int:
        return self._health_fail

    @pyqtProperty(bool, notify=languageChanged)
    def isHindi(self) -> bool:
        return self._is_hindi

    @pyqtSlot(bool)
    def setHindi(self, enabled: bool) -> None:
        clean = bool(enabled)
        if self._is_hindi == clean:
            return
        self._is_hindi = clean
        write_appearance_pref("Language", "hi" if clean else "en")
        if "Control Center" in self._status_banner or "नियंत्रण केंद्र" in self._status_banner:
            self._status_banner = "तैयार — कुशाग्र नियंत्रण केंद्र" if clean else "Ready — Kushagra OS Control Center"
            self.statusBannerChanged.emit()
        self.languageChanged.emit()

    @pyqtProperty("QVariantMap", notify=recommendedProfileChanged)
    def recommendedProfile(self) -> dict[str, Any]:
        return dict(self._recommended_profile)

    @pyqtProperty(str, notify=healthCheckUpdated)
    def healthLog(self) -> str:
        return self._health_log

    def _set_status(self, level: str, banner: str, output: str | None = None) -> None:
        self._status_level = level
        self._status_banner = banner
        self.statusLevelChanged.emit()
        self.statusBannerChanged.emit()
        if output is not None:
            self._live_output = strip_ansi(output).strip()
            self.liveOutputChanged.emit()

    def _begin_busy(self, label: str) -> None:
        was_busy = self._busy_count > 0
        self._busy_count += 1
        self._active_task = label
        self.activeTaskChanged.emit()
        if not was_busy:
            self.busyChanged.emit()

    def _end_busy(self) -> None:
        self._busy_count = max(0, self._busy_count - 1)
        if self._busy_count == 0:
            self._active_task = ""
            self.activeTaskChanged.emit()
            self.busyChanged.emit()

    def _run_async(self, label: str, fn: Callable[[], Any], on_done: Callable[[dict[str, Any]], None]) -> None:
        if self._shutting_down:
            return
        if not self._in_gui_loop or not HAS_PYQT6:
            try:
                res = fn()
                on_done({"ok": True, "result": res})
            except Exception as exc:
                on_done({"ok": False, "error": str(exc)})
            return

        self._begin_busy(label)
        worker = AsyncTaskWorker(fn, parent=None)
        self._workers.append(worker)

        def _drop_worker_ref() -> None:
            if worker in self._workers:
                self._workers.remove(worker)

        def _cleanup_and_handle(payload: dict[str, Any]) -> None:
            try:
                if self._shutting_down or payload.get("cancelled"):
                    return
                if _pyqt_sip is not None and _pyqt_sip.isdeleted(self):
                    return
                on_done(payload)
            finally:
                if not self._shutting_down and (_pyqt_sip is None or not _pyqt_sip.isdeleted(self)):
                    self._end_busy()
                _drop_worker_ref()

        worker.taskDone.connect(_cleanup_and_handle)
        worker.finished.connect(_drop_worker_ref)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    @pyqtSlot()
    def shutdownWorkers(self) -> None:
        """Cooperatively interrupt, terminate child processes, and join QThread workers."""
        self._shutting_down = True
        workers = [
            w for w in list(self._workers)
            if _pyqt_sip is None or not _pyqt_sip.isdeleted(w)
        ]
        for worker in workers:
            try:
                worker.taskDone.disconnect()
            except Exception:
                pass
            try:
                worker.cancel()
            except Exception:
                pass

        deadline = time.monotonic() + 0.6
        for worker in workers:
            try:
                if worker.isRunning():
                    rem_ms = max(50, int((deadline - time.monotonic()) * 1000))
                    worker.wait(rem_ms)
            except Exception:
                pass

        for worker in workers:
            try:
                if worker.isRunning():
                    worker.force_stop_children()
                    if not worker.wait(800):
                        worker.terminate()
                        worker.wait(500)
            except Exception:
                pass

        for worker in workers:
            try:
                if not worker.isRunning():
                    if worker in self._workers:
                        self._workers.remove(worker)
                    worker.setParent(None)
                    worker.deleteLater()
            except Exception:
                pass

    def _apply_probe_result(self, attr_name: str, signal: Any, data: dict[str, Any]) -> dict[str, Any]:
        setattr(self, attr_name, data)
        signal.emit()
        if attr_name in ("_ui_status", "_kai_status"):
            self._recommended_profile = build_recommended_profile(self._kai_status, self._ui_status)
            self.recommendedProfileChanged.emit()
        return data

    def _handle_action_payload(self, action: str, payload: dict[str, Any]) -> None:
        if not payload.get("ok"):
            err = str(payload.get("error") or "Operation failed")
            self._set_status("fail", f"{action}: {err}", err)
            self.actionCompleted.emit(action, False, err, err)
            return
        res = payload.get("result") or {}
        ok = bool(res.get("ok", True))
        level = str(res.get("level") or ("pass" if ok else "fail"))
        summary = str(res.get("summary") or ("Completed" if ok else "Failed"))
        detail = str(res.get("detail") or summary)
        self._set_status(level, summary, detail)
        if callable(res.get("after_emit")):
            res["after_emit"]()
        self.actionCompleted.emit(action, ok, summary, detail)

    @pyqtSlot()
    def refreshAll(self) -> None:
        """Refresh all 7 subsystem status probes sequentially inside one interruptible QThread."""
        probes: tuple[tuple[str, Callable[[], dict[str, Any]]], ...] = (
            ("ui", probe_ui_status),
            ("kai", probe_kai_status),
            ("flathub", probe_flathub_status),
            ("continuity", probe_continuity_status),
            ("dpi", probe_dpi_status),
            ("container", probe_container_status),
            ("bootc", probe_bootc_status),
        )

        def _is_cancelled() -> bool:
            if self._shutting_down:
                return True
            worker = _current_async_worker()
            return bool(worker is not None and worker.isInterruptionRequested())

        def _work() -> dict[str, Any]:
            parent_worker = _current_async_worker()
            results: dict[str, Any] = {}

            def _run_probe(probe_fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
                _WORKER_TLS.worker = parent_worker
                try:
                    return probe_fn()
                finally:
                    _WORKER_TLS.worker = None

            pool = concurrent.futures.ThreadPoolExecutor(max_workers=len(probes))
            try:
                futs = {pool.submit(_run_probe, probe_fn): key for key, probe_fn in probes}
                pending = set(futs.keys())
                while pending:
                    if _is_cancelled():
                        return {"_cancelled": True}
                    done, pending = concurrent.futures.wait(
                        pending, timeout=0.05, return_when=concurrent.futures.FIRST_COMPLETED
                    )
                    for fut in done:
                        results[futs[fut]] = fut.result()
                return results
            finally:
                pool.shutdown(wait=not _is_cancelled(), cancel_futures=True)

        def _done(payload: dict[str, Any]) -> None:
            if self._shutting_down or payload.get("cancelled"):
                return
            if not payload.get("ok"):
                self._set_status("warn", f"Refresh failed: {payload.get('error')}")
                return
            res = payload.get("result") or {}
            if res.get("_cancelled"):
                return
            probe_signals = (
                ("ui", "_ui_status", self.uiStatusChanged),
                ("kai", "_kai_status", self.kaiStatusChanged),
                ("flathub", "_flathub_status", self.flathubStatusChanged),
                ("continuity", "_continuity_status", self.continuityStatusChanged),
                ("dpi", "_dpi_status", self.dpiStatusChanged),
                ("container", "_container_status", self.containerStatusChanged),
                ("bootc", "_bootc_status", self.bootcStatusChanged),
            )
            for key, attr_name, sig in probe_signals:
                self._apply_probe_result(attr_name, sig, res[key])
            self._set_status("info", "All subsystem probes refreshed")

        self._run_async("Refreshing Kushagra OS telemetry...", _work, _done)

    # --- 1) UI Style ---
    @pyqtSlot(result="QVariantMap")
    def getUiStatus(self) -> dict[str, Any]:
        if not self._in_gui_loop:
            return self._apply_probe_result("_ui_status", self.uiStatusChanged, probe_ui_status())
        self._run_async(
            "Checking UI style...",
            probe_ui_status,
            lambda p: self._apply_probe_result("_ui_status", self.uiStatusChanged, p["result"]) if p.get("ok") else None,
        )
        return dict(self._ui_status)

    @pyqtSlot(str)
    def setUiMode(self, mode: str) -> None:
        clean = mode.strip().lower()
        alias_map = {
            "mac-glass": "mac-glass",
            "mac": "mac-glass",
            "studio": "mac-glass",
            "floating": "mac-glass",
            "windows-11": "windows-11",
            "windows": "windows-11",
            "classic": "windows-11",
            "familiar": "windows-11",
        }
        target_mode = alias_map.get(clean)
        if not target_mode:
            self._set_status("fail", f"Invalid UI mode '{mode}' (expected mac-glass or windows-11)")
            return

        def _work() -> dict[str, Any]:
            ui_mode_bin = resolve_tool("kushagra-ui-mode", ("bin",))
            if not ui_mode_bin:
                return {
                    "ok": False,
                    "level": "warn",
                    "summary": "kushagra-ui-mode CLI not found on host",
                    "detail": "Expected /usr/bin/kushagra-ui-mode (install/update image first).",
                }
            rc, out, err = run_cmd([ui_mode_bin, target_mode], timeout=15.0)
            write_appearance_pref("UiMode", target_mode)
            refreshed = probe_ui_status()
            if refreshed.get("mode") == "unknown":
                refreshed["mode"] = target_mode
            combined = strip_ansi((out + "\n" + err).strip())
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"UI style switched to {target_mode}" if rc == 0 else f"kushagra-ui-mode failed (exit {rc})",
                "detail": combined or f"Applied {target_mode}",
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async(f"Switching UI style to {target_mode}...", _work, lambda p: self._handle_action_payload("setUiMode", p))

    # --- 2) Glass, Wallpapers & Accessibility ---
    @pyqtSlot(str)
    def setWallpaper(self, name: str) -> None:
        clean = name.strip().lower()
        if clean == "goldengate":
            clean = "spatial"
        if clean not in VALID_WALLPAPERS:
            self._set_status("fail", f"Unknown wallpaper '{name}' (expected spatial, aurora, sunrise, forest, or silver)")
            return

        def _work() -> dict[str, Any]:
            ui_mode_bin = resolve_tool("kushagra-ui-mode", ("bin",))
            if ui_mode_bin and has_ui_mode_subcommand(ui_mode_bin, "wallpaper"):
                rc, out, err = run_cmd([ui_mode_bin, "wallpaper", clean], timeout=10.0)
                write_appearance_pref("Wallpaper", clean)
                refreshed = probe_ui_status()
                return {
                    "ok": rc == 0,
                    "level": "pass" if rc == 0 else "fail",
                    "summary": f"Wallpaper set to {clean.capitalize()}" if rc == 0 else f"Wallpaper change failed (exit {rc})",
                    "detail": strip_ansi((out + "\n" + err).strip()),
                    "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
                }

            asset = find_wallpaper_asset(clean)
            if asset is None:
                return {
                    "ok": False,
                    "level": "warn",
                    "summary": f"Wallpaper asset '{clean}' not staged on this host",
                    "detail": f"Checked /usr/share/wallpapers/kushagra-{clean} and /usr/share/kushagra-os/wallpapers/{clean}.*",
                }
            apply_wp = resolve_tool("plasma-apply-wallpaperimage", ("bin",))
            if not apply_wp:
                return {
                    "ok": False,
                    "level": "warn",
                    "summary": "plasma-apply-wallpaperimage unavailable",
                    "detail": f"Wallpaper found at {asset}, but plasma-apply-wallpaperimage is missing.",
                }
            rc, out, err = run_cmd([apply_wp, str(asset)], timeout=10.0)
            if rc == 0:
                write_appearance_pref("Wallpaper", clean)
            refreshed = probe_ui_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"Wallpaper set to {clean.capitalize()}" if rc == 0 else f"Wallpaper apply failed (exit {rc})",
                "detail": strip_ansi((out + "\n" + err).strip()) or str(asset),
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async(f"Applying {clean.capitalize()} wallpaper...", _work, lambda p: self._handle_action_payload("setWallpaper", p))

    @pyqtSlot(str)
    def setMicaTheme(self, theme: str) -> None:
        clean = theme.strip().lower()
        if clean not in VALID_MICA_THEMES:
            self._set_status("fail", f"Invalid Mica theme '{theme}' (expected light or dark)")
            return

        def _work() -> dict[str, Any]:
            cfg = get_config_dir()
            scheme = "KushagraLight" if clean == "light" else "KushagraDeep"
            user_data = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share")))
            has_spatial = Path("/usr/share/icons/KushagraSpatial").is_dir() or (user_data / "icons/KushagraSpatial").is_dir()
            has_spatial_light = Path("/usr/share/icons/KushagraSpatialLight").is_dir() or (user_data / "icons/KushagraSpatialLight").is_dir()
            if clean == "light":
                if has_spatial_light:
                    icon_theme = "KushagraSpatialLight"
                elif has_spatial:
                    icon_theme = "KushagraSpatial"
                else:
                    icon_theme = "Papirus-Light" if Path("/usr/share/icons/Papirus-Light").is_dir() else "breeze"
            else:
                if has_spatial:
                    icon_theme = "KushagraSpatial"
                else:
                    icon_theme = "Papirus-Dark" if Path("/usr/share/icons/Papirus-Dark").is_dir() else "breeze-dark"
            lnf = "org.kde.breeze.desktop" if clean == "light" else "org.kde.breezedark.desktop"
            logs: list[str] = []

            ui_mode_bin = resolve_tool("kushagra-ui-mode", ("bin",))
            if ui_mode_bin and has_ui_mode_subcommand(ui_mode_bin, "theme"):
                rc, out, err = run_cmd([ui_mode_bin, "theme", clean], timeout=10.0)
                logs.append((out + "\n" + err).strip())
            else:
                apply_cs = resolve_tool("plasma-apply-colorscheme", ("bin",))
                if apply_cs and (os.environ.get("DBUS_SESSION_BUS_ADDRESS") or os.environ.get("WAYLAND_DISPLAY")):
                    rc_cs, out_cs, err_cs = run_cmd([apply_cs, scheme], timeout=6.0)
                    logs.append(f"plasma-apply-colorscheme {scheme}: rc={rc_cs} {(out_cs or err_cs).strip()}")
                ini_set(cfg / "kdeglobals", "General", "ColorScheme", scheme)
                ini_set(cfg / "kdeglobals", "Icons", "Theme", icon_theme)
                ini_set(cfg / "kdeglobals", "KDE", "LookAndFeelPackage", lnf)
                ini_set(cfg / "kwinrc", "org.kde.kdecoration2", "library", "org.kushagra.decoration")
                ini_set(cfg / "kwinrc", "org.kde.kdecoration2", "theme", "kushagra")
                gsettings_bin = resolve_tool("gsettings", ("bin",))
                if gsettings_bin:
                    run_cmd(
                        [gsettings_bin, "set", "org.gnome.desktop.interface", "color-scheme",
                         "prefer-light" if clean == "light" else "prefer-dark"],
                        timeout=3.0,
                    )
                reconfigure_kwin()

            write_appearance_pref("MicaTheme", clean)
            refreshed = probe_ui_status()
            return {
                "ok": True,
                "level": "pass",
                "summary": f"Kushagra theme set to {clean.capitalize()} ({refreshed.get('color_scheme', scheme)})",
                "detail": "\n".join(l for l in logs if l) or f"Applied {scheme} and icon theme {icon_theme}",
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async(f"Switching theme to {clean}...", _work, lambda p: self._handle_action_payload("setMicaTheme", p))

    @pyqtSlot(bool)
    def setCircadianSchedule(self, enabled: bool) -> None:
        clean = bool(enabled)

        def _work() -> dict[str, Any]:
            write_appearance_pref("CircadianSchedule", "true" if clean else "false")
            write_appearance_pref("CircadianLightStart", "07:00")
            write_appearance_pref("CircadianDeepStart", "19:00")
            target_polar = ""
            if clean:
                hour = time.localtime().tm_hour
                target_polar = "light" if 7 <= hour < 19 else "dark"
                ui_mode_bin = resolve_tool("kushagra-ui-mode", ("bin",))
                if ui_mode_bin and has_ui_mode_subcommand(ui_mode_bin, "theme"):
                    run_cmd([ui_mode_bin, "theme", target_polar], timeout=10.0)
                else:
                    cfg = get_config_dir()
                    scheme = "KushagraLight" if target_polar == "light" else "KushagraDeep"
                    ini_set(cfg / "kdeglobals", "General", "ColorScheme", scheme)
                    reconfigure_kwin()
                write_appearance_pref("MicaTheme", target_polar)
            refreshed = probe_ui_status()
            summary = (
                f"Circadian Light/Deep schedule ENABLED (07:00 Light / 19:00 Deep · active: {target_polar})"
                if clean
                else "Circadian Light/Deep schedule DISABLED (manual theme control)"
            )
            return {
                "ok": True,
                "level": "pass",
                "summary": summary,
                "detail": summary,
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async(
            "Updating Circadian Light/Deep schedule...",
            _work,
            lambda p: self._handle_action_payload("setCircadianSchedule", p),
        )

    @pyqtSlot(str)
    def setGlassTier(self, tier: str) -> None:
        clean = tier.strip().lower()
        alias = {"1": "tier1", "2": "tier2", "3": "tier3"}.get(clean, clean)
        if alias not in VALID_GLASS_TIERS:
            self._set_status("fail", f"Invalid glass tier '{tier}' (expected auto, tier1, tier2, or tier3)")
            return

        def _work() -> dict[str, Any]:
            cfg = get_config_dir()
            glass_bin = resolve_tool("kushagra-glass-toggle", ("bin",))
            rc = 0
            detail = ""
            supports_tier = False
            if glass_bin and Path(glass_bin).is_file():
                rc_h, out_h, err_h = run_cmd([glass_bin, "--help"], timeout=3.0)
                if rc_h in (0, 1, 2) and "--tier" in (out_h + "\n" + err_h):
                    supports_tier = True
            if glass_bin and supports_tier:
                rc, out, err = run_cmd([glass_bin, "--tier", alias, "--json"], timeout=8.0)
                detail = strip_ansi((out + "\n" + err).strip())
            else:
                write_appearance_pref("TierMode", alias, group="Glass")
                eff_tier = "tier2" if alias == "auto" else alias
                write_appearance_pref("ActiveTier", eff_tier, group="Glass")
                if eff_tier == "tier3":
                    ini_set(cfg / "kwinrc", "Plugins", "glassEnabled", "false")
                    ini_set(cfg / "kwinrc", "Plugins", "blurEnabled", "false")
                else:
                    ini_set(cfg / "kwinrc", "Plugins", "glassEnabled", "true")
                    ini_set(cfg / "kwinrc", "Effect-blurplus", "BlurStrength", "14" if eff_tier == "tier1" else "12")
                reconfigure_kwin()
                detail = f"Saved Glass TierMode={alias} (active={eff_tier})"

            refreshed = probe_ui_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"Glass Tier set to {alias.upper()}",
                "detail": detail,
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async(
            f"Applying Glass {alias.upper()}...",
            _work,
            lambda p: self._handle_action_payload("setGlassTier", p),
        )

    @pyqtSlot(bool)
    def setSoundMuted(self, muted: bool) -> None:
        clean = bool(muted)

        def _work() -> dict[str, Any]:
            cfg = get_config_dir()
            ini_set(cfg / "plasmanotifyrc", "DoNotDisturb", "NotificationSoundsMuted", "true" if clean else "false")
            ini_set(cfg / "plasmanotifyrc", "Sounds", "Theme", "kushagra")
            write_appearance_pref("Muted", "true" if clean else "false", group="Sound")

            audio_detail = "Notification cues muted" if clean else "Notification cues unmuted"
            wpctl_bin = resolve_tool("wpctl", ("bin",))
            pactl_bin = resolve_tool("pactl", ("bin",))
            if wpctl_bin:
                rc_a, _, _ = run_cmd([wpctl_bin, "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if clean else "0"], timeout=3.0)
                if rc_a == 0:
                    audio_detail += " + PipeWire default sink updated"
            elif pactl_bin:
                rc_a, _, _ = run_cmd([pactl_bin, "set-sink-mute", "@DEFAULT_SINK@", "1" if clean else "0"], timeout=3.0)
                if rc_a == 0:
                    audio_detail += " + PulseAudio default sink updated"

            refreshed = probe_ui_status()
            return {
                "ok": True,
                "level": "pass",
                "summary": f"System & Notification Sound {'MUTED' if clean else 'UNMUTED'}",
                "detail": audio_detail,
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async(
            "Updating system sound mute...",
            _work,
            lambda p: self._handle_action_payload("setSoundMuted", p),
        )

    @pyqtSlot(str)
    def setGlassTint(self, tint: str) -> None:
        clean = tint.strip().lower()
        if clean not in VALID_GLASS_TINTS:
            self._set_status("fail", f"Invalid glass tint '{tint}' (expected tinted or clear)")
            return

        def _work() -> dict[str, Any]:
            cfg = get_config_dir()
            kwinrc = cfg / "kwinrc"
            blur_strength = "12" if clean == "tinted" else "10"
            noise_strength = "2"
            contrast = "1.14" if clean == "tinted" else "1.02"
            brightness = "0.98" if clean == "tinted" else "1.0"
            saturation = "1.15" if clean == "tinted" else "1.02"

            rc = 0
            detail = ""
            glass_bin = resolve_tool("kushagra-glass-toggle", ("bin",))
            if glass_bin:
                rc, out, err = run_cmd([glass_bin, "--tint", clean, "--json"], timeout=8.0)
                detail = strip_ansi((out + "\n" + err).strip())
            else:
                for grp in ("Effect-blur", "Effect-blurplus"):
                    ini_set(kwinrc, grp, "BlurStrength", blur_strength)
                    ini_set(kwinrc, grp, "NoiseStrength", noise_strength)
                ini_set(kwinrc, "Effect-blurplus", "Contrast", contrast)
                ini_set(kwinrc, "Effect-blurplus", "Brightness", brightness)
                ini_set(kwinrc, "Effect-blurplus", "Saturation", saturation)
                reconfigure_kwin()
                detail = f"Updated kwinrc Effect-blur/Effect-blurplus (BlurStrength={blur_strength}, NoiseStrength={noise_strength}, Contrast={contrast})."

            write_appearance_pref("GlassTint", clean)
            refreshed = probe_ui_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"Glass tint set to {clean.capitalize()} (BlurStrength={blur_strength}, Contrast={contrast})",
                "detail": detail,
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async(f"Applying {clean} glass tint...", _work, lambda p: self._handle_action_payload("setGlassTint", p))

    @pyqtSlot(int)
    def setLiquidGlassLevel(self, level: int) -> None:
        clamped = max(0, min(100, int(level)))

        def _work() -> dict[str, Any]:
            cfg = get_config_dir()
            lg_bin = resolve_tool("kushagra-liquid-glass", ("bin",))
            rc = 0
            detail = ""
            if lg_bin and Path(lg_bin).is_file():
                rc, out, err = run_cmd([lg_bin, str(clamped)], timeout=8.0)
                detail = strip_ansi((out + "\n" + err).strip())
            else:
                lg_state = cfg / "kushagra" / "liquid-glass-level"
                lg_state.parent.mkdir(parents=True, exist_ok=True)
                lg_state.write_text(f"{clamped}\n", encoding="utf-8")
                blur_val = str(round(10 + (clamped / 100.0) * 4))
                ini_set(cfg / "kwinrc", "Effect-blurplus", "BlurStrength", blur_val)
                ini_set(cfg / "kwinrc", "Effect-blurplus", "DockBlurStrength", blur_val)
                reconfigure_kwin()
                detail = f"Saved liquid-glass-level={clamped} (BlurStrength={blur_val})."

            tint_pref = "clear" if clamped <= 25 else "tinted"
            write_appearance_pref("GlassTint", tint_pref)
            refreshed = probe_ui_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"Liquid Glass transparency set to {clamped}%",
                "detail": detail,
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async(f"Applying Liquid Glass {clamped}%...", _work, lambda p: self._handle_action_payload("setLiquidGlassLevel", p))

    @pyqtSlot(bool)
    def setReduceTransparency(self, enabled: bool) -> None:
        def _work() -> dict[str, Any]:
            glass_bin = resolve_tool("kushagra-glass-toggle", ("bin",))
            if glass_bin:
                rc, out, err = run_cmd(
                    [glass_bin, "--reduce-transparency", "on" if enabled else "off", "--json"],
                    timeout=8.0,
                )
                detail = strip_ansi((out + "\n" + err).strip())
            else:
                kwinrc = get_config_dir() / "kwinrc"
                ini_set(kwinrc, "Plugins", "blurEnabled", "false" if enabled else "true")
                ini_set(kwinrc, "Plugins", "kwin4_effect_translucencyEnabled", "false")
                reconfigure_kwin()
                rc = 0
                detail = f"Updated {kwinrc} blurEnabled={'false' if enabled else 'true'}"

            refreshed = probe_ui_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"Reduce Transparency {'ENABLED' if enabled else 'DISABLED'}",
                "detail": detail,
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async("Updating transparency...", _work, lambda p: self._handle_action_payload("setReduceTransparency", p))

    @pyqtSlot(bool)
    def setHighContrast(self, enabled: bool) -> None:
        def _work() -> dict[str, Any]:
            cfg = get_config_dir()
            glass_bin = resolve_tool("kushagra-glass-toggle", ("bin",))
            a11y_bin = resolve_tool("kushagra-accessibility", ("bin",))
            arg = "on" if enabled else "off"
            rc = 0
            logs: list[str] = []
            if a11y_bin:
                rc, out_a, err_a = run_cmd([a11y_bin, "high-contrast", arg, "--json"], timeout=8.0)
                if out_a or err_a:
                    logs.append(strip_ansi((out_a + "\n" + err_a).strip()))
            elif glass_bin:
                rc, out_g, err_g = run_cmd([glass_bin, "--high-contrast", arg, "--json"], timeout=8.0)
                if out_g or err_g:
                    logs.append(strip_ansi((out_g + "\n" + err_g).strip()))
            else:
                ini_set(cfg / "kdeglobals", "KDE", "contrast", "7" if enabled else "4")
                ini_set(cfg / "breezerc", "Common", "OutlineEnabled", "true")
                reconfigure_kwin()
            refreshed = probe_ui_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"High Contrast & 1px Border {'ENABLED' if enabled else 'DISABLED'}",
                "detail": "\n".join(l for l in logs if l) or A11Y_HONEST_NOTICE,
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async("Updating high-contrast accessibility...", _work, lambda p: self._handle_action_payload("setHighContrast", p))

    @pyqtSlot(bool)
    def setLowRamMode(self, enabled: bool) -> None:
        def _work() -> dict[str, Any]:
            action = "enable" if enabled else "disable"
            ujust_bin = resolve_tool("ujust", ("bin",))
            rc = 1
            out = ""
            err = ""
            if ujust_bin and Path("/usr/share/ublue-os/just/60-custom.just").is_file():
                rc, out, err = run_cmd([ujust_bin, "low-ram-mode", action], timeout=10.0)

            if rc != 0:
                cfg = get_config_dir()
                ini_set(cfg / "baloofilerc", "Basic Settings", "Indexing-Enabled", "false" if enabled else "true")
                ini_set(cfg / "kwinrc", "Plugins", "blurEnabled", "false" if enabled else "true")
                ini_set(cfg / "kwinrc", "KDE", "AnimationDurationFactor", "0.5" if enabled else "1.0")
                ini_set(cfg / "kwinrc", "KWin", "AnimationDurationFactor", "0.5" if enabled else "1.0")
                glass_bin = resolve_tool("kushagra-glass-toggle", ("bin",))
                if glass_bin:
                    run_cmd([glass_bin, "off" if enabled else "auto"], timeout=6.0)
                reconfigure_kwin()
                rc = 0
                out = f"Applied Low-RAM Mode ({action}) via direct kwriteconfig6/glass-toggle."

            refreshed = probe_ui_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"Low-RAM Mode {'ENABLED' if enabled else 'DISABLED'}",
                "detail": strip_ansi((out + "\n" + err).strip()),
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async("Updating Low-RAM Mode...", _work, lambda p: self._handle_action_payload("setLowRamMode", p))

    @pyqtSlot()
    def applyRecommendedProfile(self) -> None:
        """Apply optimal Glass/Tint/Low-RAM/AI settings calibrated for detected hardware."""
        def _work() -> dict[str, Any]:
            cfg = get_config_dir()
            kai_now = probe_kai_status()
            ui_now = probe_ui_status()
            rec = build_recommended_profile(kai_now, ui_now)
            logs: list[str] = [f"Detected {rec['profile_id']}: {rec['summary_en']}"]

            low_ram = bool(rec["low_ram_mode"])
            ini_set(cfg / "baloofilerc", "Basic Settings", "Indexing-Enabled", "false" if low_ram else "true")
            ini_set(cfg / "kwinrc", "KDE", "AnimationDurationFactor", "0.5" if low_ram else "1.0")
            ini_set(cfg / "kwinrc", "KWin", "AnimationDurationFactor", "0.5" if low_ram else "1.0")

            glass_bin = resolve_tool("kushagra-glass-toggle", ("bin",))
            if glass_bin:
                cmd = [
                    glass_bin,
                    "on" if rec["glass_enabled"] else "off",
                    "--tint",
                    str(rec["glass_tint"]),
                    "--reduce-transparency",
                    "on" if rec["reduce_transparency"] else "off",
                    "--json",
                ]
                _, out_g, err_g = run_cmd(cmd, timeout=8.0)
                if out_g or err_g:
                    logs.append(strip_ansi((out_g + "\n" + err_g).strip()))
            write_appearance_pref("GlassTint", str(rec["glass_tint"]))

            if rec["unload_model"] and kai_now.get("model_loaded"):
                eng_bin = resolve_tool("k-ai-engine", ("bin",))
                if eng_bin:
                    _, out_e, err_e = run_cmd([eng_bin, "unload"], timeout=8.0)
                    if out_e or err_e:
                        logs.append(strip_ansi((out_e + "\n" + err_e).strip()))

            reconfigure_kwin()
            ref_ui = probe_ui_status()
            ref_kai = probe_kai_status()
            sum_txt = rec["summary_hi"] if self._is_hindi else rec["summary_en"]

            def _refresh() -> None:
                self._apply_probe_result("_ui_status", self.uiStatusChanged, ref_ui)
                self._apply_probe_result("_kai_status", self.kaiStatusChanged, ref_kai)

            return {
                "ok": True,
                "level": "pass",
                "summary": f"Recommended Profile Applied · {sum_txt}",
                "detail": "\n".join(l for l in logs if l),
                "after_emit": _refresh,
            }

        self._run_async("Applying recommended hardware profile...", _work, lambda p: self._handle_action_payload("applyRecommendedProfile", p))

    @pyqtSlot(bool)
    def setMagnifier(self, enabled: bool) -> None:
        def _work() -> dict[str, Any]:
            a11y_bin = resolve_tool("kushagra-accessibility", ("bin",))
            if not a11y_bin:
                return {"ok": False, "level": "warn", "summary": "kushagra-accessibility not found"}
            rc, out, err = run_cmd([a11y_bin, "magnifier", "on" if enabled else "off", "--json"], timeout=8.0)
            refreshed = probe_ui_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"KWin Magnifier {'ENABLED' if enabled else 'DISABLED'} (Meta+= / Meta+-)",
                "detail": strip_ansi((out + "\n" + err).strip()),
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async("Toggling KWin Magnifier...", _work, lambda p: self._handle_action_payload("setMagnifier", p))

    @pyqtSlot(bool)
    def setScreenReader(self, enabled: bool) -> None:
        def _work() -> dict[str, Any]:
            a11y_bin = resolve_tool("kushagra-accessibility", ("bin",))
            if not a11y_bin:
                return {"ok": False, "level": "warn", "summary": "kushagra-accessibility not found"}
            rc, out, err = run_cmd([a11y_bin, "enable" if enabled else "disable", "--json"], timeout=8.0)
            refreshed = probe_ui_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"AT-SPI2 Screen Reader {'ENABLED' if enabled else 'DISABLED'}",
                "detail": strip_ansi((out + "\n" + err).strip()) or A11Y_HONEST_NOTICE,
                "after_emit": lambda: self._apply_probe_result("_ui_status", self.uiStatusChanged, refreshed),
            }

        self._run_async("Updating AT-SPI2 Screen Reader...", _work, lambda p: self._handle_action_payload("setScreenReader", p))

    # --- 3) K-AI Engine & Models ---
    @pyqtSlot(result="QVariantMap")
    def getKaiStatus(self) -> dict[str, Any]:
        if not self._in_gui_loop:
            return self._apply_probe_result("_kai_status", self.kaiStatusChanged, probe_kai_status())
        self._run_async(
            "Probing K-AI engine...",
            probe_kai_status,
            lambda p: self._apply_probe_result("_kai_status", self.kaiStatusChanged, p["result"]) if p.get("ok") else None,
        )
        return dict(self._kai_status)

    @pyqtSlot()
    def unloadKaiModel(self) -> None:
        def _work() -> dict[str, Any]:
            engine_bin = resolve_tool("k-ai-engine", ("bin",))
            if not engine_bin:
                return {"ok": False, "level": "warn", "summary": "k-ai-engine CLI not found"}
            rc, out, err = run_cmd([engine_bin, "unload"], timeout=10.0)
            refreshed = probe_kai_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": "K-AI local model unloaded (0 MB RAM)" if rc == 0 else "Model unload failed",
                "detail": strip_ansi((out + "\n" + err).strip()),
                "after_emit": lambda: self._apply_probe_result("_kai_status", self.kaiStatusChanged, refreshed),
            }

        self._run_async("Unloading K-AI local model...", _work, lambda p: self._handle_action_payload("unloadKaiModel", p))

    @pyqtSlot()
    @pyqtSlot(bool)
    def runAiBenchmark(self, synthetic: bool = True) -> None:
        def _work() -> dict[str, Any]:
            ai_bench = resolve_tool("kushagra-ai-bench", ("bin",))
            voice_bench = resolve_tool("kushagra-voice-bench", ("bin",))
            target_bin = ai_bench or voice_bench
            if not target_bin:
                return {
                    "ok": False,
                    "level": "warn",
                    "summary": "No AI benchmark CLI found (kushagra-ai-bench / kushagra-voice-bench)",
                    "detail": "Install/stage kushagra-ai-bench or kushagra-voice-bench.",
                }
            argv = [target_bin, "--synthetic", "--json"] if synthetic else [target_bin, "--json"]
            rc, parsed, err = run_json_cmd(argv, timeout=45.0)
            if parsed is None:
                rc_raw, out_raw, err_raw = run_cmd(argv, timeout=45.0)
                text = strip_ansi((out_raw + "\n" + err_raw).strip())
                rc = rc_raw
            else:
                text = json.dumps(parsed, indent=2, ensure_ascii=False)
            self._kai_bench_output = text or err or "No benchmark output"
            refreshed = probe_kai_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "warn",
                "summary": f"Benchmark complete via {Path(target_bin).name} ({'synthetic' if synthetic else 'live'})",
                "detail": self._kai_bench_output,
                "after_emit": lambda: (
                    self.aiBenchmarkUpdated.emit(),
                    self._apply_probe_result("_kai_status", self.kaiStatusChanged, refreshed),
                ),
            }

        self._run_async("Running AI benchmark...", _work, lambda p: self._handle_action_payload("runAiBenchmark", p))

    @pyqtSlot()
    def launchKaiDrawer(self) -> None:
        drawer_bin = resolve_tool("k-ai-drawer", ("bin",))
        if not drawer_bin:
            self._set_status("warn", "k-ai-drawer CLI not found")
            return
        ok, msg = spawn_detached([drawer_bin])
        self._set_status("pass" if ok else "fail", "Opened Ai साथी" if ok else msg, msg)

    # --- 4) Install Apps (Flathub / Bazaar) ---
    @pyqtSlot(result="QVariantMap")
    def getFlathubStatus(self) -> dict[str, Any]:
        if not self._in_gui_loop:
            return self._apply_probe_result("_flathub_status", self.flathubStatusChanged, probe_flathub_status())
        self._run_async(
            "Probing Flathub remotes...",
            probe_flathub_status,
            lambda p: self._apply_probe_result("_flathub_status", self.flathubStatusChanged, p["result"]) if p.get("ok") else None,
        )
        return dict(self._flathub_status)

    @pyqtSlot()
    def launchBazaar(self) -> None:
        def _work() -> dict[str, Any]:
            gio_bin = resolve_tool("gio", ("bin",))
            desktop_candidates = [
                Path("/var/lib/flatpak/exports/share/applications/io.github.kolunmi.Bazaar.desktop"),
                Path(os.path.expanduser("~")) / ".local/share/flatpak/exports/share/applications/io.github.kolunmi.Bazaar.desktop",
            ]
            desktop_file = next((p for p in desktop_candidates if p.is_file()), None)
            if gio_bin and desktop_file is not None:
                ok, msg = spawn_detached([gio_bin, "launch", str(desktop_file)])
                return {"ok": ok, "level": "pass" if ok else "fail", "summary": "Launched Bazaar Store" if ok else msg, "detail": msg}
            if gio_bin:
                rc, out, err = run_cmd([gio_bin, "launch", "io.github.kolunmi.Bazaar.desktop"], timeout=6.0)
                if rc == 0:
                    return {"ok": True, "level": "pass", "summary": "Launched Bazaar Store", "detail": out.strip()}
                flatpak_bin = resolve_tool("flatpak", ("bin",))
                if not flatpak_bin:
                    return {"ok": False, "level": "warn", "summary": "Bazaar launcher failed", "detail": (err or out).strip()}
            flatpak_bin = resolve_tool("flatpak", ("bin",))
            if flatpak_bin:
                ok, msg = spawn_detached([flatpak_bin, "run", "io.github.kolunmi.Bazaar"])
                return {"ok": ok, "level": "pass" if ok else "fail", "summary": "Launched Bazaar Store" if ok else msg, "detail": msg}
            return {"ok": False, "level": "warn", "summary": "Neither gio nor flatpak found to launch Bazaar"}

        self._run_async("Launching Bazaar App Store...", _work, lambda p: self._handle_action_payload("launchBazaar", p))

    @pyqtSlot()
    def toggleUnfilteredFlathub(self) -> None:
        def _work() -> dict[str, Any]:
            flatpak_bin = resolve_tool("flatpak", ("bin",))
            if not flatpak_bin:
                return {"ok": False, "level": "warn", "summary": "flatpak CLI not available"}
            cur = probe_flathub_status()
            target_unfilter = not bool(cur.get("unfiltered", False))
            pkexec_bin = resolve_tool("pkexec", ("bin",))
            prefix = [pkexec_bin] if (pkexec_bin and os.geteuid() != 0) else []
            if target_unfilter:
                run_cmd(
                    [*prefix, flatpak_bin, "remote-add", "--if-not-exists", "--system", "flathub",
                     "https://dl.flathub.org/repo/flathub.flatpakrepo"],
                    timeout=30.0,
                )
                rc, out, err = run_cmd(
                    [*prefix, flatpak_bin, "remote-modify", "--system", "--enable", "--subset=", "flathub"],
                    timeout=30.0,
                )
                note = "Unfiltered Flathub enabled. Tip: run 'ujust flathub-unfilter' once to persist across reboots."
            else:
                rc, out, err = run_cmd(
                    [*prefix, flatpak_bin, "remote-modify", "--system", "--subset=verified", "flathub"],
                    timeout=30.0,
                )
                note = "Restored Verified-Only subset on system 'flathub' remote."

            refreshed = probe_flathub_status()
            detail = "\n".join(x for x in (strip_ansi((out + "\n" + err).strip()), note) if x)
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": ("Unfiltered Flathub ENABLED" if target_unfilter else "Verified-Only Flathub RESTORED") if rc == 0 else f"Flathub toggle failed (exit {rc})",
                "detail": detail,
                "after_emit": lambda: self._apply_probe_result("_flathub_status", self.flathubStatusChanged, refreshed),
            }

        self._run_async("Updating Flathub remote policy...", _work, lambda p: self._handle_action_payload("toggleUnfilteredFlathub", p))

    # --- 5) Phone Mirror & In-Memory OTP ---
    @pyqtSlot(result="QVariantMap")
    def getContinuityStatus(self) -> dict[str, Any]:
        if not self._in_gui_loop:
            return self._apply_probe_result("_continuity_status", self.continuityStatusChanged, probe_continuity_status())
        self._run_async(
            "Probing continuity services...",
            probe_continuity_status,
            lambda p: self._apply_probe_result("_continuity_status", self.continuityStatusChanged, p["result"]) if p.get("ok") else None,
        )
        return dict(self._continuity_status)

    @pyqtSlot()
    def launchPhoneMirror(self) -> None:
        def _work() -> dict[str, Any]:
            mirror_bin = resolve_tool("kushagra-phone-mirror", ("bin",))
            if not mirror_bin:
                return {"ok": False, "level": "warn", "summary": "kushagra-phone-mirror CLI not found"}
            status = probe_continuity_status()
            if not status.get("scrcpy_installed"):
                _, out, err = run_cmd([mirror_bin, "status"], timeout=6.0)
                return {
                    "ok": False,
                    "level": "warn",
                    "summary": "scrcpy not installed yet (see Phone Mirror setup guide)",
                    "detail": strip_ansi((out + "\n" + err).strip()),
                }
            ok, msg = spawn_detached([mirror_bin, "mirror"])
            return {
                "ok": ok,
                "level": "pass" if ok else "fail",
                "summary": "Launched scrcpy Phone Mirror" if ok else msg,
                "detail": f"{msg}\n{status.get('banking_advisory', '')}",
            }

        self._run_async("Starting Phone Mirror...", _work, lambda p: self._handle_action_payload("launchPhoneMirror", p))

    @pyqtSlot(bool)
    def toggleOtpWatch(self, enabled: bool) -> None:
        def _work() -> dict[str, Any]:
            systemctl_bin = resolve_tool("systemctl", ("bin",))
            if not systemctl_bin:
                return {"ok": False, "level": "warn", "summary": "systemctl unavailable"}
            sub = "enable" if enabled else "disable"
            rc, out, err = run_cmd([systemctl_bin, "--user", sub, "--now", "kushagra-otp-watch.service"], timeout=8.0)
            refreshed = probe_continuity_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"In-Memory OTP Watch {'ENABLED' if enabled else 'DISABLED'}",
                "detail": strip_ansi((out + "\n" + err).strip()) or OTP_PRIVACY_NOTICE,
                "after_emit": lambda: self._apply_probe_result("_continuity_status", self.continuityStatusChanged, refreshed),
            }

        self._run_async("Updating OTP watcher service...", _work, lambda p: self._handle_action_payload("toggleOtpWatch", p))

    @pyqtSlot(str, "QVariant")
    def setContinuityPref(self, key: str, value: Any) -> None:
        valid_keys = ("auto_copy_otp", "auto_clear_otp_seconds", "clipboard_sync", "pause_continuity")
        if key not in valid_keys:
            return
        def _work() -> dict[str, Any]:
            clean_val: Any = value
            if key == "auto_clear_otp_seconds":
                clean_val = 60 if bool(value) and int(value) != 0 else 0
            else:
                clean_val = bool(value)
            write_continuity_pref(key, clean_val)
            refreshed = probe_continuity_status()
            return {
                "ok": True,
                "level": "pass",
                "summary": f"Updated continuity setting '{key}'",
                "detail": OTP_PRIVACY_NOTICE,
                "after_emit": lambda: self._apply_probe_result("_continuity_status", self.continuityStatusChanged, refreshed),
            }
        self._run_async("Updating continuity preferences...", _work, lambda p: self._handle_action_payload("setContinuityPref", p))

    @pyqtSlot()
    def clearOtpClipboardNow(self) -> None:
        def _work() -> dict[str, Any]:
            bridge_bin = resolve_tool("kushagra-otp-bridge", ("libexec",))
            if not bridge_bin:
                return {"ok": False, "level": "warn", "summary": "kushagra-otp-bridge not found"}
            rc, parsed, _ = run_json_cmd([bridge_bin, "--clear-clipboard", "--json"], timeout=3.0)
            ok = bool(rc == 0 and (parsed or {}).get("ok"))
            return {
                "ok": ok,
                "level": "pass" if ok else "info",
                "summary": "Cleared active OTP from clipboard" if ok else "Clipboard had no active OTP",
            }
        self._run_async("Clearing OTP clipboard...", _work, lambda p: self._handle_action_payload("clearOtpClipboardNow", p))

    @pyqtSlot()
    def scanNearbyPhones(self) -> None:
        def _work() -> dict[str, Any]:
            kdec_cli = resolve_tool("kdeconnect-cli", ("bin",))
            if kdec_cli:
                run_cmd([kdec_cli, "--refresh"], timeout=4.0)
            refreshed = probe_continuity_status()
            return {
                "ok": True,
                "level": "info",
                "summary": f"Nearby scan complete ({len(refreshed.get('nearby_unpaired') or [])} new, {refreshed.get('paired_count', 0)} paired)",
                "after_emit": lambda: self._apply_probe_result("_continuity_status", self.continuityStatusChanged, refreshed),
            }
        self._run_async("Scanning nearby KDE Connect devices...", _work, lambda p: self._handle_action_payload("scanNearbyPhones", p))

    @pyqtSlot(str)
    def pairPhoneDevice(self, device_id: str) -> None:
        clean_id = str(device_id or "").strip()
        def _work() -> dict[str, Any]:
            kdec_cli = resolve_tool("kdeconnect-cli", ("bin",))
            if not kdec_cli:
                return {"ok": False, "level": "warn", "summary": "kdeconnect-cli not installed"}
            if not clean_id:
                run_cmd([kdec_cli, "--refresh"], timeout=4.0)
                spawn_detached(["kdeconnect-app"])
                refreshed = probe_continuity_status()
                return {
                    "ok": True,
                    "level": "info",
                    "summary": "Opened KDE Connect & refreshed nearby devices",
                    "after_emit": lambda: self._apply_probe_result("_continuity_status", self.continuityStatusChanged, refreshed),
                }
            rc, out, err = run_cmd([kdec_cli, "-d", clean_id, "--pair"], timeout=8.0)
            refreshed = probe_continuity_status()
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "warn",
                "summary": "Pair request sent — accept on your Android phone" if rc == 0 else f"Pair request failed (exit {rc})",
                "detail": strip_ansi((out + "\n" + err).strip()),
                "after_emit": lambda: self._apply_probe_result("_continuity_status", self.continuityStatusChanged, refreshed),
            }
        self._run_async("Sending KDE Connect pairing request...", _work, lambda p: self._handle_action_payload("pairPhoneDevice", p))

    @pyqtSlot(str)
    def unpairPhoneDevice(self, device_id: str) -> None:
        clean_id = str(device_id or "").strip()
        if not clean_id:
            return
        def _work() -> dict[str, Any]:
            kdec_cli = resolve_tool("kdeconnect-cli", ("bin",))
            if not kdec_cli:
                return {"ok": False, "level": "warn", "summary": "kdeconnect-cli not installed"}
            rc, out, err = run_cmd([kdec_cli, "-d", clean_id, "--unpair"], timeout=5.0)
            refreshed = probe_continuity_status()
            return {
                "ok": rc == 0,
                "level": "info" if rc == 0 else "warn",
                "summary": "Unpaired Android device" if rc == 0 else f"Unpair failed (exit {rc})",
                "detail": strip_ansi((out + "\n" + err).strip()),
                "after_emit": lambda: self._apply_probe_result("_continuity_status", self.continuityStatusChanged, refreshed),
            }
        self._run_async("Unpairing phone...", _work, lambda p: self._handle_action_payload("unpairPhoneDevice", p))

    @pyqtSlot(str)
    def ringPhoneDevice(self, device_id: str) -> None:
        clean_id = str(device_id or "").strip()
        if not clean_id:
            return
        def _work() -> dict[str, Any]:
            kdec_cli = resolve_tool("kdeconnect-cli", ("bin",))
            if not kdec_cli:
                return {"ok": False, "level": "warn", "summary": "kdeconnect-cli not installed"}
            rc, out, err = run_cmd([kdec_cli, "-d", clean_id, "--ring"], timeout=5.0)
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "warn",
                "summary": "Ringing paired phone..." if rc == 0 else f"Ring failed (exit {rc})",
                "detail": strip_ansi((out + "\n" + err).strip()),
            }
        self._run_async("Ringing Android device...", _work, lambda p: self._handle_action_payload("ringPhoneDevice", p))

    @pyqtSlot(str, str)
    def sendFileToPhone(self, device_id: str, file_path: str = "") -> None:
        clean_id = str(device_id or "").strip()
        chosen = str(file_path or "").strip()
        def _work() -> dict[str, Any]:
            kdec_cli = resolve_tool("kdeconnect-cli", ("bin",))
            if not kdec_cli or not clean_id:
                return {"ok": False, "level": "warn", "summary": "Select a paired KDE Connect device first"}
            target_file = chosen
            if not target_file:
                kdialog_bin = resolve_tool("kdialog", ("bin",))
                zenity_bin = resolve_tool("zenity", ("bin",))
                if kdialog_bin:
                    rc_d, out_d, _ = run_cmd([kdialog_bin, "--title", "Send File to Android Phone", "--getopenfilename", str(Path.home())], timeout=120.0)
                    if rc_d == 0:
                        target_file = out_d.strip()
                elif zenity_bin:
                    rc_d, out_d, _ = run_cmd([zenity_bin, "--file-selection", "--title=Send File to Android Phone"], timeout=120.0)
                    if rc_d == 0:
                        target_file = out_d.strip()
                if not target_file:
                    return {"ok": True, "level": "info", "summary": "File transfer cancelled"}
            if not Path(target_file).is_file():
                return {"ok": False, "level": "warn", "summary": "Selected file not found"}
            rc, out, err = run_cmd([kdec_cli, "-d", clean_id, "--share", target_file], timeout=15.0)
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": f"Sent '{Path(target_file).name}' to Android phone" if rc == 0 else f"Send failed (exit {rc})",
                "detail": strip_ansi((out + "\n" + err).strip()),
            }
        self._run_async("Sending file to phone...", _work, lambda p: self._handle_action_payload("sendFileToPhone", p))

    # --- 6) India DPI & TallyPrime ---
    @pyqtSlot(result="QVariantMap")
    def getDpiStatus(self) -> dict[str, Any]:
        if not self._in_gui_loop:
            return self._apply_probe_result("_dpi_status", self.dpiStatusChanged, probe_dpi_status())
        self._run_async(
            "Probing India DPI & TallyPrime...",
            probe_dpi_status,
            lambda p: self._apply_probe_result("_dpi_status", self.dpiStatusChanged, p["result"]) if p.get("ok") else None,
        )
        return dict(self._dpi_status)

    @pyqtSlot()
    def runDpiDoctor(self) -> None:
        def _work() -> dict[str, Any]:
            doctor_bin = resolve_tool("kushagra-dpi-doctor", ("bin",))
            if not doctor_bin:
                return {"ok": False, "level": "warn", "summary": "kushagra-dpi-doctor CLI not found"}
            rc, out, err = run_cmd([doctor_bin], timeout=12.0)
            refreshed = probe_dpi_status()
            detail = strip_ansi((out + "\n" + err).strip()) + f"\n\n{PLAY_INTEGRITY_NOTICE}"
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "warn",
                "summary": f"DPI Doctor complete ({refreshed.get('overall_status', 'checked')})",
                "detail": detail,
                "after_emit": lambda: self._apply_probe_result("_dpi_status", self.dpiStatusChanged, refreshed),
            }

        self._run_async("Running India DPI Doctor...", _work, lambda p: self._handle_action_payload("runDpiDoctor", p))

    @pyqtSlot()
    def setupIndiaDpi(self) -> None:
        def _work() -> dict[str, Any]:
            dpi_bin = resolve_tool("kushagra-india-dpi", ("bin",))
            if not dpi_bin:
                return {"ok": False, "level": "warn", "summary": "kushagra-india-dpi CLI not found"}
            rc, out, err = run_cmd([dpi_bin, "setup"], timeout=25.0)
            refreshed = probe_dpi_status()
            detail = strip_ansi((out + "\n" + err).strip()) + f"\n\n{PLAY_INTEGRITY_NOTICE}"
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "warn",
                "summary": "India DPI PKCS#11 bridge configured" if rc == 0 else f"DPI setup exited {rc}",
                "detail": detail,
                "after_emit": lambda: self._apply_probe_result("_dpi_status", self.dpiStatusChanged, refreshed),
            }

        self._run_async("Configuring India DPI PKCS#11 bridge...", _work, lambda p: self._handle_action_payload("setupIndiaDpi", p))

    @pyqtSlot()
    def launchTallySetup(self) -> None:
        def _work() -> dict[str, Any]:
            tally_bin = resolve_tool("kushagra-tally-setup", ("bin",))
            if not tally_bin:
                return {"ok": False, "level": "warn", "summary": "kushagra-tally-setup CLI not found"}
            rc, out, err = run_cmd([tally_bin, "setup"], timeout=35.0)
            refreshed = probe_dpi_status()
            detail = strip_ansi((out + "\n" + err).strip()) + f"\n\n{PLAY_INTEGRITY_NOTICE}"
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "warn",
                "summary": "TallyPrime 7.2 Bottles profile configured" if rc == 0 else "TallyPrime setup requires action (see output)",
                "detail": detail,
                "after_emit": lambda: self._apply_probe_result("_dpi_status", self.dpiStatusChanged, refreshed),
            }

        self._run_async("Configuring TallyPrime 7.2 Bottles...", _work, lambda p: self._handle_action_payload("launchTallySetup", p))

    # --- 7) Podman / Distrobox Compat ---
    @pyqtSlot(result="QVariantMap")
    def getContainerStatus(self) -> dict[str, Any]:
        if not self._in_gui_loop:
            return self._apply_probe_result("_container_status", self.containerStatusChanged, probe_container_status())
        self._run_async(
            "Probing Podman & Distrobox...",
            probe_container_status,
            lambda p: self._apply_probe_result("_container_status", self.containerStatusChanged, p["result"]) if p.get("ok") else None,
        )
        return dict(self._container_status)

    @pyqtSlot()
    def testPodmanCompat(self) -> None:
        def _work() -> dict[str, Any]:
            lines: list[str] = []
            overall_ok = True
            compat_bin = resolve_tool("kushagra-podman-compat", ("libexec", "bin"))
            if compat_bin:
                rc, out, err = run_cmd([compat_bin, "--self-test"], timeout=20.0)
                lines.append(f"=== {compat_bin} --self-test (exit {rc}) ===")
                lines.append(strip_ansi((out + "\n" + err).strip()))
                if rc != 0:
                    overall_ok = False
            else:
                lines.append("[INFO] /usr/libexec/kushagra-podman-compat not staged on this host.")
                podman_bin = resolve_tool("podman", ("bin",))
                if podman_bin:
                    rc_p, out_p, err_p = run_cmd([podman_bin, "--version"], timeout=5.0)
                    lines.append(f"podman: {(out_p or err_p).strip()} (exit {rc_p})")

            for tool_name, argv in (("toolbox", ["list"]), ("distrobox", ["list", "--no-color"])):
                tbin = resolve_tool(tool_name, ("bin",))
                if tbin:
                    rc_t, out_t, err_t = run_cmd([tbin, *argv], timeout=8.0)
                    if tool_name == "distrobox" and rc_t != 0 and "unknown flag" in (err_t + out_t).lower():
                        rc_t, out_t, err_t = run_cmd([tbin, "list"], timeout=8.0)
                    lines.append(f"\n=== {tool_name} list (exit {rc_t}) ===")
                    lines.append(strip_ansi((out_t + "\n" + err_t).strip()) or "(empty)")

            refreshed = probe_container_status()
            refreshed["compat_status"] = "Self-Test PASS" if (compat_bin and overall_ok) else (
                "Self-Test FAIL" if compat_bin else "Helper Not Installed"
            )
            return {
                "ok": overall_ok,
                "level": "pass" if (compat_bin and overall_ok) else ("warn" if not compat_bin else "fail"),
                "summary": f"Container Compat: {refreshed['compat_status']}",
                "detail": "\n".join(lines).strip(),
                "after_emit": lambda: self._apply_probe_result("_container_status", self.containerStatusChanged, refreshed),
            }

        self._run_async("Testing Podman/Distrobox compatibility...", _work, lambda p: self._handle_action_payload("testPodmanCompat", p))

    # --- 8) System Update, Health Check & Reboot to Windows ---
    @pyqtSlot(result="QVariantMap")
    def getBootcStatus(self) -> dict[str, Any]:
        if not self._in_gui_loop:
            return self._apply_probe_result("_bootc_status", self.bootcStatusChanged, probe_bootc_status())
        self._run_async(
            "Probing bootc deployment...",
            probe_bootc_status,
            lambda p: self._apply_probe_result("_bootc_status", self.bootcStatusChanged, p["result"]) if p.get("ok") else None,
        )
        return dict(self._bootc_status)

    @pyqtSlot()
    def checkSystemUpdate(self) -> None:
        def _work() -> dict[str, Any]:
            bootc_bin = resolve_tool("bootc", ("bin", "sbin"))
            if not bootc_bin:
                return {"ok": False, "level": "warn", "summary": "bootc CLI not found on host"}
            pkexec_bin = resolve_tool("pkexec", ("bin",))
            cmd = [pkexec_bin, bootc_bin, "upgrade", "--check"] if (pkexec_bin and os.geteuid() != 0) else [bootc_bin, "upgrade", "--check"]
            rc, out, err = run_cmd(cmd, timeout=45.0)
            refreshed = probe_bootc_status()
            detail = strip_ansi((out + "\n" + err).strip())
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "warn",
                "summary": "bootc upgrade --check complete" if rc == 0 else f"bootc check exited {rc}",
                "detail": detail or "No update output reported.",
                "after_emit": lambda: self._apply_probe_result("_bootc_status", self.bootcStatusChanged, refreshed),
            }

        self._run_async("Checking bootc OCI image updates...", _work, lambda p: self._handle_action_payload("checkSystemUpdate", p))

    @pyqtSlot()
    def runHealthCheck(self) -> None:
        def _work() -> dict[str, Any]:
            hc_bin = resolve_tool("kushagra-health-check", ("bin",))
            if not hc_bin:
                return {"ok": False, "level": "warn", "summary": "kushagra-health-check CLI not found"}
            rc, out, err = run_cmd([hc_bin], timeout=35.0)
            cleaned = strip_ansi((out + ("\n" + err if err.strip() else "")).strip())
            p_cnt = w_cnt = f_cnt = 0
            m = re.search(r"PASS:\s*(\d+)\s*\|\s*WARN:\s*(\d+)\s*\|\s*FAIL:\s*(\d+)", cleaned)
            if m:
                p_cnt, w_cnt, f_cnt = int(m.group(1)), int(m.group(2)), int(m.group(3))
            else:
                p_cnt = len(re.findall(r"^\[PASS\]", cleaned, re.MULTILINE))
                w_cnt = len(re.findall(r"^\[WARN\]", cleaned, re.MULTILINE))
                f_cnt = len(re.findall(r"^\[FAIL\]", cleaned, re.MULTILINE))

            self._health_pass = p_cnt
            self._health_warn = w_cnt
            self._health_fail = f_cnt
            self._health_summary = f"PASS: {p_cnt} | WARN: {w_cnt} | FAIL: {f_cnt}"
            self._health_log = cleaned or "No output emitted."

            level = "pass" if (rc == 0 and f_cnt == 0) else ("fail" if f_cnt > 0 or rc != 0 else "warn")
            return {
                "ok": rc == 0,
                "level": level,
                "summary": f"Health Check: {self._health_summary}",
                "detail": self._health_log,
                "after_emit": self.healthCheckUpdated.emit,
            }

        self._run_async("Running kushagra-health-check...", _work, lambda p: self._handle_action_payload("runHealthCheck", p))

    @pyqtSlot()
    @pyqtSlot(bool)
    def rebootToWindows(self, confirmed: bool = False) -> None:
        def _work() -> dict[str, Any]:
            win_bin = resolve_tool("kushagra-reboot-windows", ("bin",))
            if not win_bin:
                return {"ok": False, "level": "warn", "summary": "kushagra-reboot-windows CLI not found"}
            args = [win_bin] if confirmed else [win_bin, "--dry-run"]
            rc, out, err = run_cmd(args, timeout=15.0)
            cleaned = strip_ansi((out + "\n" + err).strip())
            if not confirmed:
                return {
                    "ok": rc == 0,
                    "level": "info" if rc == 0 else "warn",
                    "summary": "Windows dual-boot dry-run verified" if rc == 0 else "Windows Boot Manager unavailable",
                    "detail": cleaned,
                }
            return {
                "ok": rc == 0,
                "level": "pass" if rc == 0 else "fail",
                "summary": "One-time UEFI BootNext reboot to Windows initiated" if rc == 0 else f"Reboot to Windows blocked/failed (exit {rc})",
                "detail": cleaned,
            }

        label = "Rebooting into Windows..." if confirmed else "Checking dual-boot Windows (dry-run)..."
        self._run_async(label, _work, lambda p: self._handle_action_payload("rebootToWindows", p))


def _install_signal_handlers(app: Any) -> None:
    """Ensure SIGINT/SIGTERM shut down Qt cleanly."""
    state = {"quit": False}

    def _on_sig(_signum: int = 0, _frame: Any = None) -> None:
        state["quit"] = True

    for sig_name in ("SIGTERM", "SIGHUP", "SIGINT"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            signal.signal(sig, _on_sig)

    timer = QTimer(app)
    timer.setInterval(150)
    timer.timeout.connect(lambda: app.quit() if state["quit"] else None)
    timer.start()


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parse CLI options for headless verification or GUI launch."""
    parser = argparse.ArgumentParser(
        prog="kushagra-control-center",
        description="Kushagra OS Lightweight Qt6/Kirigami Control Center.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Run headless readiness inspection (QML, PyQt6, Kirigami paths, and backend CLIs) without launching GUI.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output (used with --check).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="With --check, exit non-zero if PyQt6 or Main.qml is unavailable.",
    )
    parser.add_argument(
        "--page",
        default="0",
        help="Initial Control Center page slug or index (e.g. continuity, kai, system, 0..7).",
    )
    return parser.parse_args(argv)


def resolve_initial_page(raw_page: str) -> int:
    clean = str(raw_page or "0").strip().lower()
    if clean in CONTROL_CENTER_PAGE_SLUGS:
        return CONTROL_CENTER_PAGE_SLUGS[clean]
    try:
        return max(0, min(7, int(clean)))
    except ValueError:
        return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    if args.check:
        report = collect_cli_readiness()
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print("=== Kushagra Control Center Readiness ===")
            print(f"Status          : {report['status']} (ready={report['ready']})")
            print(f"QML Entrypoint  : {report['qml_path']} (exists={report['qml_exists']})")
            print(f"PyQt6 Runtime   : {report['pyqt6_available']}")
            print(f"Qt Style        : {report['qt_quick_controls_style']}")
            print(f"Kirigami Found  : {report['kirigami_available']}")
        if args.strict and not report["ready"]:
            return 1
        return 0

    if not HAS_PYQT6:
        print(
            "ERROR: PyQt6 is not installed (expected 'python3-pyqt6' on Fedora 45 Kinoite).",
            file=sys.stderr,
        )
        return 1

    if not MAIN_QML_PATH.is_file():
        print(f"ERROR: Missing QML interface file: {MAIN_QML_PATH}", file=sys.stderr)
        return 1

    os.environ["QT_QUICK_CONTROLS_STYLE"] = "org.kde.desktop"
    os.environ.setdefault("QML_DISK_CACHE", "aot,qmlc-read")

    app = QGuiApplication(sys.argv)
    app.setApplicationName("Kushagra Control Center")
    app.setOrganizationName("Kushagra OS")
    app.setDesktopFileName("kushagra-control-center")

    base_font = QFont("Inter", 10)
    app.setFont(base_font)

    icon_path = resolve_icon_path()
    app_icon = QIcon(str(icon_path)) if icon_path.is_file() else QIcon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    _install_signal_handlers(app)

    engine = QQmlApplicationEngine()
    for import_path in (
        *QML_IMPORT_PATHS,
        "qrc:/kushagra-os/ui",
        "qrc:/kushagra-os",
        str(UI_MODULE_DIR),
        str(CONTROL_CENTER_DIR.parent),
    ):
        if import_path.startswith("qrc:") or os.path.isdir(import_path):
            engine.addImportPath(import_path)

    backend = KushagraControlBackend(parent=app, initial_page=resolve_initial_page(args.page))
    ctx = engine.rootContext()
    ctx.setContextProperty("controlBackend", backend)
    ctx.setContextProperty(
        "kushagraLogoUrl",
        QUrl.fromLocalFile(str(icon_path)) if icon_path.is_file() else "",
    )

    loaded_from_rcc = False
    if RCC_PATH.is_file() and QResource.registerResource(str(RCC_PATH)):
        engine.load(QUrl("qrc:/kushagra-os/control-center/Main.qml"))
        loaded_from_rcc = bool(engine.rootObjects())
    if not loaded_from_rcc:
        engine.load(QUrl.fromLocalFile(str(MAIN_QML_PATH)))
    if not engine.rootObjects():
        return 1

    win = engine.rootObjects()[0]
    if isinstance(win, QWindow) and not app_icon.isNull():
        win.setIcon(app_icon)

    app.aboutToQuit.connect(backend.shutdownWorkers)
    backend.setGuiLoopActive(True)
    QTimer.singleShot(40, backend.refreshAll)

    try:
        return int(app.exec())
    finally:
        backend.shutdownWorkers()
        del engine
        if _pyqt_sip is None or not _pyqt_sip.isdeleted(backend):
            backend.setParent(None)


if __name__ == "__main__":
    sys.exit(main())
