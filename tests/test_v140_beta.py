#!/usr/bin/env python3
"""Kushagra OS v1.4.0 Public Beta Offline Verification Suite.

Covers:
  1. kushagra-esp-guard mock ESP behavior (rw vfat/msdos creation of EFI/Linux,
     byte-identical SHA-256 preservation of EFI/Microsoft/Boot/bootmgfw.efi,
     safe no-op on unmounted / non-vfat / read-only / missing findmnt, --check --json).
  2. kushagra-health-check Check #41 ESP/BLS state reporting (ready -> PASS,
     missing EFI/Linux -> FAIL with remediation hint, ro -> FAIL).
  3. [kushagra-polkit-auth] KWin rule & kushagra-ux-migrate (1.3.0 -> 1.4.0)
     idempotency, custom rule preservation, wallpaper auto-heal, and desktopcontainment.
  4. 3-Tier Liquid Glass VRAM Governor GPU matrix (AMD RX 570 4075 MiB, AMD 8 GiB
     tier1<->tier2 under K-AI, Intel iGPU i915 absent VRAM & zero stderr,
     Intel dGPU mem_info_lmem_total, NVIDIA multi-line nvidia-smi + absent card).
  5. publish-iso-release.sh dry-run release notes, Windows copy /b + certutil,
     Linux cat + sha256sum -c SHA256SUMS, and SECTION_MARKER idempotency.
  6. Zero hardcoded personal home/drive paths across repo directories.
"""

from __future__ import annotations

import configparser
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
BIN_DIR = REPO_ROOT / "files" / "system" / "usr" / "bin"
LIBEXEC_DIR = REPO_ROOT / "files" / "system" / "usr" / "libexec"
SYSTEM_DIR = REPO_ROOT / "files" / "system"
ESP_GUARD_BIN = LIBEXEC_DIR / "kushagra-esp-guard"
ESP_GUARD_UNIT = SYSTEM_DIR / "usr" / "lib" / "systemd" / "system" / "kushagra-esp-guard.service"
HEALTH_CHECK_BIN = BIN_DIR / "kushagra-health-check"
UX_MIGRATE_BIN = LIBEXEC_DIR / "kushagra-ux-migrate"
GLASS_TOGGLE_BIN = BIN_DIR / "kushagra-glass-toggle"
GLASS_GUARD_BIN = BIN_DIR / "kushagra-glass-guard"
UI_MODE_BIN = BIN_DIR / "kushagra-ui-mode"
PUBLISH_ISO_BIN = REPO_ROOT / "files" / "scripts" / "publish-iso-release.sh"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_mock_findmnt(directory: Path, mount_map: dict[str, tuple[str, str]]) -> Path:
    """Create a mock findmnt script supporting `-n -o FSTYPE,OPTIONS -M <dir>`."""
    map_file = directory / "findmnt_map.json"
    map_file.write_text(
        json.dumps({str(Path(k)): list(v) for k, v in mount_map.items()}),
        encoding="utf-8",
    )
    script = directory / "findmnt"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        f"data = json.load(open({str(map_file)!r}, encoding='utf-8'))\n"
        "target = ''\n"
        "args = sys.argv[1:]\n"
        "for i, a in enumerate(args):\n"
        "    if a == '-M' and i + 1 < len(args):\n"
        "        target = args[i + 1]\n"
        "if not target and args:\n"
        "    target = args[-1]\n"
        "norm = os.path.normpath(target)\n"
        "entry = data.get(target) or data.get(norm)\n"
        "if not entry:\n"
        "    sys.exit(1)\n"
        "print(f'{entry[0]} {entry[1]}')\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return script


class TestEspGuardAndHealthCheck(unittest.TestCase):
    """Verify kushagra-esp-guard and kushagra-health-check Check #41 on mock ESPs."""

    def test_esp_guard_creates_efi_linux_and_preserves_windows_bootmgfw(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            esp = tmp / "esp_rw"
            win_dir = esp / "EFI" / "Microsoft" / "Boot"
            boot_dir = esp / "EFI" / "BOOT"
            win_dir.mkdir(parents=True)
            boot_dir.mkdir(parents=True)

            win_efi = win_dir / "bootmgfw.efi"
            boot_efi = boot_dir / "BOOTX64.EFI"
            win_efi.write_bytes(b"WINDOWS_BOOT_MANAGER_PAYLOAD_BYTES" * 16)
            boot_efi.write_bytes(b"UEFI_FALLBACK_SHIM_PAYLOAD" * 8)
            win_sha_before = _sha256(win_efi)
            boot_sha_before = _sha256(boot_efi)

            mock_fm = _make_mock_findmnt(tmp, {str(esp): ("vfat", "rw,relatime,fmask=0077")})
            env = dict(os.environ, KUSHAGRA_FINDMNT_BIN=str(mock_fm))

            # 1) --check --json detects missing EFI/Linux without mutating disk
            r_chk1 = subprocess.run(
                [str(ESP_GUARD_BIN), "--check", "--json", "--esp-dir", str(esp)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_chk1.returncode, 1, r_chk1.stderr + r_chk1.stdout)
            d_chk1 = json.loads(r_chk1.stdout)
            self.assertFalse(d_chk1["ok"])
            self.assertEqual(d_chk1["mode"], "check")
            self.assertEqual(d_chk1["missing_esps"], [str(esp)])
            self.assertEqual(d_chk1["results"][0]["status"], "missing")
            self.assertFalse((esp / "EFI" / "Linux").exists())

            # 2) Apply mode creates EFI/Linux and keeps Microsoft EFI byte-for-byte identical
            r_apply = subprocess.run(
                [str(ESP_GUARD_BIN), "--json", "--esp-dir", str(esp)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_apply.returncode, 0, r_apply.stderr + r_apply.stdout)
            d_apply = json.loads(r_apply.stdout)
            self.assertTrue(d_apply["ok"])
            self.assertEqual(d_apply["created_esps"], [str(esp)])
            self.assertEqual(d_apply["ready_esps"], [str(esp)])
            self.assertEqual(d_apply["results"][0]["status"], "created")
            self.assertTrue((esp / "EFI" / "Linux").is_dir())
            self.assertEqual(_sha256(win_efi), win_sha_before)
            self.assertEqual(_sha256(boot_efi), boot_sha_before)

            # 3) Subsequent --check --json passes with status=present
            r_chk2 = subprocess.run(
                [str(ESP_GUARD_BIN), "--check", "--json", "--esp-dir", str(esp)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_chk2.returncode, 0, r_chk2.stderr + r_chk2.stdout)
            d_chk2 = json.loads(r_chk2.stdout)
            self.assertTrue(d_chk2["ok"])
            self.assertEqual(d_chk2["ready_esps"], [str(esp)])
            self.assertEqual(d_chk2["results"][0]["status"], "present")

    def test_esp_guard_msdos_and_safe_noops(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            esp_msdos = tmp / "esp_msdos"
            esp_unmounted = tmp / "esp_unmounted"
            esp_ext4 = tmp / "esp_ext4"
            esp_ro = tmp / "esp_ro"
            for d in (esp_msdos, esp_unmounted, esp_ext4, esp_ro):
                d.mkdir(parents=True)

            mock_fm = _make_mock_findmnt(
                tmp,
                {
                    str(esp_msdos): ("msdos", "rw,relatime"),
                    str(esp_ext4): ("ext4", "rw,relatime"),
                    str(esp_ro): ("vfat", "ro,relatime,fmask=0077"),
                },
            )
            # Test discovery via PATH + KUSHAGRA_ESP_CANDIDATES as well
            env = dict(
                os.environ,
                PATH=f"{tmp}:{os.environ.get('PATH', '/usr/bin:/bin')}",
                KUSHAGRA_ESP_CANDIDATES=f"{esp_msdos}:{esp_unmounted}:{esp_ext4}:{esp_ro}",
            )
            env.pop("KUSHAGRA_FINDMNT_BIN", None)

            r_run = subprocess.run(
                [str(ESP_GUARD_BIN), "--json"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_run.returncode, 0, r_run.stderr + r_run.stdout)
            data = json.loads(r_run.stdout)
            self.assertFalse(data["ok"])  # because esp_ro is readonly
            self.assertEqual(data["created_esps"], [str(esp_msdos)])
            self.assertEqual(data["readonly_esps"], [str(esp_ro)])
            self.assertTrue((esp_msdos / "EFI" / "Linux").is_dir())
            self.assertFalse((esp_unmounted / "EFI").exists())
            self.assertFalse((esp_ext4 / "EFI").exists())
            self.assertFalse((esp_ro / "EFI").exists())

            statuses = {r["path"]: r["status"] for r in data["results"]}
            self.assertEqual(statuses[str(esp_msdos)], "created")
            self.assertEqual(statuses[str(esp_unmounted)], "unmounted")
            self.assertEqual(statuses[str(esp_ext4)], "not_vfat")
            self.assertEqual(statuses[str(esp_ro)], "readonly")

            # Read-only ESP in --check mode reports ok=False/readonly without crashing
            r_ro_chk = subprocess.run(
                [str(ESP_GUARD_BIN), "--check", "--json", "--esp-dir", str(esp_ro)],
                env=dict(os.environ, KUSHAGRA_FINDMNT_BIN=str(mock_fm)),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_ro_chk.returncode, 0, r_ro_chk.stderr)
            d_ro_chk = json.loads(r_ro_chk.stdout)
            self.assertFalse(d_ro_chk["ok"])
            self.assertEqual(d_ro_chk["readonly_esps"], [str(esp_ro)])

    def test_health_check_41_states(self) -> None:
        hc_raw = HEALTH_CHECK_BIN.read_text(encoding="utf-8")
        preamble_end = hc_raw.index("# 1. bootc deployment status")
        check41_start = hc_raw.index("# 38. Check #41:")
        summary_start = hc_raw.index('echo "================================================================================"\necho "Health Verification Summary:')
        harness_script = (
            hc_raw[:preamble_end]
            + "\n"
            + hc_raw[check41_start:summary_start]
            + '\necho "SUMMARY PASS=$pass_count WARN=$warn_count FAIL=$fail_count"\n'
            + '[ "$fail_count" -eq 0 ]\n'
        )

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            esp_ready = tmp / "esp_ready"
            (esp_ready / "EFI" / "Linux").mkdir(parents=True)
            esp_missing = tmp / "esp_missing"
            (esp_missing / "EFI" / "Microsoft").mkdir(parents=True)
            esp_ro = tmp / "esp_ro"
            esp_ro.mkdir(parents=True)
            sys_efi = tmp / "sys_efi"
            sys_efi.mkdir(parents=True)

            mock_fm = _make_mock_findmnt(
                tmp,
                {
                    str(esp_ready): ("vfat", "rw,relatime"),
                    str(esp_missing): ("vfat", "rw,relatime"),
                    str(esp_ro): ("vfat", "ro,relatime"),
                },
            )
            base_env = dict(
                os.environ,
                KUSHAGRA_ESP_GUARD_BIN=str(ESP_GUARD_BIN),
                KUSHAGRA_ESP_GUARD_UNIT=str(ESP_GUARD_UNIT),
                KUSHAGRA_FINDMNT_BIN=str(mock_fm),
                KUSHAGRA_SYS_EFI_DIR=str(sys_efi),
            )

            # 1) Ready -> PASS
            r_ready = subprocess.run(
                ["bash", "-c", harness_script],
                env=dict(base_env, KUSHAGRA_ESP_CANDIDATES=str(esp_ready)),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_ready.returncode, 0, r_ready.stderr + r_ready.stdout)
            self.assertIn("[0;32mPASS", r_ready.stdout)
            self.assertIn("SUMMARY PASS=1 WARN=0 FAIL=0", r_ready.stdout)

            # 2) Missing EFI/Linux -> FAIL with remediation hint
            r_miss = subprocess.run(
                ["bash", "-c", harness_script],
                env=dict(base_env, KUSHAGRA_ESP_CANDIDATES=str(esp_missing)),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_miss.returncode, 1, r_miss.stdout + r_miss.stderr)
            self.assertIn("[0;31mFAIL", r_miss.stdout)
            self.assertIn(f"sudo mkdir -p {esp_missing}/EFI/Linux", r_miss.stdout)
            self.assertIn("kushagra-esp-guard.service", r_miss.stdout)

            # 3) Read-only -> FAIL
            r_ro = subprocess.run(
                ["bash", "-c", harness_script],
                env=dict(base_env, KUSHAGRA_ESP_CANDIDATES=str(esp_ro)),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_ro.returncode, 1, r_ro.stdout + r_ro.stderr)
            self.assertIn("[0;31mFAIL", r_ro.stdout)
            self.assertIn("read-only", r_ro.stdout)


class TestPolkitKwinRuleAndUxMigrate140(unittest.TestCase):
    """Verify [kushagra-polkit-auth] rule and kushagra-ux-migrate 1.3.0 -> 1.4.0 idempotency."""

    def test_system_kwinrulesrc_polkit_keep_above(self) -> None:
        cp = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True)
        cp.optionxform = str
        cp.read(SYSTEM_DIR / "etc" / "xdg" / "kwinrulesrc", encoding="utf-8")
        self.assertEqual(cp.get("General", "count"), "5")
        self.assertIn("kushagra-polkit-auth", cp.get("General", "Order").split(","))
        self.assertIn("kushagra-polkit-auth", cp.get("General", "rules").split(","))
        self.assertEqual(cp.get("kushagra-polkit-auth", "above"), "true")
        self.assertEqual(cp.get("kushagra-polkit-auth", "aboverule"), "2")
        self.assertEqual(cp.get("kushagra-polkit-auth", "acceptfocus"), "true")
        self.assertEqual(cp.get("kushagra-polkit-auth", "acceptfocusrule"), "2")
        self.assertEqual(cp.get("kushagra-polkit-auth", "fsplevel"), "0")
        self.assertEqual(cp.get("kushagra-polkit-auth", "fsplevelrule"), "2")
        self.assertEqual(cp.get("kushagra-polkit-auth", "placement"), "5")
        self.assertEqual(cp.get("kushagra-polkit-auth", "placementrule"), "2")

    def test_ux_migrate_130_to_140_idempotency_and_custom_rule_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            home = tmp / "home"
            cfg = home / ".config"
            data = home / ".local" / "share"
            cache = home / ".cache"
            state = home / ".local" / "state"
            for d in (home / "Desktop", home / "Pictures", cfg / "kushagra", data, cache, state):
                d.mkdir(parents=True, exist_ok=True)

            wp_root = tmp / "wallpapers"
            sp_imgs = wp_root / "KushagraSpatial" / "contents" / "images"
            sp_imgs.mkdir(parents=True, exist_ok=True)
            deep_png = sp_imgs / "kushagra-spatial-deep.png"
            light_png = sp_imgs / "kushagra-spatial-light.png"
            deep_png.write_bytes(b"PNGDEEP")
            light_png.write_bytes(b"PNGLIGHT")
            custom_wp = home / "Pictures" / "custom_user_wall.png"
            custom_wp.write_bytes(b"CUSTOMWP")

            fake_bin = tmp / "fakebin"
            fake_bin.mkdir(parents=True, exist_ok=True)
            qdbus_log = tmp / "qdbus_calls.log"
            for qname in ("qdbus-qt6", "qdbus6"):
                qstub = fake_bin / qname
                qstub.write_text(
                    "#!/usr/bin/env bash\n"
                    f"printf '%s\\n' \"$*\" >> '{qdbus_log}'\n"
                    "exit 0\n",
                    encoding="utf-8",
                )
                qstub.chmod(0o755)

            glass_backend = tmp / "glass-backend"
            glass_backend.write_text("backend=kwin-effects-glass\nplugin=blurplus\n", encoding="utf-8")
            colorizer_backend = tmp / "colorizer-backend"
            colorizer_backend.write_text("backend=plasma-panel-colorizer\n", encoding="utf-8")

            # Seed existing 1.3.0 user state + custom user KWin rule + stale Orionids & valid custom wallpaper
            (cfg / "kushagra" / "ux-version").write_text("1.3.0\n", encoding="utf-8")
            (cfg / "kushagra" / "ui-mode").write_text("mac-glass\n", encoding="utf-8")
            (cfg / "kushagra" / "ui-appearance.conf").write_text(
                "[Appearance]\nUiMode=mac-glass\nWallpaper=spatial\nMicaTheme=dark\nGlassTint=tinted\n",
                encoding="utf-8",
            )
            (cfg / "kdeglobals").write_text("[General]\nColorScheme=KushagraDeep\n", encoding="utf-8")
            (cfg / "kwinrc").write_text("[Desktops]\nNumber=3\n", encoding="utf-8")
            (cfg / "kwinrulesrc").write_text(
                "[General]\n"
                "Order=user-custom-rule\n"
                "count=1\n"
                "rules=user-custom-rule\n\n"
                "[user-custom-rule]\n"
                "Description=My Custom Floating Window Rule\n"
                "above=true\n"
                "aboverule=2\n"
                "wmclass=my-floating-app\n"
                "wmclassmatch=1\n",
                encoding="utf-8",
            )
            applets = cfg / "plasma-org.kde.plasma.desktop-appletsrc"
            applets.write_text(
                "[Containments][1]\n"
                "plugin=org.kde.desktopcontainment\n"
                "wallpaperplugin=org.kde.image\n\n"
                "[Containments][1][Wallpaper][org.kde.image][General]\n"
                "Image=file:///usr/share/wallpapers/Orionids/\n\n"
                "[Containments][2][Wallpaper][org.kde.image][General]\n"
                f"Image=file://{custom_wp}\n\n"
                "[Containments][3]\nplugin=org.kde.panel\n"
                "[Containments][3][Applets][1]\nplugin=org.kushagra.tophud\n"
                "[Containments][3][Applets][2]\nplugin=org.kushagra.controlpill\n"
                "[Containments][4]\nplugin=org.kde.panel\n"
                "[Containments][4][Applets][3]\nplugin=org.kushagra.launchpad\n"
                "[Containments][4][Applets][4]\nplugin=org.kushagra.dock\n",
                encoding="utf-8",
            )
            (cfg / "kscreenlockerrc").write_text(
                "[Greeter][Wallpaper][org.kde.image][General]\n"
                "Image=/usr/share/wallpapers/Next/contents/images/1920x1080.png\n",
                encoding="utf-8",
            )
            kglobal_f = cfg / "kglobalshortcutsrc"
            kglobal_f.write_text(
                "[plasmashell]\n"
                "activate application launcher=Alt+Space\\tAlt+F1,Alt+Space\\tMeta\\tAlt+F1,Activate Application Launcher\n"
                "activate widget 1053=Alt+Space,none,Activate Kushagra Launchpad Widget\n\n"
                "[services][org.kde.krunner.desktop]\n"
                "_launch=Alt+Space\n",
                encoding="utf-8",
            )

            env = dict(
                os.environ,
                PATH=f"{fake_bin}:{os.environ.get('PATH', '/usr/bin:/bin')}",
                HOME=str(home),
                XDG_CONFIG_HOME=str(cfg),
                XDG_DATA_HOME=str(data),
                XDG_CACHE_HOME=str(cache),
                XDG_STATE_HOME=str(state),
                DBUS_SESSION_BUS_ADDRESS="unix:path=/tmp/kushagra-mock-bus",
                KUSHAGRA_UI_FORCE_SCRIPT="1",
                KUSHAGRA_OOBE_PENDING_FILE=str(tmp / "no-oobe"),
                KUSHAGRA_WALLPAPER_DIR=str(wp_root),
                KUSHAGRA_LAYOUT_DIR=str(SYSTEM_DIR / "usr/share/kushagra-os/layouts"),
                KUSHAGRA_SKEL_PRESETS_DIR=str(SYSTEM_DIR / "etc/skel/.config/panel-colorizer/presets"),
                KUSHAGRA_SKEL_KXMLGUI_DIR=str(SYSTEM_DIR / "etc/skel/.local/share/kxmlgui6"),
                KUSHAGRA_SYSTEM_KONSOLE_DIR=str(SYSTEM_DIR / "usr/share/konsole"),
                KUSHAGRA_SYSTEM_XDG_DIR=str(SYSTEM_DIR / "etc/xdg"),
                KUSHAGRA_SYSTEM_KWINRULESRC=str(SYSTEM_DIR / "etc/xdg/kwinrulesrc"),
                KUSHAGRA_SYSTEM_KDEGLOBALS=str(SYSTEM_DIR / "etc/xdg/kdeglobals"),
                KUSHAGRA_GLASS_TOGGLE_BIN=str(GLASS_TOGGLE_BIN),
                KUSHAGRA_LIQUID_GLASS_BIN=str(BIN_DIR / "kushagra-liquid-glass"),
                KUSHAGRA_UI_MODE_BIN=str(UI_MODE_BIN),
                KUSHAGRA_GLASS_BACKEND_FILE=str(glass_backend),
                KUSHAGRA_PANEL_COLORIZER_BACKEND_FILE=str(colorizer_backend),
            )

            # 1) --pre-shell migration heals wallpapers, dedupes Alt+Space, adds polkit rule, preserves custom rule
            r_pre = subprocess.run([str(UX_MIGRATE_BIN), "--pre-shell"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_pre.returncode, 0, r_pre.stderr + r_pre.stdout)
            self.assertNotIn("Traceback", r_pre.stderr)
            kglobal_after = kglobal_f.read_text(encoding="utf-8")
            self.assertIn("activate application launcher=Alt+F1,Meta\\tAlt+F1,Activate Application Launcher", kglobal_after)
            self.assertNotIn("activate application launcher=Alt+Space", kglobal_after)
            self.assertIn("activate widget 1053=Alt+Space,none,Activate Kushagra Launchpad Widget", kglobal_after)
            self.assertIn("[services][org.kde.krunner.desktop]\n_launch=Search", kglobal_after)

            ap_after = applets.read_text(encoding="utf-8")
            self.assertIn("plugin=org.kde.desktopcontainment", ap_after)
            self.assertIn(f"Image=file://{deep_png}", ap_after)
            self.assertNotIn("Orionids", ap_after)
            self.assertIn(f"Image=file://{custom_wp}", ap_after)
            self.assertIn(f"Image={deep_png}", (cfg / "kscreenlockerrc").read_text(encoding="utf-8"))

            kr_cp = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True)
            kr_cp.optionxform = str
            kr_cp.read(cfg / "kwinrulesrc", encoding="utf-8")
            self.assertEqual(kr_cp.get("kushagra-polkit-auth", "above"), "true")
            self.assertEqual(kr_cp.get("kushagra-polkit-auth", "placement"), "5")
            self.assertEqual(kr_cp.get("kushagra-polkit-auth", "fsplevel"), "0")
            self.assertEqual(kr_cp.get("user-custom-rule", "Description"), "My Custom Floating Window Rule")
            self.assertEqual(kr_cp.get("user-custom-rule", "wmclass"), "my-floating-app")
            order_list = kr_cp.get("General", "Order").split(",")
            self.assertIn("user-custom-rule", order_list)
            self.assertIn("kushagra-polkit-auth", order_list)
            self.assertEqual(kr_cp.get("General", "count"), str(len(order_list)))

            # 2) Online migration completes 1.3.0 -> 1.4.0
            r_on = subprocess.run([str(UX_MIGRATE_BIN)], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_on.returncode, 0, r_on.stderr + r_on.stdout)
            self.assertEqual((cfg / "kushagra" / "ux-version").read_text(encoding="utf-8").strip(), "1.4.0")
            self.assertTrue(qdbus_log.exists())

            # 3) Second run (both --pre-shell and online) must be an idempotent no-op
            qdbus_log.unlink()
            kwinrules_before = (cfg / "kwinrulesrc").read_text(encoding="utf-8")
            kglobal_before = kglobal_f.read_text(encoding="utf-8")
            r_pre2 = subprocess.run([str(UX_MIGRATE_BIN), "--pre-shell"], env=env, capture_output=True, text=True, check=False)
            r_on2 = subprocess.run([str(UX_MIGRATE_BIN)], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_pre2.returncode, 0, r_pre2.stderr)
            self.assertEqual(r_on2.returncode, 0, r_on2.stderr)
            self.assertFalse(qdbus_log.exists(), "Second kushagra-ux-migrate run must be a no-op")
            self.assertEqual((cfg / "kwinrulesrc").read_text(encoding="utf-8"), kwinrules_before)
            self.assertEqual(kglobal_f.read_text(encoding="utf-8"), kglobal_before)


class TestVramGovernorGpuMatrix(unittest.TestCase):
    """Verify multi-GPU detection & Tier 1/2/3 transitions with zero stderr leaks."""

    def _gpu_env(self, tmp: Path, drm_dir: Path, mem_gib: int = 16, nvidia_smi: str = "/nonexistent/nvidia-smi") -> dict[str, str]:
        meminfo = tmp / "meminfo"
        meminfo.write_text(f"MemTotal:       {mem_gib * 1024 * 1024} kB\n", encoding="utf-8")
        backend = tmp / "glass-backend"
        backend.write_text("backend=kwin-effects-glass\nplugin=blurplus\n", encoding="utf-8")
        reconf_log = tmp / "reconfigure.log"
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(tmp),
            "XDG_CONFIG_HOME": str(tmp / "cfg"),
            "XDG_STATE_HOME": str(tmp / "st"),
            "KUSHAGRA_GLASS_BACKEND_FILE": str(backend),
            "KUSHAGRA_SYSTEM_KWINRULESRC": str(SYSTEM_DIR / "etc/xdg/kwinrulesrc"),
            "KUSHAGRA_SYSTEM_KDEGLOBALS": str(SYSTEM_DIR / "etc/xdg/kdeglobals"),
            "KUSHAGRA_SYS_DRM_DIR": str(drm_dir),
            "KUSHAGRA_MEMINFO_FILE": str(meminfo),
            "KUSHAGRA_NVIDIA_SMI_BIN": nvidia_smi,
            "KUSHAGRA_DISPLAY_HEIGHT": "1080",
            "KUSHAGRA_ON_BATTERY": "false",
            "KUSHAGRA_POWER_PROFILE": "balanced",
            "KUSHAGRA_AI_ACTIVE": "false",
            "KUSHAGRA_GLASS_TOGGLE_BIN": str(GLASS_TOGGLE_BIN),
            "KUSHAGRA_GLASS_GUARD_BIN": str(GLASS_GUARD_BIN),
            "KUSHAGRA_RECONFIGURE_LOG": str(reconf_log),
        }
        return env

    def test_amd_rx570_4075mib_selects_tier2(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            drm = tmp / "drm"
            dev = drm / "card0" / "device"
            dev.mkdir(parents=True)
            (dev / "uevent").write_text("DRIVER=amdgpu\n", encoding="utf-8")
            (dev / "vendor").write_text("0x1002\n", encoding="utf-8")
            (dev / "mem_info_vram_total").write_text(str(4075 * 1048576) + "\n", encoding="utf-8")
            env = self._gpu_env(tmp, drm)

            r = subprocess.run([str(GLASS_TOGGLE_BIN), "auto", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stderr, "", f"Unexpected stderr: {r.stderr}")
            d = json.loads(r.stdout)
            self.assertEqual(d["gpu_vendor"], "amd")
            self.assertEqual(d["gpu_backend"], "amdgpu")
            self.assertEqual(d["vram_mib"], 4075)
            self.assertEqual(d["tier"], "tier2")
            self.assertEqual(d["tier_reason"], "low_or_shared_vram")

    def test_amd_8gib_tier1_to_tier2_under_kai_engine(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            drm = tmp / "drm"
            dev = drm / "card0" / "device"
            dev.mkdir(parents=True)
            (dev / "uevent").write_text("DRIVER=amdgpu\n", encoding="utf-8")
            (dev / "vendor").write_text("0x1002\n", encoding="utf-8")
            (dev / "mem_info_vram_total").write_text(str(8192 * 1048576) + "\n", encoding="utf-8")
            env = self._gpu_env(tmp, drm)

            r_idle = subprocess.run([str(GLASS_TOGGLE_BIN), "auto", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_idle.returncode, 0, r_idle.stderr)
            self.assertEqual(r_idle.stderr, "")
            d_idle = json.loads(r_idle.stdout)
            self.assertEqual(d_idle["vram_mib"], 8192)
            self.assertEqual(d_idle["tier"], "tier1")
            self.assertEqual(d_idle["precision"], "FP16")

            r_ai = subprocess.run(
                [str(GLASS_TOGGLE_BIN), "sync-vram", "--json"],
                env=dict(env, KUSHAGRA_AI_ACTIVE="true"),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_ai.returncode, 0, r_ai.stderr)
            self.assertEqual(r_ai.stderr, "")
            d_ai = json.loads(r_ai.stdout)
            self.assertEqual(d_ai["tier"], "tier2")
            self.assertEqual(d_ai["precision"], "RGBA8")
            self.assertEqual(d_ai["tier_reason"], "k_ai_engine_active")

            r_rest = subprocess.run([str(GLASS_TOGGLE_BIN), "sync-vram", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r_rest.returncode, 0, r_rest.stderr)
            d_rest = json.loads(r_rest.stdout)
            self.assertEqual(d_rest["tier"], "tier1")
            self.assertEqual(d_rest["precision"], "FP16")

    def test_intel_igpu_absent_vram_zero_stderr_and_low_ram_tier3(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            drm = tmp / "drm"
            dev = drm / "card0" / "device"
            dev.mkdir(parents=True)
            (dev / "uevent").write_text("DRIVER=i915\n", encoding="utf-8")
            (dev / "vendor").write_text("0x8086\n", encoding="utf-8")
            # Intentionally no mem_info_vram_total or mem_info_lmem_total
            env = self._gpu_env(tmp, drm, mem_gib=8)

            r = subprocess.run([str(GLASS_TOGGLE_BIN), "auto", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stderr, "", f"Unexpected stderr on i915 iGPU: {r.stderr}")
            d = json.loads(r.stdout)
            self.assertEqual(d["gpu_vendor"], "intel-igpu")
            self.assertEqual(d["gpu_backend"], "i915")
            self.assertEqual(d["vram_mib"], 0)
            self.assertEqual(d["tier"], "tier2")

            # Low RAM (< 3.5 GiB) -> drops cleanly to Tier 3 via glass-guard
            env_low = self._gpu_env(tmp, drm, mem_gib=2)
            r_low = subprocess.run([str(GLASS_GUARD_BIN), "--json"], env=env_low, capture_output=True, text=True, check=False)
            self.assertEqual(r_low.returncode, 0, r_low.stderr)
            self.assertEqual(r_low.stderr, "")
            d_low = json.loads(r_low.stdout)
            self.assertEqual(d_low["tier"], "tier3")
            self.assertEqual(d_low["tier_reason"], "low_ram")

    def test_intel_dgpu_lmem_total(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            drm = tmp / "drm"
            dev = drm / "card0" / "device"
            dev.mkdir(parents=True)
            (dev / "uevent").write_text("DRIVER=xe\n", encoding="utf-8")
            (dev / "vendor").write_text("0x8086\n", encoding="utf-8")
            (dev / "mem_info_lmem_total").write_text(str(8192 * 1048576) + "\n", encoding="utf-8")
            env = self._gpu_env(tmp, drm)

            r = subprocess.run([str(GLASS_TOGGLE_BIN), "auto", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stderr, "")
            d = json.loads(r.stdout)
            self.assertEqual(d["gpu_vendor"], "intel-dgpu")
            self.assertEqual(d["gpu_backend"], "xe")
            self.assertEqual(d["vram_mib"], 8192)
            self.assertEqual(d["tier"], "tier1")

    def test_nvidia_multiline_smi_and_absent_secondary_card(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            drm = tmp / "drm"
            # Primary NVIDIA card (no sysfs mem_info_vram_total)
            nv_dev = drm / "card0" / "device"
            nv_dev.mkdir(parents=True)
            (nv_dev / "uevent").write_text("DRIVER=nvidia\n", encoding="utf-8")
            (nv_dev / "vendor").write_text("0x10de\n", encoding="utf-8")
            # Absent/unpopulated secondary card node & iGPU without VRAM sysfs
            (drm / "card1" / "device").mkdir(parents=True)
            (drm / "card1" / "device" / "uevent").write_text("DRIVER=i915\n", encoding="utf-8")
            (drm / "card1" / "device" / "vendor").write_text("0x8086\n", encoding="utf-8")
            (drm / "card2").mkdir(parents=True)  # missing device dir

            nv_smi = tmp / "nvidia-smi"
            nv_smi.write_text("#!/usr/bin/env bash\nprintf '4096\\n8192\\n'\n", encoding="utf-8")
            nv_smi.chmod(0o755)
            env = self._gpu_env(tmp, drm, nvidia_smi=str(nv_smi))

            r = subprocess.run([str(GLASS_TOGGLE_BIN), "auto", "--json"], env=env, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stderr, "", f"Unexpected stderr on NVIDIA/hybrid DRM: {r.stderr}")
            d = json.loads(r.stdout)
            self.assertEqual(d["gpu_vendor"], "nvidia")
            self.assertEqual(d["gpu_backend"], "nvidia")
            self.assertEqual(d["vram_mib"], 8192)
            self.assertEqual(d["tier"], "tier1")


class TestIsoReleaseNotesAndPortability(unittest.TestCase):
    """Verify publish-iso-release.sh notes/idempotency and zero personal paths."""

    def test_publish_iso_release_dry_run_and_section_marker_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            iso_path = tmp / "KushagraOS-45.iso"
            iso_bytes = b"KUSHAGRA_MOCK_ISO_PAYLOAD_" * 256
            iso_path.write_bytes(iso_bytes)
            iso_sha = hashlib.sha256(iso_bytes).hexdigest()
            chk_path = tmp / "KushagraOS-45.iso-CHECKSUM"
            chk_path.write_text(f"{iso_sha}  KushagraOS-45.iso\n", encoding="utf-8")

            work1 = tmp / "work1"
            env1 = dict(
                os.environ,
                ISO_FILE=str(iso_path),
                CHECKSUM_FILE=str(chk_path),
                WORK_DIR=str(work1),
                RELEASE_TAG="",
            )
            r1 = subprocess.run(["bash", str(PUBLISH_ISO_BIN)], env=env1, capture_output=True, text=True, check=False)
            self.assertEqual(r1.returncode, 0, r1.stderr + r1.stdout)

            notes = (work1 / "release-notes.md").read_text(encoding="utf-8")
            self.assertIn("<!-- kushagra-iso-distribution -->", notes)
            self.assertIn("copy /b KushagraOS-45.iso.part.00 KushagraOS-45.iso", notes)
            self.assertIn("certutil -hashfile KushagraOS-45.iso SHA256", notes)
            self.assertIn("cat KushagraOS-45.iso.part.* > KushagraOS-45.iso && sha256sum -c SHA256SUMS", notes)

            # Verify split reassembly + sha256sum -c SHA256SUMS passes in clean directory
            reasm = tmp / "reasm"
            reasm.mkdir()
            shutil.copy2(work1 / "SHA256SUMS", reasm / "SHA256SUMS")
            for pf in sorted(work1.glob("KushagraOS-45.iso.part.*")):
                shutil.copy2(pf, reasm / pf.name)
            with (reasm / "KushagraOS-45.iso").open("wb") as out_fp:
                for pf in sorted(reasm.glob("KushagraOS-45.iso.part.*")):
                    out_fp.write(pf.read_bytes())
            r_sha = subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=str(reasm), capture_output=True, text=True, check=False)
            self.assertEqual(r_sha.returncode, 0, r_sha.stderr + r_sha.stdout)

            # Test SECTION_MARKER idempotency with mock gh CLI across two runs
            fake_bin = tmp / "fakebin"
            fake_bin.mkdir()
            body_file = tmp / "release_body.md"
            body_file.write_text(
                "## Human Release Header\n\nCustom changelog line.\n\n"
                "<!-- kushagra-iso-distribution -->\n"
                "OLD STALE SECTION\n",
                encoding="utf-8",
            )
            gh_stub = fake_bin / "gh"
            gh_stub.write_text(
                "#!/usr/bin/env python3\n"
                "import shutil, sys\n"
                f"BODY = {str(body_file)!r}\n"
                "args = sys.argv[1:]\n"
                "if args[:2] == ['release', 'view']:\n"
                "    if '--json' in args:\n"
                "        sys.stdout.write(open(BODY, encoding='utf-8').read())\n"
                "    sys.exit(0)\n"
                "if args[:2] == ['release', 'edit']:\n"
                "    nf = args[args.index('--notes-file') + 1]\n"
                "    shutil.copyfile(nf, BODY)\n"
                "    sys.exit(0)\n"
                "if args[:2] == ['release', 'upload']:\n"
                "    sys.exit(0)\n"
                "sys.exit(0)\n",
                encoding="utf-8",
            )
            gh_stub.chmod(0o755)

            for idx in range(2):
                work_gh = tmp / f"work_gh_{idx}"
                env_gh = dict(
                    os.environ,
                    PATH=f"{fake_bin}:{os.environ.get('PATH', '/usr/bin:/bin')}",
                    ISO_FILE=str(iso_path),
                    CHECKSUM_FILE=str(chk_path),
                    WORK_DIR=str(work_gh),
                    RELEASE_TAG="v1.4.0-test",
                )
                r_gh = subprocess.run(["bash", str(PUBLISH_ISO_BIN)], env=env_gh, capture_output=True, text=True, check=False)
                self.assertEqual(r_gh.returncode, 0, r_gh.stderr + r_gh.stdout)
                updated_body = body_file.read_text(encoding="utf-8")
                self.assertIn("Custom changelog line.", updated_body)
                self.assertNotIn("OLD STALE SECTION", updated_body)
                self.assertEqual(updated_body.count("<!-- kushagra-iso-distribution -->"), 1)

    def test_zero_hardcoded_personal_paths_across_repo(self) -> None:
        personal_rx = re.compile(
            "(?:"
            + "/home/" + "ri" + "dhvi"
            + "|/var/home/" + "ri" + "dhvi"
            + "|/home/" + "gu" + "njan"
            + "|/var/home/" + "gu" + "njan"
            + r"|\b" + "ri" + r"dhvi\b"
            + "|" + "sgun" + r"j(?!an2302-hash)"
            + "|" + "F:" + r"\\KUSHAGRA " + "OS"
            + "|" + "f:/" + "KUSHAGRA OS"
            + "|" + "/mnt/f/" + "KUSHAGRA OS"
            + "|" + "C:" + r"\\Users\\" + "sgun" + "j"
            + "|" + "/mnt/c/Users/" + "sgun" + "j"
            + ")",
            re.IGNORECASE,
        )
        hits: list[str] = []
        skip_ext = (".png", ".jpg", ".jpeg", ".svgz", ".webp", ".woff2", ".ttf", ".oga", ".rcc", ".qmlc", ".jsc", ".so", ".pyc")
        for root_name in ("files", "recipes", "tests", ".github", "docs", "scripts"):
            root_path = REPO_ROOT / root_name
            if not root_path.exists():
                continue
            for fp in root_path.rglob("*"):
                if not fp.is_file() or fp.suffix.lower() in skip_ext:
                    continue
                try:
                    txt = fp.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                if personal_rx.search(txt):
                    hits.append(str(fp.relative_to(REPO_ROOT)))
        self.assertEqual(hits, [], f"Hardcoded personal paths found: {hits}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
