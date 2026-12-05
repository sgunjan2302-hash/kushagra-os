#!/usr/bin/env python3
"""Standalone deterministic QEMU/OVMF E2E verification harness for Kushagra OS v0.7.0 (India DPI & Continuity).

Supports `--accel kvm|tcg|whpx`, `--iso`, optional `--disk` + `--vars` (OOBE-completed qcow2),
`--work-dir`, `--artifacts-dir`, `--network` (passt) / `--offline` (-nic none), `--smp`, and `--ram-mb`.

When `--disk` is supplied, creates a non-destructive CoW overlay over `--disk` and runs Wave 1
verification directly on the booted desktop/kmscon tty3.
When `--disk` is omitted, runs full offline LiveCD boot + K-Installer native `bootc` install
from `--iso`, Boot 1 OOBE (`Kushagra@2026!` + kmscon/fbcon checks), and Boot 2 Wave 1 verification.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import shlex
import shutil
import sys
import textwrap

TESTS_DIR = pathlib.Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import e2e_v060_f45 as harness  # noqa: E402

REPO_ROOT = harness.REPO_ROOT
OOBE_USER = harness.OOBE_USER
OOBE_PASS = harness.OOBE_PASS


def resolve_default_v070_iso() -> pathlib.Path:
    cands = [
        REPO_ROOT / "build" / "v0.7.0" / "KushagraOS-45.iso",
        REPO_ROOT / "build" / "KushagraOS-45.iso",
        REPO_ROOT / "KushagraOS-45.iso",
        REPO_ROOT / "build" / "v0.6.0" / "KushagraOS-45.iso",
    ]
    return next((p for p in cands if p.is_file()), cands[0])


def resolve_vars_for_disk(disk_path: pathlib.Path, explicit_vars: str) -> pathlib.Path:
    if explicit_vars:
        vp = pathlib.Path(explicit_vars).resolve()
        if not vp.is_file():
            raise FileNotFoundError(f"OVMF vars file not found: {vp}")
        return vp

    for name in ("ovmf_vars_main.fd", "ovmf_vars_postinstall.fd", "ovmf_vars.fd"):
        cand = disk_path.parent / name
        if cand.is_file():
            return cand

    _, _, _, default_vars = harness.resolve_qemu_paths()
    if not default_vars.is_file():
        raise FileNotFoundError(f"Default OVMF vars file not found: {default_vars}")
    return default_vars


def build_guest_verification_script() -> str:
    """Build the single deterministic guest verification script run over kmscon tty3 -> /dev/ttyS0."""
    pw_q = shlex.quote(OOBE_PASS)
    return textwrap.dedent(f"""\
        exec >/dev/ttyS0 2>&1
        S() {{ printf '%s\\n' {pw_q} | sudo -S -p '' "$@"; }}
        su_run() {{ XDG_RUNTIME_DIR="/run/user/$(id -u)" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus" "$@"; }}

        echo ==V070_INDIA_DPI_E2E_START==

        # ----------------------------------------------------------------------
        # 1. India DPI (PKCS#11, Flatpak #6740 + RHBZ 1745920, sidecar, doctor)
        # ----------------------------------------------------------------------
        echo "# W1_DPI_START"
        echo "PCSCD_SOCK_EN=$(systemctl is-enabled pcscd.socket 2>/dev/null || true)"
        echo "PCSCD_SOCK_ACT=$(systemctl is-active pcscd.socket 2>/dev/null || true)"
        echo "P11_USER_SOCK_EN=$(su_run systemctl --user is-enabled p11-kit-server.socket 2>/dev/null || true)"
        echo "P11_USER_SOCK_ACT=$(su_run systemctl --user is-active p11-kit-server.socket 2>/dev/null || true)"
        OPENSC_SO="$(find /usr/lib64 /usr/lib -maxdepth 3 -name 'opensc-pkcs11.so' 2>/dev/null | head -n1 || true)"
        P11KIT_CLIENT_SO="$(find /usr/lib64 /usr/lib -maxdepth 3 -name 'p11-kit-client.so' 2>/dev/null | head -n1 || true)"
        echo "OPENSC_SO=${{OPENSC_SO}}"
        echo "P11KIT_CLIENT_SO=${{P11KIT_CLIENT_SO}}"

        FLATPAK_SETUP="/usr/share/kushagra-os/dpi/p11-kit-flatpak-setup.sh"
        echo "FLATPAK_SETUP_EXISTS=$([ -f "$FLATPAK_SETUP" ] && echo 1 || echo 0)"
        if [ -f "$FLATPAK_SETUP" ]; then
            echo "# FLATPAK_SETUP_SNIPPET_START"
            cat "$FLATPAK_SETUP"
            echo ""
            echo "# FLATPAK_SETUP_SNIPPET_END"
        fi

        SIDECAR_CF=""
        for c in /usr/share/kushagra-os/dpi/Containerfile.dpi-sidecar /usr/share/kushagra-os/Containerfile.dpi-sidecar; do
            [ -f "$c" ] && SIDECAR_CF="$c" && break
        done
        if [ -z "$SIDECAR_CF" ]; then
            SIDECAR_CF="$(find /usr/share/kushagra-os -name 'Containerfile.dpi-sidecar' 2>/dev/null | head -n1 || true)"
        fi
        echo "SIDECAR_CF=${{SIDECAR_CF}}"

        printf '%s\\n' {pw_q} | sudo -S -v >/dev/null 2>&1 || true
        if [ -x /usr/bin/kushagra-india-dpi ]; then
            su_run kushagra-india-dpi setup --dry-run </dev/null 2>&1 >/dev/null
            DRY_DPI_RC=$?
            su_run kushagra-india-dpi setup </dev/null 2>&1
            INDIA_DPI_RC=$?
            echo "INDIA_DPI_DRY_RC=${{DRY_DPI_RC}}"
            echo "INDIA_DPI_RC=${{INDIA_DPI_RC}}"
        else
            echo "INDIA_DPI_DRY_RC=127"
            echo "INDIA_DPI_RC=127"
        fi

        echo "# DPI_DOCTOR_JSON_START"
        if [ -x /usr/bin/kushagra-dpi-doctor ]; then
            su_run kushagra-dpi-doctor --json </dev/null 2>&1
            DPI_DOCTOR_RC=$?
        else
            echo "{{}}"
            DPI_DOCTOR_RC=127
        fi
        echo ""
        echo "# DPI_DOCTOR_JSON_END"
        echo "DPI_DOCTOR_RC=${{DPI_DOCTOR_RC}}"
        echo "# W1_DPI_END"

        # ----------------------------------------------------------------------
        # 2. OTP Watch (Unit + Self-Test + Strict Zero Disk/Journal Leaks)
        # ----------------------------------------------------------------------
        echo "# W1_OTP_START"
        echo "OTP_UNIT_FILE=$(su_run systemctl --user list-unit-files kushagra-otp-watch.service --no-legend 2>/dev/null || true)"
        echo "OTP_UNIT_ENABLED=$(su_run systemctl --user is-enabled kushagra-otp-watch.service 2>/dev/null || true)"
        OTP_BIN=""
        for b in /usr/libexec/kushagra-otp-watch /usr/bin/kushagra-otp-watch; do
            [ -x "$b" ] && OTP_BIN="$b" && break
        done
        echo "OTP_BIN=${{OTP_BIN}}"

        OTP_CODE="482""910"
        OTP_PHRASE="Your SB""I O""TP"
        OTP_SMS="${{OTP_PHRASE}} is ${{OTP_CODE}} for INR 500"
        OTP_JSON=""
        OTP_RC=127
        if [ -n "$OTP_BIN" ]; then
            OTP_JSON="$(su_run "$OTP_BIN" --self-test "$OTP_SMS" --json </dev/null 2>/dev/null)" && OTP_RC=0 || OTP_RC=$?
        fi
        echo "# OTP_JSON_START"
        if [ -n "$OTP_JSON" ]; then
            printf '%s\\n' "$OTP_JSON"
        else
            echo "{{}}"
        fi
        echo "# OTP_JSON_END"
        echo "OTP_RC=${{OTP_RC}}"

        OTP_LEAK_PY="$(cat <<'PY_LEAK'
        import os, pathlib
        p1 = ("482" + "910").encode()
        p2 = ("Your SB" + "I O" + "TP").encode()
        uh = pathlib.Path("/home/{OOBE_USER}")
        roots = [uh / ".local", uh / ".cache", uh / ".config", pathlib.Path("/tmp"), pathlib.Path("/var/log")]
        hits = []
        for r in roots:
            if not r.exists():
                continue
            for dp, _, fns in os.walk(r):
                for fn in fns:
                    fp = pathlib.Path(dp) / fn
                    if str(fp) in ("/tmp/v6.b64", "/tmp/v6.sh"):
                        continue
                    try:
                        st = fp.stat()
                        if not os.path.isfile(fp) or st.st_blocks == 0 or st.st_size > 67108864:
                            continue
                        with open(fp, "rb") as fh:
                            prev = b""
                            while True:
                                ch = fh.read(1048576)
                                if not ch:
                                    break
                                buf = prev + ch
                                if p1 in buf or p2 in buf:
                                    hits.append(str(fp))
                                    break
                                prev = ch[-32:]
                    except OSError:
                        pass
        print(",".join(hits) if hits else "NONE")
        PY_LEAK
        )"
        OTP_DISK_LEAKS="$(S python3 -c "$OTP_LEAK_PY")"
        echo "OTP_DISK_LEAKS=${{OTP_DISK_LEAKS}}"

        OTP_JNL="$(su_run journalctl --user -u kushagra-otp-watch --no-pager -n 200 2>&1 || true)"
        OTP_JNL_LEAK=0
        if printf '%s\\n' "$OTP_JNL" | grep -qF "${{OTP_CODE}}" || printf '%s\\n' "$OTP_JNL" | grep -qF "${{OTP_PHRASE}}"; then
            OTP_JNL_LEAK=1
        fi
        echo "OTP_JOURNAL_LEAK=${{OTP_JNL_LEAK}}"
        echo "# W1_OTP_END"

        # ----------------------------------------------------------------------
        # 3. Phone Mirror & KDE Connect Continuity Defaults
        # ----------------------------------------------------------------------
        echo "# W1_PHONE_START"
        echo "# PHONE_MIRROR_JSON_START"
        if [ -x /usr/bin/kushagra-phone-mirror ]; then
            su_run kushagra-phone-mirror --check --json </dev/null 2>&1
            PHONE_MIRROR_RC=$?
        else
            echo "{{}}"
            PHONE_MIRROR_RC=127
        fi
        echo ""
        echo "# PHONE_MIRROR_JSON_END"
        echo "PHONE_MIRROR_RC=${{PHONE_MIRROR_RC}}"

        KDECONNECT_CONF="/etc/xdg/kdeconnect/kushagra-continuity-defaults.conf"
        echo "KDECONNECT_CONF_EXISTS=$([ -f "$KDECONNECT_CONF" ] && echo 1 || echo 0)"
        echo "# KDECONNECT_CONF_START"
        cat "$KDECONNECT_CONF" 2>&1 || true
        echo ""
        echo "# KDECONNECT_CONF_END"
        echo "# W1_PHONE_END"

        # ----------------------------------------------------------------------
        # 4. TallyPrime Bottles Setup (--dry-run --json + YAML profile)
        # ----------------------------------------------------------------------
        echo "# W1_TALLY_START"
        echo "# TALLY_JSON_START"
        if [ -x /usr/bin/kushagra-tally-setup ]; then
            su_run kushagra-tally-setup --dry-run --json </dev/null 2>&1
            TALLY_RC=$?
        else
            echo "{{}}"
            TALLY_RC=127
        fi
        echo ""
        echo "# TALLY_JSON_END"
        echo "TALLY_RC=${{TALLY_RC}}"

        TALLY_YAML="$(find /usr/share/kushagra-os -name 'tally-bottles-profile.yaml' 2>/dev/null | head -n1 || true)"
        echo "TALLY_YAML=${{TALLY_YAML}}"
        echo "# TALLY_YAML_START"
        if [ -n "$TALLY_YAML" ] && [ -f "$TALLY_YAML" ]; then
            cat "$TALLY_YAML"
        fi
        echo ""
        echo "# TALLY_YAML_END"
        echo "# W1_TALLY_END"

        # ----------------------------------------------------------------------
        # 5. S0ix Audit & Battery Limit Persistence
        # ----------------------------------------------------------------------
        echo "# W1_S0IX_START"
        echo "# S0IX_JSON_START"
        if [ -x /usr/bin/kushagra-s0ix-audit ]; then
            kushagra-s0ix-audit --json </dev/null 2>&1
            S0IX_RC=$?
        else
            echo "{{}}"
            S0IX_RC=127
        fi
        echo ""
        echo "# S0IX_JSON_END"
        echo "S0IX_RC=${{S0IX_RC}}"

        echo "BAT_LIMIT_ENABLED=$(systemctl is-enabled kushagra-battery-limit.service 2>/dev/null || true)"
        echo "BAT_LIMIT_FAILED=$(systemctl is-failed kushagra-battery-limit.service 2>/dev/null || true)"
        echo "# BAT_LIMIT_STATUS_START"
        systemctl status kushagra-battery-limit.service --no-pager 2>&1 || true
        echo "# BAT_LIMIT_STATUS_END"
        echo "# BAT_LIMIT_CONF_START"
        cat /etc/kushagra-battery-limit.conf 2>&1 || true
        echo ""
        echo "# BAT_LIMIT_CONF_END"

        echo "# FORBIDDEN_S0IX_START"
        S grep -rInE '^[[:space:]]*[^#].*(mem_sleep_default=deep|blacklist[[:space:]]+e1000e)' /etc/ 2>/dev/null || true
        echo "# FORBIDDEN_S0IX_END"
        echo "# W1_S0IX_END"

        # ----------------------------------------------------------------------
        # 6. Accessibility (AT-SPI2) & Passkeys Preview (credentialsd)
        # ----------------------------------------------------------------------
        echo "# W1_A11Y_PASSKEYS_START"
        echo "# A11Y_JSON_START"
        if [ -x /usr/bin/kushagra-accessibility ]; then
            su_run kushagra-accessibility --status --json </dev/null 2>&1
            A11Y_RC=$?
        else
            echo "{{}}"
            A11Y_RC=127
        fi
        echo ""
        echo "# A11Y_JSON_END"
        echo "A11Y_RC=${{A11Y_RC}}"

        if [ -x /usr/bin/kushagra-accessibility ]; then
            su_run kushagra-accessibility --check --json </dev/null >/dev/null 2>&1
            echo "A11Y_CHECK_RC=$?"
        else
            echo "A11Y_CHECK_RC=127"
        fi

        echo "# PASSKEYS_JSON_START"
        if [ -x /usr/bin/kushagra-passkeys-preview ]; then
            su_run kushagra-passkeys-preview --status --json </dev/null 2>&1
            PASSKEYS_RC=$?
        else
            echo "{{}}"
            PASSKEYS_RC=127
        fi
        echo ""
        echo "# PASSKEYS_JSON_END"
        echo "PASSKEYS_RC=${{PASSKEYS_RC}}"

        echo "# PASSKEYS_DRY_JSON_START"
        if [ -x /usr/bin/kushagra-passkeys-preview ]; then
            su_run kushagra-passkeys-preview enable --dry-run --json </dev/null 2>&1
            PASSKEYS_DRY_RC=$?
        else
            echo "{{}}"
            PASSKEYS_DRY_RC=127
        fi
        echo ""
        echo "# PASSKEYS_DRY_JSON_END"
        echo "PASSKEYS_DRY_RC=${{PASSKEYS_DRY_RC}}"
        echo "# W1_A11Y_PASSKEYS_END"

        # ----------------------------------------------------------------------
        # 7. Full System Health, SELinux, Failed Units, Coredumps & Core Sanity
        # ----------------------------------------------------------------------
        echo "# CORE_SANITY_START"
        echo "# OS_RELEASE_START"
        cat /etc/os-release
        echo ""
        echo "# OS_RELEASE_END"
        echo "# BOOTC_STATUS_START"
        S bootc status --json 2>&1 || true
        echo ""
        echo "# BOOTC_STATUS_END"
        echo "SELINUX_ENFORCE=$(getenforce 2>&1 || true)"
        echo "# FAILED_UNITS_START"
        systemctl --failed --no-legend --no-pager 2>&1 || true
        echo "# FAILED_UNITS_END"
        echo "# COREDUMPS_START"
        S coredumpctl list --no-pager 2>&1 | tail -n 10 || true
        echo "# COREDUMPS_END"
        echo "# KMSCON_START"
        echo "KMSCON_TTY5_MASKED=$(systemctl is-enabled kmsconvt@tty5.service 2>/dev/null || true)"
        cat /etc/kmscon/kmscon.conf 2>&1 || true
        echo ""
        echo "# KMSCON_END"
        echo "OOBE_DONE_PLASMA=$([ -f /etc/plasma-setup-done ] && echo 1 || echo 0)"
        echo "OOBE_USER_UID=$(id -u {OOBE_USER} 2>/dev/null || true)"
        echo "KAI_DETECT_RC=$(k-ai-detect --json >/dev/null 2>&1; echo $?)"
        echo "KAI_VOICE_SOCK=$(su_run systemctl --user is-active k-ai-voice.socket 2>/dev/null || true)"
        echo "KAI_VOICE_SVC=$(su_run systemctl --user is-active k-ai-voice.service 2>/dev/null || true)"
        echo "KAI_ENGINE_SOCK=$(su_run systemctl --user is-active k-ai-engine.socket 2>/dev/null || true)"
        echo "KAI_ENGINE_SVC=$(su_run systemctl --user is-active k-ai-engine.service 2>/dev/null || true)"
        echo "KAI_RAGD_SOCK=$(su_run systemctl --user is-active k-ai-ragd.socket 2>/dev/null || true)"
        echo "KAI_RAGD_SVC=$(su_run systemctl --user is-active k-ai-ragd.service 2>/dev/null || true)"

        echo "# HEALTH_CHECK_START"
        S kushagra-health-check 2>&1
        HEALTH_CHECK_RC=$?
        echo ""
        echo "# HEALTH_CHECK_END"
        echo "HEALTH_CHECK_RC=${{HEALTH_CHECK_RC}}"
        echo "# CORE_SANITY_END"

        echo ==V070_INDIA_DPI_E2E_DONE==
    """)


def assert_guest_output(out: str, vt_banner: str) -> None:
    """Validate every Wave 1 and core F45 assertion from serial telemetry output."""
    assert "tty=/dev/pts/" in vt_banner and "vt=3" in vt_banner, (
        f"Expected kmscon pts + XDG_VTNR=3 on tty3, got: {vt_banner!r}"
    )

    body = harness.extract_block(out, "==V070_INDIA_DPI_E2E_START==", "==V070_INDIA_DPI_E2E_DONE==")

    # 1. India DPI
    dpi_blk = harness.extract_block(body, "# W1_DPI_START", "# W1_DPI_END")
    assert harness.extract_kv(dpi_blk, "PCSCD_SOCK_EN") == "enabled", f"pcscd.socket not enabled:\n{dpi_blk}"
    assert harness.extract_kv(dpi_blk, "PCSCD_SOCK_ACT") == "active", f"pcscd.socket not active:\n{dpi_blk}"
    assert harness.extract_kv(dpi_blk, "P11_USER_SOCK_EN") == "enabled", (
        f"user p11-kit-server.socket not enabled:\n{dpi_blk}"
    )
    assert harness.extract_kv(dpi_blk, "P11_USER_SOCK_ACT") == "active", (
        f"user p11-kit-server.socket not active:\n{dpi_blk}"
    )
    assert harness.extract_kv(dpi_blk, "OPENSC_SO"), f"opensc-pkcs11.so missing:\n{dpi_blk}"
    assert harness.extract_kv(dpi_blk, "P11KIT_CLIENT_SO"), f"p11-kit-client.so missing:\n{dpi_blk}"
    assert harness.extract_kv(dpi_blk, "FLATPAK_SETUP_EXISTS") == "1", (
        f"/usr/share/kushagra-os/dpi/p11-kit-flatpak-setup.sh missing:\n{dpi_blk}"
    )
    flatpak_setup_txt = harness.extract_block(dpi_blk, "# FLATPAK_SETUP_SNIPPET_START", "# FLATPAK_SETUP_SNIPPET_END")
    assert "6740" in flatpak_setup_txt and "1745920" in flatpak_setup_txt, (
        f"p11-kit-flatpak-setup.sh missing #6740 or RHBZ 1745920 wiring:\n{flatpak_setup_txt}"
    )
    assert harness.extract_kv(dpi_blk, "SIDECAR_CF"), f"Containerfile.dpi-sidecar missing:\n{dpi_blk}"
    assert harness.extract_kv(dpi_blk, "INDIA_DPI_DRY_RC") == "0", f"kushagra-india-dpi setup --dry-run failed:\n{dpi_blk}"
    assert harness.extract_kv(dpi_blk, "INDIA_DPI_RC") == "0", f"kushagra-india-dpi setup failed:\n{dpi_blk}"
    assert harness.extract_kv(dpi_blk, "DPI_DOCTOR_RC") == "0", f"kushagra-dpi-doctor --json failed:\n{dpi_blk}"

    dpi_doc_raw = harness.extract_block(dpi_blk, "# DPI_DOCTOR_JSON_START", "# DPI_DOCTOR_JSON_END")
    dpi_doc = json.loads(dpi_doc_raw)
    dpi_doc_s = json.dumps(dpi_doc)
    dpi_checks = dpi_doc.get("checks") or {}
    assert "pcscd_socket" in dpi_checks or "pcscd_socket" in dpi_doc or "pcscd_socket" in dpi_doc_s, (
        f"kushagra-dpi-doctor JSON missing pcscd_socket:\n{dpi_doc_raw}"
    )
    for port in (1585, 2095, 2568, 2868, 4587):
        assert str(port) in dpi_doc_s, (
            f"kushagra-dpi-doctor JSON missing DPI port {port} inspection:\n{dpi_doc_raw}"
        )

    # 2. OTP Watch
    otp_blk = harness.extract_block(body, "# W1_OTP_START", "# W1_OTP_END")
    assert "kushagra-otp-watch.service" in harness.extract_kv(otp_blk, "OTP_UNIT_FILE"), (
        f"kushagra-otp-watch.service unit not installed:\n{otp_blk}"
    )
    assert harness.extract_kv(otp_blk, "OTP_UNIT_ENABLED") == "enabled", (
        f"kushagra-otp-watch.service not enabled:\n{otp_blk}"
    )
    assert harness.extract_kv(otp_blk, "OTP_RC") == "0", f"kushagra-otp-watch --self-test failed:\n{otp_blk}"
    otp_json = json.loads(harness.extract_block(otp_blk, "# OTP_JSON_START", "# OTP_JSON_END"))
    assert otp_json.get("matched") is True, f"OTP self-test matched != True: {otp_json}"
    assert otp_json.get("digits") == 6, f"OTP self-test digits != 6: {otp_json}"
    assert otp_json.get("zero_disk_writes") is True, f"OTP self-test zero_disk_writes != True: {otp_json}"
    assert harness.extract_kv(otp_blk, "OTP_DISK_LEAKS") == "NONE", (
        f"OTP/SMS strings leaked to disk: {harness.extract_kv(otp_blk, 'OTP_DISK_LEAKS')}"
    )
    assert harness.extract_kv(otp_blk, "OTP_JOURNAL_LEAK") == "0", (
        "OTP/SMS strings leaked to journalctl --user -u kushagra-otp-watch!"
    )

    # 3. Phone Mirror & KDE Connect Continuity Defaults
    phone_blk = harness.extract_block(body, "# W1_PHONE_START", "# W1_PHONE_END")
    assert harness.extract_kv(phone_blk, "PHONE_MIRROR_RC") == "0", (
        f"kushagra-phone-mirror --check --json failed:\n{phone_blk}"
    )
    pm_json_raw = harness.extract_block(phone_blk, "# PHONE_MIRROR_JSON_START", "# PHONE_MIRROR_JSON_END")
    pm_json = json.loads(pm_json_raw)
    pm_low = json.dumps(pm_json).lower()
    assert "rust_binder" in pm_low and "waydroid" in pm_low, (
        f"kushagra-phone-mirror JSON missing rust_binder/Waydroid guard:\n{pm_json_raw}"
    )
    assert "developer" in pm_low and ("banking" in pm_low or "upi" in pm_low), (
        f"kushagra-phone-mirror JSON missing banking/Developer Options warning:\n{pm_json_raw}"
    )
    assert harness.extract_kv(phone_blk, "KDECONNECT_CONF_EXISTS") == "1", (
        "Missing /etc/xdg/kdeconnect/kushagra-continuity-defaults.conf"
    )
    kc_conf = harness.extract_block(phone_blk, "# KDECONNECT_CONF_START", "# KDECONNECT_CONF_END")
    assert "clipboard" in kc_conf.lower() and ("false" in kc_conf.lower() or "opt-in" in kc_conf.lower()), (
        f"KDE Connect defaults missing opt-in clipboard setting:\n{kc_conf}"
    )

    # 4. TallyPrime Bottles Setup
    tally_blk = harness.extract_block(body, "# W1_TALLY_START", "# W1_TALLY_END")
    assert harness.extract_kv(tally_blk, "TALLY_RC") == "0", (
        f"kushagra-tally-setup --dry-run --json failed:\n{tally_blk}"
    )
    tally_json_raw = harness.extract_block(tally_blk, "# TALLY_JSON_START", "# TALLY_JSON_END")
    tally_json = json.loads(tally_json_raw)
    tally_yaml = harness.extract_block(tally_blk, "# TALLY_YAML_START", "# TALLY_YAML_END")
    assert harness.extract_kv(tally_blk, "TALLY_YAML"), "Missing tally-bottles-profile.yaml"
    assert "vcrun2015" in tally_yaml and "dotnet48" in tally_yaml, (
        f"tally-bottles-profile.yaml missing vcrun2015 or dotnet48:\n{tally_yaml}"
    )
    tally_low = json.dumps(tally_json).lower()
    assert "vcrun2015" in tally_low and "dotnet48" in tally_low, (
        f"kushagra-tally-setup JSON missing vcrun2015/dotnet48:\n{tally_json_raw}"
    )
    assert "excel" in tally_low and "com" in tally_low and ("ms print to pdf" in tally_low or "print to pdf" in tally_low), (
        f"kushagra-tally-setup JSON missing honest Excel COM / MS Print to PDF disclosure:\n{tally_json_raw}"
    )

    # 5. S0ix Audit & Battery Limit Persistence
    s0ix_blk = harness.extract_block(body, "# W1_S0IX_START", "# W1_S0IX_END")
    assert harness.extract_kv(s0ix_blk, "S0IX_RC") == "0", f"kushagra-s0ix-audit --json failed:\n{s0ix_blk}"
    s0ix_json_raw = harness.extract_block(s0ix_blk, "# S0IX_JSON_START", "# S0IX_JSON_END")
    s0ix_json = json.loads(s0ix_json_raw)
    assert isinstance(s0ix_json, dict) and s0ix_json, f"Empty kushagra-s0ix-audit JSON: {s0ix_json_raw}"
    assert harness.extract_kv(s0ix_blk, "BAT_LIMIT_ENABLED") == "enabled", (
        f"kushagra-battery-limit.service not enabled:\n{s0ix_blk}"
    )
    assert harness.extract_kv(s0ix_blk, "BAT_LIMIT_FAILED") != "failed", (
        f"kushagra-battery-limit.service is in failed state:\n{s0ix_blk}"
    )
    bat_conf = harness.extract_block(s0ix_blk, "# BAT_LIMIT_CONF_START", "# BAT_LIMIT_CONF_END")
    assert "80" in bat_conf, f"/etc/kushagra-battery-limit.conf missing 80% threshold:\n{bat_conf}"
    forbidden_s0ix = harness.extract_block(s0ix_blk, "# FORBIDDEN_S0IX_START", "# FORBIDDEN_S0IX_END")
    assert not [ln for ln in forbidden_s0ix.splitlines() if ln.strip()], (
        f"Forbidden mem_sleep_default=deep or blacklist e1000e found in /etc/:\n{forbidden_s0ix}"
    )

    # 6. Accessibility & Passkeys Preview
    a11y_pk_blk = harness.extract_block(body, "# W1_A11Y_PASSKEYS_START", "# W1_A11Y_PASSKEYS_END")
    assert harness.extract_kv(a11y_pk_blk, "A11Y_RC") == "0", (
        f"kushagra-accessibility --status --json failed:\n{a11y_pk_blk}"
    )
    assert harness.extract_kv(a11y_pk_blk, "A11Y_CHECK_RC") == "0", (
        f"kushagra-accessibility --check --json failed (orca/speech-dispatcher missing?):\n{a11y_pk_blk}"
    )
    a11y_json = json.loads(harness.extract_block(a11y_pk_blk, "# A11Y_JSON_START", "# A11Y_JSON_END"))
    assert a11y_json.get("protocol_backend") == "AT-SPI2", f"Unexpected a11y backend: {a11y_json}"
    assert a11y_json.get("newton_protocol_used") is False, f"Newton must not be used: {a11y_json}"
    comps = a11y_json.get("components") or {}
    assert (comps.get("orca") or {}).get("present") is True, f"orca not present: {a11y_json}"
    assert (comps.get("speech_dispatcher") or {}).get("present") is True, (
        f"speech-dispatcher not present: {a11y_json}"
    )

    assert harness.extract_kv(a11y_pk_blk, "PASSKEYS_RC") == "0", (
        f"kushagra-passkeys-preview --status --json failed:\n{a11y_pk_blk}"
    )
    assert harness.extract_kv(a11y_pk_blk, "PASSKEYS_DRY_RC") == "0", (
        f"kushagra-passkeys-preview enable --dry-run --json failed:\n{a11y_pk_blk}"
    )
    pk_json = json.loads(harness.extract_block(a11y_pk_blk, "# PASSKEYS_JSON_START", "# PASSKEYS_JSON_END"))
    assert pk_json.get("stock_f45_preinstalled") is False, f"Unexpected preinstalled flag: {pk_json}"
    assert "#4" in ((pk_json.get("tpm2_hardware") or {}).get("platform_authenticator_status") or ""), (
        f"Missing upstream #4 WIP disclosure in passkeys JSON: {pk_json}"
    )
    pk_dry = json.loads(harness.extract_block(a11y_pk_blk, "# PASSKEYS_DRY_JSON_START", "# PASSKEYS_DRY_JSON_END"))
    assert pk_dry.get("dry_run") is True, f"Passkeys --dry-run JSON flag mismatch: {pk_dry}"

    # 7. Core System Health, Failed Units, SELinux, Coredumps & F45 Sanity
    core_blk = harness.extract_block(body, "# CORE_SANITY_START", "# CORE_SANITY_END")
    os_rel = harness.extract_block(core_blk, "# OS_RELEASE_START", "# OS_RELEASE_END")
    assert "VERSION_ID=45" in os_rel or 'VERSION_ID="45"' in os_rel, f"Missing VERSION_ID=45:\n{os_rel}"
    bootc_blk = harness.extract_block(core_blk, "# BOOTC_STATUS_START", "# BOOTC_STATUS_END")
    assert "kushagra-os" in bootc_blk and '"booted"' in bootc_blk, f"bootc status invalid:\n{bootc_blk}"
    assert harness.extract_kv(core_blk, "SELINUX_ENFORCE") == "Enforcing", (
        f"SELinux is not Enforcing:\n{core_blk}"
    )
    failed_blk = harness.extract_block(core_blk, "# FAILED_UNITS_START", "# FAILED_UNITS_END")
    assert not [ln for ln in failed_blk.splitlines() if ln.strip()], f"Failed systemd units:\n{failed_blk}"

    cd_blk = harness.extract_block(core_blk, "# COREDUMPS_START", "# COREDUMPS_END")
    cd_lines = [ln.strip() for ln in cd_blk.splitlines() if ln.strip()]
    assert not cd_lines or (len(cd_lines) == 1 and "no coredumps found" in cd_lines[0].lower()), (
        f"Unexpected coredumps:\n{cd_blk}"
    )

    kmscon_blk = harness.extract_block(core_blk, "# KMSCON_START", "# KMSCON_END")
    assert harness.extract_kv(kmscon_blk, "KMSCON_TTY5_MASKED") == "masked" and "Noto Sans Devanagari" in kmscon_blk, (
        f"kmscon sanity failed:\n{kmscon_blk}"
    )
    assert harness.extract_kv(core_blk, "OOBE_DONE_PLASMA") == "1", "Missing /etc/plasma-setup-done"
    assert harness.extract_kv(core_blk, "OOBE_USER_UID"), f"Missing OOBE user {OOBE_USER}"
    assert harness.extract_kv(core_blk, "KAI_DETECT_RC") == "0", "k-ai-detect --json failed"
    assert harness.extract_kv(core_blk, "KAI_VOICE_SOCK") == "active", "k-ai-voice.socket not active"
    assert harness.extract_kv(core_blk, "KAI_VOICE_SVC") == "inactive", "k-ai-voice.service must be 0 MB idle"
    assert harness.extract_kv(core_blk, "KAI_ENGINE_SOCK") == "active", "k-ai-engine.socket not active"
    assert harness.extract_kv(core_blk, "KAI_ENGINE_SVC") == "inactive", "k-ai-engine.service must be 0 MB idle"
    assert harness.extract_kv(core_blk, "KAI_RAGD_SOCK") == "active", "k-ai-ragd.socket not active"
    assert harness.extract_kv(core_blk, "KAI_RAGD_SVC") == "inactive", "k-ai-ragd.service must be 0 MB idle"

    hc_blk = harness.extract_block(core_blk, "# HEALTH_CHECK_START", "# HEALTH_CHECK_END")
    assert harness.extract_kv(core_blk, "HEALTH_CHECK_RC") == "0", f"kushagra-health-check exited non-zero:\n{hc_blk}"
    assert "FAIL: 0" in hc_blk, f"kushagra-health-check did not report FAIL: 0:\n{hc_blk}"


def run_v070_verification(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> None:
    if args.disk:
        base_disk = pathlib.Path(args.disk).resolve()
        if not base_disk.is_file():
            raise FileNotFoundError(f"Provided --disk image not found: {base_disk}")
        base_vars = resolve_vars_for_disk(base_disk, args.vars)
    else:
        iso_path = pathlib.Path(args.iso).resolve()
        post_disk = work / "kushagra_v070_postinstall.qcow2"
        post_vars = work / "ovmf_vars_postinstall.fd"
        if args.skip_install and post_disk.is_file() and post_vars.is_file():
            print(f"=== [v0.7.0] Reusing post-install disk: {post_disk} ===", flush=True)
        else:
            harness.create_clean_disk(post_disk, size_gb=40, vars_path=post_vars)
            harness.run_live_install(
                iso_path, work / "install", arts, post_disk, post_vars,
                args.accel, args.smp, args.ram_mb, "v070_install",
            )

        base_disk = work / "kushagra_v070_oobe.qcow2"
        base_vars = work / "ovmf_vars_oobe.fd"
        if args.skip_oobe and base_disk.is_file() and base_vars.is_file():
            print(f"=== [v0.7.0] Reusing OOBE-completed disk: {base_disk} ===", flush=True)
        else:
            harness.create_cow_overlay(post_disk, base_disk, post_vars, base_vars)
            harness.run_boot1_oobe(
                work / "boot1", arts, base_disk, base_vars,
                args.accel, args.smp, args.ram_mb, "v070_boot1", verify_kmscon_ttys=True,
            )

    verify_work = work / "verify"
    verify_disk = verify_work / "kushagra_v070_verify.qcow2"
    verify_vars = verify_work / "ovmf_vars_verify.fd"
    harness.create_cow_overlay(base_disk, verify_disk, base_vars, verify_vars)

    offline = not args.network
    net_label = "offline (-nic none)" if offline else "passt/user network"
    print(f"=== [v0.7.0] Booting Wave 1 India DPI & Continuity E2E ({net_label}) ===", flush=True)

    ser = verify_work / "v070_serial.log"
    err = verify_work / "v070_err.log"
    proc, port = harness.start_qemu(
        verify_work, "disk", verify_disk, verify_vars, ser, err,
        accel=args.accel, ram_mb=args.ram_mb, smp=args.smp, offline=offline,
    )
    try:
        frame = verify_work / "v070_desktop.png"
        desktop_green = harness.wait_plasma_desktop(
            verify_work, port, frame, timeout_sec=420, stable_sec=5.0,
        )
        shutil.copy2(frame, arts / "v070_desktop.png")
        print(f"V070_DESKTOP_READY green_ok_pixels={desktop_green}", flush=True)

        q = harness.QMP(verify_work, port)
        try:
            vt_banner = harness.vt_login(q, ser, OOBE_USER, OOBE_PASS, vt=3)
            script = build_guest_verification_script()
            out = harness.run_vt_script(
                q, ser, script, "==V070_INDIA_DPI_E2E_DONE==", timeout_sec=300,
            )
            (verify_work / "v070_telemetry.txt").write_text(out, encoding="utf-8")
            (arts / "v070_telemetry.txt").write_text(out, encoding="utf-8")
            print(out, flush=True)
            harness.poweroff_vm(q, proc)
        finally:
            q.close()
    finally:
        harness.stop_qemu(proc)

    assert_guest_output(out, vt_banner)


def main() -> int:
    default_accel = "whpx" if harness.IS_WINDOWS else ("kvm" if os.path.exists("/dev/kvm") else "tcg")
    ap = argparse.ArgumentParser(
        description="Kushagra OS v0.7.0 (India DPI, Continuity, TallyPrime, S0ix & Accessibility) QEMU/OVMF E2E Suite",
    )
    ap.add_argument("--accel", default=default_accel, choices=["kvm", "tcg", "whpx"])
    ap.add_argument("--iso", default=str(resolve_default_v070_iso()))
    ap.add_argument("--disk", default="", help="Optional path to an OOBE-completed qcow2 image (uses CoW overlay).")
    ap.add_argument("--vars", default="", help="Optional path to OVMF vars .fd matching --disk.")
    ap.add_argument("--work-dir", default=str(REPO_ROOT / "build" / "v0.7.0_qemu"))
    ap.add_argument("--artifacts-dir", default="")
    ap.add_argument("--skip-install", action="store_true")
    ap.add_argument("--skip-oobe", action="store_true")
    ap.add_argument("--network", action="store_true", help="Enable passt/user networking instead of offline -nic none.")
    ap.add_argument("--offline", action="store_true", help="Force offline -nic none mode (default unless --network).")
    ap.add_argument("--smp", type=int, default=8)
    ap.add_argument("--ram-mb", type=int, default=8192)
    args = ap.parse_args()

    if args.offline and args.network:
        ap.error("Specify at most one of --offline or --network")

    work = pathlib.Path(args.work_dir).resolve()
    arts = pathlib.Path(args.artifacts_dir).resolve() if args.artifacts_dir else (work / "artifacts")
    work.mkdir(parents=True, exist_ok=True)
    arts.mkdir(parents=True, exist_ok=True)

    run_v070_verification(args, work, arts)
    print("V070_INDIA_DPI_E2E_PASS", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
