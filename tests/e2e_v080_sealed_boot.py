#!/usr/bin/env python3
"""Standalone deterministic QEMU/OVMF + swtpm E2E suite for Kushagra OS v0.8.0 (Sealed Verified Boot).

Supports `--accel kvm|tcg|whpx`, `--iso`, optional `--disk` + `--vars` (OOBE-completed qcow2),
`--work-dir`, `--artifacts-dir`, `--skip-install`, `--skip-oobe`, `--track both|sealed|grub`,
`--network` (passt) / `--offline` (-nic none), `--smp`, and `--ram-mb`.

Track 1 (`sealed`):
- Constructs a simulated Windows 11 40 GiB GPT disk (100 MiB ESP w/ bootmgfw.efi + BCD SHA256,
  2 GiB NTFS w/ ntfs_guard_marker.bin + raw partition SHA256, >= 30 GiB unallocated free space).
- Attaches a swtpm TPM 2.0 emulator via `-chardev socket` / `-tpmdev emulator` / `-device tpm-tis`.
- Deploys `--sealed-uki` via K-Installer / `sealed_deploy.py`, solving the 100 MiB ESP overflow
  via a 1.5 GiB VFAT XBOOTLDR (`/boot`, GPT GUID `BC13C2FF-59E6-4262-A352-B275FD6F7172`), while
  mounting the untouched Windows ESP strictly at `/efi` (never `/boot/efi`).
- Verifies `systemd-boot`, `bootctl status` (Windows Boot Manager auto-detection), `loader.conf`
  (`timeout 4`), composefs / UKI PE sections, `/dev/tpmrm0`, `/usr/lib/systemd/systemd-pcrlock`,
  `kushagra-recovery-qr generate --dry-run --json` (zero `/etc` key storage),
  `kushagra-tpm-unlock status --json` (never raw `--tpm2-pcrs=7+11`),
  `kushagra-voice-bench --synthetic --json` (RSS < 71%, clean NC exclusion, IndicVoices-R slot),
  and `sudo kushagra-health-check` (`0 FAIL`).

Track 2 (`grub`):
- Verifies the default GRUB2 + `ostree` + `greenboot-rs` dual-boot track remains regression-free
  (`0 FAIL`, `boot_success=1`, byte-identical Windows ESP & NTFS SHA256).
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import textwrap
import time
from typing import Any

TESTS_DIR = pathlib.Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))
if not (TESTS_DIR / "e2e_v060_f45.py").is_file():
    _cwd = pathlib.Path.cwd()
    if (_cwd / "e2e_v060_f45.py").is_file() and str(_cwd) not in sys.path:
        sys.path.insert(0, str(_cwd))
    elif (_cwd / "tests" / "e2e_v060_f45.py").is_file() and str(_cwd / "tests") not in sys.path:
        sys.path.insert(0, str(_cwd / "tests"))

import e2e_v060_f45 as harness  # noqa: E402

REPO_ROOT = harness.REPO_ROOT
OOBE_USER = harness.OOBE_USER
OOBE_PASS = harness.OOBE_PASS
XBOOTLDR_GUID = "bc13c2ff-59e6-4262-a352-b275fd6f7172"
BANNED_VOICE_TOKENS = ("pratham", "priyamvada", "rohan", "bodhan-ai", "indic-transcribe-" + "core")


def resolve_default_v080_iso() -> pathlib.Path:
    """Locate the Kushagra OS v0.8.0 (or fallback v0.7.0/v0.6.0) ISO image."""
    cands = [
        REPO_ROOT / "build" / "v0.8.0" / "KushagraOS-45.iso",
        REPO_ROOT / "build" / "KushagraOS-45.iso",
        REPO_ROOT / "KushagraOS-45.iso",
        REPO_ROOT / "build" / "v0.7.0" / "KushagraOS-45.iso",
        REPO_ROOT / "build" / "v0.6.0" / "KushagraOS-45.iso",
    ]
    return next((p for p in cands if p.is_file()), cands[0])


def resolve_vars_for_disk(disk_path: pathlib.Path, explicit_vars: str) -> pathlib.Path:
    """Resolve OVMF NVRAM vars file matching an existing disk image."""
    if explicit_vars:
        vp = pathlib.Path(explicit_vars).resolve()
        if not vp.is_file():
            raise FileNotFoundError(f"OVMF vars file not found: {vp}")
        return vp

    for name in (
        "ovmf_vars_sealed_oobe.fd",
        "ovmf_vars_sealed_postinstall.fd",
        "ovmf_vars_grub_oobe.fd",
        "ovmf_vars_main.fd",
        "ovmf_vars_postinstall.fd",
        "ovmf_vars.fd",
    ):
        cand = disk_path.parent / name
        if cand.is_file():
            return cand

    _, _, _, default_vars = harness.resolve_qemu_paths()
    if not default_vars.is_file():
        raise FileNotFoundError(f"Default OVMF vars file not found: {default_vars}")
    return default_vars


def copy_tpm_state_dir(src_dir: pathlib.Path, dst_dir: pathlib.Path) -> None:
    """Clone an initialized swtpm state directory cleanly without mutating the source."""
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    if src_dir.is_dir():
        shutil.copytree(src_dir, dst_dir)
    else:
        dst_dir.mkdir(parents=True, exist_ok=True)


def start_swtpm_socket(
    tpm_state_dir: pathlib.Path,
    port_hint: int,
    log_path: pathlib.Path,
) -> tuple[subprocess.Popen[bytes], pathlib.Path]:
    """Launch swtpm TPM 2.0 socket emulator on WSL/Linux and wait for Unix socket readiness."""
    if harness.IS_WINDOWS:
        raise RuntimeError(
            "swtpm TPM 2.0 socket attachment requires WSL2/Linux execution (qemu-system-x86_64 + swtpm)."
        )
    swtpm_bin = shutil.which("swtpm")
    if not swtpm_bin:
        raise FileNotFoundError("swtpm binary not found in PATH (install 'swtpm' in WSL/Linux).")

    tpm_state_dir.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    sock_path = pathlib.Path(f"/tmp/kushagra_swtpm_{port_hint}.sock")
    sock_path.unlink(missing_ok=True)

    swtpm_proc = subprocess.Popen(
        [
            swtpm_bin,
            "socket",
            "--tpmstate",
            f"dir={tpm_state_dir}",
            "--ctrl",
            f"type=unixio,path={sock_path}",
            "--tpm2",
            "--terminate",
            "--log",
            f"file={log_path},level=2",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    for _ in range(40):
        if swtpm_proc.poll() is not None:
            log_tail = log_path.read_text(encoding="utf-8", errors="ignore") if log_path.exists() else ""
            raise RuntimeError(f"swtpm exited prematurely rc={swtpm_proc.returncode}: {log_tail}")
        if sock_path.exists():
            return swtpm_proc, sock_path
        time.sleep(0.1)

    stop_swtpm_socket(swtpm_proc, sock_path)
    raise RuntimeError(f"Timed out waiting for swtpm Unix socket: {sock_path}")


def stop_swtpm_socket(
    swtpm_proc: subprocess.Popen[bytes] | None,
    swtpm_sock: pathlib.Path | None,
) -> None:
    """Terminate any running swtpm emulator and unlink its Unix control socket."""
    if swtpm_proc is not None:
        try:
            if swtpm_proc.poll() is None:
                try:
                    swtpm_proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    swtpm_proc.terminate()
                    try:
                        swtpm_proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        swtpm_proc.kill()
                        swtpm_proc.wait(timeout=3)
        except Exception:
            pass
    if swtpm_sock is not None:
        try:
            swtpm_sock.unlink(missing_ok=True)
        except Exception:
            pass


def start_qemu_with_swtpm(
    work_dir: pathlib.Path,
    mode: str,
    disk_path: pathlib.Path,
    vars_path: pathlib.Path,
    serial_path: pathlib.Path,
    err_path: pathlib.Path,
    tpm_state_dir: pathlib.Path | None = None,
    tpm_log_name: str = "swtpm.log",
    iso_path: pathlib.Path | None = None,
    attach_cdrom_too: bool = False,
    accel: str = "kvm",
    ram_mb: int = 8192,
    smp: int = 8,
    offline: bool = True,
) -> tuple[subprocess.Popen[bytes], int]:
    """Start QEMU/OVMF mirroring harness.start_qemu with attached swtpm TPM 2.0 emulator."""
    harness.ensure_zero_stale_qemu()
    qbin, _, ovmf_code, _ = harness.resolve_qemu_paths()
    if not ovmf_code.is_file():
        raise FileNotFoundError(f"OVMF firmware code file not found: {ovmf_code}")
    if not vars_path.is_file():
        raise FileNotFoundError(f"OVMF vars file not found: {vars_path}")

    work_dir.mkdir(parents=True, exist_ok=True)
    if serial_path.exists():
        serial_path.unlink()
    port = harness.pick_unused_port()

    if accel == "kvm":
        accel_args = ["-enable-kvm", "-cpu", "host"]
    elif accel == "whpx":
        accel_args = ["-accel", "whpx,kernel-irqchip=off", "-cpu", "max"]
    else:
        accel_args = ["-accel", "tcg,thread=multi", "-cpu", "max"]

    passt_proc: subprocess.Popen[bytes] | None = None
    passt_sock: pathlib.Path | None = None
    if offline:
        net_args = ["-nic", "none"]
    elif not harness.IS_WINDOWS and shutil.which("passt"):
        passt_sock = pathlib.Path(f"/tmp/kushagra_passt_{port}.sock")
        passt_sock.unlink(missing_ok=True)
        passt_proc = subprocess.Popen(
            ["passt", "-f", "-1", "-4", "-q", "-s", str(passt_sock)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(40):
            if passt_sock.exists():
                break
            time.sleep(0.1)
        if passt_sock.exists():
            net_args = [
                "-netdev",
                f"stream,id=net0,server=off,addr.type=unix,addr.path={passt_sock}",
                "-device",
                "virtio-net-pci,netdev=net0",
            ]
        else:
            passt_proc.kill()
            passt_proc = None
            passt_sock = None
            net_args = ["-netdev", "user,id=net0", "-device", "virtio-net-pci,netdev=net0"]
    else:
        net_args = ["-netdev", "user,id=net0", "-device", "virtio-net-pci,netdev=net0"]

    tpm_dir = tpm_state_dir if tpm_state_dir is not None else (work_dir / "swtpm_state")
    swtpm_proc: subprocess.Popen[bytes] | None = None
    swtpm_sock: pathlib.Path | None = None
    try:
        swtpm_proc, swtpm_sock = start_swtpm_socket(tpm_dir, port, work_dir / tpm_log_name)
        tpm_args = [
            "-chardev",
            f"socket,id=chrtpm,path={swtpm_sock}",
            "-tpmdev",
            "emulator,id=tpm0,chardev=chrtpm",
            "-device",
            "tpm-tis,tpmdev=tpm0",
        ]

        cmd = [
            str(qbin),
            *accel_args,
            "-machine",
            "q35",
            "-m",
            str(ram_mb),
            "-smp",
            str(smp),
            "-drive",
            f"if=pflash,format=raw,readonly=on,file={ovmf_code}",
            "-drive",
            f"if=pflash,format=raw,file={vars_path}",
            "-drive",
            f"file={disk_path},if=virtio,format=qcow2,cache=unsafe",
            "-device",
            "virtio-vga",
            "-display",
            "none",
            "-device",
            "qemu-xhci",
            "-device",
            "usb-tablet",
            "-device",
            "usb-kbd",
            *tpm_args,
            *net_args,
            "-serial",
            f"file:{serial_path}",
            "-qmp",
            f"tcp:127.0.0.1:{port},server=on,wait=off",
        ]
        if mode == "live":
            if iso_path is None:
                raise ValueError("Live mode requires iso_path")
            cmd.extend(["-cdrom", str(iso_path), "-boot", "d"])
        else:
            if attach_cdrom_too and iso_path is not None:
                cmd.extend(["-cdrom", str(iso_path)])
            cmd.extend(["-boot", "c"])

        err_fp = open(err_path, "w", encoding="utf-8")
        proc = subprocess.Popen(
            cmd,
            cwd=str(qbin.parent if harness.IS_WINDOWS else work_dir),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=err_fp,
        )
        proc._v060_err_fp = err_fp  # type: ignore[attr-defined]
        proc._v060_qmp_port = port  # type: ignore[attr-defined]
        proc._v060_work_dir = work_dir  # type: ignore[attr-defined]
        proc._v060_passt_proc = passt_proc  # type: ignore[attr-defined]
        proc._v060_passt_sock = passt_sock  # type: ignore[attr-defined]
        proc._v080_swtpm_proc = swtpm_proc  # type: ignore[attr-defined]
        proc._v080_swtpm_sock = swtpm_sock  # type: ignore[attr-defined]
    except Exception:
        stop_swtpm_socket(swtpm_proc, swtpm_sock)
        if passt_proc is not None:
            try:
                passt_proc.kill()
            except Exception:
                pass
        if passt_sock is not None:
            passt_sock.unlink(missing_ok=True)
        raise

    for _ in range(40):
        if proc.poll() is not None:
            err_txt = err_path.read_text(encoding="utf-8", errors="ignore") if err_path.exists() else ""
            stop_qemu_with_swtpm(proc)
            raise RuntimeError(f"QEMU exited immediately ({proc.returncode}): {err_txt}")
        try:
            q = harness.QMP(work_dir, port)
            q.close()
            return proc, port
        except Exception:
            time.sleep(0.25)

    stop_qemu_with_swtpm(proc)
    raise RuntimeError(f"Timed out waiting for QMP port {port}")


_RAW_STOP_QEMU = harness.stop_qemu


def stop_qemu_with_swtpm(proc: subprocess.Popen[bytes], use_powerdown: bool = False) -> None:
    """Stop QEMU/passt via harness.stop_qemu and tear down attached swtpm emulator."""
    swtpm_proc = getattr(proc, "_v080_swtpm_proc", None)
    swtpm_sock = getattr(proc, "_v080_swtpm_sock", None)
    try:
        _RAW_STOP_QEMU(proc, use_powerdown=use_powerdown)
    finally:
        stop_swtpm_socket(swtpm_proc, swtpm_sock)
        proc._v080_swtpm_proc = None  # type: ignore[attr-defined]
        proc._v080_swtpm_sock = None  # type: ignore[attr-defined]


@contextlib.contextmanager
def patch_harness_swtpm(tpm_state_dir: pathlib.Path, tag: str):
    """Temporarily attach swtpm TPM 2.0 when invoking harness.run_live_install/run_boot1_oobe."""
    orig_start = harness.start_qemu
    orig_stop = harness.stop_qemu

    def _wrapped_start(
        work_dir: pathlib.Path,
        mode: str,
        disk_path: pathlib.Path,
        vars_path: pathlib.Path,
        serial_path: pathlib.Path,
        err_path: pathlib.Path,
        iso_path: pathlib.Path | None = None,
        attach_cdrom_too: bool = False,
        accel: str = "kvm",
        ram_mb: int = 8192,
        smp: int = 8,
        offline: bool = True,
    ) -> tuple[subprocess.Popen[bytes], int]:
        return start_qemu_with_swtpm(
            work_dir=work_dir,
            mode=mode,
            disk_path=disk_path,
            vars_path=vars_path,
            serial_path=serial_path,
            err_path=err_path,
            tpm_state_dir=tpm_state_dir,
            tpm_log_name=f"{tag}_swtpm.log",
            iso_path=iso_path,
            attach_cdrom_too=attach_cdrom_too,
            accel=accel,
            ram_mb=ram_mb,
            smp=smp,
            offline=offline,
        )

    def _wrapped_stop(proc: subprocess.Popen[bytes], use_powerdown: bool = False) -> None:
        stop_qemu_with_swtpm(proc, use_powerdown=use_powerdown)

    harness.start_qemu = _wrapped_start
    harness.stop_qemu = _wrapped_stop
    try:
        yield
    finally:
        harness.start_qemu = orig_start
        harness.stop_qemu = orig_stop


def prepare_windows_dualboot_disk(work: pathlib.Path, disk: pathlib.Path, vars_fd: pathlib.Path) -> pathlib.Path:
    """Create 40 GiB GPT Windows 11 dual-boot disk (100 MiB ESP, 2 GiB NTFS, ~37.9 GiB free)."""
    if not harness.IS_WINDOWS and os.geteuid() != 0:
        raise PermissionError(
            "Dual-boot GPT image preparation requires root privileges in WSL2/Linux "
            "(run via 'wsl -u root' or 'sudo', or pass --disk)."
        )
    return harness.prepare_dualboot_qcow2(work, disk, vars_fd)


def build_live_sealed_install_script() -> str:
    """Build deterministic LiveCD bash script that executes `--sealed-uki` dual-boot install."""
    return textwrap.dedent("""\
        exec >/dev/ttyS0 2>&1
        set -u
        echo "==V080_SEALED_INSTALL_START=="

        BACKEND_BIN="/usr/libexec/kushagra-installer-backend"
        SEALED_PY="/usr/share/kushagra-os/installer/sealed_deploy.py"
        echo "BACKEND_EXISTS=$([ -x "$BACKEND_BIN" ] && echo 1 || echo 0)"
        echo "SEALED_DEPLOY_EXISTS=$([ -f "$SEALED_PY" ] && echo 1 || echo 0)"
        echo "TPM_DEV_LIVE=$([ -c /dev/tpmrm0 ] && echo 1 || echo 0)"

        SCAN_JSON="$(sudo "$BACKEND_BIN" --scan)"
        SCAN_RC=$?
        echo "SCAN_RC=${SCAN_RC}"

        printf '%s\\n' "$SCAN_JSON" >/tmp/v080_scan.json
        python3 - <<'PY_SCAN_CHECK'
        import json, pathlib
        data = json.loads(pathlib.Path("/tmp/v080_scan.json").read_text(encoding="utf-8"))
        rec_id = data.get("recommendedTargetId", "")
        disks = data.get("disks", [])
        target = None
        esp_ok = False
        win_ok = False
        for d in disks:
            for s in d.get("segments", []):
                if s.get("id") == rec_id:
                    target = s
                if s.get("isEsp") and s.get("selectable") is False:
                    esp_ok = True
                if s.get("isWindows") and s.get("selectable") is False:
                    win_ok = True
        assert target is not None, f"Missing recommended target in scan: {rec_id}"
        assert target.get("kind") == "unallocated", f"Expected unallocated target: {target}"
        assert int(target.get("sizeBytes", 0)) >= 30 * 1024 * 1024 * 1024, f"Free space < 30 GiB: {target}"
        assert esp_ok and win_ok, f"Protected ESP/Windows flags missing: esp={esp_ok} win={win_ok}"
        payload = {
            "targetId": rec_id,
            "confirmed": True,
            "sealedUki": True,
            "sealed_uki": True,
            "mode": "sealed-uki",
        }
        pathlib.Path("/tmp/v080_sealed_target.json").write_text(json.dumps(payload), encoding="utf-8")
        print(f"TARGET_ID={rec_id}")
        print(f"TARGET_ESP={target.get('espPath', '')}")
        print(f"TARGET_SIZE_BYTES={target.get('sizeBytes', 0)}")
        PY_SCAN_CHECK
        TARGET_PREP_RC=$?
        echo "TARGET_PREP_RC=${TARGET_PREP_RC}"

        SEALED_METHOD="none"
        SEALED_INSTALL_RC=127
        if [ "$TARGET_PREP_RC" -eq 0 ]; then
            if grep -q -- '--sealed-uki' "$BACKEND_BIN" 2>/dev/null; then
                SEALED_METHOD="backend-flag"
                sudo "$BACKEND_BIN" --install --sealed-uki </tmp/v080_sealed_target.json && SEALED_INSTALL_RC=0 || SEALED_INSTALL_RC=$?
            elif grep -qE 'sealedUki|sealed_uki|sealed_deploy' "$BACKEND_BIN" 2>/dev/null; then
                SEALED_METHOD="backend-json"
                sudo "$BACKEND_BIN" --install </tmp/v080_sealed_target.json && SEALED_INSTALL_RC=0 || SEALED_INSTALL_RC=$?
            elif [ -f "$SEALED_PY" ]; then
                SEALED_METHOD="sealed-deploy-module"
                sudo python3 - <<'PY_SEALED_DIRECT' && SEALED_INSTALL_RC=0 || SEALED_INSTALL_RC=$?
        import json, pathlib, sys
        sys.path.insert(0, "/usr/share/kushagra-os/installer")
        import storage_probe
        import sealed_deploy

        req = json.loads(pathlib.Path("/tmp/v080_sealed_target.json").read_text(encoding="utf-8"))
        target, _disk, _topo = storage_probe.validate_target_selection(req["targetId"])

        def _cb(pct, stage, logs=None):
            print(f"PROGRESS {pct}%: {stage}", flush=True)
            for ln in (logs or []):
                print(f"  {ln}", flush=True)

        fn = (
            getattr(sealed_deploy, "deploy_sealed_system", None)
            or getattr(sealed_deploy, "deploy_sealed", None)
            or getattr(sealed_deploy, "deploy_system", None)
        )
        if fn is None:
            raise RuntimeError(f"No deploy entrypoint found in sealed_deploy.py: {dir(sealed_deploy)}")
        fn(target, _cb)
        PY_SEALED_DIRECT
            fi
        fi
        echo "SEALED_METHOD=${SEALED_METHOD}"
        echo "SEALED_INSTALL_RC=${SEALED_INSTALL_RC}"
        sync
        echo "==V080_SEALED_INSTALL_DONE=="
    """)


def build_guest_verification_script(track: str = "auto") -> str:
    """Build deterministic guest verification bash script executed over kmscon tty3 -> /dev/ttyS0."""
    pw_q = shlex.quote(OOBE_PASS)
    template = textwrap.dedent("""\
        exec >/dev/ttyS0 2>&1
        S() { printf '%s\\n' __OOBE_PASS_Q__ | sudo -S -p '' "$@"; }
        su_run() { XDG_RUNTIME_DIR="/run/user/$(id -u)" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus" "$@"; }
        printf '%s\\n' __OOBE_PASS_Q__ | sudo -S -v >/dev/null 2>&1 || true

        echo "==V080_SEALED_BOOT_E2E_START=="
        echo "REQUESTED_TRACK=__TRACK__"

        # ----------------------------------------------------------------------
        # 1. Boot Track, Mounts (/efi vs /boot/efi), XBOOTLDR & Dual-Boot Layout
        # ----------------------------------------------------------------------
        echo "# TRACK_LAYOUT_START"
        ESP_EFI_MNT="$(findmnt -n -o SOURCE,FSTYPE,TARGET -M /efi 2>/dev/null || true)"
        ESP_BOOTEFI_MNT="$(findmnt -n -o SOURCE,FSTYPE,TARGET -M /boot/efi 2>/dev/null || true)"
        BOOT_MNT="$(findmnt -n -o SOURCE,FSTYPE,TARGET -M /boot 2>/dev/null || true)"
        BOOT_SRC="$(findmnt -n -o SOURCE -M /boot 2>/dev/null | sed 's/\\[.*\\]//' || true)"
        BOOT_FSTYPE="$(findmnt -n -o FSTYPE -M /boot 2>/dev/null || true)"
        ROOT_MNT="$(findmnt -n -o SOURCE,FSTYPE,OPTIONS -M / 2>/dev/null || true)"
        USR_MNT="$(findmnt -n -o SOURCE,FSTYPE,OPTIONS -M /usr 2>/dev/null || true)"

        echo "ESP_EFI_MNT=${ESP_EFI_MNT}"
        echo "ESP_BOOTEFI_MNT=${ESP_BOOTEFI_MNT}"
        echo "BOOT_MNT=${BOOT_MNT}"
        echo "BOOT_SRC=${BOOT_SRC}"
        echo "BOOT_FSTYPE=${BOOT_FSTYPE}"
        echo "ROOT_MNT=${ROOT_MNT}"
        echo "USR_MNT=${USR_MNT}"

        BOOT_PARTTYPE=""
        if [ -n "${BOOT_SRC}" ] && [ -b "${BOOT_SRC}" ]; then
            BOOT_PARTTYPE="$(S lsblk -no PARTTYPE "${BOOT_SRC}" 2>/dev/null | head -n1 || S blkid -p -s PART_ENTRY_TYPE -o value "${BOOT_SRC}" 2>/dev/null || true)"
        fi
        echo "BOOT_PARTTYPE=${BOOT_PARTTYPE}"

        if [ -n "${ESP_EFI_MNT}" ] && [ "${BOOT_FSTYPE}" = "vfat" ]; then
            DETECTED_TRACK="sealed"
        else
            DETECTED_TRACK="grub"
        fi
        echo "DETECTED_TRACK=${DETECTED_TRACK}"

        echo "# FSTAB_START"
        cat /etc/fstab 2>&1 || true
        echo ""
        echo "# FSTAB_END"

        echo "# LSBLK_START"
        S lsblk -J -b -o NAME,PATH,SIZE,FSTYPE,PARTTYPE,PARTLABEL,MOUNTPOINTS /dev/vda 2>&1 || S lsblk -o NAME,PATH,SIZE,FSTYPE,PARTTYPE,PARTLABEL,MOUNTPOINTS 2>&1 || true
        echo ""
        echo "# LSBLK_END"

        echo "# PARTED_START"
        S parted -ms /dev/vda unit MiB print 2>&1 || true
        echo ""
        echo "# PARTED_END"
        echo "# TRACK_LAYOUT_END"

        # ----------------------------------------------------------------------
        # 2. Windows 11 ESP & NTFS Byte-Identical Preservation
        # ----------------------------------------------------------------------
        echo "# DUALBOOT_PRESERVE_START"
        WIN_ESP_DIR=""
        if S test -d /efi/EFI/Microsoft/Boot; then
            WIN_ESP_DIR="/efi"
        elif S test -d /boot/efi/EFI/Microsoft/Boot; then
            WIN_ESP_DIR="/boot/efi"
        fi
        echo "WIN_ESP_DIR=${WIN_ESP_DIR}"
        if [ -n "${WIN_ESP_DIR}" ]; then
            echo "ACTUAL_MGFW_SHA=$(S sha256sum "${WIN_ESP_DIR}/EFI/Microsoft/Boot/bootmgfw.efi" 2>/dev/null | awk '{print $1}')"
            echo "ACTUAL_BCD_SHA=$(S sha256sum "${WIN_ESP_DIR}/EFI/Microsoft/Boot/BCD" 2>/dev/null | awk '{print $1}')"
        fi
        if [ -b /dev/vda2 ]; then
            VDA2_FSTYPE="$(S blkid -s TYPE -o value /dev/vda2 2>/dev/null || true)"
            echo "VDA2_FSTYPE=${VDA2_FSTYPE}"
            if [ "${VDA2_FSTYPE}" = "ntfs" ]; then
                S mkdir -p /mnt/check_ntfs
                if S mount -o ro /dev/vda2 /mnt/check_ntfs 2>/dev/null; then
                    echo "ACTUAL_NTFS_MARKER_SHA=$(S sha256sum /mnt/check_ntfs/Windows/System32/ntfs_guard_marker.bin 2>/dev/null | awk '{print $1}')"
                    S umount /mnt/check_ntfs || true
                fi
                echo "ACTUAL_NTFS_PART_SHA=$(S sha256sum /dev/vda2 2>/dev/null | awk '{print $1}')"
            fi
        fi
        echo "# DUALBOOT_PRESERVE_END"

        # ----------------------------------------------------------------------
        # 3. systemd-boot, loader.conf, UKI/composefs & GRUB2/greenboot-rs
        # ----------------------------------------------------------------------
        echo "# BOOT_VERITY_START"
        echo "PROC_CMDLINE=$(cat /proc/cmdline 2>/dev/null || true)"
        echo "SECURE_BOOT_STATE=$(mokutil --sb-state 2>&1 || true)"

        echo "# BOOTCTL_STATUS_START"
        S bootctl --no-pager status 2>&1 || true
        echo ""
        echo "# BOOTCTL_STATUS_END"

        echo "# BOOTCTL_LIST_START"
        S bootctl --no-pager list 2>&1 || true
        echo ""
        echo "# BOOTCTL_LIST_END"

        echo "# LOADER_CONF_START"
        for lf in /efi/loader/loader.conf /boot/loader/loader.conf; do
            if S test -f "$lf"; then
                echo "LOADER_CONF_PATH=$lf"
                S cat "$lf" 2>&1 || true
                echo ""
            fi
        done
        echo "# LOADER_CONF_END"

        echo "# UKI_COMPOSEFS_START"
        cat <<'PY_UKI_CHECK' >/tmp/v8_uki_check.py
        import json, pathlib, struct, subprocess

        def pe_sections(efi_path: pathlib.Path) -> list[str]:
            data = efi_path.read_bytes()
            if len(data) < 0x40 or data[:2] != b"MZ":
                return []
            pe_off = struct.unpack_from("<I", data, 0x3C)[0]
            if pe_off + 24 > len(data) or data[pe_off:pe_off + 4] != b"PE\\x00\\x00":
                return []
            num_sec = struct.unpack_from("<H", data, pe_off + 6)[0]
            opt_sz = struct.unpack_from("<H", data, pe_off + 20)[0]
            sec_off = pe_off + 24 + opt_sz
            names = []
            for idx in range(num_sec):
                off = sec_off + idx * 40
                if off + 40 > len(data):
                    break
                raw_name = data[off:off + 8].split(b"\\x00", 1)[0].decode("ascii", errors="replace")
                names.append(raw_name)
            return names

        efis = []
        for root in ("/boot", "/efi"):
            rp = pathlib.Path(root)
            if not rp.exists():
                continue
            for p in sorted(rp.rglob("*.efi")):
                rel = str(p)
                low = rel.lower()
                secs = pe_sections(p) if ("linux" in low or "kushagra" in low or "uki" in low) else []
                efis.append({"path": rel, "size": p.stat().st_size, "sections": secs})

        mounts = []
        for ln in pathlib.Path("/proc/mounts").read_text(encoding="utf-8", errors="replace").splitlines():
            parts = ln.split()
            if len(parts) >= 4 and parts[1] in ("/", "/usr", "/boot", "/efi", "/boot/efi", "/sysroot"):
                mounts.append({"source": parts[0], "target": parts[1], "fstype": parts[2], "opts": parts[3]})

        cfs_cli = ""
        for tool in ("composefs-info", "cfsctl"):
            rc = subprocess.run(["which", tool], capture_output=True, text=True, check=False)
            if rc.returncode == 0 and rc.stdout.strip():
                cfs_cli = rc.stdout.strip()
                break

        print(json.dumps({
            "efi_files": efis,
            "key_mounts": mounts,
            "composefs_cli": cfs_cli,
            "cmdline": pathlib.Path("/proc/cmdline").read_text(encoding="utf-8", errors="replace").strip(),
        }, indent=2))
        PY_UKI_CHECK
        S python3 /tmp/v8_uki_check.py </dev/null 2>&1 || true
        rm -f /tmp/v8_uki_check.py
        echo ""
        echo "# UKI_COMPOSEFS_END"

        echo "# BOOTC_STATUS_START"
        S bootc status --json 2>&1 || true
        echo ""
        echo "# BOOTC_STATUS_END"

        echo "# GRUB_GREENBOOT_START"
        echo "GRUB_CFG_EXISTS=$(S test -f /boot/grub2/grub.cfg && echo 1 || echo 0)"
        echo "GRUB_CUSTOM_CFG_EXISTS=$(S test -f /boot/grub2/custom.cfg && echo 1 || echo 0)"
        if S test -f /boot/grub2/custom.cfg; then
            S cat /boot/grub2/custom.cfg 2>&1 || true
            echo ""
        fi
        echo "GREENBOOT_CONF=$(grep -E '^GREENBOOT_MAX_BOOT_ATTEMPTS=' /etc/greenboot/greenboot.conf 2>/dev/null || true)"
        for _w in $(seq 1 30); do
            st_h=$(systemctl show -p ActiveState --value greenboot-healthcheck.service 2>/dev/null || true)
            st_g=$(systemctl show -p ActiveState --value greenboot.service 2>/dev/null || true)
            [ "$st_h" != "activating" ] && [ "$st_g" != "activating" ] && break
            sleep 1
        done
        echo "GREENBOOT_HC_STATE=$(systemctl show -p ActiveState,Result --value greenboot-healthcheck.service 2>/dev/null | tr '\\n' ' ' || true)"
        echo "GREENBOOT_SVC_STATE=$(systemctl show -p ActiveState,Result --value greenboot.service 2>/dev/null | tr '\\n' ' ' || true)"
        echo "GREENBOOT_REQ_CORE=$([ -x /usr/lib/greenboot/check/required.d/10_kushagra_core.sh ] && echo 1 || echo 0)"
        echo "GREENBOOT_REQ_GFX=$([ -x /usr/lib/greenboot/check/required.d/20_kushagra_graphics.sh ] && echo 1 || echo 0)"
        S grub2-editenv list 2>&1 || true
        echo "# GRUB_GREENBOOT_END"
        echo "# BOOT_VERITY_END"

        # ----------------------------------------------------------------------
        # 4. swtpm TPM 2.0 + systemd-pcrlock + Recovery QR + kushagra-tpm-unlock
        # ----------------------------------------------------------------------
        echo "# TPM_PCRLOCK_QR_START"
        echo "TPM_DEV_RM=$([ -c /dev/tpmrm0 ] && echo 1 || echo 0)"
        echo "TPM_DEV_0=$([ -c /dev/tpm0 ] && echo 1 || echo 0)"
        echo "TPM_VER_MAJOR=$(cat /sys/class/tpm/tpm0/tpm_version_major 2>/dev/null || true)"
        echo "PCRLOCK_BIN=$([ -x /usr/lib/systemd/systemd-pcrlock ] && echo 1 || echo 0)"
        echo "PCRLOCK_DIR_COUNT=$(find /usr/lib/pcrlock.d -maxdepth 2 -type f 2>/dev/null | wc -l || echo 0)"

        ETC_SNAPSHOT_BEFORE="$(S find /etc -xdev \\( -type f -o -type l \\) 2>/dev/null | sort || true)"
        ETC_RECOVERY_PRE="$(S find /etc -maxdepth 4 \\( -iname '*recovery*' -o -iname '*luks*' -o -iname '*kushagra*key*' \\) 2>/dev/null | sort || true)"
        echo "ETC_RECOVERY_PRE=${ETC_RECOVERY_PRE}"

        echo "# RECOVERY_QR_JSON_START"
        if [ -x /usr/bin/kushagra-recovery-qr ]; then
            kushagra-recovery-qr generate --dry-run --json </dev/null 2>&1
            RECOVERY_QR_RC=$?
        else
            echo "{}"
            RECOVERY_QR_RC=127
        fi
        echo ""
        echo "# RECOVERY_QR_JSON_END"
        echo "RECOVERY_QR_RC=${RECOVERY_QR_RC}"

        ETC_SNAPSHOT_AFTER="$(S find /etc -xdev \\( -type f -o -type l \\) 2>/dev/null | sort || true)"
        ETC_NEW_FILES="$(comm -13 <(printf '%s\\n' "${ETC_SNAPSHOT_BEFORE}") <(printf '%s\\n' "${ETC_SNAPSHOT_AFTER}") | tr '\\n' ',' | sed 's/,$//')"
        echo "ETC_NEW_FILES=${ETC_NEW_FILES}"

        echo "# TPM_UNLOCK_JSON_START"
        if [ -x /usr/bin/kushagra-tpm-unlock ]; then
            kushagra-tpm-unlock status --json </dev/null 2>&1
            TPM_UNLOCK_RC=$?
        else
            echo "{}"
            TPM_UNLOCK_RC=127
        fi
        echo ""
        echo "# TPM_UNLOCK_JSON_END"
        echo "TPM_UNLOCK_RC=${TPM_UNLOCK_RC}"

        echo "# TPM_UNLOCK_POLICY_CHECK_START"
        python3 - <<'PY_TPM_SRC'
        import pathlib, re
        cands = [pathlib.Path("/usr/bin/kushagra-tpm-unlock"), pathlib.Path("/usr/libexec/kushagra-tpm-unlock")]
        found = [p for p in cands if p.is_file()]
        print(f"TPM_UNLOCK_FILES={len(found)}")
        bad_hits = []
        has_pcrlock = False
        for p in found:
            for idx, ln in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                s = ln.strip()
                if not s or s.startswith("#"):
                    continue
                if "systemd-pcrlock" in s or "pcrlock" in s:
                    has_pcrlock = True
                if re.search(r"--tpm2-pcrs(?:\\s*=|\\s+)['\\x22]?7\\+11", s):
                    bad_hits.append(f"{p}:{idx}:{s}")
        print(f"TPM_UNLOCK_HAS_PCRLOCK={1 if has_pcrlock else 0}")
        print(f"TPM_UNLOCK_RAW_7_11_HITS={len(bad_hits)}")
        for b in bad_hits:
            print("BAD_LINE=" + b)
        PY_TPM_SRC
        echo "# TPM_UNLOCK_POLICY_CHECK_END"
        echo "# TPM_PCRLOCK_QR_END"

        # ----------------------------------------------------------------------
        # 5. Voice IndicVoices-R Manifest, NC Exclusion & Benchmark
        # ----------------------------------------------------------------------
        echo "# VOICE_BENCH_START"
        echo "VOICE_BENCH_BIN=$([ -x /usr/bin/kushagra-voice-bench ] && echo 1 || echo 0)"
        echo "VOICE_SOCK_ACT=$(su_run systemctl --user is-active k-ai-voice.socket 2>/dev/null || true)"
        echo "VOICE_SVC_ACT=$(su_run systemctl --user is-active k-ai-voice.service 2>/dev/null || true)"

        echo "# VOICE_MANIFEST_JSON_START"
        python3 - <<'PY_VM'
        import json, pathlib
        p = pathlib.Path("/usr/share/kushagra-os/kai/voice_manifest.json")
        data = json.loads(p.read_text(encoding="utf-8"))
        models = data.get("models", {})
        excluded_pol = [str(x).lower() for x in (data.get("policy") or {}).get("excluded_licenses", [])]
        banned_voices = ["pratham", "priyamvada", "rohan", "bodhan-ai", "indic-transcribe-" + "core"]
        hits = []
        indic_r_ids = []
        nc_models = []
        for mid, info in models.items():
            blob = json.dumps(info).lower()
            for bv in banned_voices:
                if bv in blob or bv in mid.lower():
                    hits.append(f"{mid}:{bv}")
            lic = str(info.get("license", "")).lower()
            if "non-commercial" in lic or "cc-by-nc" in lic or "-nc" in lic:
                nc_models.append(f"{mid}:{lic}")
            if "indicvoices" in mid.lower() or "indicvoices" in blob:
                indic_r_ids.append({"id": mid, "license": info.get("license"), "role": info.get("role")})
        print(json.dumps({
            "indicvoices_slots": indic_r_ids,
            "banned_hits": hits,
            "nc_models": nc_models,
            "excluded_policy": excluded_pol,
            "max_peak_rss_pct_8gb": (data.get("policy") or {}).get("max_peak_rss_pct_8gb"),
        }))
        PY_VM
        echo ""
        echo "# VOICE_MANIFEST_JSON_END"

        echo "# VOICE_BENCH_JSON_START"
        if [ -x /usr/bin/kushagra-voice-bench ]; then
            su_run kushagra-voice-bench --synthetic --json </dev/null 2>&1
            VOICE_BENCH_RC=$?
        else
            echo "{}"
            VOICE_BENCH_RC=127
        fi
        echo ""
        echo "# VOICE_BENCH_JSON_END"
        echo "VOICE_BENCH_RC=${VOICE_BENCH_RC}"
        echo "# VOICE_BENCH_END"

        # ----------------------------------------------------------------------
        # 6. Core System Sanity & kushagra-health-check (0 FAIL)
        # ----------------------------------------------------------------------
        echo "# CORE_SANITY_START"
        echo "# OS_RELEASE_START"
        cat /etc/os-release
        echo ""
        echo "# OS_RELEASE_END"
        echo "SELINUX_ENFORCE=$(getenforce 2>&1 || true)"
        echo "# FAILED_UNITS_START"
        systemctl --failed --no-legend --no-pager 2>&1 || true
        echo "# FAILED_UNITS_END"
        echo "# COREDUMPS_START"
        S coredumpctl list --no-pager 2>&1 | tail -n 10 || true
        echo "# COREDUMPS_END"
        echo "# HEALTH_CHECK_START"
        S kushagra-health-check 2>&1
        HEALTH_CHECK_RC=$?
        echo ""
        echo "# HEALTH_CHECK_END"
        echo "HEALTH_CHECK_RC=${HEALTH_CHECK_RC}"
        echo "# CORE_SANITY_END"

        echo "==V080_SEALED_BOOT_E2E_DONE=="
    """)
    return template.replace("__OOBE_PASS_Q__", pw_q).replace("__TRACK__", track)


def _extract_json_from_block(raw_text: str, label: str) -> dict[str, Any]:
    """Parse JSON object cleanly from serial block output."""
    stripped = raw_text.strip()
    if not stripped:
        raise AssertionError(f"Empty JSON block for {label}")
    try:
        obj = json.loads(stripped)
    except json.JSONDecodeError:
        first = stripped.find("{")
        last = stripped.rfind("}")
        if first == -1 or last <= first:
            raise AssertionError(f"Invalid JSON in {label}:\n{raw_text}")
        obj = json.loads(stripped[first : last + 1])
    if not isinstance(obj, dict):
        raise AssertionError(f"Expected JSON dict for {label}, got {type(obj).__name__}")
    return obj


def _collect_rss_percentages(obj: Any) -> list[float]:
    """Recursively collect RSS percentage measurements (and derived MB/RAM ratios) from JSON."""
    pcts: list[float] = []

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            mb_val = None
            ram_val = None
            for k, v in node.items():
                kl = k.lower()
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    if (
                        ("rss" in kl or "ram" in kl or "peak" in kl or "hwm" in kl)
                        and ("pct" in kl or "percent" in kl)
                        and "budget" not in kl
                        and "max_" not in kl
                        and "limit" not in kl
                    ):
                        pcts.append(float(v))
                    elif kl in ("peak_rss_mb", "rss_mb", "max_rss_mb"):
                        mb_val = float(v)
                    elif kl in ("total_ram_mb", "ram_total_mb", "system_ram_mb", "baseline_ram_mb"):
                        ram_val = float(v)
                else:
                    _walk(v)
            if mb_val is not None and ram_val is not None and ram_val > 0:
                pcts.append((mb_val / ram_val) * 100.0)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(obj)
    return pcts


def _assert_sealed_track(
    body: str,
    track_blk: str,
    dual_blk: str,
    boot_blk: str,
    expected_dualboot: dict[str, str] | None,
) -> None:
    """Assert `--sealed-uki` dual-boot layout, XBOOTLDR GUID, bootctl, loader.conf & composefs/UKI."""
    esp_efi = harness.extract_kv(track_blk, "ESP_EFI_MNT")
    esp_bootefi = harness.extract_kv(track_blk, "ESP_BOOTEFI_MNT")
    boot_fstype = harness.extract_kv(track_blk, "BOOT_FSTYPE")
    boot_parttype = harness.extract_kv(track_blk, "BOOT_PARTTYPE").strip("{}").lower()
    fstab_txt = harness.extract_block(track_blk, "# FSTAB_START", "# FSTAB_END")
    parted_txt = harness.extract_block(track_blk, "# PARTED_START", "# PARTED_END")

    assert esp_efi and "vfat" in esp_efi.lower() and "/efi" in esp_efi, (
        f"Windows ESP must be mounted strictly at /efi (vfat), got: {esp_efi!r}\n{track_blk}"
    )
    assert not esp_bootefi, (
        f"Windows ESP must NEVER be mounted at /boot/efi in --sealed-uki mode, got: {esp_bootefi!r}"
    )
    assert "/efi" in fstab_txt and "/boot/efi" not in fstab_txt, (
        f"/etc/fstab must mount ESP at /efi (never /boot/efi):\n{fstab_txt}"
    )
    assert boot_fstype == "vfat", f"/boot must be VFAT XBOOTLDR, got FSTYPE={boot_fstype!r}\n{track_blk}"
    assert boot_parttype == XBOOTLDR_GUID, (
        f"/boot GPT PARTTYPE must be {XBOOTLDR_GUID}, got {boot_parttype!r}\n{track_blk}"
    )
    assert "bls_boot" in parted_txt.lower(), (
        f"Expected bls_boot flag on XBOOTLDR partition in parted output:\n{parted_txt}"
    )

    if expected_dualboot is not None:
        assert harness.extract_kv(dual_blk, "WIN_ESP_DIR") == "/efi", (
            f"Expected Windows Boot Manager under /efi, got:\n{dual_blk}"
        )
        assert harness.extract_kv(dual_blk, "ACTUAL_MGFW_SHA") == expected_dualboot["ESP_MGFW_SHA"], (
            f"Windows bootmgfw.efi SHA256 mismatch!\n{dual_blk}"
        )
        assert harness.extract_kv(dual_blk, "ACTUAL_BCD_SHA") == expected_dualboot["ESP_BCD_SHA"], (
            f"Windows BCD SHA256 mismatch!\n{dual_blk}"
        )
        assert harness.extract_kv(dual_blk, "ACTUAL_NTFS_MARKER_SHA") == expected_dualboot["NTFS_MARKER_SHA"], (
            f"Windows NTFS marker SHA256 mismatch!\n{dual_blk}"
        )
        assert harness.extract_kv(dual_blk, "ACTUAL_NTFS_PART_SHA") == expected_dualboot["NTFS_PART_SHA"], (
            f"Windows NTFS raw partition SHA256 mismatch!\n{dual_blk}"
        )

    bootctl_status = harness.extract_block(boot_blk, "# BOOTCTL_STATUS_START", "# BOOTCTL_STATUS_END")
    bootctl_list = harness.extract_block(boot_blk, "# BOOTCTL_LIST_START", "# BOOTCTL_LIST_END")
    assert "systemd-boot" in bootctl_status.lower(), (
        f"bootctl status did not report systemd-boot:\n{bootctl_status}"
    )
    assert (
        "windows boot manager" in bootctl_status.lower()
        or "windows boot manager" in bootctl_list.lower()
    ), (
        f"bootctl status/list did not auto-detect Windows Boot Manager:\n"
        f"--- status ---\n{bootctl_status}\n--- list ---\n{bootctl_list}"
    )

    loader_conf = harness.extract_block(boot_blk, "# LOADER_CONF_START", "# LOADER_CONF_END")
    assert re.search(r"^\s*timeout\s+4\b", loader_conf, re.MULTILINE), (
        f"loader.conf missing dual-boot 'timeout 4':\n{loader_conf}"
    )

    uki_raw = harness.extract_block(boot_blk, "# UKI_COMPOSEFS_START", "# UKI_COMPOSEFS_END")
    uki_info = _extract_json_from_block(uki_raw, "UKI_COMPOSEFS")
    efi_files = uki_info.get("efi_files") or []
    xbootldr_ukis = [
        ef for ef in efi_files
        if str(ef.get("path", "")).startswith("/boot/EFI/Linux/")
        and ".linux" in (ef.get("sections") or [])
        and ".cmdline" in (ef.get("sections") or [])
    ]
    assert xbootldr_ukis, (
        f"No signed/valid UKI (.linux + .cmdline) found in XBOOTLDR /boot/EFI/Linux/: {uki_info}"
    )
    esp_ukis = [ef for ef in efi_files if str(ef.get("path", "")).startswith("/efi/EFI/Linux/")]
    assert not esp_ukis, f"UKI images must live on XBOOTLDR /boot, not 100 MiB /efi: {esp_ukis}"

    mounts = uki_info.get("key_mounts") or []
    mount_map = {m.get("target"): m for m in mounts if isinstance(m, dict)}
    assert (mount_map.get("/efi") or {}).get("fstype") == "vfat", f"/efi mount missing/wrong: {mounts}"
    assert (mount_map.get("/boot") or {}).get("fstype") == "vfat", f"/boot mount missing/wrong: {mounts}"
    assert "/usr" in mount_map or "/" in mount_map, f"Root/usr mount info missing: {mounts}"
    bootc_blk = harness.extract_block(boot_blk, "# BOOTC_STATUS_START", "# BOOTC_STATUS_END")
    assert "kushagra-os" in bootc_blk and '"booted"' in bootc_blk, (
        f"bootc status missing booted kushagra-os deployment:\n{bootc_blk}"
    )
    uki_blob = json.dumps(uki_info).lower()
    assert "composefs" in uki_blob or "verity" in uki_blob or "composefs" in bootc_blk.lower(), (
        f"composefs/verity status missing in UKI/mount/bootc inspection: {uki_info}"
    )


def _assert_grub_track(
    track_blk: str,
    dual_blk: str,
    boot_blk: str,
    expected_dualboot: dict[str, str] | None,
) -> None:
    """Assert default GRUB2 + ostree + greenboot-rs non-regression track."""
    esp_bootefi = harness.extract_kv(track_blk, "ESP_BOOTEFI_MNT")
    boot_fstype = harness.extract_kv(track_blk, "BOOT_FSTYPE")
    assert boot_fstype == "ext4", f"Default GRUB2 track expects ext4 /boot, got {boot_fstype!r}"
    assert esp_bootefi and "vfat" in esp_bootefi.lower(), (
        f"Default GRUB2 track expects /boot/efi vfat ESP, got {esp_bootefi!r}"
    )

    if expected_dualboot is not None:
        assert harness.extract_kv(dual_blk, "ACTUAL_MGFW_SHA") == expected_dualboot["ESP_MGFW_SHA"], (
            f"GRUB2 track Windows bootmgfw.efi SHA256 mismatch!\n{dual_blk}"
        )
        assert harness.extract_kv(dual_blk, "ACTUAL_BCD_SHA") == expected_dualboot["ESP_BCD_SHA"], (
            f"GRUB2 track Windows BCD SHA256 mismatch!\n{dual_blk}"
        )
        assert harness.extract_kv(dual_blk, "ACTUAL_NTFS_MARKER_SHA") == expected_dualboot["NTFS_MARKER_SHA"], (
            f"GRUB2 track Windows NTFS marker SHA256 mismatch!\n{dual_blk}"
        )
        assert harness.extract_kv(dual_blk, "ACTUAL_NTFS_PART_SHA") == expected_dualboot["NTFS_PART_SHA"], (
            f"GRUB2 track Windows NTFS partition SHA256 mismatch!\n{dual_blk}"
        )

    bootc_blk = harness.extract_block(boot_blk, "# BOOTC_STATUS_START", "# BOOTC_STATUS_END")
    assert "kushagra-os" in bootc_blk and '"booted"' in bootc_blk and "ostree" in bootc_blk.lower(), (
        f"Default GRUB2 track missing booted ostree deployment:\n{bootc_blk}"
    )

    gb_blk = harness.extract_block(boot_blk, "# GRUB_GREENBOOT_START", "# GRUB_GREENBOOT_END")
    assert harness.extract_kv(gb_blk, "GRUB_CFG_EXISTS") == "1", f"Missing /boot/grub2/grub.cfg:\n{gb_blk}"
    if expected_dualboot is not None:
        assert harness.extract_kv(gb_blk, "GRUB_CUSTOM_CFG_EXISTS") == "1" and "Windows Boot Manager" in gb_blk, (
            f"Missing dual-boot custom.cfg Windows Boot Manager entry:\n{gb_blk}"
        )
    assert "GREENBOOT_MAX_BOOT_ATTEMPTS=2" in gb_blk, f"Missing GREENBOOT_MAX_BOOT_ATTEMPTS=2:\n{gb_blk}"
    assert harness.extract_kv(gb_blk, "GREENBOOT_REQ_CORE") == "1", f"Missing 10_kushagra_core.sh:\n{gb_blk}"
    assert harness.extract_kv(gb_blk, "GREENBOOT_REQ_GFX") == "1", f"Missing 20_kushagra_graphics.sh:\n{gb_blk}"
    assert "boot_success=1" in gb_blk, f"greenboot-rs did not mark boot_success=1:\n{gb_blk}"


def _assert_no_nc_license_in_bench(obj: Any) -> None:
    """Walk benchmark JSON ensuring no benchmarked/installed model uses an NC license."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = k.lower()
            if kl == "license" and isinstance(v, str):
                vl = v.lower()
                assert "cc-by-nc" not in vl and "non-commercial" not in vl and "-nc" not in vl, (
                    f"Non-Commercial license detected in benchmark model: {v!r}"
                )
            elif kl not in ("excluded_licenses", "policy", "excluded"):
                _assert_no_nc_license_in_bench(v)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_nc_license_in_bench(item)


def assert_guest_output(
    out: str,
    vt_banner: str,
    expected_track: str = "auto",
    expected_dualboot: dict[str, str] | None = None,
) -> str:
    """Validate all v0.8.0 track, TPM2/pcrlock/QR, Voice IndicVoices-R & health assertions."""
    assert "tty=/dev/pts/" in vt_banner and "vt=3" in vt_banner, (
        f"Expected kmscon pts + XDG_VTNR=3 on tty3, got: {vt_banner!r}"
    )

    body = harness.extract_block(out, "==V080_SEALED_BOOT_E2E_START==", "==V080_SEALED_BOOT_E2E_DONE==")
    track_blk = harness.extract_block(body, "# TRACK_LAYOUT_START", "# TRACK_LAYOUT_END")
    dual_blk = harness.extract_block(body, "# DUALBOOT_PRESERVE_START", "# DUALBOOT_PRESERVE_END")
    boot_blk = harness.extract_block(body, "# BOOT_VERITY_START", "# BOOT_VERITY_END")

    detected_track = harness.extract_kv(track_blk, "DETECTED_TRACK")
    active_track = detected_track if expected_track == "auto" else expected_track
    assert active_track in ("sealed", "grub"), f"Unknown boot track: {active_track!r}"
    if expected_track != "auto":
        assert detected_track == expected_track, (
            f"Expected boot track {expected_track!r}, detected {detected_track!r}\n{track_blk}"
        )

    if active_track == "sealed":
        _assert_sealed_track(body, track_blk, dual_blk, boot_blk, expected_dualboot)
    else:
        _assert_grub_track(track_blk, dual_blk, boot_blk, expected_dualboot)

    # 2. swtpm TPM 2.0 + systemd-pcrlock + Recovery QR + kushagra-tpm-unlock
    tpm_blk = harness.extract_block(body, "# TPM_PCRLOCK_QR_START", "# TPM_PCRLOCK_QR_END")
    assert harness.extract_kv(tpm_blk, "TPM_DEV_RM") == "1", (
        f"/dev/tpmrm0 missing inside VM with swtpm attached:\n{tpm_blk}"
    )
    assert harness.extract_kv(tpm_blk, "TPM_VER_MAJOR") == "2", (
        f"Expected TPM version major 2, got:\n{tpm_blk}"
    )
    assert harness.extract_kv(tpm_blk, "PCRLOCK_BIN") == "1", (
        f"/usr/lib/systemd/systemd-pcrlock missing:\n{tpm_blk}"
    )
    assert harness.extract_kv(tpm_blk, "RECOVERY_QR_RC") == "0", (
        f"kushagra-recovery-qr generate --dry-run --json failed:\n{tpm_blk}"
    )
    qr_json = _extract_json_from_block(
        harness.extract_block(tpm_blk, "# RECOVERY_QR_JSON_START", "# RECOVERY_QR_JSON_END"),
        "kushagra-recovery-qr",
    )
    if "dry_run" in qr_json:
        assert qr_json["dry_run"] is True, f"kushagra-recovery-qr dry_run mismatch: {qr_json}"
    assert not harness.extract_kv(tpm_blk, "ETC_NEW_FILES"), (
        f"kushagra-recovery-qr --dry-run created files in /etc:\n{tpm_blk}"
    )
    assert not harness.extract_kv(tpm_blk, "ETC_RECOVERY_PRE"), (
        f"Pre-existing recovery key files found in /etc:\n{tpm_blk}"
    )

    assert harness.extract_kv(tpm_blk, "TPM_UNLOCK_RC") == "0", (
        f"kushagra-tpm-unlock status --json failed:\n{tpm_blk}"
    )
    tpm_unlock_json = _extract_json_from_block(
        harness.extract_block(tpm_blk, "# TPM_UNLOCK_JSON_START", "# TPM_UNLOCK_JSON_END"),
        "kushagra-tpm-unlock",
    )
    assert tpm_unlock_json, f"Empty JSON from kushagra-tpm-unlock status --json"
    policy_blk = harness.extract_block(tpm_blk, "# TPM_UNLOCK_POLICY_CHECK_START", "# TPM_UNLOCK_POLICY_CHECK_END")
    assert int(harness.extract_kv(policy_blk, "TPM_UNLOCK_FILES") or "0") >= 1, (
        f"kushagra-tpm-unlock binary missing:\n{policy_blk}"
    )
    assert harness.extract_kv(policy_blk, "TPM_UNLOCK_RAW_7_11_HITS") == "0", (
        f"kushagra-tpm-unlock binds raw --tpm2-pcrs=7+11 (FORBIDDEN):\n{policy_blk}"
    )
    assert harness.extract_kv(policy_blk, "TPM_UNLOCK_HAS_PCRLOCK") == "1", (
        f"kushagra-tpm-unlock missing systemd-pcrlock integration:\n{policy_blk}"
    )

    # 3. Voice IndicVoices-R Benchmark + NC Exclusion
    voice_blk = harness.extract_block(body, "# VOICE_BENCH_START", "# VOICE_BENCH_END")
    assert harness.extract_kv(voice_blk, "VOICE_BENCH_BIN") == "1", (
        f"/usr/bin/kushagra-voice-bench missing:\n{voice_blk}"
    )
    assert harness.extract_kv(voice_blk, "VOICE_SOCK_ACT") == "active", (
        f"k-ai-voice.socket not active:\n{voice_blk}"
    )
    assert harness.extract_kv(voice_blk, "VOICE_SVC_ACT") == "inactive", (
        f"k-ai-voice.service must remain 0 MB inactive at idle:\n{voice_blk}"
    )

    vm_json = _extract_json_from_block(
        harness.extract_block(voice_blk, "# VOICE_MANIFEST_JSON_START", "# VOICE_MANIFEST_JSON_END"),
        "voice_manifest_check",
    )
    assert not vm_json.get("banned_hits"), f"Banned voice tokens found in manifest: {vm_json}"
    assert not vm_json.get("nc_models"), f"Non-Commercial license models in manifest: {vm_json}"
    indic_slots = vm_json.get("indicvoices_slots") or []
    assert any("cc-by-4.0" in str(s.get("license", "")).lower() for s in indic_slots), (
        f"Missing CC-BY-4.0 IndicVoices-R slot in voice_manifest.json: {vm_json}"
    )

    assert harness.extract_kv(voice_blk, "VOICE_BENCH_RC") == "0", (
        f"kushagra-voice-bench --synthetic --json failed:\n{voice_blk}"
    )
    bench_raw = harness.extract_block(voice_blk, "# VOICE_BENCH_JSON_START", "# VOICE_BENCH_JSON_END")
    bench_json = _extract_json_from_block(bench_raw, "kushagra-voice-bench")
    bench_low = json.dumps(bench_json).lower()
    for tok in BANNED_VOICE_TOKENS:
        assert tok not in bench_low, f"Banned NC voice token {tok!r} in benchmark output: {bench_raw}"
    _assert_no_nc_license_in_bench(bench_json)
    rss_pcts = _collect_rss_percentages(bench_json)
    assert rss_pcts, f"kushagra-voice-bench JSON missing RSS percentage metric: {bench_raw}"
    assert all(0.0 <= pct < 71.0 for pct in rss_pcts), (
        f"Voice benchmark RSS exceeded 71% budget: {rss_pcts} in {bench_raw}"
    )

    # 4. Core System Sanity & kushagra-health-check (0 FAIL)
    core_blk = harness.extract_block(body, "# CORE_SANITY_START", "# CORE_SANITY_END")
    os_rel = harness.extract_block(core_blk, "# OS_RELEASE_START", "# OS_RELEASE_END")
    assert "VERSION_ID=45" in os_rel or 'VERSION_ID="45"' in os_rel, f"Missing VERSION_ID=45:\n{os_rel}"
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

    hc_blk = harness.extract_block(core_blk, "# HEALTH_CHECK_START", "# HEALTH_CHECK_END")
    assert harness.extract_kv(core_blk, "HEALTH_CHECK_RC") == "0", (
        f"kushagra-health-check exited non-zero:\n{hc_blk}"
    )
    assert "FAIL: 0" in hc_blk, f"kushagra-health-check did not report FAIL: 0:\n{hc_blk}"

    return active_track


def _open_live_konsole(q: harness.QMP, ser: pathlib.Path, work: pathlib.Path, arts: pathlib.Path) -> None:
    """Open Konsole on the LiveCD Plasma desktop and validate /dev/ttyS0 output."""
    for attempt in range(3):
        q.release_mods()
        if attempt == 0:
            q.keys(["ctrl", "alt", "t"], after_sec=3.0)
        elif attempt == 1:
            q.click(32, 775, 1280, 800)
            time.sleep(2.0)
            q.slow_type("konsole\n")
            time.sleep(5.0)
        else:
            q.keys(["alt", "f2"], after_sec=1.5)
            q.slow_type("konsole\n")
            time.sleep(5.0)
        q.click(640, 400, 1280, 800)
        time.sleep(0.5)
        base = ser.stat().st_size if ser.exists() else 0
        q.slow_type("sudo chmod 666 /dev/ttyS0 && echo V080_LIVE_KONSOLE_OK >/dev/ttyS0\n")
        for _ in range(15):
            time.sleep(1.0)
            if "V080_LIVE_KONSOLE_OK" in harness._safe_read_serial_tail(ser, base):
                return
    fail_png = work / "v080_live_konsole_fail.png"
    q.screendump(fail_png)
    shutil.copy2(fail_png, arts / "v080_live_konsole_fail.png")
    raise RuntimeError("Failed to open LiveCD Konsole via Kickoff/KRunner")


def run_live_sealed_install(
    iso: pathlib.Path,
    work: pathlib.Path,
    arts: pathlib.Path,
    disk: pathlib.Path,
    vars_fd: pathlib.Path,
    tpm_state_dir: pathlib.Path,
    accel: str,
    smp: int,
    ram_mb: int,
) -> int:
    """Boot LiveCD offline with swtpm attached, assert zero-text silent boot, and run --sealed-uki install."""
    print("=== [v080 Sealed Track] Offline LiveCD + swtpm + --sealed-uki Dual-Boot Install ===", flush=True)
    if not iso.is_file():
        raise FileNotFoundError(f"ISO not found: {iso}")

    ser = work / "sealed_live_serial.log"
    err = work / "sealed_live_err.log"
    proc, port = start_qemu_with_swtpm(
        work,
        "live",
        disk,
        vars_fd,
        ser,
        err,
        tpm_state_dir=tpm_state_dir,
        tpm_log_name="sealed_live_swtpm.log",
        iso_path=iso,
        accel=accel,
        ram_mb=ram_mb,
        smp=smp,
        offline=True,
    )
    max_green = 0
    try:
        t0 = time.time()
        wel = work / "v080_sealed_live_welcome.png"
        btn = None
        while time.time() - t0 < 600:
            time.sleep(4)
            q = harness.QMP(work, port)
            try:
                q.screendump(wel)
            finally:
                q.close()
            st = harness.check_text_console_pixels(wel)
            max_green = max(max_green, st["green_ok_pixels"])
            btn = harness.find_orange_box(wel, 220, 578, 595, 625, min_pixels=40)
            if btn:
                shutil.copy2(wel, arts / "v080_sealed_live_kinstaller.png")
                print(f"V080_LIVECD_READY sec={int(time.time() - t0)} max_green={max_green}", flush=True)
                break
        if not btn:
            raise RuntimeError("K-Installer Welcome screen did not appear on LiveCD")
        assert max_green == 0, f"Silent boot leaked {max_green} systemd [OK] pixels!"

        # Switch to Try Live Desktop cleanly (right card has 2 bullets so button sits around y=564)
        try_ys: list[int] = []
        with harness.Image.open(wel) as raw_w:
            rgb_w = raw_w.convert("RGB")
            px_w = rgb_w.load()
            for yy in range(515, 615):
                bright = sum(1 for xx in range(700, 1040, 2) if sum(px_w[xx, yy]) > 140)
                if bright > 50:
                    try_ys.append(yy)
        try_y = (min(try_ys) + max(try_ys)) // 2 if try_ys else 564
        for attempt_y in (try_y, 564, 570):
            q = harness.QMP(work, port)
            try:
                q.click(870, attempt_y, 1280, 800)
            finally:
                q.close()
            time.sleep(3.5)
            q = harness.QMP(work, port)
            try:
                q.screendump(wel)
            finally:
                q.close()
            if not harness.find_orange_box(wel, 220, 578, 595, 625, min_pixels=40):
                break

        live_desktop_png = work / "v080_live_desktop.png"
        harness.wait_plasma_desktop(work, port, live_desktop_png, timeout_sec=180, stable_sec=2.0)

        q = harness.QMP(work, port)
        try:
            _open_live_konsole(q, ser, work, arts)
            install_script = build_live_sealed_install_script()
            out = harness.run_vt_script(q, ser, install_script, "==V080_SEALED_INSTALL_DONE==", timeout_sec=7200)
            (work / "sealed_install_serial.txt").write_text(out, encoding="utf-8")
            print(out, flush=True)
            q.slow_type("sudo sync && sudo poweroff\n")
            proc.wait(timeout=90)
        finally:
            q.close()
    finally:
        stop_qemu_with_swtpm(proc)

    inst_blk = harness.extract_block(out, "==V080_SEALED_INSTALL_START==", "==V080_SEALED_INSTALL_DONE==")
    assert harness.extract_kv(inst_blk, "SEALED_DEPLOY_EXISTS") == "1", (
        f"Missing /usr/share/kushagra-os/installer/sealed_deploy.py on LiveCD:\n{inst_blk}"
    )
    assert harness.extract_kv(inst_blk, "TPM_DEV_LIVE") == "1", (
        f"/dev/tpmrm0 missing during LiveCD install with swtpm attached:\n{inst_blk}"
    )
    assert harness.extract_kv(inst_blk, "TARGET_PREP_RC") == "0", (
        f"Dual-boot storage scan/validation failed:\n{inst_blk}"
    )
    assert harness.extract_kv(inst_blk, "SEALED_INSTALL_RC") == "0", (
        f"--sealed-uki installation failed:\n{inst_blk}"
    )
    return max_green


def run_boot_and_verify_guest(
    work: pathlib.Path,
    arts: pathlib.Path,
    disk: pathlib.Path,
    vars_fd: pathlib.Path,
    tpm_state_dir: pathlib.Path,
    args: argparse.Namespace,
    track_label: str,
    expected_track: str,
    expected_dualboot: dict[str, str] | None,
    offline: bool,
    capture_boot_menu: bool = False,
) -> str:
    """Boot installed system with swtpm attached, run kmscon tty3 verification script, and assert."""
    net_label = "offline (-nic none)" if offline else "passt/user network"
    print(f"=== [v080 {track_label}] Booting with swtpm TPM 2.0 ({net_label}) ===", flush=True)

    ser = work / f"{track_label}_serial.log"
    err = work / f"{track_label}_err.log"
    proc, port = start_qemu_with_swtpm(
        work,
        "disk",
        disk,
        vars_fd,
        ser,
        err,
        tpm_state_dir=tpm_state_dir,
        tpm_log_name=f"{track_label}_swtpm.log",
        accel=args.accel,
        ram_mb=args.ram_mb,
        smp=args.smp,
        offline=offline,
    )
    try:
        if capture_boot_menu:
            menu_frame = work / f"{track_label}_boot_menu.png"
            t0 = time.time()
            while time.time() - t0 < 14.0:
                time.sleep(1.0)
                q = harness.QMP(work, port)
                try:
                    q.screendump(menu_frame)
                finally:
                    q.close()
                st = harness.check_text_console_pixels(menu_frame)
                if st["console_glyph_pixels"] >= 60 and st["green_ok_pixels"] == 0:
                    shutil.copy2(menu_frame, arts / f"v080_{track_label}_boot_menu.png")
                    break

        frame = work / f"{track_label}_desktop.png"
        desktop_green = harness.wait_plasma_desktop(work, port, frame, timeout_sec=420, stable_sec=5.0)
        shutil.copy2(frame, arts / f"v080_{track_label}_desktop.png")
        print(f"V080_{track_label.upper()}_DESKTOP_READY green_ok_pixels={desktop_green}", flush=True)

        q = harness.QMP(work, port)
        try:
            vt_banner = harness.vt_login(q, ser, OOBE_USER, OOBE_PASS, vt=3)
            script = build_guest_verification_script(track=expected_track)
            out = harness.run_vt_script(
                q, ser, script, "==V080_SEALED_BOOT_E2E_DONE==", timeout_sec=300,
            )
            (work / f"{track_label}_telemetry.txt").write_text(out, encoding="utf-8")
            (arts / f"v080_{track_label}_telemetry.txt").write_text(out, encoding="utf-8")
            print(out, flush=True)
            harness.poweroff_vm(q, proc)
        finally:
            q.close()
    finally:
        stop_qemu_with_swtpm(proc)

    return assert_guest_output(
        out,
        vt_banner,
        expected_track=expected_track,
        expected_dualboot=expected_dualboot,
    )


def _run_iso_dualboot_track(
    args: argparse.Namespace,
    work: pathlib.Path,
    arts: pathlib.Path,
    track_name: str,
    install_fn: Any,
    capture_boot_menu: bool,
) -> None:
    """Shared dual-boot ISO install -> OOBE -> Boot 2 verify pipeline with swtpm state cloning."""
    t_work = work / f"{track_name}_track"
    t_work.mkdir(parents=True, exist_ok=True)
    iso_path = pathlib.Path(args.iso).resolve()

    post_disk = t_work / f"v080_{track_name}_postinstall.qcow2"
    post_vars = t_work / f"ovmf_vars_{track_name}_postinstall.fd"
    post_tpm = t_work / f"swtpm_{track_name}_postinstall"
    expected_json = t_work / "dualboot_expected.json"

    if args.skip_install and post_disk.is_file() and post_vars.is_file() and expected_json.is_file():
        print(f"=== [v080 {track_name}] Reusing post-install disk: {post_disk} ===", flush=True)
    else:
        if post_tpm.exists():
            shutil.rmtree(post_tpm)
        post_tpm.mkdir(parents=True, exist_ok=True)
        expected_json = prepare_windows_dualboot_disk(t_work, post_disk, post_vars)
        install_fn(iso_path, t_work / "install", arts, post_disk, post_vars, post_tpm)

    expected_dualboot = json.loads(expected_json.read_text(encoding="utf-8"))

    oobe_disk = t_work / f"v080_{track_name}_oobe.qcow2"
    oobe_vars = t_work / f"ovmf_vars_{track_name}_oobe.fd"
    oobe_tpm = t_work / f"swtpm_{track_name}_oobe"
    if args.skip_oobe and oobe_disk.is_file() and oobe_vars.is_file():
        print(f"=== [v080 {track_name}] Reusing OOBE disk: {oobe_disk} ===", flush=True)
    else:
        harness.create_cow_overlay(post_disk, oobe_disk, post_vars, oobe_vars)
        copy_tpm_state_dir(post_tpm, oobe_tpm)
        with patch_harness_swtpm(oobe_tpm, f"{track_name}_boot1"):
            harness.run_boot1_oobe(
                t_work / "boot1",
                arts,
                oobe_disk,
                oobe_vars,
                args.accel,
                args.smp,
                args.ram_mb,
                f"v080_{track_name}",
                verify_kmscon_ttys=True,
            )

    verify_work = t_work / "verify"
    verify_disk = verify_work / f"v080_{track_name}_verify.qcow2"
    verify_vars = verify_work / f"ovmf_vars_{track_name}_verify.fd"
    verify_tpm = verify_work / f"swtpm_{track_name}_verify"
    harness.create_cow_overlay(oobe_disk, verify_disk, oobe_vars, verify_vars)
    copy_tpm_state_dir(oobe_tpm, verify_tpm)

    run_boot_and_verify_guest(
        verify_work,
        arts,
        verify_disk,
        verify_vars,
        verify_tpm,
        args,
        track_label=track_name,
        expected_track=track_name,
        expected_dualboot=expected_dualboot,
        offline=not args.network,
        capture_boot_menu=capture_boot_menu,
    )


def run_sealed_uki_track(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> None:
    """Track 1: Fresh `--sealed-uki` dual-boot install + swtpm + XBOOTLDR + pcrlock/QR + voice bench."""
    def _do_install(iso_p, inst_work, inst_arts, disk_p, vars_p, tpm_p):
        run_live_sealed_install(iso_p, inst_work, inst_arts, disk_p, vars_p, tpm_p, args.accel, args.smp, args.ram_mb)

    _run_iso_dualboot_track(args, work, arts, "sealed", _do_install, capture_boot_menu=True)
    print("V080_SEALED_TRACK_PASS", flush=True)


def run_grub_nonregression_track(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> None:
    """Track 2: Default GRUB2 + ostree + greenboot-rs dual-boot non-regression verification."""
    def _do_install(iso_p, inst_work, inst_arts, disk_p, vars_p, tpm_p):
        with patch_harness_swtpm(tpm_p, "grub_install"):
            harness.run_live_install(
                iso_p, inst_work, inst_arts, disk_p, vars_p, args.accel, args.smp, args.ram_mb, "v080_grub",
            )

    _run_iso_dualboot_track(args, work, arts, "grub", _do_install, capture_boot_menu=False)
    print("V080_GRUB_NONREGRESSION_PASS", flush=True)


def run_existing_disk_verification(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> None:
    """Verify an existing OOBE-completed `--disk` image over CoW overlay with swtpm attached."""
    base_disk = pathlib.Path(args.disk).resolve()
    if not base_disk.is_file():
        raise FileNotFoundError(f"Provided --disk image not found: {base_disk}")
    base_vars = resolve_vars_for_disk(base_disk, args.vars)

    expected_dualboot = None
    for cand in (base_disk.parent / "dualboot_expected.json", work / "dualboot_expected.json"):
        if cand.is_file():
            expected_dualboot = json.loads(cand.read_text(encoding="utf-8"))
            break

    verify_work = work / "disk_verify"
    verify_disk = verify_work / "v080_disk_verify.qcow2"
    verify_vars = verify_work / "ovmf_vars_verify.fd"
    verify_tpm = verify_work / "swtpm_disk_verify"
    harness.create_cow_overlay(base_disk, verify_disk, base_vars, verify_vars)
    if verify_tpm.exists():
        shutil.rmtree(verify_tpm)
    verify_tpm.mkdir(parents=True, exist_ok=True)

    expected_track = "auto" if args.track == "both" else args.track
    offline = not args.network
    detected = run_boot_and_verify_guest(
        verify_work,
        arts,
        verify_disk,
        verify_vars,
        verify_tpm,
        args,
        track_label="disk_verify",
        expected_track=expected_track,
        expected_dualboot=expected_dualboot,
        offline=offline,
        capture_boot_menu=False,
    )
    print(f"V080_DISK_VERIFY_PASS track={detected}", flush=True)


def main() -> int:
    default_accel = "whpx" if harness.IS_WINDOWS else ("kvm" if os.path.exists("/dev/kvm") else "tcg")
    ap = argparse.ArgumentParser(
        description="Kushagra OS v0.8.0 (Sealed Verified Boot, XBOOTLDR, swtpm TPM2 & IndicVoices-R) E2E Suite",
    )
    ap.add_argument("--accel", default=default_accel, choices=["kvm", "tcg", "whpx"])
    ap.add_argument("--iso", default=str(resolve_default_v080_iso()))
    ap.add_argument("--disk", default="", help="Optional path to an OOBE-completed qcow2 image (uses CoW overlay).")
    ap.add_argument("--vars", default="", help="Optional path to OVMF vars .fd matching --disk.")
    ap.add_argument("--work-dir", default=str(REPO_ROOT / "build" / "v0.8.0_qemu"))
    ap.add_argument("--artifacts-dir", default="")
    ap.add_argument("--skip-install", action="store_true")
    ap.add_argument("--skip-oobe", action="store_true")
    ap.add_argument("--track", default="both", choices=["both", "sealed", "grub"])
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

    if args.disk:
        run_existing_disk_verification(args, work, arts)
    else:
        if args.track in ("both", "sealed"):
            run_sealed_uki_track(args, work, arts)
        if args.track in ("both", "grub"):
            run_grub_nonregression_track(args, work, arts)

    print("V080_SEALED_BOOT_E2E_PASS", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
