#!/usr/bin/env python3
"""Kushagra OS v0.9.0 (v1.0-RC) End-to-End & Unit Verification Suite.

Covers all 4 v0.9.0 Release Candidate pillars:
  1. World-Class Desktop UX (mac-glass / windows-11, Mica + Tinted Glass,
     4 wallpapers, Inter/Devanagari typography, Panel Colorizer presets, and
     kushagra-control-center Qt6/Kirigami backend).
  2. Option 5 Local AI Tuning (kargs.d, k-ai.slice, k-ai-gpu-profile dynamic
     COMPUTE index, llama-server Vulkan0 flags, 8 GiB vs 16 GiB load-mode,
     GGML_VK_ALLOW_GRAPHICS_QUEUE=1 auto-retry, and kushagra-ai-bench).
  3. Distrobox Podman 6.2 composefs (:ro:rslave -> :ro,rslave) compat &
     sealed_deploy.py UEFI NVRAM efibootmgr fallback.
  4. Optional live KVM + swtpm boot & bootc upgrade/rollback verification when
     invoked with --iso or --disk.
"""

from __future__ import annotations

import argparse
from importlib.machinery import SourceFileLoader
import importlib.util
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BIN_DIR = REPO_ROOT / "files" / "system" / "usr" / "bin"
LIBEXEC_DIR = REPO_ROOT / "files" / "system" / "usr" / "libexec"
SYSTEM_DIR = REPO_ROOT / "files" / "system"

try:
    import tomllib  # type: ignore[import-not-found]
except ImportError:
    tomllib = None


def _load_py_module(name: str, path: Path) -> Any:
    loader = SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load Python module from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class V090OfflineUnitTests(unittest.TestCase):
    """Deterministic sandboxed verification tests for Kushagra OS v0.9.0."""

    def _base_ux_env(self, tmpdir: Path) -> dict[str, str]:
        home = tmpdir / "home"
        cfg = home / ".config"
        state = home / ".local" / "state"
        home.mkdir(parents=True, exist_ok=True)
        cfg.mkdir(parents=True, exist_ok=True)
        state.mkdir(parents=True, exist_ok=True)

        glass_backend = tmpdir / "kushagra-glass-backend"
        glass_backend.write_text(
            "backend=kwin-effects-glass\nplugin=blurplus\n",
            encoding="utf-8",
        )
        colorizer_backend = tmpdir / "kushagra-panel-colorizer-backend"
        colorizer_backend.write_text(
            "backend=plasma-panel-colorizer\n",
            encoding="utf-8",
        )

        env = os.environ.copy()
        env.update(
            {
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(cfg),
                "XDG_DATA_HOME": str(home / ".local" / "share"),
                "XDG_CACHE_HOME": str(home / ".cache"),
                "XDG_STATE_HOME": str(state),
                "DBUS_SESSION_BUS_ADDRESS": "",
                "WAYLAND_DISPLAY": "",
                "DISPLAY": "",
                "KUSHAGRA_LAYOUT_DIR": str(SYSTEM_DIR / "usr/share/kushagra-os/layouts"),
                "KUSHAGRA_WALLPAPER_DIR": str(SYSTEM_DIR / "usr/share/wallpapers"),
                "KUSHAGRA_SKEL_PRESETS_DIR": str(SYSTEM_DIR / "etc/skel/.config/panel-colorizer/presets"),
                "KUSHAGRA_SKEL_KXMLGUI_DIR": str(SYSTEM_DIR / "etc/skel/.local/share/kxmlgui6"),
                "KUSHAGRA_SYSTEM_KONSOLE_DIR": str(SYSTEM_DIR / "usr/share/konsole"),
                "KUSHAGRA_SYSTEM_XDG_DIR": str(SYSTEM_DIR / "etc/xdg"),
                "KUSHAGRA_GLASS_TOGGLE_BIN": str(BIN_DIR / "kushagra-glass-toggle"),
                "KUSHAGRA_LIQUID_GLASS_BIN": str(BIN_DIR / "kushagra-liquid-glass"),
                "KUSHAGRA_GLASS_BACKEND_FILE": str(glass_backend),
                "KUSHAGRA_PANEL_COLORIZER_BACKEND_FILE": str(colorizer_backend),
                "KUSHAGRA_SYSTEM_KWINRULESRC": str(SYSTEM_DIR / "etc/xdg/kwinrulesrc"),
                "KUSHAGRA_SYSTEM_KDEGLOBALS": str(SYSTEM_DIR / "etc/xdg/kdeglobals"),
                "KUSHAGRA_SW_RENDER": "false",
                "KUSHAGRA_VRAM_MIB": "8192",
                "KUSHAGRA_ON_BATTERY": "false",
                "KUSHAGRA_POWER_PROFILE": "balanced",
                "KUSHAGRA_AI_ACTIVE": "false",
            }
        )
        return env

    def test_01_ui_mode_layouts_wallpapers_mica_and_accessibility(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            env = self._base_ux_env(tmp)
            ui_mode = str(BIN_DIR / "kushagra-ui-mode")

            # 1) Default status & mac-glass switch
            res = subprocess.run(
                [ui_mode, "mac-glass", "--seed-desktop", "--json"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            status = json.loads(res.stdout)
            self.assertEqual(status["mode"], "mac-glass")
            self.assertTrue(status.get("presets_seeded"))

            home = Path(env["HOME"])
            self.assertTrue((home / ".config/panel-colorizer/presets/Kushagra-TopHUD/settings.json").is_file())
            self.assertTrue((home / ".config/panel-colorizer/presets/Kushagra-FloatingDock/settings.json").is_file())
            self.assertTrue((home / ".config/panel-colorizer/presets/Kushagra-DockedBar/settings.json").is_file())
            self.assertTrue((home / ".config/kushagra-ui-mode.json").is_file())
            for desk_icon in ("Files.desktop", "Browser.desktop", "K-AI.desktop", "Control-Center.desktop", "Trash.desktop"):
                self.assertTrue((home / "Desktop" / desk_icon).is_file(), desk_icon)
            kwinrc_user = (home / ".config/kwinrc").read_text(encoding="utf-8")
            self.assertIn("Number=3", kwinrc_user)
            self.assertIn("library=org.kushagra.decoration", kwinrc_user)

            # Verify enforced desktop UX defaults (strict 19-field Qt6 Inter font + ShowIconsInMenuItems=false)
            kdeglobals_user = (home / ".config/kdeglobals").read_text(encoding="utf-8")
            self.assertIn("SingleClick=false", kdeglobals_user)
            self.assertIn("ShowIconsInMenuItems=false", kdeglobals_user)
            self.assertRegex(kdeglobals_user, r"Inter,10,-1,5,[45]00,0,0,0,0,0,0,0,0,0,0,1,,0,0")
            self.assertNotIn("union", kdeglobals_user.lower())
            shortcuts_user = (home / ".config/kglobalshortcutsrc").read_text(encoding="utf-8")
            self.assertIn("Meta+T", shortcuts_user)

            # 2) Cycle wallpapers, Architectural Light/Deep polarity, Clear tint, Reduce Transparency & High Contrast
            for wp in ("sunrise", "forest", "silver", "aurora", "spatial"):
                r_wp = subprocess.run(
                    [ui_mode, "wallpaper", wp, "--json"],
                    env=env, capture_output=True, text=True, check=False,
                )
                self.assertEqual(r_wp.returncode, 0, r_wp.stderr)
                self.assertEqual(json.loads(r_wp.stdout)["wallpaper"], wp)

            r_light = subprocess.run(
                [ui_mode, "windows-11", "--mica", "light", "--tint", "clear", "--json"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_light.returncode, 0, r_light.stderr)
            d_light = json.loads(r_light.stdout)
            self.assertEqual(d_light["mode"], "windows-11")
            self.assertEqual(d_light["mica_theme"], "light")
            self.assertEqual(d_light["tint"], "clear")
            self.assertEqual(d_light["color_scheme"], "KushagraLight")

            # Verify Panel Colorizer presets automatically synchronize Light polarity (#0B1120 text on #F6F8FC glass)
            top_light_cfg = json.loads((Path(env["XDG_CONFIG_HOME"]) / "panel-colorizer/presets/Kushagra-TopHUD/settings.json").read_text(encoding="utf-8"))
            dock_light_cfg = json.loads((Path(env["XDG_CONFIG_HOME"]) / "panel-colorizer/presets/Kushagra-FloatingDock/settings.json").read_text(encoding="utf-8"))
            self.assertEqual(top_light_cfg["globalSettings"]["panel"]["normal"]["foregroundColor"]["custom"], "#0B1120")
            self.assertEqual(dock_light_cfg["globalSettings"]["panel"]["normal"]["backgroundColor"]["custom"], "#F6F8FC")

            # High Contrast on + off must restore KushagraLight cleanly
            glass_bin = str(BIN_DIR / "kushagra-glass-toggle")
            r_hc_on = subprocess.run(
                [ui_mode, "--high-contrast", "on", "--reduce-transparency", "on", "--json"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_hc_on.returncode, 0, r_hc_on.stderr)
            d_hc_on = json.loads(r_hc_on.stdout)
            self.assertTrue(d_hc_on["high_contrast"])
            self.assertTrue(d_hc_on["reduce_transparency"])
            self.assertEqual(d_hc_on["color_scheme"], "KushagraLightHC")
            r_g_on = subprocess.run([glass_bin, "status", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_g_on.returncode, 0, r_g_on.stderr)
            self.assertEqual(json.loads(r_g_on.stdout)["mica_opacity_active"], 100)

            r_hc_off = subprocess.run(
                [ui_mode, "--high-contrast", "off", "--reduce-transparency", "off", "--json"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_hc_off.returncode, 0, r_hc_off.stderr)
            d_hc_off = json.loads(r_hc_off.stdout)
            self.assertFalse(d_hc_off["high_contrast"])
            self.assertFalse(d_hc_off["reduce_transparency"])
            self.assertEqual(d_hc_off["color_scheme"], "KushagraLight")
            self.assertNotIn("OutlineIntensity", (home / ".config/breezerc").read_text(encoding="utf-8"))
            r_g_off = subprocess.run([glass_bin, "status", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_g_off.returncode, 0, r_g_off.stderr)
            self.assertEqual(json.loads(r_g_off.stdout)["mica_opacity_active"], 95)

            # Switching to Deep restores #F6F9FD / #0D111A presets and Medium 500 font
            r_dark = subprocess.run([ui_mode, "mac-glass", "--mica", "deep", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_dark.returncode, 0, r_dark.stderr)
            d_dark = json.loads(r_dark.stdout)
            self.assertEqual(d_dark["color_scheme"], "KushagraDeep")
            top_dark_cfg = json.loads((Path(env["XDG_CONFIG_HOME"]) / "panel-colorizer/presets/Kushagra-TopHUD/settings.json").read_text(encoding="utf-8"))
            self.assertEqual(top_dark_cfg["globalSettings"]["panel"]["normal"]["foregroundColor"]["custom"], "#F6F9FD")
            self.assertEqual(top_dark_cfg["globalSettings"]["panel"]["normal"]["backgroundColor"]["custom"], "#0D111A")
            self.assertIn("Inter,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0", (home / ".config/kdeglobals").read_text(encoding="utf-8"))

    def test_02_glass_toggle_specs_and_no_overblur(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            env = self._base_ux_env(tmp)
            glass_bin = str(BIN_DIR / "kushagra-glass-toggle")

            res = subprocess.run(
                [glass_bin, "on", "--tint", "tinted", "--json"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            st = json.loads(res.stdout)
            self.assertEqual(st["blur_strength"], 12)
            self.assertEqual(st["noise_strength"], 2)
            self.assertAlmostEqual(float(st["contrast"]), 1.14, places=2)
            self.assertTrue(st["blur_decorations"])
            self.assertTrue(st["translucency_disabled"])
            self.assertEqual(st["blur_enabled_config"], "false")
            self.assertEqual(st["plugin_enabled_config"], "true")

            # Verify kushagra-liquid-glass slider mutates Light dock alpha (clamped >= 0.72), blur, and Konsole opacity deterministically
            lg_bin = str(BIN_DIR / "kushagra-liquid-glass")
            for lvl, exp_dock, exp_blur in ((0, 0.72, 10), (100, 0.94, 14), (50, 0.84, 12)):
                r_lg = subprocess.run([lg_bin, str(lvl)], env=env, capture_output=True, text=True, check=False)
                self.assertEqual(r_lg.returncode, 0, r_lg.stderr + r_lg.stdout)
                dock_cfg = json.loads((Path(env["XDG_CONFIG_HOME"]) / "panel-colorizer/presets/Kushagra-FloatingDock/settings.json").read_text(encoding="utf-8"))
                self.assertAlmostEqual(dock_cfg["globalSettings"]["panel"]["normal"]["backgroundColor"]["alpha"], exp_dock, places=2)
                self.assertIn(f"blur={exp_blur}", r_lg.stdout)
                konsole_cs = (Path(env["XDG_DATA_HOME"]) / "konsole/KushagraLight.colorscheme").read_text(encoding="utf-8")
                self.assertIn("Opacity=", konsole_cs)

            r_rep = subprocess.run([glass_bin, "repair-rules", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_rep.returncode, 0, r_rep.stderr)
            st_rep = json.loads(r_rep.stdout)
            self.assertTrue(st_rep.get("blur_docks"), st_rep)
            kwinrules_user = (Path(env["HOME"]) / ".config/kwinrulesrc").read_text(encoding="utf-8")
            self.assertIn("Order=kushagra-gtk4,kushagra-chromium-electron,kushagra-flatpak-apps,kushagra-mica-apps,kushagra-polkit-auth", kwinrules_user)
            self.assertIn("[kushagra-polkit-auth]", kwinrules_user)
            self.assertIn("above=true", kwinrules_user)
            self.assertIn("placement=5", kwinrules_user)
            self.assertIn("fsplevel=0", kwinrules_user)

            kwinrules = (SYSTEM_DIR / "etc/xdg/kwinrulesrc").read_text(encoding="utf-8")
            self.assertIn("[kushagra-mica-apps]", kwinrules)
            self.assertIn("opacityactive=95", kwinrules)
            self.assertIn("opacityactive=100", kwinrules)
            self.assertIn("[kushagra-polkit-auth]", kwinrules)
            self.assertIn("above=true", kwinrules)
            self.assertIn("placement=5", kwinrules)
            self.assertIn("fsplevel=0", kwinrules)

            kwinrc_user = (Path(env["HOME"]) / ".config/kwinrc").read_text(encoding="utf-8")
            self.assertIn("DockCornerRadius=20", kwinrc_user)
            self.assertIn("TopCornerRadius=14", kwinrc_user)
            self.assertIn("MenuCornerRadius=12", kwinrc_user)
            self.assertIn("UseDeclaredCornerRadius=true", kwinrc_user)

            mac_js = (SYSTEM_DIR / "usr/share/kushagra-os/layouts/mac-glass.js").read_text(encoding="utf-8")
            mac_non_comment = "\n".join(
                ln for ln in mac_js.splitlines() if not ln.lstrip().startswith("//")
            )
            win11_js = (SYSTEM_DIR / "usr/share/kushagra-os/layouts/windows-11.js").read_text(encoding="utf-8")
            self.assertNotIn("org.kde.plasma.appmenu", mac_non_comment)
            self.assertIn("kushagra-control-center.desktop", win11_js)
            self.assertIn("org.kushagra.tophud", mac_js)
            self.assertIn("org.kushagra.controlpill", mac_js)
            self.assertIn("org.kushagra.dock", mac_js)
            self.assertIn("org.kushagra.launchpad", mac_js)
            self.assertNotIn("org.kushagra.searchpill", mac_js)
            self.assertNotIn("org.kushagra.docksearch", mac_js)
            self.assertNotIn("org.kushagra.aiorb", mac_js)
            self.assertNotIn("org.kushagra.spotlight", mac_js)
            self.assertNotIn("org.kushagra.spaces", mac_non_comment)
            self.assertIn("hiddenItems", mac_js)
            self.assertIn("org.kde.plasma.notifications", mac_js)
            self.assertIn("Kushagra-TopHUD", mac_js)
            self.assertIn("Kushagra-FloatingDock", mac_js)

            for pl_id in (
                "org.kushagra.tophud",
                "org.kushagra.controlpill",
                "org.kushagra.launchpad",
                "org.kushagra.dock",
            ):
                pl_root = SYSTEM_DIR / "usr/share/plasma/plasmoids" / pl_id
                meta = json.loads((pl_root / "metadata.json").read_text(encoding="utf-8"))
                self.assertEqual(meta["KPackageStructure"], "Plasma/Applet")
                self.assertTrue((pl_root / "contents/ui/main.qml").is_file())

            for icon_name in ("kushagra-control-center.svg", "k-ai-assistant.svg", "k-ai-followalong.svg", "k-ai-ocr.svg", "io.github.kolunmi.Bazaar.svg"):
                icon_path = SYSTEM_DIR / "usr/share/icons/hicolor/scalable/apps" / icon_name
                ET.fromstring(icon_path.read_text(encoding="utf-8"))

            self.assertTrue((LIBEXEC_DIR / "kushagra-ux-migrate").is_file())
            self.assertTrue((SYSTEM_DIR / "etc/xdg/autostart/kushagra-ux-migrate.desktop").is_file())

    def test_03_control_center_backend_and_qml(self) -> None:
        cc_dir = SYSTEM_DIR / "usr/share/kushagra-os/control-center"
        main_py = cc_dir / "main.py"
        main_qml = cc_dir / "Main.qml"

        res = subprocess.run(
            [sys.executable, str(main_py), "--check", "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        chk = json.loads(res.stdout)
        self.assertEqual(chk["qt_quick_controls_style"], "org.kde.desktop")
        self.assertTrue(chk["qml_exists"])
        self.assertTrue(chk["desktop_exists"])

        qml_txt = main_qml.read_text(encoding="utf-8")
        self.assertIn("import org.kde.kirigami as Kirigami", qml_txt)
        self.assertIn("Kirigami.Units", qml_txt)
        self.assertIn('"tnum": 1', qml_txt)
        self.assertNotIn("Union", qml_txt)

        # Offscreen QQmlComponent compile gate when PyQt6 is present on host
        with tempfile.TemporaryDirectory() as td_qml:
            def _stage_qml_if_stub(qp: Path, label: str) -> str:
                tt = qp.parent / "ThemeTokens.js"
                if tt.is_file() and not tt.is_symlink():
                    stub = tt.read_text(encoding="utf-8", errors="ignore").strip()
                    if "\n" not in stub and stub.startswith("../"):
                        target = (tt.parent / stub).resolve()
                        if target.is_file():
                            staged_ui = Path(td_qml) / label / "ui"
                            shutil.copytree(qp.parent, staged_ui)
                            staged_tt = staged_ui / "ThemeTokens.js"
                            staged_tt.unlink()
                            os.symlink(str(target), str(staged_tt))
                            return str(staged_ui / qp.name)
                return str(qp)

            qml_probe_env = dict(os.environ)
            qml_probe_env.setdefault("XDG_RUNTIME_DIR", td_qml)
            qml_probe = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import os, sys; os.environ['QT_QPA_PLATFORM']='offscreen'; "
                        "os.environ['QT_QUICK_CONTROLS_STYLE']='Basic'; "
                        "from PyQt6.QtCore import QUrl; from PyQt6.QtGui import QGuiApplication; "
                        "from PyQt6.QtQml import QQmlEngine, QQmlComponent; "
                        "app = QGuiApplication(sys.argv); eng = QQmlEngine(); "
                        "[eng.addImportPath(p) for p in ('/usr/lib64/qt6/qml', '/usr/lib/qt6/qml') if os.path.isdir(p)]; "
                        "bad = []; "
                        "[bad.append((p, [e.toString() for e in c.errors()])) for p in sys.argv[1:] for c in [QQmlComponent(eng, QUrl.fromLocalFile(p))] if c.isError()]; "
                        "assert not bad, bad"
                    ),
                    str(main_qml),
                    str(SYSTEM_DIR / "usr/share/kushagra-os/this-pc/Main.qml"),
                    str(SYSTEM_DIR / "usr/share/kushagra-os/kai/Main.qml"),
                    str(SYSTEM_DIR / "usr/share/kushagra-os/oobe/Main.qml"),
                    str(SYSTEM_DIR / "usr/share/kushagra-os/installer/Main.qml"),
                    str(SYSTEM_DIR / "usr/share/kushagra-os/ui/KushagraMotion.qml"),
                    str(SYSTEM_DIR / "usr/share/kushagra-os/ui/KushagraTokens.qml"),
                    _stage_qml_if_stub(SYSTEM_DIR / "usr/share/plasma/plasmoids/org.kushagra.tophud/contents/ui/main.qml", "tophud"),
                    _stage_qml_if_stub(SYSTEM_DIR / "usr/share/plasma/plasmoids/org.kushagra.controlpill/contents/ui/main.qml", "controlpill"),
                    _stage_qml_if_stub(SYSTEM_DIR / "usr/share/plasma/plasmoids/org.kushagra.launchpad/contents/ui/main.qml", "launchpad"),
                    _stage_qml_if_stub(SYSTEM_DIR / "usr/share/plasma/plasmoids/org.kushagra.dock/contents/ui/main.qml", "dock"),
                ],
                env=qml_probe_env,
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(qml_probe.returncode, 0, qml_probe.stderr + qml_probe.stdout)

        mod = _load_py_module("kushagra_cc_test", main_py)
        with tempfile.TemporaryDirectory() as td:
            old_home = os.environ.get("HOME")
            old_cfg = os.environ.get("XDG_CONFIG_HOME")
            old_data = os.environ.get("XDG_DATA_HOME")
            try:
                os.environ["HOME"] = td
                os.environ["XDG_CONFIG_HOME"] = str(Path(td) / ".config")
                os.environ["XDG_DATA_HOME"] = str(Path(td) / ".local" / "share")
                os.environ["KUSHAGRA_UI_MODE_BIN"] = str(BIN_DIR / "kushagra-ui-mode")
                os.environ["KUSHAGRA_LIQUID_GLASS_BIN"] = str(BIN_DIR / "kushagra-liquid-glass")
                os.environ["KUSHAGRA_SKEL_PRESETS_DIR"] = str(SYSTEM_DIR / "etc/skel/.config/panel-colorizer/presets")
                os.environ["KUSHAGRA_WALLPAPER_DIR"] = str(SYSTEM_DIR / "usr/share/wallpapers")
                wp_sp = mod.find_wallpaper_asset("spatial")
                self.assertIsNotNone(wp_sp)
                self.assertIn("KushagraSpatial", str(wp_sp))
                wp = mod.find_wallpaper_asset("aurora")
                self.assertIsNotNone(wp)
                self.assertIn("KushagraAurora", str(wp))
                ui_state = mod.probe_ui_status()
                self.assertIn("glass_tint", ui_state)
                self.assertIn("liquid_glass_level", ui_state)
                r_lg_cc = subprocess.run([str(BIN_DIR / "kushagra-liquid-glass"), "75"], env=os.environ, capture_output=True, text=True, check=False)
                self.assertEqual(r_lg_cc.returncode, 0, r_lg_cc.stderr)
                self.assertEqual(mod.probe_ui_status()["liquid_glass_level"], 75)
            finally:
                if old_home is not None:
                    os.environ["HOME"] = old_home
                if old_cfg is not None:
                    os.environ["XDG_CONFIG_HOME"] = old_cfg
                if old_data is not None:
                    os.environ["XDG_DATA_HOME"] = old_data
                elif "XDG_DATA_HOME" in os.environ:
                    del os.environ["XDG_DATA_HOME"]

        # Regression test: closing Control Center mid-refreshAll() must cleanly stop QThreads without SIGABRT
        qthread_exit_probe = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import importlib.util, os, sys, time; "
                    "os.environ['QT_QPA_PLATFORM']='offscreen'; "
                    "from PyQt6.QtCore import QTimer; "
                    "from PyQt6.QtGui import QGuiApplication; "
                    "spec = importlib.util.spec_from_file_location('cc_exit', sys.argv[1]); "
                    "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); "
                    "mod.probe_ui_status = lambda: (mod.run_cmd(['sleep', '20'], timeout=25.0), {'summary': 'ok'})[1]\n"
                    "for fn in ('probe_kai_status','probe_flathub_status','probe_continuity_status','probe_dpi_status','probe_container_status','probe_bootc_status'):\n"
                    "    setattr(mod, fn, lambda: {'summary': 'ok'})\n"
                    "app = QGuiApplication(['cc-exit-test'])\n"
                    "backend = mod.KushagraControlBackend(parent=app)\n"
                    "app.aboutToQuit.connect(backend.shutdownWorkers)\n"
                    "backend.setGuiLoopActive(True)\n"
                    "t0 = time.monotonic()\n"
                    "QTimer.singleShot(10, backend.refreshAll)\n"
                    "QTimer.singleShot(120, app.quit)\n"
                    "rc = app.exec()\n"
                    "backend.shutdownWorkers()\n"
                    "dt = time.monotonic() - t0\n"
                    "assert rc == 0 and dt < 3.0 and not backend._workers, (rc, dt, backend._workers)"
                ),
                str(main_py),
            ],
            capture_output=True, text=True, check=False, timeout=15,
        )
        self.assertEqual(qthread_exit_probe.returncode, 0, qthread_exit_probe.stderr + qthread_exit_probe.stdout)
        self.assertNotIn("QThread: Destroyed", qthread_exit_probe.stderr + qthread_exit_probe.stdout)

    def test_04_option5_ai_tuning_gpu_profile_and_bench(self) -> None:
        kargs_path = SYSTEM_DIR / "usr/lib/bootc/kargs.d/20-kushagra-ai-tuning.toml"
        kargs_raw = kargs_path.read_text(encoding="utf-8")
        if tomllib is not None:
            parsed = tomllib.loads(kargs_raw)
            self.assertIn("transparent_hugepage=madvise", parsed.get("kargs", []))
            self.assertIn("amdgpu.lockup_timeout=600000", parsed.get("kargs", []))

        # Mock DRM sysfs where COMPUTE sits at index 3 (testing dynamic parsing, NOT hardcoded 5)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            drm = tmp / "drm"
            dev = drm / "card0" / "device"
            dev.mkdir(parents=True, exist_ok=True)
            (dev / "vendor").write_text("0x1002\n", encoding="utf-8")
            (dev / "power_dpm_force_performance_level").write_text("auto\n", encoding="utf-8")
            (dev / "pp_power_profile_mode").write_text(
                "NUM        MODE_NAME     SCLK_UP_HYST\n"
                "  0   BOOTUP_DEFAULT*:\n"
                "  1       3D_FULL_SCREEN:\n"
                "  3          COMPUTE:\n"
                "  6           CUSTOM:\n",
                encoding="utf-8",
            )
            (dev / "mem_info_vram_used").write_text(str(512 * 1024 * 1024), encoding="utf-8")
            (dev / "mem_info_vram_total").write_text(str(4096 * 1024 * 1024), encoding="utf-8")

            gpu_prof = LIBEXEC_DIR / "k-ai-gpu-profile"
            r_cmp = subprocess.run(
                [sys.executable, str(gpu_prof), "compute", "--sysfs-root", str(drm), "--json"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_cmp.returncode, 0, r_cmp.stderr)
            d_cmp = json.loads(r_cmp.stdout)
            self.assertEqual(d_cmp["status"], "ok")
            self.assertTrue(d_cmp["applied"])
            self.assertEqual((dev / "power_dpm_force_performance_level").read_text(encoding="utf-8").strip(), "manual")
            self.assertEqual((dev / "pp_power_profile_mode").read_text(encoding="utf-8").strip(), "3")

            r_auto = subprocess.run(
                [sys.executable, str(gpu_prof), "auto", "--sysfs-root", str(drm), "--json"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_auto.returncode, 0, r_auto.stderr)
            self.assertEqual((dev / "power_dpm_force_performance_level").read_text(encoding="utf-8").strip(), "auto")

            # Verify k-ai-engine resolve_tuning_plan & build_llama_command + graphics queue fallback
            kai_eng = _load_py_module("k_ai_engine_test", BIN_DIR / "k-ai-engine")
            model_file = tmp / "qwen2.5-3b-instruct-q4_k_m.gguf"
            model_file.write_bytes(b"GGUF")

            caps_b12823 = {
                "supports_host": True,
                "supports_port": True,
                "model_flag": "--model",
                "device_flag": "--device",
                "ngl_flag": "--n-gpu-layers",
                "split_mode_flag": "--split-mode",
                "flash_attn_flag": "--flash-attn",
                "ctk_flag": "-ctk",
                "ctv_flag": "-ctv",
                "ctx_flag": "--ctx-size",
                "ubatch_flag": "--ubatch-size",
                "cache_reuse_flag": "--cache-reuse",
                "load_mode_flag": "--load-mode",
                "supports_no_mmap": False,
                "supports_mlock": False,
                "vulkan_runtime_detected": True,
                "vulkan_device": "Vulkan0",
                "vulkan_device_name": "AMD Radeon RX 570 Series",
            }
            prof_8g = {"ram_gib": 8.0, "vram_gib": 4.0, "tier": 2, "ctx_size": 4096, "gpu_layers": 99, "gpus": ["RX 570"], "local_enabled": True}
            cmd_8g = kai_eng.build_llama_command("llama-server", caps_b12823, model_file, 8080, prof_8g)
            self.assertIn("--load-mode", cmd_8g)
            self.assertEqual(cmd_8g[cmd_8g.index("--load-mode") + 1], "none")
            self.assertIn("Vulkan0", cmd_8g)
            self.assertIn("q8_0", cmd_8g)
            self.assertIn("64", cmd_8g)
            self.assertIn("256", cmd_8g)

            prof_16g = dict(prof_8g, ram_gib=16.0)
            cmd_16g = kai_eng.build_llama_command("llama-server", caps_b12823, model_file, 8080, prof_16g)
            self.assertEqual(cmd_16g[cmd_16g.index("--load-mode") + 1], "mlock")

            # Synthetic benchmark persistence test (must never touch /etc)
            bench_state = tmp / "bench.json"
            r_bench = subprocess.run(
                [sys.executable, str(BIN_DIR / "kushagra-ai-bench"), "--synthetic", "--sysfs-root", str(drm), "--state-file", str(bench_state), "--json"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_bench.returncode, 0, r_bench.stderr)
            b_data = json.loads(r_bench.stdout)
            self.assertTrue(b_data["ok"])
            self.assertEqual(b_data["mode"], "synthetic")
            self.assertIn("vulkan0", b_data["results"])
            self.assertIn("cpu", b_data["results"])
            self.assertTrue(bench_state.is_file())

    def test_05_distrobox_podman_compat_and_sealed_nvram_fallback(self) -> None:
        compat = LIBEXEC_DIR / "kushagra-podman-compat"
        r_st = subprocess.run([str(compat), "--self-test", "--json"], capture_output=True, text=True, check=False)
        st = json.loads(r_st.stdout)
        self.assertEqual(st["failed"], 0, st)

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            fake_podman = tmp / "real_podman"
            fake_podman.write_text("#!/usr/bin/env bash\nprintf '%s\\n' \"$@\"\n", encoding="utf-8")
            fake_podman.chmod(0o755)

            env = os.environ.copy()
            env["KUSHAGRA_REAL_PODMAN"] = str(fake_podman)
            shim_podman = LIBEXEC_DIR / "kushagra-podman-compat-bin" / "podman"
            r_rw = subprocess.run(
                [str(shim_podman), "create", "-v", "/sysroot:/run/host/sysroot:ro:rslave", "--volume=/tmp/a:/tmp/a:rw:rslave", "--", "echo", ":ro:rslave"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_rw.returncode, 0, r_rw.stderr)
            out_lines = r_rw.stdout.splitlines()
            self.assertIn("/sysroot:/run/host/sysroot:ro,rslave", out_lines)
            self.assertIn("--volume=/tmp/a:/tmp/a:rw,rslave", out_lines)
            self.assertEqual(out_lines[-1], ":ro:rslave")

            compat_hook = (REPO_ROOT / "files/scripts/11-fix-distrobox-podman6.sh").read_text(encoding="utf-8")
            self.assertIn('distrobox_path="', compat_hook)
            self.assertIn(
                "ConditionPathExists=/boot/grub2/grubenv",
                (SYSTEM_DIR / "usr/lib/systemd/user/grub-boot-success.service.d/10-sealed-boot-guard.conf").read_text(encoding="utf-8"),
            )
            self.assertIn(
                "disable NetworkManager-wait-online.service",
                (SYSTEM_DIR / "usr/lib/systemd/system-preset/80-kushagra-desktop.preset").read_text(encoding="utf-8"),
            )

            # Sealed deploy efibootmgr fallback unit test (mocked binaries + os.path.isdir/listdir)
            sealed = _load_py_module("sealed_deploy_test", SYSTEM_DIR / "usr/share/kushagra-os/installer/sealed_deploy.py")
            logs: list[Any] = []
            calls: list[list[str]] = []

            class FakeRes:
                def __init__(self, rc: int, out: str = "", err: str = "") -> None:
                    self.returncode = rc
                    self.stdout = out
                    self.stderr = err

            orig_which = sealed.shutil.which
            orig_run = sealed.subprocess.run
            orig_isdir = sealed.os.path.isdir
            orig_listdir = sealed.os.listdir
            try:
                sealed.shutil.which = lambda n: f"/usr/bin/{n}" if n in ("bootctl", "efibootmgr", "findmnt", "lsblk") else orig_which(n)
                sealed.os.path.isdir = lambda p: True if str(p) == "/sys/firmware/efi/efivars" else orig_isdir(p)
                sealed.os.listdir = lambda p: ["BootOrder-123"] if str(p) == "/sys/firmware/efi/efivars" else orig_listdir(p)

                def fake_run(cmd: list[str], **_kw: Any) -> FakeRes:
                    calls.append(list(cmd))
                    exe = Path(cmd[0]).name
                    if exe == "bootctl" and "--no-variables" not in cmd:
                        return FakeRes(1, "", "Failed to write EFI variable")
                    if exe == "bootctl":
                        return FakeRes(0)
                    if exe == "efibootmgr" and "-v" in cmd:
                        return FakeRes(0, "Boot0001* Windows Boot Manager")
                    if exe == "findmnt":
                        return FakeRes(0, "/dev/nvme0n1p1\n")
                    if exe == "lsblk":
                        return FakeRes(0, "nvme0n1 1\n")
                    if exe == "efibootmgr" and "--create" in cmd:
                        return FakeRes(0, "Boot0002* Kushagra OS")
                    return FakeRes(0)

                sealed.subprocess.run = fake_run
                sealed._install_systemd_boot(
                    "/mnt/efi",
                    "/mnt/boot",
                    lambda pct, stage, lines: logs.append((pct, stage, lines)),
                )
                create_calls = [c for c in calls if Path(c[0]).name == "efibootmgr" and "--create" in c]
                self.assertEqual(len(create_calls), 1, calls)
                self.assertIn("Kushagra OS", create_calls[0])
                self.assertIn("/dev/nvme0n1", create_calls[0])
            finally:
                sealed.shutil.which = orig_which
                sealed.subprocess.run = orig_run
                sealed.os.path.isdir = orig_isdir
                sealed.os.listdir = orig_listdir

    def test_06_preview02_upgrade_migration_and_icons(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            env = self._base_ux_env(tmp)
            home = Path(env["HOME"])
            cfg = Path(env["XDG_CONFIG_HOME"])

            # Provide mock qdbus-qt6 and qdbus6 executables on PATH that log evaluateScript calls
            fake_bin = tmp / "fakebin"
            fake_bin.mkdir(parents=True, exist_ok=True)
            qdbus_log = tmp / "qdbus_calls.log"
            for qdbus_name in ("qdbus-qt6", "qdbus6"):
                qdbus_stub = fake_bin / qdbus_name
                qdbus_stub.write_text(
                    "#!/usr/bin/env bash\n"
                    f"printf '%s\\n' \"$*\" >> '{qdbus_log}'\n"
                    "exit 0\n",
                    encoding="utf-8",
                )
                qdbus_stub.chmod(0o755)

            env["PATH"] = f"{fake_bin}:{env['PATH']}"
            env["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/tmp/kushagra-mock-bus"
            env["KUSHAGRA_UI_FORCE_SCRIPT"] = "1"
            env["KUSHAGRA_UI_MODE_BIN"] = str(BIN_DIR / "kushagra-ui-mode")
            env["KUSHAGRA_OOBE_PENDING_FILE"] = str(tmp / "no-oobe-pending")

            migrate_bin = str(LIBEXEC_DIR / "kushagra-ux-migrate")

            # 1) Race guard: while firstboot autostart hook exists, ux-migrate must exit 0 without running
            firstboot_dir = cfg / "autostart"
            firstboot_dir.mkdir(parents=True, exist_ok=True)
            firstboot_hook = firstboot_dir / "kushagra-firstboot-layout.desktop"
            firstboot_hook.write_text("[Desktop Entry]\nType=Application\n", encoding="utf-8")
            r_guard = subprocess.run([migrate_bin], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_guard.returncode, 0, r_guard.stderr + r_guard.stdout)
            self.assertFalse(qdbus_log.exists(), "ux-migrate must skip while firstboot layout hook exists")
            self.assertFalse((cfg / "kushagra/ux-version").exists())
            firstboot_hook.unlink()

            # 2) Simulate an upgraded v0.9.0 user who chose windows-11 + light + clear + sunrise
            kcfg_dir = cfg / "kushagra"
            kcfg_dir.mkdir(parents=True, exist_ok=True)
            (kcfg_dir / "ui-mode").write_text("windows-11\n", encoding="utf-8")
            (kcfg_dir / "ui-appearance.conf").write_text(
                "[Appearance]\nUiMode=windows-11\nWallpaper=sunrise\nMicaTheme=light\nGlassTint=clear\n",
                encoding="utf-8",
            )
            (cfg / "kdeglobals").write_text("[General]\nColorScheme=KushagraGlassLight\n", encoding="utf-8")

            r1 = subprocess.run([migrate_bin], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r1.returncode, 0, r1.stderr + r1.stdout)

            self.assertEqual((cfg / "kushagra/ux-version").read_text(encoding="utf-8").strip(), "1.4.0")
            kwinrules_mig = (cfg / "kwinrulesrc").read_text(encoding="utf-8")
            self.assertIn("[kushagra-polkit-auth]", kwinrules_mig)
            self.assertIn("above=true", kwinrules_mig)
            self.assertIn("placement=5", kwinrules_mig)
            self.assertIn("fsplevel=0", kwinrules_mig)
            self.assertTrue((cfg / "panel-colorizer/presets/Kushagra-TopHUD/settings.json").is_file())
            self.assertTrue((cfg / "panel-colorizer/presets/Kushagra-FloatingDock/settings.json").is_file())
            self.assertTrue((cfg / "panel-colorizer/presets/Kushagra-DockedBar/settings.json").is_file())
            for desk_icon in ("Files.desktop", "Browser.desktop", "K-AI.desktop", "Control-Center.desktop", "Trash.desktop"):
                self.assertTrue((home / "Desktop" / desk_icon).is_file(), desk_icon)
            self.assertIn("Number=3", (cfg / "kwinrc").read_text(encoding="utf-8"))
            self.assertIn("KushagraLight", (cfg / "kdeglobals").read_text(encoding="utf-8"))

            state_after = json.loads((cfg / "kushagra-ui-mode.json").read_text(encoding="utf-8"))
            self.assertEqual(state_after["mode"], "windows-11")
            self.assertEqual(state_after["wallpaper"], "sunrise")
            self.assertEqual(state_after["mica"], "light")
            self.assertEqual(state_after["tint"], "clear")

            calls_first = qdbus_log.read_text(encoding="utf-8").splitlines()
            self.assertTrue(any("evaluateScript" in ln for ln in calls_first), calls_first)

            # 3) Second invocation must be a fast no-op without calling qdbus6 again
            qdbus_log.unlink()
            r2 = subprocess.run([migrate_bin], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)
            self.assertFalse(qdbus_log.exists(), "Second run of kushagra-ux-migrate should be idempotent")

            # 4) Simulate full v1.1.x -> v1.2.0 upgrade (--pre-shell + online):
            #    fixes 10-field Inter, strips orphan Spaces + retired plasmoids, heals desktopcontainment,
            #    switches Aurorae -> org.kushagra.decoration, clears stale caches, promotes spatial
            (kcfg_dir / "ux-version").write_text("1.1.2\n", encoding="utf-8")
            (kcfg_dir / "ui-mode").write_text("mac-glass\n", encoding="utf-8")
            (kcfg_dir / "ui-appearance.conf").write_text("[Appearance]\nUiMode=mac-glass\nWallpaper=goldengate\nMicaTheme=dark\nGlassTint=tinted\n", encoding="utf-8")
            (cfg / "kdeglobals").write_text(
                "[General]\nColorScheme=KushagraGoldenGateDark\nfont=Inter,10,-1,5,400,0,0,0,0,0\n[Icons]\nTheme=Papirus-Dark\n",
                encoding="utf-8",
            )
            (cfg / "kwinrc").write_text(
                "[org.kde.kdecoration2]\nlibrary=org.kde.kwin.aurorae.v2\ntheme=__aurorae__svg__Kushagra-GoldenGate-27\n"
                "[Tiling]\npadding[$d]\n[Tiling][031004e0-6905-4e1a-95af-2eb3bc0eb1aa][]\npadding=4\n",
                encoding="utf-8",
            )
            cache_dir = Path(env["XDG_CACHE_HOME"])
            cache_dir.mkdir(parents=True, exist_ok=True)
            stale_cache = cache_dir / "icon-cache.kcache"
            stale_cache.write_bytes(b"stale")
            applets_f = cfg / "plasma-org.kde.plasma.desktop-appletsrc"
            applets_f.write_text(
                "[Containments][1]\nItemGeometries-1920x1080=Applet-85:1520,80,352,320,0;\n"
                "plugin=org.kde.plasma.desktop\nwallpaperplugin=org.kde.image\n\n"
                "[Containments][1][Applets][85]\nplugin=org.kushagra.welcome\n\n"
                "[Containments][2][Applets][5]\nplugin=org.kushagra.docksearch\n\n"
                "[Containments][99]\nlocation=4\nplugin=org.kde.panel\n"
                "[Containments][99][Applets][100]\nplugin=org.kushagra.spaces\n",
                encoding="utf-8",
            )
            (cfg / "plasmashellrc").write_text("[PlasmaViews][Panel 99]\nfloating=1\n", encoding="utf-8")

            r_pre = subprocess.run([migrate_bin, "--pre-shell"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_pre.returncode, 0, r_pre.stderr + r_pre.stdout)
            self.assertNotIn("Traceback", r_pre.stderr)
            healed_kwin = (cfg / "kwinrc").read_text(encoding="utf-8")
            self.assertIn("library=org.kushagra.decoration", healed_kwin)
            self.assertIn("PhysicallyBasedRefraction=true", healed_kwin)
            self.assertIn("padding[$d]", healed_kwin)
            healed_ap = applets_f.read_text(encoding="utf-8")
            self.assertIn("plugin=org.kde.desktopcontainment", healed_ap)
            self.assertNotIn("org.kushagra.spaces", healed_ap)
            self.assertNotIn("org.kushagra.docksearch", healed_ap)
            self.assertNotIn("org.kushagra.welcome", healed_ap)
            self.assertNotIn("Applet-85:", healed_ap)
            self.assertNotIn("Panel 99", (cfg / "plasmashellrc").read_text(encoding="utf-8"))
            self.assertFalse(stale_cache.exists(), "Stale icon-cache.kcache must be cleared on UX upgrade")

            kg_pre = (cfg / "kdeglobals").read_text(encoding="utf-8")
            self.assertIn("Inter,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0", kg_pre)
            self.assertIn("ShowIconsInMenuItems=false", kg_pre)
            self.assertIn("Theme=KushagraSpatial", kg_pre)
            self.assertIn("ColorScheme=KushagraDeep", kg_pre)
            self.assertIn("library=org.kushagra.decoration", (cfg / "kwinrc").read_text(encoding="utf-8"))
            self.assertTrue((Path(env["XDG_DATA_HOME"]) / "konsole/KushagraDeep.profile").is_file())
            self.assertTrue((Path(env["XDG_DATA_HOME"]) / "konsole/KushagraLight.profile").is_file())
            self.assertTrue((Path(env["XDG_DATA_HOME"]) / "kxmlgui6/konsole/konsoleui.rc").is_file())
            self.assertIn("@media (prefers-color-scheme:", (cfg / "gtk-4.0/gtk.css").read_text(encoding="utf-8"))

            r_upg = subprocess.run([migrate_bin], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_upg.returncode, 0, r_upg.stderr + r_upg.stdout)
            self.assertEqual((cfg / "kushagra/ux-version").read_text(encoding="utf-8").strip(), "1.4.0")
            state_upg = json.loads((cfg / "kushagra-ui-mode.json").read_text(encoding="utf-8"))
            self.assertEqual(state_upg["wallpaper"], "spatial")
            healed_ksc = (cfg / "kglobalshortcutsrc").read_text(encoding="utf-8")
            self.assertIn("activate application launcher=Alt+F1", healed_ksc)
            self.assertNotIn("activate application launcher=Alt+Space", healed_ksc)
            self.assertIn("[services][org.kde.krunner.desktop]\n_launch=Search", healed_ksc)

            # 5) Simulate v1.2.1 -> v1.2.2 upgrade when ux-version is ALREADY 1.2.0:
            #    stale deleted Orionids/Next wallpaper paths in desktop-appletsrc and kscreenlockerrc
            #    must heal automatically to polarity-matched KushagraSpatial without clobbering existing custom wallpapers.
            wp_root = tmp / "wallpapers"
            sp_imgs = wp_root / "KushagraSpatial/contents/images"
            sp_imgs.mkdir(parents=True, exist_ok=True)
            deep_png = sp_imgs / "kushagra-spatial-deep.png"
            light_png = sp_imgs / "kushagra-spatial-light.png"
            deep_png.write_bytes(b"PNGDEEP")
            light_png.write_bytes(b"PNGLIGHT")
            custom_wp = home / "Pictures/my_custom_wall.png"
            custom_wp.parent.mkdir(parents=True, exist_ok=True)
            custom_wp.write_bytes(b"CUSTOM")

            env_wp = dict(env)
            env_wp["KUSHAGRA_WALLPAPER_DIR"] = str(wp_root)
            applets_f.write_text(
                "[Containments][1]\nplugin=org.kde.desktopcontainment\nwallpaperplugin=org.kde.image\n\n"
                "[Containments][1][Wallpaper][org.kde.image][General]\n"
                "Image=file:///usr/share/wallpapers/Orionids/\n"
                "SlidePaths=/usr/share/wallpapers/\n\n"
                "[Containments][2][Wallpaper][org.kde.image][General]\n"
                f"Image=file://{custom_wp}\n",
                encoding="utf-8",
            )
            (cfg / "kscreenlockerrc").write_text(
                "[Greeter][Wallpaper][org.kde.image][General]\n"
                "Image=/usr/share/wallpapers/Next/contents/images/1920x1080.png\n",
                encoding="utf-8",
            )
            (kcfg_dir / "ux-version").write_text("1.4.0\n", encoding="utf-8")
            (kcfg_dir / "ui-appearance.conf").write_text("[Appearance]\nUiMode=mac-glass\nWallpaper=spatial\nMicaTheme=dark\nGlassTint=tinted\n", encoding="utf-8")

            r_wp = subprocess.run([migrate_bin, "--pre-shell"], env=env_wp, capture_output=True, text=True, check=False)
            self.assertEqual(r_wp.returncode, 0, r_wp.stderr + r_wp.stdout)
            healed_wp_ap = applets_f.read_text(encoding="utf-8")
            self.assertIn(f"Image=file://{deep_png}", healed_wp_ap)
            self.assertNotIn("Orionids", healed_wp_ap)
            self.assertIn(f"Image=file://{custom_wp}", healed_wp_ap)
            healed_lock = (cfg / "kscreenlockerrc").read_text(encoding="utf-8")
            self.assertIn(f"Image={deep_png}", healed_lock)
            self.assertNotIn("Next/contents", healed_lock)

        apply_txt = (LIBEXEC_DIR / "kushagra-apply-user-layout").read_text(encoding="utf-8")
        self.assertIn("--mica light --tint tinted --wallpaper spatial --seed-desktop", apply_txt)
        self.assertIn("1.4.0", apply_txt)

        desktop_icons = {}
        for name in ("kushagra-control-center.desktop", "k-ai-drawer.desktop", "k-ai-followalong.desktop", "k-ai-ocr.desktop"):
            raw = (SYSTEM_DIR / "usr/share/applications" / name).read_text(encoding="utf-8")
            m = re.search(r"^Icon=(.+)$", raw, re.MULTILINE)
            self.assertIsNotNone(m, name)
            desktop_icons[name] = m.group(1).strip()
        self.assertEqual(len(set(desktop_icons.values())), 4, desktop_icons)

        for layout_name in ("windows-11.js", "windows-classic.js"):
            js_txt = (SYSTEM_DIR / "usr/share/kushagra-os/layouts" / layout_name).read_text(encoding="utf-8")
            self.assertIn('autoFontAndSize", false', js_txt, layout_name)
            self.assertIn('fontSize", 10', js_txt, layout_name)
        tophud_txt = (SYSTEM_DIR / "usr/share/plasma/plasmoids/org.kushagra.tophud/contents/ui/main.qml").read_text(encoding="utf-8")
        self.assertIn('"tnum": 1', tophud_txt)

        sealed_upg = _load_py_module("kushagra_sealed_upg_test", BIN_DIR / "kushagra-sealed-upgrade")
        self.assertEqual(sealed_upg.ESP_GUID, "C12A7328-F81F-11D2-BA4B-00A0C93EC93B")
        self.assertEqual(sealed_upg.XBOOTLDR_GUID, "bc13c2ff-59e6-4262-a352-b275fd6f7172")
        with tempfile.TemporaryDirectory() as td_su:
            su_root = Path(td_su)
            entries_dir = su_root / "loader/entries"
            entries_dir.mkdir(parents=True)
            (entries_dir / "old.conf").write_text("options composefs=abc123\n", encoding="utf-8")
            (entries_dir / "new.conf").write_text("options composefs.digest=def456\n", encoding="utf-8")
            self.assertEqual(sealed_upg._collect_bls_hexes(str(su_root)), {"abc123", "def456"})
            picked, _ = sealed_upg._pick_new_bls_entry(str(su_root), {"abc123"})
            self.assertTrue(picked.endswith(".conf"))

            orig_status = sealed_upg._bootc_status_json
            orig_cmd = sealed_upg._read_cmdline
            orig_src = sealed_upg._findmnt_source
            orig_fs = sealed_upg._findmnt_fstype
            orig_lsblk = sealed_upg._lsblk_parent_and_part
            orig_isdir = sealed_upg.os.path.isdir
            try:
                sealed_upg._bootc_status_json = lambda: {}
                sealed_upg._read_cmdline = lambda: "quiet composefs.digest=999aaa"
                sealed_upg._findmnt_source = lambda t: {"/": "composefs:0", "/boot": "/dev/nvme0n1p5", "/efi": "/dev/nvme0n1p1"}.get(t, "")
                sealed_upg._findmnt_fstype = lambda t: "vfat" if t in ("/boot", "/efi") else "composefs"
                sealed_upg._lsblk_parent_and_part = lambda dev: ("/dev/nvme0n1", 5 if dev.endswith("5") else 1, "x")
                sealed_upg.os.path.isdir = lambda p: True if str(p) == "/sysroot/composefs" else orig_isdir(p)
                lay = sealed_upg.detect_layout()
                self.assertEqual(lay["track"], "sealed-xbootldr")
                self.assertTrue(lay["sealed_handoff_needed"])
                self.assertEqual(lay["booted_verity"], "999aaa")
            finally:
                sealed_upg._bootc_status_json = orig_status
                sealed_upg._read_cmdline = orig_cmd
                sealed_upg._findmnt_source = orig_src
                sealed_upg._findmnt_fstype = orig_fs
                sealed_upg._lsblk_parent_and_part = orig_lsblk
                sealed_upg.os.path.isdir = orig_isdir

    def test_07_world_class_ui_polish_and_kai_contracts(self) -> None:
        """Verify Papirus/KWin/Greeter configs, zero-activation plasmoids, Ai साथी v2, and Control Center profiles."""
        breezerc_txt = (SYSTEM_DIR / "etc/xdg/breezerc").read_text(encoding="utf-8")
        self.assertIn("OutlineEnabled=true", breezerc_txt)
        self.assertIn("RoundedCorners=true", breezerc_txt)
        self.assertNotIn("OutlineIntensity", breezerc_txt)

        kwin_sys = (SYSTEM_DIR / "etc/xdg/kwinrc").read_text(encoding="utf-8")
        self.assertIn("scaleEnabled=true", kwin_sys)
        self.assertIn("library=org.kushagra.decoration", kwin_sys)
        self.assertIn("ButtonsOnLeft=M", kwin_sys)
        self.assertIn("ButtonsOnRight=IAX", kwin_sys)
        self.assertIn("TopCornerRadius=14", kwin_sys)
        self.assertIn("DockCornerRadius=20", kwin_sys)

        lock_txt = (SYSTEM_DIR / "etc/xdg/kscreenlockerrc").read_text(encoding="utf-8")
        greeter_txt = (SYSTEM_DIR / "etc/plasmalogin.conf.d/20-kushagra-branding.conf").read_text(encoding="utf-8")
        self.assertIn("KushagraSpatial", lock_txt)
        self.assertIn("KushagraSpatial", greeter_txt)
        self.assertNotIn("autologin", greeter_txt.lower())

        tophud_qml = (SYSTEM_DIR / "usr/share/plasma/plasmoids/org.kushagra.tophud/contents/ui/main.qml").read_text(encoding="utf-8")
        dock_qml = (SYSTEM_DIR / "usr/share/plasma/plasmoids/org.kushagra.dock/contents/ui/main.qml").read_text(encoding="utf-8")
        cpill_qml = (SYSTEM_DIR / "usr/share/plasma/plasmoids/org.kushagra.controlpill/contents/ui/main.qml").read_text(encoding="utf-8")
        lpad_qml = (SYSTEM_DIR / "usr/share/plasma/plasmoids/org.kushagra.launchpad/contents/ui/main.qml").read_text(encoding="utf-8")
        self.assertIn("emblem.svg", tophud_qml)
        self.assertIn("kai-mark.svg", tophud_qml)
        self.assertNotIn("Finder", tophud_qml)
        self.assertIn("/usr/bin/kushagra-control-center", tophud_qml)
        self.assertIn("systemctl --user is-active", tophud_qml)
        self.assertNotIn("11435", tophud_qml)
        self.assertNotIn("k-ai-engine status", tophud_qml)
        self.assertIn("parent.height", dock_qml)
        self.assertIn("/usr/bin/kushagra-control-center", cpill_qml)
        self.assertIn("/usr/bin/k-ai-drawer", lpad_qml)

        kai_main_py = SYSTEM_DIR / "usr/share/kushagra-os/kai/main.py"
        kai_main_qml = (SYSTEM_DIR / "usr/share/kushagra-os/kai/Main.qml").read_text(encoding="utf-8")
        for cmd_tok in ("/glass", "/win11", "/macglass", "/docs"):
            self.assertIn(cmd_tok, kai_main_qml)

        cc_mod = _load_py_module("kushagra_cc_v2", SYSTEM_DIR / "usr/share/kushagra-os/control-center/main.py")
        kai_mod = _load_py_module("kushagra_kai_v2", kai_main_py)

        # Control Center adaptive recommended profiles across RAM/GPU tiers
        p_low = cc_mod.build_recommended_profile({"ram_gib": 3.0, "vram_gib": 0.0, "tier": 1, "vulkan_available": False}, {}, {"software_renderer": False})
        p_sw = cc_mod.build_recommended_profile({"ram_gib": 16.0, "vram_gib": 0.0, "tier": 2, "vulkan_available": False}, {}, {"software_renderer": True})
        p_t1 = cc_mod.build_recommended_profile({"ram_gib": 8.0, "vram_gib": 1.0, "tier": 1, "vulkan_available": True}, {}, {"software_renderer": False})
        p_t2 = cc_mod.build_recommended_profile({"ram_gib": 16.0, "vram_gib": 4.0, "tier": 2, "vulkan_available": True}, {}, {"software_renderer": False})
        p_t3 = cc_mod.build_recommended_profile({"ram_gib": 32.0, "vram_gib": 8.0, "tier": 3, "vulkan_available": True}, {}, {"software_renderer": False})
        self.assertEqual(p_low["profile_id"], "low_ram_safe")
        self.assertTrue(p_low["low_ram_mode"])
        self.assertEqual(p_sw["profile_id"], "low_ram_safe")
        self.assertEqual(p_t1["profile_id"], "tier1_lean")
        self.assertEqual(p_t2["profile_id"], "tier2_standard")
        self.assertEqual(p_t3["profile_id"], "tier3_pro")

        with tempfile.TemporaryDirectory() as td2:
            tmp2 = Path(td2)
            old_home = os.environ.get("HOME")
            old_cfg = os.environ.get("XDG_CONFIG_HOME")
            old_state = os.environ.get("XDG_STATE_HOME")
            try:
                os.environ["HOME"] = str(tmp2)
                cfg2 = tmp2 / ".config"
                state2 = tmp2 / ".local" / "state"
                os.environ["XDG_CONFIG_HOME"] = str(cfg2)
                os.environ["XDG_STATE_HOME"] = str(state2)
                state2.mkdir(parents=True, exist_ok=True)
                (state2 / "kushagra-glass-guard.status").write_text(
                    "mode=auto\naction=disabled\nreason=software_renderer\nsoftware_renderer=true\n",
                    encoding="utf-8",
                )
                g_parsed = cc_mod.read_glass_guard_status()
                self.assertTrue(g_parsed["software_renderer"])
                self.assertEqual(g_parsed["reason"], "software_renderer")
                p_guard = cc_mod.build_recommended_profile({"ram_gib": 16.0, "vram_gib": 0.0, "tier": 2, "vulkan_available": False}, {})
                self.assertEqual(p_guard["profile_id"], "low_ram_safe")
                (cfg2 / "kushagra").mkdir(parents=True, exist_ok=True)
                (cfg2 / "kushagra/ui-appearance.conf").write_text("[Appearance]\nMicaTheme=light\n", encoding="utf-8")

                is_light, _ = kai_mod.detect_ui_theme()
                self.assertTrue(is_light)

                docs_prev = kai_mod.scan_local_docs(preview_mode=True)
                self.assertGreaterEqual(len(docs_prev), 1)
                self.assertEqual(kai_mod.read_language_pref() if hasattr(kai_mod, "read_language_pref") else kai_mod.read_persisted_hindi(), False)

                cc_b = cc_mod.KushagraControlBackend()
                cc_b.setHindi(True)
                self.assertTrue(kai_mod.read_persisted_hindi())
                kai_b = kai_mod.KaiBackend(preview_mode=True, initial_hindi=kai_mod.read_persisted_hindi())
                self.assertTrue(kai_b.isHindi)
                kai_b.setHindi(False)
                self.assertEqual(cc_mod.read_appearance_prefs()["language"], "en")

                # Verify Study Mode (Jane Street Socratic Tutor) KV-cache byte-stable prefix & 0 MB idle
                study_prompt = kai_mod.load_study_mode_prompt()
                self.assertIn("Socratic Tutor (Study Mode)", study_prompt)
                self.assertNotIn("kv_cache_prefix_invariant", study_prompt)
                p_no_rag = kai_mod._build_system_prompt(False, {}, has_rag_sources=False, study_mode=True, study_prompt=study_prompt)
                p_with_rag = kai_mod._build_system_prompt(True, {"health_report": {}}, has_rag_sources=True, study_mode=True, study_prompt=study_prompt)
                self.assertTrue(p_no_rag.startswith(study_prompt))
                self.assertTrue(p_with_rag.startswith(study_prompt))
                self.assertEqual(p_no_rag[: len(study_prompt)], p_with_rag[: len(study_prompt)])
                self.assertFalse(kai_b.studyMode)
                kai_b.submitMessage("/study on")
                self.assertTrue(kai_b.studyMode)
                kai_b.submitMessage("/study off")
                self.assertFalse(kai_b.studyMode)

                # Verify OOBE defaults IST timezone (Asia/Kolkata) and rejects path traversal
                oobe_apply_mod = _load_py_module("kushagra_oobe_apply_v2", SYSTEM_DIR / "usr/share/kushagra-os/oobe/apply.py")
                tz_link = tmp2 / "etc/localtime"
                applied_tz = oobe_apply_mod.configure_timezone("Asia/Kolkata", etc_localtime=str(tz_link), run_system_tools=False)
                self.assertEqual(applied_tz, "Asia/Kolkata")
                self.assertTrue(os.path.islink(tz_link))
                self.assertEqual(os.path.realpath(tz_link), os.path.realpath("/usr/share/zoneinfo/Asia/Kolkata"))
                safe_tz = oobe_apply_mod.configure_timezone("../../etc/passwd", etc_localtime=str(tz_link), run_system_tools=False)
                self.assertEqual(safe_tz, "Asia/Kolkata")
                self.assertIn('"timezone": "Asia/Kolkata"', (SYSTEM_DIR / "usr/share/kushagra-os/oobe/main.py").read_text(encoding="utf-8"))
            finally:
                if old_home is not None:
                    os.environ["HOME"] = old_home
                else:
                    os.environ.pop("HOME", None)
                if old_cfg is not None:
                    os.environ["XDG_CONFIG_HOME"] = old_cfg
                else:
                    os.environ.pop("XDG_CONFIG_HOME", None)
                if old_state is not None:
                    os.environ["XDG_STATE_HOME"] = old_state
                else:
                    os.environ.pop("XDG_STATE_HOME", None)

    def test_08_installer_and_oobe_responsive_layout_bounds(self) -> None:
        """Verify K-Installer and OOBE responsive layout bounds at 1280x800 and 1280x720 in EN/HI."""
        inst_qml = SYSTEM_DIR / "usr/share/kushagra-os/installer/Main.qml"
        oobe_qml = SYSTEM_DIR / "usr/share/kushagra-os/oobe/Main.qml"
        logo_svg = SYSTEM_DIR / "usr/share/kushagra-os/branding/logo-symbol.svg"
        ui_dir = SYSTEM_DIR / "usr/share/kushagra-os/ui"
        share_dir = SYSTEM_DIR / "usr/share/kushagra-os"

        helper_src = """
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"

from PyQt6.QtCore import (
    QEventLoop,
    QObject,
    QPointF,
    QTimer,
    QUrl,
    QtMsgType,
    pyqtProperty,
    pyqtSignal,
    pyqtSlot,
    qInstallMessageHandler,
)
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickItem, QQuickWindow

inst_qml, oobe_qml, logo_svg, ui_dir, share_dir = sys.argv[1:6]

qt_errors = []


def _msg_handler(mode, _ctx, text):
    if mode in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
        qt_errors.append(f"{mode}: {text}")


qInstallMessageHandler(_msg_handler)


class MockInstallerBackend(QObject):
    disksChanged = pyqtSignal()
    scanningChanged = pyqtSignal()
    scanErrorChanged = pyqtSignal()
    recommendedTargetIdChanged = pyqtSignal()
    installingChanged = pyqtSignal()
    installPercentChanged = pyqtSignal()
    installStageChanged = pyqtSignal()
    installLogsChanged = pyqtSignal()
    installErrorChanged = pyqtSignal()
    installSucceededChanged = pyqtSignal()
    launchingDesktopChanged = pyqtSignal()
    ramGibChanged = pyqtSignal()
    legacyRamAdvisoryChanged = pyqtSignal()

    @pyqtProperty(list, notify=disksChanged)
    def disks(self):
        return []

    @pyqtProperty(bool, notify=scanningChanged)
    def scanning(self):
        return False

    @pyqtProperty(str, notify=scanErrorChanged)
    def scanError(self):
        return ""

    @pyqtProperty(str, notify=recommendedTargetIdChanged)
    def recommendedTargetId(self):
        return ""

    @pyqtProperty(bool, notify=installingChanged)
    def installing(self):
        return False

    @pyqtProperty(int, notify=installPercentChanged)
    def installPercent(self):
        return 0

    @pyqtProperty(str, notify=installStageChanged)
    def installStage(self):
        return ""

    @pyqtProperty(str, notify=installLogsChanged)
    def installLogsText(self):
        return ""

    @pyqtProperty(str, notify=installErrorChanged)
    def installError(self):
        return ""

    @pyqtProperty(bool, notify=installSucceededChanged)
    def installSucceeded(self):
        return False

    @pyqtProperty(bool, notify=launchingDesktopChanged)
    def launchingDesktop(self):
        return False

    @pyqtProperty(float, notify=ramGibChanged)
    def ramGib(self):
        return 3.8

    @pyqtProperty(bool, notify=legacyRamAdvisoryChanged)
    def legacyRamAdvisory(self):
        return True

    @pyqtSlot()
    def scanDrives(self):
        pass

    @pyqtSlot()
    def tryLiveDesktop(self):
        pass

    @pyqtSlot()
    def launchClassicAnaconda(self):
        pass

    @pyqtSlot(str, bool)
    def startInstall(self, _target_id, _sealed):
        pass

    @pyqtSlot()
    def rebootNow(self):
        pass


class MockOobeBackend(QObject):
    wifiListChanged = pyqtSignal()
    wifiBusyChanged = pyqtSignal()
    wifiStatusChanged = pyqtSignal()
    applyBusyChanged = pyqtSignal()
    setupErrorChanged = pyqtSignal()
    setupCompleted = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._apply_busy = False
        self._setup_error = ""

    @pyqtProperty(list, notify=wifiListChanged)
    def wifiList(self):
        return []

    @pyqtProperty(bool, notify=wifiBusyChanged)
    def wifiBusy(self):
        return False

    @pyqtProperty(str, notify=wifiStatusChanged)
    def wifiStatus(self):
        return ""

    @pyqtProperty(bool, notify=applyBusyChanged)
    def applyBusy(self):
        return self._apply_busy

    @pyqtProperty(str, notify=setupErrorChanged)
    def setupError(self):
        return self._setup_error

    @pyqtSlot(str, result=str)
    def suggestUsername(self, _name):
        return "kushagra"

    @pyqtSlot(str, result=str)
    def validateUsername(self, _name):
        return ""

    @pyqtSlot(str, result="QVariantMap")
    @pyqtSlot(str, str, result="QVariantMap")
    def validatePassword(self, _password, _username=""):
        return {
            "valid": False,
            "score": 35,
            "level": "weak",
            "label": "Weak",
            "labelHi": "कमज़ोर",
            "error": "Password does not meet security requirements.",
            "errorHi": "पासवर्ड सुरक्षा मानकों पर खरा नहीं उतरता।",
            "checks": {
                "minLength": False,
                "mixedClasses": False,
                "noForbiddenChars": True,
                "notUsername": True,
                "notDictionary": True,
            },
        }

    @pyqtSlot()
    def clearSetupError(self):
        pass

    @pyqtSlot()
    def scanWifi(self):
        pass

    @pyqtSlot(str, str)
    def connectWifi(self, _ssid, _password):
        pass

    @pyqtSlot(str, str, str, bool, str, str)
    def finishSetup(self, *_args):
        pass


def pump_qt(app, ms=50):
    app.processEvents()
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
    app.processEvents()


def find_item(node, target_name):
    if node is None:
        return None
    if isinstance(node, QQuickItem) and node.objectName() == target_name:
        return node
    candidates = []
    if isinstance(node, QQuickWindow):
        candidates.append(node.contentItem())
    if isinstance(node, QQuickItem):
        candidates.extend(node.childItems())
    candidates.extend(node.children())
    for prop in ("item", "contentItem"):
        try:
            val = node.property(prop)
            if isinstance(val, QObject):
                candidates.append(val)
        except Exception:
            pass
    seen = set()
    for ch in candidates:
        if ch is not None and id(ch) not in seen:
            seen.add(id(ch))
            found = find_item(ch, target_name)
            if found is not None:
                return found
    return None


def make_engine(app):
    eng = QQmlApplicationEngine(app)
    for imp in ("/usr/lib64/qt6/qml", "/usr/lib/qt6/qml", ui_dir, share_dir):
        if os.path.isdir(imp):
            eng.addImportPath(imp)
    return eng


app = QGuiApplication(["kushagra-layout-bounds-test"])

# 1. K-Installer responsive layout bounds at 1280x800 and 1280x720 in en_IN and hi_IN
inst_warnings = []
inst_eng = make_engine(app)
inst_eng.warnings.connect(lambda ws: inst_warnings.extend([w.toString() for w in ws]))
inst_backend = MockInstallerBackend(inst_eng)
inst_eng.rootContext().setContextProperty("installerBackend", inst_backend)
inst_eng.rootContext().setContextProperty("kushagraLogoUrl", QUrl.fromLocalFile(logo_svg))
inst_eng.rootContext().setContextProperty("isPreviewMode", True)
inst_eng.load(QUrl.fromLocalFile(inst_qml))
assert inst_eng.rootObjects(), f"Failed to load installer/Main.qml: {inst_warnings}"
inst_root = inst_eng.rootObjects()[0]
assert isinstance(inst_root, QQuickWindow), type(inst_root)

for w, h in ((1280, 800), (1280, 720)):
    for lang in ("en_IN", "hi_IN"):
        inst_root.setProperty("width", w)
        inst_root.setProperty("height", h)
        inst_root.setProperty("visible", True)
        inst_root.setProperty("uiLang", lang)
        pump_qt(app, 50)

        welcome_scroll = find_item(inst_root, "welcomeScroll")
        install_card = find_item(inst_root, "installCard")
        install_btn = find_item(inst_root, "installCardBtn")
        trylive_card = find_item(inst_root, "tryLiveCard")
        trylive_btn = find_item(inst_root, "tryLiveCardBtn")
        hint_row = find_item(inst_root, "anacondaHintRow")

        for name, item in (
            ("welcomeScroll", welcome_scroll),
            ("installCard", install_card),
            ("installCardBtn", install_btn),
            ("tryLiveCard", trylive_card),
            ("tryLiveCardBtn", trylive_btn),
            ("anacondaHintRow", hint_row),
        ):
            assert item is not None, f"Missing objectName='{name}' in installer/Main.qml ({w}x{h}, {lang})"

        assert install_card.height() > 0, f"installCard.height={install_card.height()} ({w}x{h}, {lang})"
        assert trylive_card.height() > 0, f"tryLiveCard.height={trylive_card.height()} ({w}x{h}, {lang})"

        for label, btn, card in (
            ("installCardBtn", install_btn, install_card),
            ("tryLiveCardBtn", trylive_btn, trylive_card),
        ):
            pos = btn.mapToItem(card, QPointF(0, 0))
            assert pos.y() >= 0, f"{label} y={pos.y()} < 0 inside card ({w}x{h}, {lang})"
            assert pos.y() + btn.height() <= card.height() + 0.5, (
                f"{label} overflows card: bottom={pos.y() + btn.height()} > card.height={card.height()} ({w}x{h}, {lang})"
            )

        install_bottom = install_card.mapToItem(welcome_scroll, QPointF(0, 0)).y() + install_card.height()
        trylive_bottom = trylive_card.mapToItem(welcome_scroll, QPointF(0, 0)).y() + trylive_card.height()
        cards_bottom_in_scroll = max(install_bottom, trylive_bottom)
        hint_top_in_scroll = hint_row.mapToItem(welcome_scroll, QPointF(0, 0)).y()
        assert cards_bottom_in_scroll <= hint_top_in_scroll + 0.5, (
            f"Cards overlap anacondaHintRow: cards_bottom={cards_bottom_in_scroll} > hint_top={hint_top_in_scroll} ({w}x{h}, {lang})"
        )

for step in (1, 2, 3):
    inst_root.setProperty("currentStep", step)
    pump_qt(app, 80)

assert not inst_warnings, f"installer QML warnings across steps 0..3: {inst_warnings}"
inst_root.close()
del inst_eng
pump_qt(app, 20)

# 2. OOBE responsive layout bounds across currentStep 0..3 at 1280x800 in en_IN and hi_IN
oobe_warnings = []
oobe_eng = make_engine(app)
oobe_eng.warnings.connect(lambda ws: oobe_warnings.extend([w.toString() for w in ws]))
oobe_backend = MockOobeBackend(oobe_eng)
oobe_eng.rootContext().setContextProperty("oobeBackend", oobe_backend)
oobe_eng.rootContext().setContextProperty("kushagraLogoUrl", QUrl.fromLocalFile(logo_svg))
oobe_eng.rootContext().setContextProperty("isPreviewMode", True)
oobe_eng.load(QUrl.fromLocalFile(oobe_qml))
assert oobe_eng.rootObjects(), f"Failed to load oobe/Main.qml: {oobe_warnings}"
oobe_root = oobe_eng.rootObjects()[0]
assert isinstance(oobe_root, QQuickWindow), type(oobe_root)

step_card_names = {
    0: ("enLangCard", "hiLangCard"),
    1: ("wifiListCard",),
    2: ("familiarModeCard", "studioModeCard"),
    3: ("passwordStrengthCard", "accountErrorBanner"),
}

for w, h in ((1280, 800), (1280, 720)):
    for lang in ("en_IN", "hi_IN"):
        oobe_root.setProperty("width", w)
        oobe_root.setProperty("height", h)
        oobe_root.setProperty("visible", True)
        oobe_root.setProperty("selectedLanguage", lang)
        for step in (0, 1, 2, 3):
            oobe_root.setProperty("currentStep", step)
            if step == 3:
                oobe_backend._apply_busy = True
                oobe_backend.applyBusyChanged.emit()
                oobe_backend._setup_error = "Simulated PAM validation error"
                oobe_backend.setupErrorChanged.emit()
            for _ in range(20):
                pump_qt(app, 20)
                if all(find_item(oobe_root, nm) is not None for nm in step_card_names[step]):
                    break
            glass_card = find_item(oobe_root, "glassCard")
            assert glass_card is not None and glass_card.height() > 0, (
                f"Invalid glassCard on OOBE step={step} ({w}x{h}, {lang})"
            )
            for nm in step_card_names[step]:
                card = find_item(oobe_root, nm)
                assert card is not None, f"Missing objectName='{nm}' on OOBE step={step} ({w}x{h}, {lang})"
                assert card.height() > 0, f"Non-positive height {card.height()} for {nm} on OOBE step={step} ({w}x{h}, {lang})"
            if step == 3:
                oobe_backend._apply_busy = False
                oobe_backend.applyBusyChanged.emit()
                oobe_backend._setup_error = ""
                oobe_backend.setupErrorChanged.emit()

oobe_root.close()
del oobe_eng
pump_qt(app, 20)

assert not inst_warnings, f"Installer QML warnings/errors: {inst_warnings}"
assert not oobe_warnings, f"OOBE QML warnings/errors: {oobe_warnings}"
assert not qt_errors, f"Qt console warnings/errors: {qt_errors}"
print("LAYOUT_BOUNDS_OK")
"""
        res = subprocess.run(
            [
                sys.executable,
                "-",
                str(inst_qml),
                str(oobe_qml),
                str(logo_svg),
                str(ui_dir),
                str(share_dir),
            ],
            input=helper_src,
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertIn("LAYOUT_BOUNDS_OK", res.stdout)


def _build_v090_guest_script(oobe_user: str, oobe_pass: str = "Kushagra@2026!") -> str:
    """Build guest VT verification script for v0.9.0 runtime UX, Control Center, AI, Distrobox & bootc."""
    pw_quoted = shlex.quote(oobe_pass)
    return f"""
        set +e
        exec >/dev/ttyS0 2>&1
        export XDG_RUNTIME_DIR="/run/user/$(id -u)"
        if [ -z "${{DBUS_SESSION_BUS_ADDRESS:-}}" ] && [ -S "${{XDG_RUNTIME_DIR}}/bus" ]; then
            export DBUS_SESSION_BUS_ADDRESS="unix:path=${{XDG_RUNTIME_DIR}}/bus"
        fi
        eval "$(systemctl --user show-environment 2>/dev/null | grep -E '^(WAYLAND_DISPLAY|DISPLAY|DBUS_SESSION_BUS_ADDRESS|XDG_RUNTIME_DIR)=')" || true
        export WAYLAND_DISPLAY DISPLAY DBUS_SESSION_BUS_ADDRESS XDG_RUNTIME_DIR
        echo "==V090_GUEST_VERIFY_START=="
        S() {{
            if [ "$(id -u)" -eq 0 ]; then
                "$@"
            else
                sudo -n "$@" 2>/dev/null || printf '%s\\n' {pw_quoted} | sudo -S -p '' "$@"
            fi
        }}
        su_run() {{
            if [ "$(id -u)" -eq 0 ]; then
                su - {oobe_user} -c "$*"
            else
                "$@"
            fi
        }}

        echo "# V090_OS_RELEASE_START"
        cat /etc/os-release
        echo ""
        echo "# V090_OS_RELEASE_END"

        echo "V090_PROC_CMDLINE=$(cat /proc/cmdline 2>/dev/null || true)"
        echo "V090_DOLPHIN_FILES=$(grep -c '^Name=Files$' /usr/share/applications/org.kde.dolphin.desktop 2>/dev/null || echo 0)"
        echo "V090_DOCK_LAUNCHERS=$(grep -h '^launchers=' ~/.config/plasma-org.kde.plasma.desktop-appletsrc 2>/dev/null | tr '\\n' ' ' || true)"
        echo "V090_COLORIZER_SO=$([ -f /usr/lib64/qt6/qml/org/kde/plasma/panelcolorizer/libpanelcolorizerplugin.so ] && echo 1 || echo 0)"
        echo "V090_COLORIZER_BACKEND=$(tr '\\n' ' ' < /etc/kushagra-panel-colorizer-backend 2>/dev/null || true)"
        echo "V090_LLAMA_BENCH_BIN=$([ -x /usr/bin/llama-bench ] && echo 1 || echo 0)"
        echo "V090_LLAMA_BENCH_VER=$(/usr/bin/llama-bench --version 2>&1 | head -n 1 || true)"

        echo "# V090_UI_DEFAULT_START"
        su_run kushagra-ui-mode status --json </dev/null 2>&1
        V090_UI_DEFAULT_RC=$?
        echo ""
        echo "# V090_UI_DEFAULT_END"
        echo "V090_UI_DEFAULT_RC=${{V090_UI_DEFAULT_RC}}"

        # Switch briefly to active GUI session VT1 so KWin Wayland outputs remain active during Plasma scripting
        S chvt 1
        sleep 2

        echo "# V090_UI_SWITCH_WIN11_START"
        su_run kushagra-ui-mode windows-11 --mica light --tint clear --json </dev/null 2>&1
        V090_UI_SWITCH_WIN11_RC=$?
        echo ""
        echo "# V090_UI_SWITCH_WIN11_END"
        echo "V090_UI_SWITCH_WIN11_RC=${{V090_UI_SWITCH_WIN11_RC}}"
        sleep 2

        echo "# V090_UI_RESTORE_MAC_START"
        su_run kushagra-ui-mode mac-glass --mica deep --tint tinted --wallpaper spatial --json </dev/null 2>&1
        V090_UI_RESTORE_MAC_RC=$?
        echo ""
        echo "# V090_UI_RESTORE_MAC_END"
        echo "V090_UI_RESTORE_MAC_RC=${{V090_UI_RESTORE_MAC_RC}}"
        sleep 2

        S chvt 3
        sleep 1

        echo "# V090_COREDUMPS_START"
        S coredumpctl list --no-pager 2>&1 || true
        echo ""
        echo "# V090_COREDUMPS_END"

        echo "# V090_GLASS_JSON_START"
        su_run kushagra-glass-toggle status --json </dev/null 2>&1
        V090_GLASS_RC=$?
        echo ""
        echo "# V090_GLASS_JSON_END"
        echo "V090_GLASS_RC=${{V090_GLASS_RC}}"

        echo "# V090_CC_STRICT_START"
        su_run kushagra-control-center --check --json --strict </dev/null 2>&1
        V090_CC_STRICT_RC=$?
        echo ""
        echo "# V090_CC_STRICT_END"
        echo "V090_CC_STRICT_RC=${{V090_CC_STRICT_RC}}"

        echo "# V090_GPU_PROFILE_START"
        /usr/libexec/k-ai-gpu-profile status --json </dev/null 2>&1
        V090_GPU_PROFILE_RC=$?
        echo ""
        echo "# V090_GPU_PROFILE_END"
        echo "V090_GPU_PROFILE_RC=${{V090_GPU_PROFILE_RC}}"

        echo "# V090_AI_BENCH_START"
        su_run kushagra-ai-bench --synthetic --json </dev/null 2>&1
        V090_AI_BENCH_RC=$?
        echo ""
        echo "# V090_AI_BENCH_END"
        echo "V090_AI_BENCH_RC=${{V090_AI_BENCH_RC}}"

        echo "# V090_PODMAN_COMPAT_START"
        /usr/libexec/kushagra-podman-compat --self-test --json </dev/null 2>&1
        V090_PODMAN_COMPAT_RC=$?
        echo ""
        echo "# V090_PODMAN_COMPAT_END"
        echo "V090_PODMAN_COMPAT_RC=${{V090_PODMAN_COMPAT_RC}}"

        echo "# V090_BOOTC_STATUS_START"
        S bootc status --json </dev/null 2>&1
        V090_BOOTC_STATUS_RC=$?
        echo ""
        echo "# V090_BOOTC_STATUS_END"
        echo "V090_BOOTC_STATUS_RC=${{V090_BOOTC_STATUS_RC}}"
        S bootc rollback --help >/dev/null 2>&1
        echo "V090_BOOTC_ROLLBACK_HELP_RC=$?"
        S touch /usr/.kushagra_ro_probe 2>/dev/null
        echo "V090_IMMUTABLE_USR_RO_RC=$?"

        echo "# V090_HEALTH_START"
        S kushagra-health-check </dev/null 2>&1
        V090_HC_RC=$?
        echo ""
        echo "# V090_HEALTH_END"
        echo "V090_HC_RC=${{V090_HC_RC}}"
        echo "==V090_GUEST_VERIFY_DONE=="
    """


def _assert_v090_guest_telemetry(body: str, extract_block: Any, extract_kv: Any) -> None:
    """Assert v0.9.0 runtime telemetry parsed from live KVM guest."""
    os_rel = extract_block(body, "# V090_OS_RELEASE_START", "# V090_OS_RELEASE_END")
    assert "v1.2.0" in os_rel, f"Expected v1.2.0 in /etc/os-release:\n{os_rel}"
    assert "VERSION_ID=45" in os_rel or 'VERSION_ID="45"' in os_rel, f"Missing VERSION_ID=45:\n{os_rel}"

    assert extract_kv(body, "V090_DOLPHIN_FILES") == "1", "org.kde.dolphin.desktop missing Name=Files"
    assert extract_kv(body, "V090_COLORIZER_SO") == "1", "libpanelcolorizerplugin.so missing in image"
    assert "plasma-panel-colorizer" in extract_kv(body, "V090_COLORIZER_BACKEND"), (
        f"Unexpected colorizer backend: {extract_kv(body, 'V090_COLORIZER_BACKEND')!r}"
    )
    assert extract_kv(body, "V090_LLAMA_BENCH_BIN") == "1", "/usr/bin/llama-bench missing"
    assert extract_kv(body, "V090_UI_DEFAULT_RC") == "0", "kushagra-ui-mode status failed"
    assert extract_kv(body, "V090_UI_SWITCH_WIN11_RC") == "0", "kushagra-ui-mode windows-11 switch failed"
    assert extract_kv(body, "V090_UI_RESTORE_MAC_RC") == "0", "kushagra-ui-mode mac-glass restore failed"
    assert extract_kv(body, "V090_GLASS_RC") == "0", "kushagra-glass-toggle status failed"
    assert extract_kv(body, "V090_CC_STRICT_RC") == "0", "kushagra-control-center --strict failed in live VM"
    assert extract_kv(body, "V090_GPU_PROFILE_RC") == "0", "k-ai-gpu-profile status failed"
    assert extract_kv(body, "V090_AI_BENCH_RC") == "0", "kushagra-ai-bench --synthetic failed"
    assert extract_kv(body, "V090_PODMAN_COMPAT_RC") == "0", "kushagra-podman-compat --self-test failed"
    assert extract_kv(body, "V090_BOOTC_STATUS_RC") == "0", "bootc status --json failed"
    assert extract_kv(body, "V090_BOOTC_ROLLBACK_HELP_RC") == "0", "bootc rollback --help failed"
    assert extract_kv(body, "V090_IMMUTABLE_USR_RO_RC") != "0", "/usr must be read-only immutable!"
    assert extract_kv(body, "V090_HC_RC") == "0", "kushagra-health-check returned non-zero"

    ui_def = json.loads(extract_block(body, "# V090_UI_DEFAULT_START", "# V090_UI_DEFAULT_END"))
    assert ui_def["mode"] == "mac-glass", ui_def
    assert ui_def["single_click"] is False, ui_def
    assert str(ui_def["panel_colorizer_backend"]).startswith("plasma-panel-colorizer"), ui_def

    ui_win = json.loads(extract_block(body, "# V090_UI_SWITCH_WIN11_START", "# V090_UI_SWITCH_WIN11_END"))
    assert ui_win["mode"] == "windows-11" and ui_win["color_scheme"] == "KushagraLight", ui_win

    ui_mac = json.loads(extract_block(body, "# V090_UI_RESTORE_MAC_START", "# V090_UI_RESTORE_MAC_END"))
    assert ui_mac["mode"] == "mac-glass" and ui_mac["color_scheme"] == "KushagraDeep", ui_mac

    glass_d = json.loads(extract_block(body, "# V090_GLASS_JSON_START", "# V090_GLASS_JSON_END"))
    assert glass_d["blur_strength"] == 12 and glass_d["noise_strength"] == 2 and glass_d["blur_decorations"] is True, glass_d

    cc_d = json.loads(extract_block(body, "# V090_CC_STRICT_START", "# V090_CC_STRICT_END"))
    assert cc_d["status"] in ("ok", "ready") and cc_d.get("ready") is True and cc_d["pyqt6_available"] and cc_d["kirigami_available"], cc_d

    bench_d = json.loads(extract_block(body, "# V090_AI_BENCH_START", "# V090_AI_BENCH_END"))
    assert bench_d["ok"] is True, bench_d

    compat_d = json.loads(extract_block(body, "# V090_PODMAN_COMPAT_START", "# V090_PODMAN_COMPAT_END"))
    assert compat_d["failed"] == 0, compat_d

    hc_txt = extract_block(body, "# V090_HEALTH_START", "# V090_HEALTH_END")
    assert "FAIL: 0" in hc_txt, hc_txt

    cd_txt = extract_block(body, "# V090_COREDUMPS_START", "# V090_COREDUMPS_END")
    assert "No coredumps found" in cd_txt, f"Unexpected core dumps during v0.9.0 verify:\n{cd_txt}"


def run_kvm_e2e(args: argparse.Namespace) -> int:
    """Run live QEMU/KVM + swtpm Sealed Boot E2E followed by v0.9.0 RC runtime verification."""
    target = Path(args.iso or args.disk or "")
    if not target.is_file():
        print(f"[FAIL] KVM artifact not found: {target}", file=sys.stderr)
        return 1
    tests_dir = REPO_ROOT / "tests"
    if str(tests_dir) not in sys.path:
        sys.path.insert(0, str(tests_dir))

    sealed_harness = tests_dir / "e2e_v080_sealed_boot.py"
    if not sealed_harness.is_file():
        print(f"[FAIL] Missing sealed-boot KVM harness: {sealed_harness}", file=sys.stderr)
        return 1

    work_dir = Path(args.work_dir).resolve()
    arts_dir = work_dir / "artifacts"
    work_dir.mkdir(parents=True, exist_ok=True)
    arts_dir.mkdir(parents=True, exist_ok=True)

    # Stage 1: Execute v0.8.0 Sealed Verified Boot + OOBE + Health Check E2E (unless skipped)
    if not args.skip_base_e2e:
        cmd = [
            sys.executable,
            str(sealed_harness),
            "--work-dir",
            str(work_dir),
            "--artifacts-dir",
            str(arts_dir),
            "--ram-mb",
            str(args.ram),
            "--smp",
            str(args.smp),
            "--accel",
            args.accel,
        ]
        if args.iso:
            cmd.extend(["--iso", str(Path(args.iso).resolve()), "--track", args.track])
            if args.skip_install:
                cmd.append("--skip-install")
            if args.skip_oobe:
                cmd.append("--skip-oobe")
        elif args.disk:
            cmd.extend(["--disk", str(Path(args.disk).resolve())])

        print(f"[INFO] Stage 1 KVM/swtpm verification: {' '.join(cmd)}", flush=True)
        proc = subprocess.run(cmd, check=False)
        if proc.returncode != 0:
            return proc.returncode

    # Stage 2: Dedicated v0.9.0 RC deep verification pass on CoW overlay + cloned swtpm
    import e2e_v060_f45 as harness  # type: ignore[import-not-found]
    import e2e_v080_sealed_boot as sealed_e2e  # type: ignore[import-not-found]

    if args.disk:
        base_disk = Path(args.disk).resolve()
        base_vars = sealed_e2e.resolve_vars_for_disk(base_disk, "")
        src_tpm = base_disk.parent / f"swtpm_{args.track}_oobe"
        if not src_tpm.is_dir():
            src_tpm = base_disk.parent / "swtpm_sealed_oobe"
    else:
        track_dir = work_dir / "sealed_track"
        base_disk = track_dir / "v080_sealed_oobe.qcow2"
        if not base_disk.is_file():
            track_dir = work_dir / "grub_track"
            base_disk = track_dir / "v080_grub_oobe.qcow2"
        base_vars = sealed_e2e.resolve_vars_for_disk(base_disk, "")
        src_tpm = track_dir / "swtpm_sealed_oobe"

    rc_work = work_dir / "v090_rc_verify"
    rc_disk = rc_work / "v090_rc_verify.qcow2"
    rc_vars = rc_work / "ovmf_vars_v090_rc.fd"
    rc_tpm = rc_work / "swtpm_v090_rc"
    harness.create_cow_overlay(base_disk, rc_disk, base_vars, rc_vars)
    sealed_e2e.copy_tpm_state_dir(src_tpm, rc_tpm)

    ser = rc_work / "v090_rc_serial.log"
    err = rc_work / "v090_rc_err.log"
    qproc, qport = sealed_e2e.start_qemu_with_swtpm(
        rc_work, "disk", rc_disk, rc_vars, ser, err,
        tpm_state_dir=rc_tpm, tpm_log_name="v090_rc_swtpm.log",
        accel=args.accel, ram_mb=args.ram, smp=args.smp, offline=True,
    )
    try:
        frame = rc_work / "v090_rc_desktop.png"
        harness.wait_plasma_desktop(rc_work, qport, frame, timeout_sec=360)
        shutil.copy2(frame, arts_dir / "v090_rc_desktop.png")
        q = harness.QMP(rc_work, qport)
        try:
            harness.vt_login(q, ser, sealed_e2e.OOBE_USER, sealed_e2e.OOBE_PASS, vt=3)
            out = harness.run_vt_script(
                q, ser, _build_v090_guest_script(sealed_e2e.OOBE_USER, sealed_e2e.OOBE_PASS), "==V090_GUEST_VERIFY_DONE==", timeout_sec=240,
            )
            (arts_dir / "v090_rc_telemetry.txt").write_text(out, encoding="utf-8")
            print(out, flush=True)
            harness.poweroff_vm(q, qproc)
        finally:
            q.close()
    finally:
        sealed_e2e.stop_qemu_with_swtpm(qproc)

    _assert_v090_guest_telemetry(out, harness.extract_block, harness.extract_kv)
    print("V090_KVM_E2E_PASS", flush=True)
    return 0


def main() -> int:
    default_accel = "whpx" if sys.platform.startswith("win") else ("kvm" if os.path.exists("/dev/kvm") else "tcg")
    parser = argparse.ArgumentParser(description="Kushagra OS v0.9.0 (v1.0-RC) Verification Suite")
    parser.add_argument("--unit-only", action="store_true", help="Run all offline sandboxed unit tests only")
    parser.add_argument("--iso", help="Optional path to Kushagra OS v0.9.0 ISO for KVM E2E")
    parser.add_argument("--disk", help="Optional path to Kushagra OS qcow2 disk for KVM/bootc verification")
    parser.add_argument("--work-dir", default=str(REPO_ROOT / "build" / "v0.9.0_qemu"), help="Working directory for QEMU E2E")
    parser.add_argument("--accel", default=default_accel, choices=["kvm", "tcg", "whpx"], help="QEMU accelerator")
    parser.add_argument("--track", default="sealed", choices=["sealed", "grub", "both"], help="Boot track for ISO install")
    parser.add_argument("--smp", type=int, default=8, help="QEMU vCPU count (default: 8)")
    parser.add_argument("--ram", type=int, default=8192, help="QEMU RAM size in MiB (default: 8192)")
    parser.add_argument("--skip-install", action="store_true", help="Reuse existing post-install disk in work-dir")
    parser.add_argument("--skip-oobe", action="store_true", help="Reuse existing OOBE-completed disk in work-dir")
    parser.add_argument("--skip-base-e2e", action="store_true", help="Run only Stage 2 v0.9.0 RC verification on existing OOBE disk")
    args = parser.parse_args()

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(V090OfflineUnitTests)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        return 1

    print("V090_RC_UNIT_PASS")
    if args.unit_only or (not args.iso and not args.disk):
        return 0

    return run_kvm_e2e(args)


if __name__ == "__main__":
    raise SystemExit(main())
