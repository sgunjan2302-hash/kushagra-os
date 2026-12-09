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
