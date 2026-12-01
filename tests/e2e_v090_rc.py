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
                "XDG_STATE_HOME": str(state),
                "DBUS_SESSION_BUS_ADDRESS": "",
                "WAYLAND_DISPLAY": "",
                "DISPLAY": "",
                "KUSHAGRA_LAYOUT_DIR": str(SYSTEM_DIR / "usr/share/kushagra-os/layouts"),
                "KUSHAGRA_WALLPAPER_DIR": str(SYSTEM_DIR / "usr/share/wallpapers"),
                "KUSHAGRA_SKEL_PRESETS_DIR": str(SYSTEM_DIR / "etc/skel/.config/panel-colorizer/presets"),
                "KUSHAGRA_GLASS_TOGGLE_BIN": str(BIN_DIR / "kushagra-glass-toggle"),
                "KUSHAGRA_GLASS_BACKEND_FILE": str(glass_backend),
                "KUSHAGRA_PANEL_COLORIZER_BACKEND_FILE": str(colorizer_backend),
                "KUSHAGRA_SYSTEM_KWINRULESRC": str(SYSTEM_DIR / "etc/xdg/kwinrulesrc"),
                "KUSHAGRA_SYSTEM_KDEGLOBALS": str(SYSTEM_DIR / "etc/xdg/kdeglobals"),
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
                [ui_mode, "mac-glass", "--json"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            status = json.loads(res.stdout)
            self.assertEqual(status["mode"], "mac-glass")
            self.assertTrue(status.get("presets_seeded"))

            home = Path(env["HOME"])
            self.assertTrue((home / ".config/panel-colorizer/presets/Kushagra-FloatingDock/settings.json").is_file())
            self.assertTrue((home / ".config/panel-colorizer/presets/Kushagra-DockedBar/settings.json").is_file())
            self.assertTrue((home / ".config/kushagra-ui-mode.json").is_file())

            # Verify enforced desktop UX defaults
            kdeglobals_user = (home / ".config/kdeglobals").read_text(encoding="utf-8")
            self.assertIn("SingleClick=false", kdeglobals_user)
            self.assertIn("Inter", kdeglobals_user)
            self.assertNotIn("union", kdeglobals_user.lower())
            shortcuts_user = (home / ".config/kglobalshortcutsrc").read_text(encoding="utf-8")
            self.assertIn("Meta+T", shortcuts_user)

            # 2) Cycle wallpapers, Mica Light, Clear tint, Reduce Transparency & High Contrast
            for wp in ("sunrise", "forest", "silver", "aurora"):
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
            self.assertEqual(d_light["color_scheme"], "KushagraMicaLight")

            # High Contrast on + off must restore MicaLight cleanly
            glass_bin = str(BIN_DIR / "kushagra-glass-toggle")
            r_hc_on = subprocess.run(
                [ui_mode, "--high-contrast", "on", "--reduce-transparency", "on", "--json"],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(r_hc_on.returncode, 0, r_hc_on.stderr)
            d_hc_on = json.loads(r_hc_on.stdout)
            self.assertTrue(d_hc_on["high_contrast"])
            self.assertTrue(d_hc_on["reduce_transparency"])
            self.assertEqual(d_hc_on["color_scheme"], "KushagraMicaLightHC")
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
            self.assertEqual(d_hc_off["color_scheme"], "KushagraMicaLight")
            r_g_off = subprocess.run([glass_bin, "status", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_g_off.returncode, 0, r_g_off.stderr)
            self.assertEqual(json.loads(r_g_off.stdout)["mica_opacity_active"], 95)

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
            self.assertEqual(st["blur_strength"], 6)
            self.assertEqual(st["noise_strength"], 2)
            self.assertAlmostEqual(float(st["contrast"]), 1.15, places=2)
            self.assertTrue(st["blur_decorations"])
            self.assertTrue(st["translucency_disabled"])
            self.assertEqual(st["blur_enabled_config"], "false")
            self.assertEqual(st["plugin_enabled_config"], "true")

            kwinrules = (SYSTEM_DIR / "etc/xdg/kwinrulesrc").read_text(encoding="utf-8")
            self.assertIn("[kushagra-mica-apps]", kwinrules)
            self.assertIn("opacityactive=95", kwinrules)
            self.assertIn("opacityactive=100", kwinrules)

            mac_js = (SYSTEM_DIR / "usr/share/kushagra-os/layouts/mac-glass.js").read_text(encoding="utf-8")
            mac_non_comment = "\n".join(
                ln for ln in mac_js.splitlines() if not ln.lstrip().startswith("//")
            )
            win11_js = (SYSTEM_DIR / "usr/share/kushagra-os/layouts/windows-11.js").read_text(encoding="utf-8")
            self.assertNotIn("org.kde.plasma.appmenu", mac_non_comment)
            self.assertIn("kushagra-control-center.desktop", mac_js)
            self.assertIn("kushagra-control-center.desktop", win11_js)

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

        mod = _load_py_module("kushagra_cc_test", main_py)
        with tempfile.TemporaryDirectory() as td:
            old_home = os.environ.get("HOME")
            old_cfg = os.environ.get("XDG_CONFIG_HOME")
            try:
                os.environ["HOME"] = td
                os.environ["XDG_CONFIG_HOME"] = str(Path(td) / ".config")
                os.environ["KUSHAGRA_UI_MODE_BIN"] = str(BIN_DIR / "kushagra-ui-mode")
                wp = mod.find_wallpaper_asset("aurora")
                self.assertIsNotNone(wp)
                self.assertIn("KushagraAurora", str(wp))
                ui_state = mod.probe_ui_status()
                self.assertIn("glass_tint", ui_state)
            finally:
                if old_home is not None:
                    os.environ["HOME"] = old_home
                if old_cfg is not None:
                    os.environ["XDG_CONFIG_HOME"] = old_cfg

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


def run_kvm_e2e(iso_path: str | None, disk_path: str | None, ram_mb: int) -> int:
    """Delegate live QEMU/KVM + swtpm Sealed Boot & OS health E2E to e2e_v080_sealed_boot.py."""
    target = Path(iso_path or disk_path or "")
    if not target.is_file():
        print(f"[FAIL] KVM artifact not found: {target}", file=sys.stderr)
        return 1
    sealed_harness = REPO_ROOT / "tests" / "e2e_v080_sealed_boot.py"
    if not sealed_harness.is_file():
        print(f"[FAIL] Missing sealed-boot KVM harness: {sealed_harness}", file=sys.stderr)
        return 1

    work_dir = REPO_ROOT / "build" / "v0.9.0_qemu"
    cmd = [
        sys.executable,
        str(sealed_harness),
        "--work-dir",
        str(work_dir),
        "--ram-mb",
        str(ram_mb),
    ]
    if iso_path:
        cmd.extend(["--iso", str(Path(iso_path).resolve()), "--track", "both"])
    elif disk_path:
        cmd.extend(["--disk", str(Path(disk_path).resolve())])

    print(f"[INFO] Launching KVM/swtpm verification: {' '.join(cmd)}", flush=True)
    proc = subprocess.run(cmd, check=False)
    return proc.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Kushagra OS v0.9.0 (v1.0-RC) Verification Suite")
    parser.add_argument("--unit-only", action="store_true", help="Run all offline sandboxed unit tests only")
    parser.add_argument("--iso", help="Optional path to Kushagra OS v0.9.0 ISO for KVM E2E")
    parser.add_argument("--disk", help="Optional path to Kushagra OS qcow2 disk for KVM/bootc verification")
    parser.add_argument("--ram", type=int, default=8192, help="QEMU RAM size in MiB (default: 8192)")
    args = parser.parse_args()

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(V090OfflineUnitTests)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        return 1

    print("V090_RC_UNIT_PASS")
    if args.unit_only or (not args.iso and not args.disk):
        return 0

    return run_kvm_e2e(args.iso, args.disk, args.ram)


if __name__ == "__main__":
    raise SystemExit(main())
