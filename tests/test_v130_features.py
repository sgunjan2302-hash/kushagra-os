#!/usr/bin/env python3
"""Kushagra OS v1.3.0 Feature, Security & Offscreen PyQt6 E2E Verification Suite.

Covers:
  1. Android Continuity OTP parser (28 Indian bank/UPI/Aadhaar/tricky false-positive samples)
     + strict zero plaintext OTP disk/log assertions.
  2. Super Command HUD safe AST math, Indian GST / reverse-GST, unit conversion,
     code-injection rejection, fuzzy search, and strict 0 MB idle RAG socket isolation.
  3. 3-tier kwin-effects-glass VRAM Auto-Governor step-down & restore transitions.
  4. Offscreen PyQt6 E2E QML-warning, binding-loop & layout-bounds verification for
     Control Center Android Continuity Page, Super Command HUD, and Top HUD OTP Pill
     across Light/Deep modes and en_IN / hi_IN locales.
"""

from __future__ import annotations

import gzip
from importlib.machinery import SourceFileLoader
import importlib.util
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parent.parent
LIBEXEC_DIR = REPO_ROOT / "files/system/usr/libexec"
BIN_DIR = REPO_ROOT / "files/system/usr/bin"
HUD_DIR = REPO_ROOT / "files/system/usr/share/kushagra-os/hud"
CONTROL_CENTER_DIR = REPO_ROOT / "files/system/usr/share/kushagra-os/control-center"
LAUNCHPAD_QML = REPO_ROOT / "files/system/usr/share/plasma/plasmoids/org.kushagra.launchpad/contents/ui/main.qml"
TOPHUD_QML = REPO_ROOT / "files/system/usr/share/plasma/plasmoids/org.kushagra.tophud/contents/ui/main.qml"
THEME_DIR = REPO_ROOT / "files/system/usr/share/plasma/desktoptheme/kushagra-spatial"

for _p in (str(LIBEXEC_DIR), str(HUD_DIR), str(CONTROL_CENTER_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import kushagra_otp_parser as otp_parser  # noqa: E402
import hud_engine  # noqa: E402


class TestAndroidOtpParserAndSecurity(unittest.TestCase):
    """Verify high-precision Indian/Global OTP parsing and zero plaintext logging."""

    POSITIVE_CASES = [
        ("HDFC Bank: 482910 is your OTP for UPI transaction of INR 1,250.00. Do not share.", "482910"),
        ("Dear Customer, 739104 is the One Time Password for SBI Internet Banking login.", "739104"),
        ("Use 5182 as OTP to approve ICICI Bank netbanking transfer of Rs. 900.00.", "5182"),
        ("Axis Bank Credit Card verification code: 604921 for transaction on Amazon.", "604921"),
        ("Kotak Mahindra Bank: 83920145 is your secret passcode for IMPS beneficiary addition.", "83920145"),
        ("UIDAI: Your Aadhaar authentication OTP is 914528. Valid for 10 minutes.", "914528"),
        ("BHIM UPI: 2941 is your verification PIN / OTP. Never share this with anyone.", "2941"),
        ("G-654321 is your Google verification code.", "654321"),
        ("IRCTC Rail Connect: 372819 is your login verification passcode.", "372819"),
        ("Flipkart: Use 8291 as security code to confirm Cash on Delivery order.", "8291"),
        ("Amazon Pay: 123 456 is your one time password for sign-in.", "123456"),
        ("JioMart: Aapka satyapan code 741852 hai. Kisi ke sath share na karein.", "741852"),
        ("Len-den pusti ke liye OTP 639120 darj karein.", "639120"),
        ("आपका आधार सत्यापन ओटीपी ४८२९१५ है।", "482915"),
        ("Your Airtel 2FA verification code is 519402.", "519402"),
        ("Paytm Wallet: Passcode 908172 for device login. Helpline 1800123456.", "908172"),
    ]

    FALSE_POSITIVE_CASES = [
        "Dear customer, call +91-9876543210 or 9876543210 for your broadband installation.",
        "Alert: Rs. 4500 debited from A/c XX1234 on 08/12/2026 via UPI Ref 654321987654.",
        "HDFC Bank: INR 12000 credited to your salary account via NEFT on 2026-12-08.",
        "Payment of ₹5000 received from Rajesh Kumar. Thank you!",
        "Your Order #402-1234567 has shipped! Track AWB 98765432 at https://shop.example/track?id=482910.",
        "Statement generated on 08/12/2026 for Card ending 4321. Minimum due Rs 4,500.00.",
        "Tracking update: Packet 55443322 arrived at Bengaluru hub on 12/2026.",
        "Missed call alert from 0804567890 at 14:30. Visit https://telco.example/callback/192837.",
        "Suspect fraud? Report immediately on national cyber helpline 1930 or toll-free 1800112233.",
        "Reminder: EMI of Rs. 8999 due on 10/01/2027 for Loan Account 77889911.",
        "Invoice INV-2026-44551 total INR 2450.00 paid cleanly.",
        "Meet me at gate 4 at 18:45 near sector 14.",
    ]

    def test_otp_positives_and_false_positives(self) -> None:
        self.assertGreaterEqual(len(self.POSITIVE_CASES) + len(self.FALSE_POSITIVE_CASES), 28)

        for sms, expected in self.POSITIVE_CASES:
            res = otp_parser.parse_otp(sms)
            self.assertIsNotNone(res, f"Missed valid OTP in: {sms}")
            assert res is not None
            self.assertEqual(res.otp, expected, f"Mismatch for: {sms}")
            self.assertEqual(len(res.masked_otp), len(expected))
            self.assertNotIn(expected, res.masked_otp)

        for non_otp in self.FALSE_POSITIVE_CASES:
            res = otp_parser.parse_otp(non_otp)
            self.assertIsNone(res, f"False positive triggered on: {non_otp} -> {res}")

    def test_zero_plaintext_otp_logging_and_disk_writes(self) -> None:
        secret_otp = "849271"
        sample_sms = f"ICICI Bank: Your OTP for NEFT transfer of INR 5,000 is {secret_otp}. Never share."

        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            env = dict(os.environ)
            env["HOME"] = td
            env["XDG_CONFIG_HOME"] = str(tmp / ".config")
            env["XDG_CACHE_HOME"] = str(tmp / ".cache")
            env["XDG_STATE_HOME"] = str(tmp / ".local/state")

            r_watch = subprocess.run(
                [sys.executable, str(LIBEXEC_DIR / "kushagra-otp-watch"), "--self-test", sample_sms, "--json"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_watch.returncode, 0, r_watch.stderr)
            self.assertNotIn(secret_otp, r_watch.stdout)
            self.assertNotIn(secret_otp, r_watch.stderr)
            payload_w = json.loads(r_watch.stdout)
            self.assertTrue(payload_w["ok"])
            self.assertTrue(payload_w["matched"])
            self.assertTrue(payload_w["zero_disk_writes"])
            self.assertEqual(payload_w["disk_logs"], 0)

            r_bridge = subprocess.run(
                [sys.executable, str(LIBEXEC_DIR / "kushagra-otp-bridge"), "--extract-test", sample_sms, "--json"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_bridge.returncode, 0, r_bridge.stderr)
            self.assertNotIn(secret_otp, r_bridge.stdout)
            self.assertNotIn(secret_otp, r_bridge.stderr)
            payload_b = json.loads(r_bridge.stdout)
            self.assertTrue(payload_b["matched"])
            self.assertEqual(payload_b["digits"], 6)

            for root_dir in (tmp / ".cache", tmp / ".local/state", tmp / ".config"):
                if root_dir.exists():
                    for p in root_dir.rglob("*"):
                        if p.is_file():
                            self.assertNotIn(secret_otp, p.read_text(encoding="utf-8", errors="ignore"))

    def test_reveal_nonce_caller_verification(self) -> None:
        watch_path = LIBEXEC_DIR / "kushagra-otp-watch"
        loader = SourceFileLoader("kushagra_otp_watch_mod", str(watch_path))
        spec = importlib.util.spec_from_loader("kushagra_otp_watch_mod", loader)
        assert spec is not None
        watch_mod = importlib.util.module_from_spec(spec)
        loader.exec_module(watch_mod)

        uid = os.getuid()
        with tempfile.TemporaryDirectory() as td:
            proc_root = Path(td)
            fake_bin = proc_root / "bins"
            fake_bin.mkdir()
            plasma_bin = fake_bin / "plasmashell"
            sh_bin = fake_bin / "sh"
            py_bin = fake_bin / "python3"
            bash_bin = fake_bin / "bash"
            gdbus_bin = fake_bin / "gdbus"
            for b in (plasma_bin, sh_bin, py_bin, bash_bin, gdbus_bin):
                b.write_text("", encoding="utf-8")

            def _mk_proc(
                pid: int,
                ppid: int,
                puid: int,
                exe_target: Path,
                argv: list[str],
                *,
                cgroup: str | None = None,
                comm: str | None = None,
            ) -> None:
                pdir = proc_root / str(pid)
                pdir.mkdir()
                proc_comm = comm or exe_target.name
                (pdir / "stat").write_text(f"{pid} ({proc_comm}) S {ppid} 1 1 0\n", encoding="utf-8")
                (pdir / "status").write_text(f"Name:\t{proc_comm}\nUid:\t{puid}\t{puid}\t{puid}\t{puid}\n", encoding="utf-8")
                (pdir / "comm").write_text(f"{proc_comm}\n", encoding="utf-8")
                (pdir / "cmdline").write_bytes(b"\x00".join(a.encode("utf-8") for a in argv) + b"\x00")
                if cgroup is not None:
                    (pdir / "cgroup").write_text(f"0::{cgroup}\n", encoding="utf-8")
                os.symlink(str(exe_target), str(pdir / "exe"))

            plasma_cg = f"/user.slice/user-{uid}.slice/user@{uid}.service/session.slice/plasma-plasmashell.service"
            app_cg = f"/user.slice/user-{uid}.slice/user@{uid}.service/app.slice/app-org.kde.konsole-123.scope"

            # Direct plasmashell & sh -> plasmashell bridge descendant tree
            _mk_proc(100, 1, uid, plasma_bin, [str(plasma_bin)], cgroup=plasma_cg)
            _mk_proc(110, 100, uid, sh_bin, ["sh", "-c", "/usr/libexec/kushagra-otp-bridge --reveal n1 --json"], cgroup=plasma_cg)
            _mk_proc(120, 110, uid, py_bin, ["python3", "/usr/libexec/kushagra-otp-bridge", "--reveal", "n1", "--json"], cgroup=plasma_cg)
            # Same-UID non-plasmashell session callers (must be rejected)
            _mk_proc(200, 1, uid, bash_bin, ["bash"], cgroup=app_cg)
            _mk_proc(210, 200, uid, gdbus_bin, ["gdbus", "call", "--session"], cgroup=app_cg)
            _mk_proc(220, 200, uid, py_bin, ["python3", "/usr/libexec/kushagra-otp-bridge", "--reveal", "n1"], cgroup=app_cg)
            # Spoofed comm/cmdline inside app.slice must still be rejected in both normal and NoNewPrivileges EPERM modes
            _mk_proc(230, 1, uid, bash_bin, ["/usr/bin/plasmashell", "--no-respawn"], cgroup=app_cg, comm="plasmashell")
            # Arbitrary binary inside plasma-plasmashell.service without bridge --reveal must be rejected
            _mk_proc(240, 100, uid, gdbus_bin, ["gdbus", "call", "--session"], cgroup=plasma_cg)
            # Mismatched UID caller
            _mk_proc(300, 1, uid + 1, plasma_bin, [str(plasma_bin)], cgroup=plasma_cg)

            ok_direct, r_direct = watch_mod.is_trusted_reveal_pid(100, expected_uid=uid, proc_root=td)
            self.assertTrue(ok_direct, r_direct)
            ok_bridge, r_bridge = watch_mod.is_trusted_reveal_pid(120, expected_uid=uid, proc_root=td)
            self.assertTrue(ok_bridge, r_bridge)

            for bad_pid in (210, 220, 230, 240, 300, 999999):
                ok_bad, _ = watch_mod.is_trusted_reveal_pid(bad_pid, expected_uid=uid, proc_root=td)
                self.assertFalse(ok_bad, f"Unauthorized pid {bad_pid} unexpectedly allowed")

            # Under NoNewPrivileges=yes, readlink(/proc/<pid>/exe) raises PermissionError:
            # plasma-plasmashell.service cgroup + proc identity must ALLOW plasmashell & Top HUD bridge,
            # while app.slice callers (even spoofed plasmashell comm/cmdline) must be DENIED.
            with unittest.mock.patch.object(watch_mod.os, "readlink", side_effect=PermissionError(13, "Permission denied")):
                ok_cg_plasma, r_cg_plasma = watch_mod.is_trusted_reveal_pid(100, expected_uid=uid, proc_root=td)
                self.assertTrue(ok_cg_plasma, r_cg_plasma)
                self.assertEqual(r_cg_plasma, "direct_plasmashell_cgroup")

                ok_cg_bridge, r_cg_bridge = watch_mod.is_trusted_reveal_pid(120, expected_uid=uid, proc_root=td)
                self.assertTrue(ok_cg_bridge, r_cg_bridge)
                self.assertEqual(r_cg_bridge, "bridge_under_plasmashell_cgroup")

                for denied_pid in (210, 220, 230, 240, 300):
                    ok_cg_bad, r_cg_bad = watch_mod.is_trusted_reveal_pid(denied_pid, expected_uid=uid, proc_root=td)
                    self.assertFalse(ok_cg_bad, f"NoNewPrivileges fallback unexpectedly allowed pid {denied_pid}: {r_cg_bad}")
                ok_app_bridge, r_app_bridge = watch_mod.is_trusted_reveal_pid(220, expected_uid=uid, proc_root=td)
                self.assertFalse(ok_app_bridge)
                self.assertEqual(r_app_bridge, "untrusted_caller_cgroup")

            if watch_mod.HAS_GI and watch_mod.GLib is not None:
                daemon = object.__new__(watch_mod.OtpWatchDaemon)
                daemon.config = {"pause_continuity": False}
                daemon.nonce_store = {
                    "n1": {
                        "otp": "654321",
                        "sha256": "deadbeef",
                        "masked_otp": "••••••",
                        "sender": "Test",
                        "auto_copied": True,
                        "expires_at": float("inf"),
                        "expiry_src_id": None,
                        "notif_id": None,
                    }
                }
                daemon._is_paused = lambda: False  # type: ignore[method-assign]
                daemon._clear_nonce_entry = lambda _n: False  # type: ignore[method-assign]
                daemon._verify_reveal_caller = lambda _s: (False, "untrusted_caller_exe")  # type: ignore[method-assign]

                returned: list[Any] = []
                fake_inv = type("FakeInv", (), {"return_value": lambda _self, v: returned.append(v.unpack())})()
                out_buf = io.StringIO()
                old_stdout = sys.stdout
                sys.stdout = out_buf
                try:
                    daemon._on_dbus_method_call(
                        None,
                        ":1.999",
                        "/org/kushagra/OtpBridge",
                        "org.kushagra.OtpBridge",
                        "RevealNonce",
                        watch_mod.GLib.Variant("(s)", ("n1",)),
                        fake_inv,
                    )
                finally:
                    sys.stdout = old_stdout
                self.assertEqual(returned, [(False, "")])
                self.assertNotIn("654321", out_buf.getvalue())
                self.assertIn("otp_reveal_denied reason=untrusted_caller_exe", out_buf.getvalue())


class TestSuperCommandHudAndRagIsolation(unittest.TestCase):
    """Verify safe AST calculator, Indian GST, injection blocking, fuzzy search & 0 MB RAG isolation."""

    def test_safe_ast_math_gst_and_units(self) -> None:
        r1 = hud_engine.evaluate_expression("2450 * 0.18")
        self.assertIsNotNone(r1)
        assert r1 is not None
        self.assertEqual(r1["value"], "441")

        r2 = hud_engine.evaluate_expression("15000 + 18%")
        self.assertIsNotNone(r2)
        assert r2 is not None
        self.assertEqual(r2["value"], "17700")
        self.assertEqual(r2["kind"], "gst_add")
        self.assertEqual(r2["breakdown"]["cgst"], 1350)
        self.assertEqual(r2["breakdown"]["sgst"], 1350)

        r3 = hud_engine.evaluate_expression("11800 - 18% gst")
        self.assertIsNotNone(r3)
        assert r3 is not None
        self.assertEqual(r3["value"], "10000")
        self.assertEqual(r3["kind"], "gst_reverse")
        self.assertEqual(r3["breakdown"]["gst"], 1800)

        r4 = hud_engine.evaluate_expression("15000 - 18%")
        self.assertIsNotNone(r4)
        assert r4 is not None
        self.assertEqual(r4["value"], "12300")
        self.assertEqual(r4["kind"], "discount")

        r5 = hud_engine.evaluate_expression("2 gb to mb")
        self.assertIsNotNone(r5)
        assert r5 is not None
        self.assertEqual(r5["kind"], "unit")
        self.assertEqual(r5["value"], "2000")

        r6 = hud_engine.evaluate_expression("100 c to f")
        self.assertIsNotNone(r6)
        assert r6 is not None
        self.assertEqual(r6["value"], "212")

    def test_code_injection_and_dos_payloads_rejected(self) -> None:
        unsafe_payloads = [
            "__import__('os').system('id')",
            "eval('2+2')",
            "exec('import os')",
            "open('/etc/passwd').read()",
            "(1).__class__.__base__.__subclasses__()",
            "[x for x in range(10)]",
            "lambda x: x + 1",
            "10 ** 100000",
            "pow(2, 100000)",
            "().__doc__",
        ]
        for payload in unsafe_payloads:
            self.assertIsNone(hud_engine.evaluate_expression(payload), f"Unsafe payload accepted: {payload}")
            res_cli = subprocess.run(
                [str(LIBEXEC_DIR / "kushagra-hud-cli"), "--mode", "math", "--query", payload, "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_cli.returncode, 0, res_cli.stderr)
            parsed = json.loads(res_cli.stdout)
            self.assertFalse(parsed.get("ok"), f"CLI accepted unsafe payload: {payload}")

    def test_fuzzy_actions_and_zero_idle_rag_isolation(self) -> None:
        s_pair = hud_engine.search("Pair Android Phone", top_k=5)
        titles_pair = [r["title"] for r in s_pair["results"]]
        self.assertIn("Pair Android Phone", titles_pair)

        s_theme = hud_engine.search("Switch Light", top_k=5)
        self.assertIn("Switch Light/Deep Mode", [r["title"] for r in s_theme["results"]])

        cleaned_fp = hud_engine._clean_exec_line(
            "/usr/bin/flatpak run --branch=stable --arch=x86_64 --command=bazaar-daemon --file-forwarding io.github.kolunmi.Bazaar @@u %u @@"
        )
        self.assertEqual(
            cleaned_fp,
            "/usr/bin/flatpak run --branch=stable --arch=x86_64 --command=bazaar-daemon io.github.kolunmi.Bazaar",
        )

        # Spy listener on ephemeral port verifying search() NEVER connects unless mode=="rag"
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.bind(("127.0.0.1", 0))
            srv.listen(4)
            srv.settimeout(0.2)
            port = srv.getsockname()[1]
            orig_url = hud_engine.RAGD_QUERY_URL
            try:
                hud_engine.RAGD_QUERY_URL = f"http://127.0.0.1:{port}/v1/query"
                hud_engine.search("calculator", top_k=5)
                hud_engine.search("", top_k=5)
                hud_engine.search("Pair Android", top_k=5)
                with self.assertRaises(socket.timeout):
                    conn, _ = srv.accept()
                    conn.close()

                # Explicit query_rag MUST attempt connection to k-ai-ragd socket
                rag_out = hud_engine.query_rag("gst invoice", top_k=3)
                conn, _ = srv.accept()
                req_data = conn.recv(4096)
                conn.sendall(
                    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 43\r\n\r\n"
                    b'{"results":[{"path":"/tmp/inv.pdf","score":0.9}]}'
                )
                conn.close()
                self.assertIn(b"/v1/query", req_data)
                self.assertIsInstance(rag_out, dict)
            finally:
                hud_engine.RAGD_QUERY_URL = orig_url


class TestVramGovernorAndOsdMicroCraft(unittest.TestCase):
    """Verify automatic Tier 1 <-> Tier 2 VRAM governor and 14px/8px OSD SVGs."""

    def test_vram_governor_step_down_and_restore(self) -> None:
        glass_bin = str(BIN_DIR / "kushagra-glass-toggle")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            reconf_log = tmp / "reconfigure.log"
            base_env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": td,
                "XDG_CONFIG_HOME": str(tmp / "cfg"),
                "XDG_STATE_HOME": str(tmp / "st"),
                "KUSHAGRA_GLASS_BACKEND_FILE": str(tmp / "backend"),
                "KUSHAGRA_SYSTEM_KWINRULESRC": str(REPO_ROOT / "files/system/etc/xdg/kwinrulesrc"),
                "KUSHAGRA_SYSTEM_KDEGLOBALS": str(REPO_ROOT / "files/system/etc/xdg/kdeglobals"),
                "KUSHAGRA_MEMINFO_FILE": "/proc/meminfo",
                "KUSHAGRA_VRAM_MIB": "8192",
                "KUSHAGRA_SW_RENDER": "false",
                "KUSHAGRA_ON_BATTERY": "false",
                "KUSHAGRA_POWER_PROFILE": "balanced",
                "KUSHAGRA_AI_ACTIVE": "false",
                "KUSHAGRA_RECONFIGURE_LOG": str(reconf_log),
            }

            r_init = subprocess.run([glass_bin, "on", "--tier", "tier1", "--json"], env=base_env, capture_output=True, text=True, check=False)
            self.assertEqual(r_init.returncode, 0, r_init.stderr)
            d_init = json.loads(r_init.stdout)
            self.assertEqual(d_init["tier"], "tier1")
            self.assertEqual(d_init["tier_mode"], "tier1")
            self.assertEqual(d_init["precision"], "FP16")

            env_ai = dict(base_env, KUSHAGRA_AI_ACTIVE="true")
            r_ai = subprocess.run([glass_bin, "sync-vram", "--json"], env=env_ai, capture_output=True, text=True, check=False)
            self.assertEqual(r_ai.returncode, 0, r_ai.stderr)
            d_ai = json.loads(r_ai.stdout)
            self.assertEqual(d_ai["tier"], "tier2")
            self.assertEqual(d_ai["tier_mode"], "tier1")
            self.assertEqual(d_ai["precision"], "RGBA8")
            self.assertIn("PhysicallyBasedRefraction=false", (tmp / "cfg/kwinrc").read_text(encoding="utf-8"))

            r_rest = subprocess.run([glass_bin, "sync-vram", "--json"], env=base_env, capture_output=True, text=True, check=False)
            self.assertEqual(r_rest.returncode, 0, r_rest.stderr)
            d_rest = json.loads(r_rest.stdout)
            self.assertEqual(d_rest["tier"], "tier1")
            self.assertEqual(d_rest["precision"], "FP16")
            self.assertIn("PhysicallyBasedRefraction=true", (tmp / "cfg/kwinrc").read_text(encoding="utf-8"))

            env_ps = dict(base_env, KUSHAGRA_POWER_PROFILE="power-saver")
            r_ps = subprocess.run([glass_bin, "sync-vram", "--json"], env=env_ps, capture_output=True, text=True, check=False)
            self.assertEqual(r_ps.returncode, 0, r_ps.stderr)
            d_ps = json.loads(r_ps.stdout)
            self.assertEqual(d_ps["tier"], "tier2")
            self.assertEqual(d_ps["tier_reason"], "power_saver_stepdown")

            log_lines = reconf_log.read_text(encoding="utf-8").splitlines()
            self.assertTrue(any("tier1->tier2:k_ai_engine_vram_stepdown" in x for x in log_lines), log_lines)
            self.assertTrue(any("tier2->tier1:user_tier1" in x for x in log_lines), log_lines)

    def test_osd_notification_svgs_geometry(self) -> None:
        for rel, req_ids in (
            ("dialogs/background.svgz", ("center", "topleft", "hint-top-margin", "mask-topleft")),
            ("widgets/background.svgz", ("center", "topleft", "hint-top-margin", "mask-topleft")),
            ("widgets/bar_meter_horizontal.svgz", ("hint-bar-size", "bar-inactive-center", "bar-active-center")),
        ):
            xml_txt = gzip.open(THEME_DIR / rel, "rt", encoding="utf-8").read()
            ET.fromstring(xml_txt)
            for rid in req_ids:
                self.assertIn(f'id="{rid}"', xml_txt, f"Missing {rid} in {rel}")


class TestOffscreenPyQt6Surfaces(unittest.TestCase):
    """Run PyQt6 offscreen E2E across Light/Deep & en_IN/hi_IN with 0 QML warnings/binding loops."""

    def test_control_center_continuity_and_plasmoids_offscreen(self) -> None:
        import shutil

        probe_script = r'''
import os, sys, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_CONTROLS_STYLE"] = "org.kde.desktop"
sys.path.insert(0, sys.argv[1])
import main as cc
from PyQt6.QtCore import QUrl, QTimer, qInstallMessageHandler
from PyQt6.QtGui import QGuiApplication, QFont
from PyQt6.QtQml import QQmlApplicationEngine, QQmlEngine, QQmlComponent

captured = []
qInstallMessageHandler(lambda m, c, s: captured.append(s))

app = QGuiApplication(["kushagra-control-center"])
app.setFont(QFont("Inter", 10))

# 1. Compile-check both upgraded plasmoids
c_eng = QQmlEngine()
for p in ("/usr/lib64/qt6/qml", "/usr/lib/qt6/qml"):
    if os.path.isdir(p):
        c_eng.addImportPath(p)
for qp in (sys.argv[2], sys.argv[3]):
    comp = QQmlComponent(c_eng, QUrl.fromLocalFile(qp))
    assert not comp.isError(), f"Plasmoid QML errors in {qp}: {[e.toString() for e in comp.errors()]}"

# 2. Render Control Center Page 4 (Android Continuity) in Light/en_IN & Deep/hi_IN
for is_hindi in (False, True):
    eng = QQmlApplicationEngine()
    for p in ("/usr/lib64/qt6/qml", sys.argv[4], sys.argv[5]):
        if os.path.isdir(p):
            eng.addImportPath(p)
    backend = cc.KushagraControlBackend(parent=app, initial_page=4)
    backend.setHindi(is_hindi)
    eng.rootContext().setContextProperty("controlBackend", backend)
    eng.rootContext().setContextProperty("kushagraLogoUrl", "")
    eng.load(QUrl.fromLocalFile(os.path.join(sys.argv[1], "Main.qml")))
    assert eng.rootObjects(), f"Failed to instantiate Main.qml (hi={is_hindi}): {captured}"
    win = eng.rootObjects()[0]
    QTimer.singleShot(250, app.quit)
    app.exec()
    assert win.property("currentPage") == 4
    assert win.property("width") >= 860
    assert win.property("height") >= 580
    del eng

bad_msgs = [
    m for m in captured
    if any(k in m for k in ("Main.qml", "main.qml", "TypeError", "ReferenceError", "Binding loop", "Cannot assign"))
]
assert not bad_msgs, f"QML runtime warnings detected: {bad_msgs}"
print("OFFSCREEN_PYQT6_PASS")
'''
        with tempfile.TemporaryDirectory() as td:
            def _resolve_qml(qp: Path, label: str) -> Path:
                tt = qp.parent / "ThemeTokens.js"
                if tt.is_file() and not tt.is_symlink():
                    stub = tt.read_text(encoding="utf-8", errors="ignore").strip()
                    if "\n" not in stub and stub.startswith("../"):
                        target = (tt.parent / stub).resolve()
                        if target.is_file():
                            staged_ui = Path(td) / label / "ui"
                            shutil.copytree(qp.parent, staged_ui)
                            staged_tt = staged_ui / "ThemeTokens.js"
                            staged_tt.unlink()
                            os.symlink(str(target), str(staged_tt))
                            return staged_ui / qp.name
                return qp

            tophud_probe = _resolve_qml(TOPHUD_QML, "tophud")
            launchpad_probe = _resolve_qml(LAUNCHPAD_QML, "launchpad")
            probe_env = dict(os.environ)
            probe_env["HOME"] = td
            probe_env["XDG_CONFIG_HOME"] = str(Path(td) / ".config")
            probe_env["XDG_DATA_HOME"] = str(Path(td) / ".local/share")
            probe_env["XDG_CACHE_HOME"] = str(Path(td) / ".cache")
            probe_env["XDG_STATE_HOME"] = str(Path(td) / ".local/state")
            probe_env.setdefault("XDG_RUNTIME_DIR", td)
            res = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    probe_script,
                    str(CONTROL_CENTER_DIR),
                    str(tophud_probe),
                    str(launchpad_probe),
                    str(REPO_ROOT / "files/system/usr/share/kushagra-os/ui"),
                    str(REPO_ROOT / "files/system/usr/share/kushagra-os"),
                ],
                env=probe_env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + "\n" + res.stderr)
            self.assertIn("OFFSCREEN_PYQT6_PASS", res.stdout)

    def test_launchpad_schedule_hud_query_qt6_v4(self) -> None:
        """Execute real LAUNCHPAD_QML scheduleHudQuery/isRagQuery/cleanRagQuery in Qt6 QML V4."""
        q_text = LAUNCHPAD_QML.read_text(encoding="utf-8")

        def _extract_fn(name: str) -> str:
            m = re.search(rf"^    function {re.escape(name)}\(.*?\n    \}}(?=\n|$)", q_text, re.MULTILINE | re.DOTALL)
            assert m is not None, f"Could not extract QML function {name}"
            return m.group(0)

        extracted = "\n".join(
            _extract_fn(n)
            for n in (
                "shellQuote",
                "runDetached",
                "isRagQuery",
                "cleanRagQuery",
                "cleanAiPrompt",
                "submitKaiPrompt",
                "activateHudItem",
                "scheduleHudQuery",
                "executeHudQuery",
            )
        )
        qml_harness = (
            "import QtQuick\n\n"
            "Item {\n"
            "    id: root\n"
            '    property string searchQuery: ""\n'
            "    property bool ragFilterEnabled: false\n"
            "    property var hudResults: []\n"
            "    property var hudMath: null\n"
            '    property string hudHint: ""\n'
            "    property int selectedHudIdx: 0\n"
            "    property int cmdSeq: 0\n"
            "    property int hudSeq: 0\n"
            "    property int ragRestartCount: 0\n"
            "    property var lastCommands: []\n"
            "    property var detachedCommands: []\n"
            '    property string lastAiPrompt: ""\n'
            "    QtObject { id: launchpadPopup; property bool visible: true }\n"
            "    QtObject { id: ragDebounceTimer; function stop() {} function restart() { root.ragRestartCount += 1; } }\n"
            "    QtObject { id: hudSource; function connectSource(cmd) { var a = root.lastCommands.slice(); a.push(cmd); root.lastCommands = a; } }\n"
            "    QtObject { id: execSource; function connectSource(cmd) { var a = root.detachedCommands.slice(); a.push(cmd); root.detachedCommands = a; } }\n"
            + extracted
            + "\n}\n"
        )

        probe_script = r'''
import os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QByteArray, QUrl, qInstallMessageHandler
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlEngine, QQmlComponent

msgs = []
qInstallMessageHandler(lambda m, c, s: msgs.append(s))
app = QGuiApplication(["lpad-v4-test"])
eng = QQmlEngine()
comp = QQmlComponent(eng)
comp.setData(QByteArray(sys.argv[1].encode("utf-8")), QUrl("LaunchpadHudHarness.qml"))
assert not comp.isError(), f"QML compile errors: {[e.toString() for e in comp.errors()]}"
obj = comp.create()
assert obj is not None, f"Failed to instantiate harness: {msgs}"

# 1. App search
obj.setProperty("searchQuery", "firefox")
obj.scheduleHudQuery()
# 2. GST Math
obj.setProperty("searchQuery", "11800 - 18% gst")
obj.scheduleHudQuery()
# 3. '?' RAG query with leading whitespace (previously threw trimStart TypeError)
obj.setProperty("searchQuery", " ? tax")
obj.scheduleHudQuery()
assert obj.isRagQuery(" ? tax") is True
assert obj.cleanRagQuery(" ? tax") == "tax"
assert obj.property("ragRestartCount") >= 1
# 4. '@ai' handoff (both empty and non-empty prompts)
obj.setProperty("searchQuery", "@ai summarize")
obj.scheduleHudQuery()
assert obj.cleanAiPrompt("  @ai summarize") == "summarize"
obj.activateHudItem({"kind": "ai", "prompt": ""})
obj.activateHudItem({"kind": "file", "path": "/tmp/invoice.pdf"})
obj.activateHudItem({"kind": "action", "action": "toggle-theme"})
raw_cmds = obj.property("lastCommands")
cmds = raw_cmds.toVariant() if hasattr(raw_cmds, "toVariant") else list(raw_cmds)
raw_det = obj.property("detachedCommands")
det = raw_det.toVariant() if hasattr(raw_det, "toVariant") else list(raw_det)
assert any("--mode search --top-k 12 --query 'firefox'" in c for c in cmds), cmds
assert any("--mode search --top-k 12 --query '11800 - 18% gst'" in c for c in cmds), cmds
assert any("/usr/bin/k-ai-drawer" in c for c in det), det
assert any("/usr/bin/xdg-open '/tmp/invoice.pdf'" in c for c in det), det
assert any("/usr/libexec/kushagra-hud-cli --action 'toggle-theme'" in c for c in det), det
bad = [m for m in msgs if any(k in m for k in ("TypeError", "ReferenceError", "SyntaxError", "trimStart"))]
assert not bad, f"QML runtime JS errors detected: {bad}"
print("LAUNCHPAD_V4_PASS")
'''
        res = subprocess.run([sys.executable, "-c", probe_script, qml_harness], capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stdout + "\n" + res.stderr)
        self.assertIn("LAUNCHPAD_V4_PASS", res.stdout)

    def test_launchpad_responsive_zero_overflow(self) -> None:
        """Instantiate real LAUNCHPAD_QML across 1920x1080 & 1280x800 and assert 0 layout overflows."""
        probe = r'''
import os, sys, tempfile, shutil
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_CONTROLS_STYLE"] = "org.kde.desktop"
from PyQt6.QtCore import QUrl, QTimer, QSize
from PyQt6.QtGui import QGuiApplication, QFont, QPalette, QColor
from PyQt6.QtQuick import QQuickWindow, QQuickItem
from PyQt6.QtQml import QQmlApplicationEngine

qml_dir = Path(sys.argv[1])
with tempfile.TemporaryDirectory() as td:
    td_p = Path(td)
    ui_dir = td_p / "ui"
    ui_dir.mkdir()
    shutil.copy2(qml_dir / "ThemeTokens.js", ui_dir / "ThemeTokens.js")
    imp = td_p / "mocks"
    mdir = imp / "KushagraMock/Plasma"
    mdir.mkdir(parents=True)
    for fname, content in {
        "qmldir": "module KushagraMock.Plasma\nPlasmoidItem 2.0 PlasmoidItem.qml\nPlasmoid 2.0 Plasmoid.qml\nTypes 2.0 Types.qml\nDialog 2.0 Dialog.qml\nRootModel 2.0 RootModel.qml\nDataSource 2.0 DataSource.qml\n",
        "PlasmoidItem.qml": "import QtQuick\nItem { property var preferredRepresentation: null; property var fullRepresentation: null; property real clickBounce: 0 }\n",
        "Plasmoid.qml": "pragma Singleton\nimport QtQuick\nQtObject { property int backgroundHints: 0; signal activated() }\n",
        "Types.qml": "pragma Singleton\nimport QtQuick\nQtObject { property int NoBackground: 0; property int BottomEdge: 4; property int Tooltip: 1 }\n",
        "Dialog.qml": "import QtQuick\nQtObject { property int type: 0; property bool outputOnly: false; property int location: 0; property var visualParent: null; property int backgroundHints: 0; property bool visible: false; property var mainItem: null }\n",
        "RootModel.qml": "import QtQuick\nQtObject { property bool autoPopulate: true; property bool flat: false; property bool sorted: true; property bool showSeparators: false; property bool showAllApps: true; property bool showAllAppsCategorized: false; property bool showTopLevelItems: true; property bool showRecentApps: false; property bool showRecentDocs: false; property bool showPowerSession: false; property var appletInterface: null; property int count: 1; signal modelReset(); signal rowsInserted(); signal rowsRemoved(); function modelForRow(r) { return { count: 8, index: function(i,c){return i;}, data: function(i,role){return role===Qt.DisplayRole?(\"App \"+i):\"applications-system\";}, trigger: function(){} }; } function index(i,c){return i;} function data(i,r){return \"All Applications\";} }\n",
        "DataSource.qml": "import QtQuick\nQtObject { property string engine: \"\"; property var connectedSources: []; signal newData(string s, var d); function connectSource(s){} function disconnectSource(s){} }\n",
    }.items():
        (mdir / fname).write_text(content, encoding="utf-8")

    out_lines = []
    for ln in (qml_dir / "main.qml").read_text(encoding="utf-8").splitlines():
        if ln.startswith("import org.kde.plasma.plasmoid"):
            ln = "import KushagraMock.Plasma as KP"
        elif ln.startswith(("import org.kde.plasma.core", "import org.kde.layershell", "import org.kde.plasma.private.kicker", "import org.kde.plasma.plasma5support")):
            ln = "// stripped"
        elif "LayerShell.Window." in ln:
            continue
        elif "PlasmoidItem {" in ln:
            ln = ln.replace("PlasmoidItem {", "KP.PlasmoidItem {")
        elif "Plasmoid.backgroundHints:" in ln or "Plasmoid.onActivated:" in ln:
            ln = "// stripped"
        elif "PlasmaCore.Dialog." in ln:
            ln = ln.replace("PlasmaCore.Dialog.", "KP.Types.")
        elif "PlasmaCore.Types." in ln:
            ln = ln.replace("PlasmaCore.Types.", "KP.Types.")
        elif "PlasmaCore.Dialog" in ln:
            ln = ln.replace("PlasmaCore.Dialog", "KP.Dialog")
        elif "P5Support.DataSource" in ln:
            ln = ln.replace("P5Support.DataSource", "KP.DataSource")
        elif "Kicker.RootModel" in ln:
            ln = ln.replace("Kicker.RootModel", "KP.RootModel")
        out_lines.append(ln)
    (ui_dir / "main.qml").write_text("\n".join(out_lines) + "\n", encoding="utf-8")

    app = QGuiApplication(["lpad-layout-check"])
    app.setFont(QFont("Inter", 10))
    eng = QQmlApplicationEngine()
    eng.addImportPath(str(imp))
    for p in ("/usr/lib64/qt6/qml", "/usr/lib/qt6/qml"):
        if os.path.isdir(p):
            eng.addImportPath(p)
    eng.load(QUrl.fromLocalFile(str(ui_dir / "main.qml")))
    assert eng.rootObjects()
    root = eng.rootObjects()[0]
    win = root.findChildren(QQuickWindow)[0]
    root.setProperty("hudResults", [{"id": "a1", "kind": "action", "title": "Switch Light/Deep Mode", "subtitle": "Test", "icon": "weather-clear-night"}])
    win.setProperty("visible", True)
    win.setProperty("openAnim", True)

    def check_res(w, h, mode):
        root.setProperty("hudMode", mode)
        win.resize(QSize(w, h))
        win.contentItem().setWidth(w)
        win.contentItem().setHeight(h)
        for ch in win.contentItem().childItems():
            ch.setWidth(w)
            ch.setHeight(h)
        QTimer.singleShot(120, app.quit)
        app.exec()
        def walk(it):
            res = [it] if isinstance(it, QQuickItem) else []
            for c in it.childItems():
                res.extend(walk(c))
            return res
        main_col = [it for it in walk(win.contentItem()) if "ColumnLayout" in it.metaObject().className() and it.width() > 400][0]
        assert main_col.implicitWidth() <= main_col.width(), f"Header implicitWidth overflow at {w}x{h} ({mode}): {main_col.implicitWidth()} > {main_col.width()}"
        for ch in main_col.childItems():
            if isinstance(ch, QQuickItem) and ch.isVisible() and ch.width() > 0:
                assert round(ch.x() + ch.width(), 1) <= round(main_col.width(), 1) + 0.5, f"Child overflow at {w}x{h} ({mode})"

    for dark in (False, True):
        if dark:
            dp = QPalette()
            dp.setColor(QPalette.ColorRole.Window, QColor("#0D111A"))
            app.setPalette(dp)
        for mode in ("hud", "apps"):
            check_res(1920, 1080, mode)
            check_res(1280, 800, mode)
print("LAUNCHPAD_LAYOUT_PASS")
'''
        res = subprocess.run([sys.executable, "-c", probe, str(LAUNCHPAD_QML.parent)], capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stdout + "\n" + res.stderr)
        self.assertIn("LAUNCHPAD_LAYOUT_PASS", res.stdout)

    def test_no_raw_hex_literals_in_upgraded_qml(self) -> None:
        raw_hex = re.compile(r"['\"]#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})['\"]")
        for qp in (TOPHUD_QML, LAUNCHPAD_QML):
            txt = qp.read_text(encoding="utf-8")
            hits = raw_hex.findall(txt)
            self.assertEqual(hits, [], f"Raw hex colors found in {qp}: {hits}")
        cc_txt = (CONTROL_CENTER_DIR / "Main.qml").read_text(encoding="utf-8")
        p4_start = cc_txt.index("// PAGE 4:")
        p5_start = cc_txt.index("// PAGE 5:")
        p4_hits = raw_hex.findall(cc_txt[p4_start:p5_start])
        self.assertEqual(p4_hits, [], f"Raw hex colors found in Control Center Continuity Page 4: {p4_hits}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
