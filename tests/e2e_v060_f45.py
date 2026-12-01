#!/usr/bin/env python3
"""Standalone deterministic QEMU/OVMF E2E verification harness for Kushagra OS v0.6.0 (Fedora 45).

Supports `--accel kvm|tcg|whpx`, `--iso`, and `--gate 1..6|all`:
- Gate 1: Offline (-nic none) LiveCD zero-text silent boot + native bootc install (KushagraOS-45.iso)
- Gate 2: Boot 1 OOBE (weak 'abcd' rejection + PAM 'Kushagra@2026!') + kmscon (pts + XDG_VTNR)
          + tty5 fbcon rescue + Boot 2 Fedora 45 / ksecretd / Podman 6 / BadUSB / health telemetry
- Gate 3: Dual-boot simulated 100 MiB Windows ESP + NTFS byte-identical preservation & GRUB custom.cfg
- Gate 4: Offline Voice (k-ai-voice socket 0 MB idle, Silero VAD, unload) + Local Semantic RAG
          (k-ai-ragd, Baloo lock, 0600 rag.sqlite, Devanagari FTS5) + k-ai-broker / k-ai-drawer
- Gate 5: greenboot-rs automatic rollback on 99_force_fail.sh -> kushagra-os:45 ORIG_CSUM + boot_success=1
- Gate 6: flathub-verified + fwupd + registry pull mirror fallback + Kushagra-DX :45 (code/brew/podman)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import pathlib
import re
import shlex
import shutil
import socket
import subprocess
import sys
import textwrap
import time
import zlib
from typing import Any
from PIL import Image

IS_WINDOWS = os.name == "nt"
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
OOBE_USER = "kushagrasharma"
OOBE_FULL_NAME = "Kushagra Sharma"
OOBE_WEAK_PASS = "abcd"
OOBE_PASS = "Kushagra@2026!"
GHCR_OWNER = os.environ.get("KUSHAGRA_GHCR_OWNER", "sgunjan2302-hash")

CHAR_MAP = {
    " ": "spc", "-": "minus", "=": "equal", "/": "slash", ".": "dot",
    ",": "comma", ":": "shift+semicolon", ";": "semicolon", "_": "shift+minus",
    "\n": "ret", "|": "shift+backslash", ">": "shift+dot", "<": "shift+comma",
    "'": "apostrophe", '"': "shift+apostrophe", "!": "shift+1", "@": "shift+2",
    "#": "shift+3", "$": "shift+4", "%": "shift+5", "^": "shift+6",
    "&": "shift+7", "*": "shift+8", "(": "shift+9", ")": "shift+0",
    "+": "shift+equal", "~": "shift+grave_accent", "`": "grave_accent",
    "?": "shift+slash", "[": "bracket_left", "]": "bracket_right",
    "{": "shift+bracket_left", "}": "shift+bracket_right", "\\": "backslash",
}


def resolve_qemu_paths() -> tuple[pathlib.Path, pathlib.Path, pathlib.Path, pathlib.Path]:
    """Locate QEMU binaries and OVMF firmware cleanly across WSL2 Linux and Windows."""
    qemu_dir = REPO_ROOT / "build" / "qemu"
    if IS_WINDOWS:
        qbin = qemu_dir / "qemu-system-x86_64.exe"
        qimg = qemu_dir / "qemu-img.exe"
        ovmf_code = qemu_dir / "share" / "edk2-x86_64-code.fd"
        ovmf_vars = qemu_dir / "share" / "edk2-i386-vars.fd"
        return qbin, qimg, ovmf_code, ovmf_vars

    qbin = pathlib.Path(shutil.which("qemu-system-x86_64") or "/usr/bin/qemu-system-x86_64")
    qimg = pathlib.Path(shutil.which("qemu-img") or "/usr/bin/qemu-img")

    code_cands = [
        pathlib.Path("/usr/share/OVMF/OVMF_CODE_4M.fd"),
        pathlib.Path("/usr/share/OVMF/OVMF_CODE.fd"),
        pathlib.Path("/usr/share/edk2/ovmf/OVMF_CODE.fd"),
        qemu_dir / "share" / "edk2-x86_64-code.fd",
    ]
    vars_cands = [
        pathlib.Path("/usr/share/OVMF/OVMF_VARS_4M.fd"),
        pathlib.Path("/usr/share/OVMF/OVMF_VARS.fd"),
        pathlib.Path("/usr/share/edk2/ovmf/OVMF_VARS.fd"),
        qemu_dir / "share" / "edk2-i386-vars.fd",
    ]
    ovmf_code = next((p for p in code_cands if p.is_file()), code_cands[0])
    ovmf_vars = next((p for p in vars_cands if p.is_file()), vars_cands[0])
    return qbin, qimg, ovmf_code, ovmf_vars


def resolve_default_iso() -> pathlib.Path:
    cands = [
        REPO_ROOT / "build" / "v0.6.0" / "KushagraOS-45.iso",
        REPO_ROOT / "build" / "KushagraOS-45.iso",
        REPO_ROOT / "KushagraOS-45.iso",
    ]
    return next((p for p in cands if p.is_file()), cands[0])


def ensure_zero_stale_qemu() -> None:
    """Assert zero leftover qemu-system-x86_64 processes before starting any gate."""
    if IS_WINDOWS:
        res = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-Process qemu-system-x86_64 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    else:
        res = subprocess.run(
            ["pgrep", "-x", "qemu-system-x86_64"],
            capture_output=True,
            text=True,
            check=False,
        )
    pids = [ln.strip() for ln in res.stdout.splitlines() if ln.strip().isdigit()]
    if pids:
        raise RuntimeError(f"Refused to start: stale QEMU process(es) still running: {pids}")


def pick_unused_port(start: int = 4460, end: int = 4520) -> int:
    """Bind an ephemeral probe to find an unused local TCP port."""
    for port in range(start, end + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"No free TCP port in {start}..{end}")


class QMP:
    """Minimal QMP client supporting screenshots, tablet clicks, and slow USB keyboard typing."""

    def __init__(self, work_dir: pathlib.Path, port: int, host: str = "127.0.0.1"):
        self.work_dir = pathlib.Path(work_dir)
        self.port = port
        self.sock = socket.create_connection((host, port), timeout=15)
        self.f = self.sock.makefile("r", encoding="utf-8")
        self._recv()
        self.cmd("qmp_capabilities")

    def _recv(self) -> dict[str, Any]:
        while True:
            line = self.f.readline()
            if not line:
                raise EOFError("QMP closed")
            msg = json.loads(line)
            if "event" not in msg:
                return msg

    def cmd(self, execute: str, arguments: dict[str, Any] | None = None) -> Any:
        payload: dict[str, Any] = {"execute": execute}
        if arguments is not None:
            payload["arguments"] = arguments
        self.sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
        res = self._recv()
        if "error" in res:
            raise RuntimeError(f"QMP error {execute}: {res['error']}")
        return res.get("return")

    def screendump(self, out_png: pathlib.Path) -> tuple[int, int]:
        out_png = pathlib.Path(out_png)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        ppm = self.work_dir / f"tmp_screen_{self.port}.ppm"
        if ppm.exists():
            ppm.unlink()
        self.cmd("screendump", {"filename": str(ppm)})
        for _ in range(30):
            if ppm.exists() and ppm.stat().st_size > 100:
                break
            time.sleep(0.1)
        with Image.open(ppm) as img:
            img.save(out_png)
            return img.size

    def click(self, px: int, py: int, w: int, h: int) -> None:
        ax = max(0, min(32767, int(round(px * 32767.0 / w))))
        ay = max(0, min(32767, int(round(py * 32767.0 / h))))
        ax_j = min(32767, ax + 32)
        self.cmd(
            "input-send-event",
            {
                "events": [
                    {"type": "abs", "data": {"axis": "x", "value": ax_j}},
                    {"type": "abs", "data": {"axis": "y", "value": ay}},
                ]
            },
        )
        time.sleep(0.35)
        self.cmd(
            "input-send-event",
            {
                "events": [
                    {"type": "abs", "data": {"axis": "x", "value": ax}},
                    {"type": "abs", "data": {"axis": "y", "value": ay}},
                ]
            },
        )
        time.sleep(0.35)
        self.cmd("input-send-event", {"events": [{"type": "btn", "data": {"button": "left", "down": True}}]})
        time.sleep(0.18)
        self.cmd("input-send-event", {"events": [{"type": "btn", "data": {"button": "left", "down": False}}]})

    def keys(self, key_list: list[str], hold_sec: float = 0.06, after_sec: float = 0.15) -> None:
        for k in key_list:
            self.cmd(
                "input-send-event",
                {"events": [{"type": "key", "data": {"down": True, "key": {"type": "qcode", "data": k}}}]},
            )
        time.sleep(hold_sec)
        for k in reversed(key_list):
            self.cmd(
                "input-send-event",
                {"events": [{"type": "key", "data": {"down": False, "key": {"type": "qcode", "data": k}}}]},
            )
        time.sleep(after_sec)

    def slow_type(self, text: str, down_sec: float = 0.04, gap_sec: float = 0.05) -> None:
        clean = text.replace("\r\n", "\n").replace("\r", "")
        for ch in clean:
            if "a" <= ch <= "z":
                combo = [ch]
            elif "A" <= ch <= "Z":
                combo = ["shift", ch.lower()]
            elif "0" <= ch <= "9":
                combo = [ch]
            elif ch in CHAR_MAP:
                combo = CHAR_MAP[ch].split("+")
            else:
                raise ValueError(f"Unsupported char: {ch!r}")
            for k in combo:
                self.cmd(
                    "input-send-event",
                    {"events": [{"type": "key", "data": {"down": True, "key": {"type": "qcode", "data": k}}}]},
                )
            time.sleep(down_sec)
            for k in reversed(combo):
                self.cmd(
                    "input-send-event",
                    {"events": [{"type": "key", "data": {"down": False, "key": {"type": "qcode", "data": k}}}]},
                )
            time.sleep(gap_sec)

    def release_mods(self) -> None:
        for k in ("ctrl", "ctrl_r", "alt", "alt_r", "shift", "shift_r", "meta_l", "meta_r"):
            try:
                self.cmd(
                    "input-send-event",
                    {"events": [{"type": "key", "data": {"down": False, "key": {"type": "qcode", "data": k}}}]},
                )
            except Exception:
                pass

    def close(self) -> None:
        try:
            self.f.close()
        finally:
            self.sock.close()


def create_clean_disk(
    disk_path: pathlib.Path,
    size_gb: int = 40,
    vars_path: pathlib.Path | None = None,
) -> None:
    _, qimg, _, ovmf_vars_src = resolve_qemu_paths()
    disk_path.parent.mkdir(parents=True, exist_ok=True)
    if disk_path.exists():
        disk_path.unlink()
    subprocess.run([str(qimg), "create", "-f", "qcow2", str(disk_path), f"{size_gb}G"], check=True)
    if vars_path is not None:
        shutil.copy2(ovmf_vars_src, vars_path)


def create_cow_overlay(
    base_qcow2: pathlib.Path,
    overlay_qcow2: pathlib.Path,
    base_vars: pathlib.Path | None = None,
    overlay_vars: pathlib.Path | None = None,
) -> None:
    _, qimg, _, ovmf_vars_src = resolve_qemu_paths()
    overlay_qcow2.parent.mkdir(parents=True, exist_ok=True)
    if overlay_qcow2.exists():
        overlay_qcow2.unlink()
    subprocess.run(
        [str(qimg), "create", "-f", "qcow2", "-F", "qcow2", "-b", str(base_qcow2.resolve()), str(overlay_qcow2)],
        check=True,
    )
    if overlay_vars is not None:
        src = base_vars if (base_vars and base_vars.exists()) else ovmf_vars_src
        shutil.copy2(src, overlay_vars)


def start_qemu(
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
    ensure_zero_stale_qemu()
    qbin, _, ovmf_code, _ = resolve_qemu_paths()
    if not ovmf_code.is_file():
        raise FileNotFoundError(f"OVMF firmware code file not found: {ovmf_code}")
    if not vars_path.is_file():
        raise FileNotFoundError(f"OVMF vars file not found: {vars_path}")

    work_dir.mkdir(parents=True, exist_ok=True)
    if serial_path.exists():
        serial_path.unlink()
    port = pick_unused_port()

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
    elif not IS_WINDOWS and shutil.which("passt"):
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
        *net_args,
        "-serial",
        f"file:{serial_path}",
        "-qmp",
        f"tcp:127.0.0.1:{port},server=on,wait=off",
    ]
    if mode == "live":
        assert iso_path is not None
        cmd.extend(["-cdrom", str(iso_path), "-boot", "d"])
    else:
        if attach_cdrom_too and iso_path is not None:
            cmd.extend(["-cdrom", str(iso_path)])
        cmd.extend(["-boot", "c"])

    err_fp = open(err_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        cmd,
        cwd=str(qbin.parent if IS_WINDOWS else work_dir),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=err_fp,
    )
    proc._v060_err_fp = err_fp  # type: ignore[attr-defined]
    proc._v060_qmp_port = port  # type: ignore[attr-defined]
    proc._v060_work_dir = work_dir  # type: ignore[attr-defined]
    proc._v060_passt_proc = passt_proc  # type: ignore[attr-defined]
    proc._v060_passt_sock = passt_sock  # type: ignore[attr-defined]

    for _ in range(40):
        if proc.poll() is not None:
            err_fp.close()
            err_txt = err_path.read_text(encoding="utf-8", errors="ignore") if err_path.exists() else ""
            raise RuntimeError(f"QEMU exited immediately ({proc.returncode}): {err_txt}")
        try:
            q = QMP(work_dir, port)
            q.close()
            return proc, port
        except Exception:
            time.sleep(0.25)

    stop_qemu(proc)
    raise RuntimeError(f"Timed out waiting for QMP port {port}")


def stop_qemu(proc: subprocess.Popen[bytes], use_powerdown: bool = False) -> None:
    port = getattr(proc, "_v060_qmp_port", None)
    work_dir = getattr(proc, "_v060_work_dir", REPO_ROOT / "build" / "v0.6.0_qemu")
    err_fp = getattr(proc, "_v060_err_fp", None)
    try:
        if proc.poll() is None and port is not None:
            if use_powerdown:
                try:
                    q = QMP(work_dir, port)
                    q.cmd("system_powerdown")
                    q.close()
                    proc.wait(timeout=35)
                except Exception:
                    pass
            if proc.poll() is None:
                try:
                    q = QMP(work_dir, port)
                    q.cmd("quit")
                    q.close()
                    proc.wait(timeout=12)
                except Exception:
                    pass
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
    finally:
        if err_fp is not None:
            try:
                err_fp.close()
            except Exception:
                pass
            proc._v060_err_fp = None  # type: ignore[attr-defined]
        p_proc = getattr(proc, "_v060_passt_proc", None)
        if p_proc is not None:
            try:
                if p_proc.poll() is None:
                    p_proc.kill()
                    p_proc.wait(timeout=3)
            except Exception:
                pass
            proc._v060_passt_proc = None  # type: ignore[attr-defined]
        p_sock = getattr(proc, "_v060_passt_sock", None)
        if p_sock is not None:
            try:
                p_sock.unlink(missing_ok=True)
            except Exception:
                pass
            proc._v060_passt_sock = None  # type: ignore[attr-defined]


def check_text_console_pixels(png_path: pathlib.Path) -> dict[str, Any]:
    """Measure systemd [ OK ] green pixels and flexible kmscon/fbcon text pixels."""
    with Image.open(png_path) as raw:
        img = raw.convert("RGB")
        w, h = img.size
        px = img.load()
        green_ok = 0
        bright_text = 0
        kmscon_aa_text = 0
        for y in range(0, min(h, 460), 2):
            for x in range(0, min(w, 680), 2):
                r, g, b = px[x, y]
                if g > 140 and r < 80 and b < 80:
                    green_ok += 1
                elif r > 180 and g > 180 and b > 180:
                    bright_text += 1
                    kmscon_aa_text += 1
                elif r > 130 and g > 130 and b > 130 and abs(r - g) < 28 and abs(g - b) < 28:
                    kmscon_aa_text += 1
    return {
        "size": f"{w}x{h}",
        "green_ok_pixels": green_ok,
        "bright_topleft_pixels": bright_text,
        "console_glyph_pixels": kmscon_aa_text,
    }


def find_orange_box(
    img_path: pathlib.Path,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    min_pixels: int = 40,
):
    with Image.open(img_path) as raw:
        img = raw.convert("RGB")
        w, h = img.size
        px = img.load()
        xs, ys = [], []
        for y in range(max(0, y0), min(h, y1)):
            for x in range(max(0, x0), min(w, x1)):
                r, g, b = px[x, y]
                if r > 180 and 90 < g < 185 and b < 80:
                    xs.append(x)
                    ys.append(y)
    if len(xs) < min_pixels:
        return None
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    return (xmin, ymin, xmax, ymax, (xmin + xmax) // 2, (ymin + ymax) // 2, len(xs))


def find_checkbox(
    img_path: pathlib.Path,
    x0: int = 180,
    y0: int = 380,
    x1: int = 215,
    y1: int = 615,
):
    with Image.open(img_path) as raw:
        img = raw.convert("RGB")
        w, h = img.size
        px = img.load()
        xs, ys = [], []
        for y in range(max(0, y0), min(h, y1)):
            for x in range(max(0, x0), min(w, x1)):
                r, g, b = px[x, y]
                if 75 <= r <= 125 and 95 <= g <= 140 and 115 <= b <= 165:
                    xs.append(x)
                    ys.append(y)
    if len(xs) < 15:
        return None
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    return (xmin, ymin, xmax, ymax, (xmin + xmax) // 2, (ymin + ymax) // 2, len(xs))


def find_all_checkboxes(
    img_path: pathlib.Path,
    x0: int = 175,
    y0: int = 380,
    x1: int = 220,
    y1: int = 650,
    min_pixels: int = 12,
    min_gap: int = 20,
) -> list:
    """Return a list of all unchecked checkboxes in the confirmation screen, top-to-bottom.

    Each checkbox is a tuple: (xmin, ymin, xmax, ymax, cx, cy, pixel_count).
    Uses a row-cluster scan: pixels are grouped into separate checkboxes when
    there is a vertical gap of >= min_gap rows between clusters.
    """
    with Image.open(img_path) as raw:
        img = raw.convert("RGB")
        w, h = img.size
        px = img.load()
        # Collect all matching pixels grouped by row
        row_hits: dict[int, list[int]] = {}
        for y in range(max(0, y0), min(h, y1)):
            for x in range(max(0, x0), min(w, x1)):
                r, g, b = px[x, y]
                if 75 <= r <= 125 and 95 <= g <= 140 and 115 <= b <= 165:
                    row_hits.setdefault(y, []).append(x)

    if not row_hits:
        return []

    # Cluster rows into separate checkboxes (gap >= min_gap separates them)
    sorted_rows = sorted(row_hits)
    clusters: list[list[int]] = []
    current: list[int] = [sorted_rows[0]]
    for r in sorted_rows[1:]:
        if r - current[-1] > min_gap:
            clusters.append(current)
            current = [r]
        else:
            current.append(r)
    clusters.append(current)

    result = []
    for cluster in clusters:
        xs_all = [x for row in cluster for x in row_hits[row]]
        if len(xs_all) < min_pixels:
            continue
        xmin, xmax = min(xs_all), max(xs_all)
        ymin, ymax = cluster[0], cluster[-1]
        result.append((xmin, ymin, xmax, ymax, (xmin + xmax) // 2, (ymin + ymax) // 2, len(xs_all)))
    return result


def count_red_error_pixels(img_path: pathlib.Path, x0: int, y0: int, x1: int, y1: int) -> int:
    with Image.open(img_path) as raw:
        img = raw.convert("RGB")
        w, h = img.size
        px = img.load()
        cnt = 0
        for y in range(max(0, y0), min(h, y1), 2):
            for x in range(max(0, x0), min(w, x1), 2):
                r, g, b = px[x, y]
                if r > 195 and g < 110 and b < 110:
                    cnt += 1
        return cnt


def find_account_fields(img_path: pathlib.Path) -> dict[str, tuple[int, int]]:
    """Locate Full Name, Username, Password, and Confirm Password TextFields dynamically."""
    with Image.open(img_path) as raw:
        img = raw.convert("RGB")
        w, h = img.size
        px = img.load()

        def is_field_px(rgb: tuple[int, int, int]) -> bool:
            r, g, b = rgb
            return (30 <= r <= 75 and 36 <= g <= 80 and 52 <= b <= 105) or (
                r > 180 and 90 < g < 185 and b < 80
            )

        def scan_col(x_probes: list[int], rx0: int, rx1: int) -> list[tuple[int, int, int, int, int, int]]:
            y0, y1 = int(h * 0.25), int(h * 0.68)
            bands = []
            in_band = False
            start_y = 0
            for y in range(y0, y1):
                hits = sum(1 for xp in x_probes if is_field_px(px[xp, y]))
                if hits >= 2 and not in_band:
                    in_band = True
                    start_y = y
                elif hits < 2 and in_band:
                    in_band = False
                    if 22 <= (y - start_y) <= 55:
                        ym = (start_y + y - 1) // 2
                        xs = [x for x in range(rx0, rx1) if is_field_px(px[x, ym])]
                        if xs:
                            xmin, xmax = min(xs), max(xs)
                            bands.append((xmin, start_y, xmax, y - 1, (xmin + xmax) // 2, ym))
            return bands

        left_boxes = scan_col(
            [int(w * 0.38), int(w * 0.42), int(w * 0.46)],
            int(w * 0.19),
            int(w * 0.495),
        )
        right_boxes = scan_col(
            [int(w * 0.68), int(w * 0.73), int(w * 0.78)],
            int(w * 0.505),
            int(w * 0.81),
        )

    sx, sy = w / 1280.0, h / 800.0
    detected = {
        "full_name": (int(round(432 * sx)), int(round(333 * sy))),
        "username": (int(round(836 * sx)), int(round(333 * sy))),
        "password": (int(round(432 * sx)), int(round(400 * sy))),
        "confirm": (int(round(836 * sx)), int(round(400 * sy))),
    }
    if len(left_boxes) >= 2:
        detected["full_name"] = (left_boxes[0][4], left_boxes[0][5])
        detected["password"] = (left_boxes[1][4], left_boxes[1][5])
    if len(right_boxes) >= 2:
        detected["username"] = (right_boxes[0][4], right_boxes[0][5])
        detected["confirm"] = (right_boxes[1][4], right_boxes[1][5])
    return detected


def analyze_desktop_or_oobe(img_path: pathlib.Path) -> dict[str, Any]:
    ts = check_text_console_pixels(img_path)
    with Image.open(img_path) as raw:
        img = raw.convert("RGB")
        w, h = img.size
        px = img.load()
        sx, sy = w / 1280.0, h / 800.0
        blue_wp, top_dark, top_clock, bot_dark, bot_clock = 0, 0, 0, 0, 0
        pill_green, pill_orange_xs = 0, []
        for y in range(0, h, 8):
            for x in range(0, w, 8):
                r, g, b = px[x, y]
                if b > r + 25 and b > 70:
                    blue_wp += 1
        # Check v0.9.0 Mac-Glass top HUD bar + top-right clock (y=4..38) AND legacy/win11 bottom panel (y=756..798)
        for y in range(int(4 * sy), min(h, int(38 * sy)), 2):
            for x in range(int(200 * sx), int(900 * sx), 8):
                r, g, b = px[x, y]
                if r < 65 and g < 70 and b < 85:
                    top_dark += 1
            for x in range(int(1170 * sx), min(w, int(1275 * sx)), 2):
                r, g, b = px[x, y]
                if r > 155 and g > 155 and b > 155:
                    top_clock += 1
        for y in range(int(756 * sy), min(h, int(798 * sy)), 2):
            for x in range(int(200 * sx), int(900 * sx), 8):
                r, g, b = px[x, y]
                if r < 55 and g < 60 and b < 75:
                    bot_dark += 1
            for x in range(int(1180 * sx), min(w, int(1272 * sx)), 2):
                r, g, b = px[x, y]
                if r > 155 and g > 155 and b > 155:
                    bot_clock += 1
        panel_dark = max(top_dark, bot_dark)
        clock_px = max(top_clock, bot_clock)
        for y in range(int(90 * sy), min(h, int(175 * sy)), 2):
            for x in range(int(920 * sx), min(w, int(1055 * sx)), 2):
                r, g, b = px[x, y]
                if 10 < r < 60 and g > 110 and b < 50:
                    pill_green += 1
                elif r > 195 and 95 < g < 185 and b < 80:
                    pill_orange_xs.append(x)
        orange_btn = find_orange_box(
            img_path,
            int(860 * sx),
            int(655 * sy),
            min(w, int(1125 * sx)),
            min(h, int(725 * sy)),
            min_pixels=250,
        )
        oobe_step = None
        if pill_orange_xs:
            cx = sum(pill_orange_xs) / len(pill_orange_xs)
            if cx < 974 * sx and pill_green < 8:
                oobe_step = 0
            elif cx < 992 * sx and 8 <= pill_green < 40:
                oobe_step = 1
            elif cx < 1010 * sx and pill_green >= 25:
                oobe_step = 2
            elif cx >= 1010 * sx and pill_green >= 40:
                oobe_step = 3
        is_plasma = oobe_step is None and blue_wp >= 2500 and panel_dark >= 400 and clock_px >= 25
    return {
        "size": (w, h),
        "green_ok_pixels": ts["green_ok_pixels"],
        "bright_topleft_pixels": ts["bright_topleft_pixels"],
        "console_glyph_pixels": ts["console_glyph_pixels"],
        "blue_wp": blue_wp,
        "panel_dark": panel_dark,
        "clock_px": clock_px,
        "oobe_step": oobe_step,
        "orange_btn": orange_btn,
        "is_plasma": is_plasma,
    }


def _safe_read_serial_tail(serial_path: pathlib.Path, base: int) -> str:
    try:
        if not serial_path.exists():
            return ""
        return serial_path.read_bytes()[base:].decode("utf-8", errors="replace").replace("\r\n", "\n")
    except OSError:
        return ""


def vt_login(
    q: QMP,
    serial_path: pathlib.Path,
    user: str,
    password: str,
    vt: int = 3,
) -> str:
    """Switch to VT (kmscon on tty3 -> pts + XDG_VTNR=3, or fbcon rescue on tty5) and log in."""
    q.release_mods()
    q.keys(["ctrl", "alt", f"f{vt}"])
    prompt_png = q.work_dir / f"vt{vt}_prompt_{user}.png"

    # Flexible readiness detection supporting Pango anti-aliased kmscon and classic fbcon
    t_wait = time.time()
    while time.time() - t_wait < 30.0:
        time.sleep(1.0)
        q.screendump(prompt_png)
        info = analyze_desktop_or_oobe(prompt_png)
        if not info["is_plasma"] and info["console_glyph_pixels"] >= 25:
            break
        if (time.time() - t_wait) >= 12.0 and not info["is_plasma"] and info["blue_wp"] < 400:
            break

    time.sleep(1.5)
    q.release_mods()
    q.keys(["ctrl", "u"])
    time.sleep(0.3)
    q.slow_type("\n")
    time.sleep(1.5)

    pw_quoted = shlex.quote(password)
    for attempt in range(4):
        if attempt > 0:
            q.release_mods()
            q.keys(["ctrl", "c"])
            time.sleep(0.5)
            q.keys(["ctrl", "u"])
            time.sleep(2.5)
        q.slow_type(f"{user}\n", down_sec=0.045, gap_sec=0.06)
        time.sleep(2.8)
        q.slow_type(f"{password}\n", down_sec=0.045, gap_sec=0.06)
        time.sleep(3.2)
        q.slow_type("set +H\n", down_sec=0.035, gap_sec=0.04)
        time.sleep(0.3)

        try:
            base = serial_path.stat().st_size if serial_path.exists() else 0
        except OSError:
            base = 0
        q.slow_type(
            f"printf '%s\\n' {pw_quoted} | sudo -S -p '' chmod 666 /dev/ttyS0 && "
            'echo "V060_VT_OK vt=${XDG_VTNR:-} tty=$(tty)" >/dev/ttyS0\n'
        )
        for _ in range(15):
            time.sleep(1.0)
            chunk = _safe_read_serial_tail(serial_path, base)
            if "V060_VT_OK" in chunk:
                return chunk
    raise RuntimeError(f"VT{vt} login failed for user={user}")


def run_vt_script(
    q: QMP,
    serial_path: pathlib.Path,
    script_src: str,
    marker: str,
    timeout_sec: int = 300,
) -> str:
    b64 = base64.b64encode(zlib.compress(script_src.encode("utf-8"), 9)).decode("ascii")
    try:
        base = serial_path.stat().st_size if serial_path.exists() else 0
    except OSError:
        base = 0
    q.slow_type("cat <<'E' >/tmp/v6.b64\n", down_sec=0.025, gap_sec=0.03)
    for i in range(0, len(b64), 88):
        q.slow_type(b64[i : i + 88] + "\n", down_sec=0.02, gap_sec=0.025)
    q.slow_type("E\n", down_sec=0.03, gap_sec=0.04)
    time.sleep(0.35)
    q.slow_type(
        'python3 -c "import zlib,base64;open(\'/tmp/v6.sh\',\'wb\').write('
        'zlib.decompress(base64.b64decode(open(\'/tmp/v6.b64\').read())))" && bash /tmp/v6.sh\n'
    )

    deadline = time.time() + timeout_sec
    chunk = ""
    while time.time() < deadline:
        new_chunk = _safe_read_serial_tail(serial_path, base)
        if new_chunk:
            chunk = new_chunk
        if marker in chunk:
            return chunk
        time.sleep(2.0)
    raise TimeoutError(f"Timed out waiting for marker {marker}. Partial output:\n{chunk[-2000:]}")


def poweroff_vm(q: QMP, proc: subprocess.Popen[bytes]) -> None:
    pw_quoted = shlex.quote(OOBE_PASS)
    q.slow_type(f"sync && printf '%s\\n' {pw_quoted} | sudo -S -p '' poweroff\n")
    proc.wait(timeout=90)


def _strip_ansi_osc(text: str) -> str:
    clean = re.sub(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)", "", text)
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", clean)


def extract_kv(output: str, key: str) -> str:
    prefix = f"{key}="
    for line in _strip_ansi_osc(output).splitlines():
        s = line.strip()
        if s.startswith(prefix):
            return s[len(prefix) :].strip()
    return ""


def extract_block(output: str, begin_marker: str, end_marker: str) -> str:
    lines = [ln.strip("\r ") for ln in _strip_ansi_osc(output).splitlines()]
    try:
        i0 = lines.index(begin_marker)
    except ValueError as exc:
        raise AssertionError(f"Missing marker {begin_marker!r} in output:\n{output[-2000:]}") from exc
    try:
        i1 = lines.index(end_marker, i0 + 1)
    except ValueError as exc:
        raise AssertionError(f"Missing marker {end_marker!r} after {begin_marker!r}") from exc
    return "\n".join(lines[i0 + 1 : i1])


def wait_plasma_desktop(
    work: pathlib.Path,
    port: int,
    frame_path: pathlib.Path,
    timeout_sec: int = 420,
    stable_sec: float = 5.0,
) -> int:
    t0 = time.time()
    max_green = 0
    while time.time() - t0 < timeout_sec:
        time.sleep(3)
        q = QMP(work, port)
        try:
            q.screendump(frame_path)
        finally:
            q.close()
        info = analyze_desktop_or_oobe(frame_path)
        max_green = max(max_green, info["green_ok_pixels"])
        if info["is_plasma"]:
            time.sleep(stable_sec)
            q = QMP(work, port)
            try:
                q.screendump(frame_path)
            finally:
                q.close()
            recheck = analyze_desktop_or_oobe(frame_path)
            max_green = max(max_green, recheck["green_ok_pixels"])
            if recheck["is_plasma"]:
                return max_green
    raise RuntimeError(f"Plasma desktop did not settle within {timeout_sec}s")


def run_live_install(
    iso: pathlib.Path,
    work: pathlib.Path,
    arts: pathlib.Path,
    disk: pathlib.Path,
    vars_fd: pathlib.Path,
    accel: str,
    smp: int,
    ram_mb: int,
    shot_prefix: str = "v060_gate1",
) -> int:
    print(f"=== [{shot_prefix}] Offline (-nic none) LiveCD Silent Boot + Native bootc Install ===", flush=True)
    if not iso.is_file():
        raise FileNotFoundError(f"ISO not found: {iso}")

    ser = work / f"{shot_prefix}_live_serial.log"
    err = work / f"{shot_prefix}_live_err.log"
    proc, port = start_qemu(
        work, "live", disk, vars_fd, ser, err,
        iso_path=iso, accel=accel, ram_mb=ram_mb, smp=smp, offline=True,
    )
    max_green = 0
    try:
        t0 = time.time()
        wel = work / f"{shot_prefix}_live_welcome.png"
        btn = None
        while time.time() - t0 < 600:
            time.sleep(5)
            q = QMP(work, port)
            try:
                q.screendump(wel)
            finally:
                q.close()
            st = check_text_console_pixels(wel)
            max_green = max(max_green, st["green_ok_pixels"])
            btn = find_orange_box(wel, 220, 578, 595, 625, min_pixels=40)
            if btn:
                shutil.copy2(wel, arts / f"{shot_prefix}_live_kinstaller.png")
                print(f"LIVECD_READY sec={int(time.time() - t0)} max_green={max_green} btn={btn}", flush=True)
                break
        if not btn:
            raise RuntimeError("K-Installer Welcome screen did not appear")
        assert max_green == 0, f"Silent boot leaked {max_green} systemd [OK] pixels!"

        q = QMP(work, port)
        try:
            q.click(btn[4], btn[5], 1280, 800)
        finally:
            q.close()

        stor = work / f"{shot_prefix}_storage.png"
        next_btn = None
        for _ in range(25):
            time.sleep(2)
            q = QMP(work, port)
            try:
                q.screendump(stor)
            finally:
                q.close()
            next_btn = find_orange_box(stor, 900, 620, 1115, 720, min_pixels=40)
            if next_btn:
                shutil.copy2(stor, arts / f"{shot_prefix}_storage.png")
                break
        if not next_btn:
            shutil.copy2(stor, arts / f"{shot_prefix}_storage_fail.png")
            raise RuntimeError("Storage Next button did not highlight")

        conf = work / f"{shot_prefix}_confirm.png"
        all_cbs: list = []
        for _ in range(3):
            q = QMP(work, port)
            try:
                q.click(next_btn[4], next_btn[5], 1280, 800)
            finally:
                q.close()
            for _ in range(8):
                time.sleep(1.5)
                q = QMP(work, port)
                try:
                    q.screendump(conf)
                finally:
                    q.close()
                all_cbs = find_all_checkboxes(conf)
                if all_cbs:
                    break
            if all_cbs:
                break
        if not all_cbs:
            shutil.copy2(conf, arts / f"{shot_prefix}_confirm_fail.png")
            raise RuntimeError("Confirm checkbox not found on Screen 2")

        # Click ONLY the last (bottom-most) checkbox ("I confirm installing…"),
        # leaving the optional top "Enable Sealed Verified Boot" checkbox unchecked
        # so run_live_install deterministically exercises the default GRUB track.
        cb = all_cbs[-1]
        cb_x0, cb_y0, cb_x1, cb_y1 = max(0, cb[0] - 8), max(0, cb[1] - 8), cb[2] + 8, cb[3] + 8
        chk = work / f"{shot_prefix}_checked.png"
        inst_btn = None
        for mode_act, cx_off in (("click", 0), ("click", 85), ("spc", 0)):
            q = QMP(work, port)
            try:
                if mode_act == "click":
                    q.click(cb[4] + cx_off, cb[5], 1280, 800)
                else:
                    q.keys(["spc"])
            finally:
                q.close()
            time.sleep(2.5)
            q = QMP(work, port)
            try:
                q.screendump(chk)
            finally:
                q.close()
            inst_btn = find_orange_box(chk, 860, 620, 1115, 720, min_pixels=300)
            if inst_btn:
                shutil.copy2(chk, arts / f"{shot_prefix}_checked.png")
                break
        if not inst_btn:
            shutil.copy2(chk, arts / f"{shot_prefix}_checked_fail.png")
            raise RuntimeError("Install button did not highlight after confirm")

        latest = work / f"{shot_prefix}_install_latest.png"
        screen3_entered = False
        for _ in range(3):
            q = QMP(work, port)
            try:
                q.click(inst_btn[4], inst_btn[5], 1280, 800)
            finally:
                q.close()
            time.sleep(3.0)
            q = QMP(work, port)
            try:
                q.screendump(latest)
            finally:
                q.close()
            still_cb_orange = find_orange_box(latest, cb_x0, cb_y0, cb_x1, cb_y1, min_pixels=80)
            still_cb_grey = find_checkbox(latest, cb_x0, cb_y0, cb_x1, cb_y1)
            if still_cb_orange is None and still_cb_grey is None:
                screen3_entered = True
                shutil.copy2(latest, arts / f"{shot_prefix}_install_started.png")
                break
        if not screen3_entered:
            shutil.copy2(latest, arts / f"{shot_prefix}_screen3_enter_fail.png")
            raise RuntimeError("Installer stayed on Screen 2 after clicking Install Kushagra OS")

        deadline = time.time() + 7200
        while time.time() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"QEMU exited during install rc={proc.returncode}")
            q = QMP(work, port)
            try:
                q.screendump(latest)
            finally:
                q.close()
            with Image.open(latest) as raw:
                px = raw.convert("RGB").load()
                green_xs, red_xs = 0, 0
                for yp in range(250, 340, 4):
                    for x in range(185, 1096, 5):
                        r, g, b = px[x, yp]
                        if g > 170 and r < 90 and b < 130:
                            green_xs += 1
                for yp in range(240, 440, 2):
                    row_red = 0
                    for x in range(185, 1096, 5):
                        r, g, b = px[x, yp]
                        if r > 200 and g < 100 and b < 100:
                            row_red += 1
                    red_xs = max(red_xs, row_red)
            restart_btn = find_orange_box(latest, 860, 620, 1115, 720, min_pixels=300)
            sz_mb = disk.stat().st_size / (1024 * 1024)
            print(
                f"[{time.strftime('%H:%M:%S')}] qcow2={sz_mb:.1f}MiB green={green_xs} red={red_xs} restart={bool(restart_btn)}",
                flush=True,
            )
            if restart_btn or green_xs >= 80:
                shutil.copy2(latest, arts / f"{shot_prefix}_install_done.png")
                print("INSTALL_RESULT=SUCCEEDED", flush=True)
                return max_green
            if red_xs >= 20:
                shutil.copy2(latest, arts / f"{shot_prefix}_install_failed.png")
                raise RuntimeError("Offline bootc install reported RED error banner")
            time.sleep(15)
        raise TimeoutError("Offline bootc install timed out")
    finally:
        stop_qemu(proc)


def run_boot1_oobe(
    work: pathlib.Path,
    arts: pathlib.Path,
    disk: pathlib.Path,
    vars_fd: pathlib.Path,
    accel: str,
    smp: int,
    ram_mb: int,
    shot_prefix: str = "v060_gate2",
    verify_kmscon_ttys: bool = True,
) -> int:
    """Boot 1 OOBE: step Screens 1-3, test weak 'abcd' password rejection on Screen 4, then apply 'Kushagra@2026!'."""
    print(f"=== [{shot_prefix}] Boot 1 OOBE (Weak-Password Rejection + PAM '{OOBE_PASS}') ===", flush=True)
    ser = work / f"{shot_prefix}_boot1_serial.log"
    err = work / f"{shot_prefix}_boot1_err.log"
    proc, port = start_qemu(
        work, "disk", disk, vars_fd, ser, err, accel=accel, ram_mb=ram_mb, smp=smp, offline=True
    )
    max_green = 0
    try:
        t0 = time.time()
        frame = work / f"{shot_prefix}_b1_poll.png"
        while time.time() - t0 < 420:
            time.sleep(3)
            q = QMP(work, port)
            try:
                q.screendump(frame)
            finally:
                q.close()
            info = analyze_desktop_or_oobe(frame)
            max_green = max(max_green, info["green_ok_pixels"])
            if info["oobe_step"] == 0 and info["orange_btn"] is not None:
                shutil.copy2(frame, arts / f"{shot_prefix}_oobe_welcome.png")
                break
        else:
            raise RuntimeError("OOBE Screen 0 did not appear on Boot 1")

        for expected_step in (0, 1, 2):
            deadline = time.time() + 30
            btn = None
            w, h = 1280, 800
            while time.time() < deadline:
                q = QMP(work, port)
                try:
                    q.screendump(frame)
                finally:
                    q.close()
                info = analyze_desktop_or_oobe(frame)
                if info["oobe_step"] == expected_step and info["orange_btn"] is not None:
                    btn = info["orange_btn"]
                    w, h = info["size"]
                    break
                time.sleep(1.5)
            if not btn:
                raise RuntimeError(f"OOBE step {expected_step} button missing")
            q = QMP(work, port)
            try:
                q.click(btn[4], btn[5], w, h)
            finally:
                q.close()
            time.sleep(2.5)

        acct_png = work / f"{shot_prefix}_oobe_screen4.png"
        for _ in range(25):
            q = QMP(work, port)
            try:
                q.screendump(acct_png)
            finally:
                q.close()
            if analyze_desktop_or_oobe(acct_png)["oobe_step"] == 3:
                break
            time.sleep(1.5)
        else:
            raise RuntimeError("OOBE Step 3 (Create Your Account) did not appear")

        fields = find_account_fields(acct_png)
        fn_x, fn_y = fields["full_name"]
        pw_x, pw_y = fields["password"]
        cf_x, cf_y = fields["confirm"]
        w, h = 1280, 800

        def _type_field(fx: int, fy: int, value: str) -> None:
            q.click(fx, fy, w, h)
            time.sleep(0.5)
            q.keys(["ctrl", "a"], after_sec=0.25)
            q.keys(["backspace"], after_sec=0.3)
            q.slow_type(value)
            time.sleep(0.5)

        # Negative test: verify weak password 'abcd' is rejected on Screen 4
        q = QMP(work, port)
        try:
            _type_field(fn_x, fn_y, OOBE_FULL_NAME)
            _type_field(pw_x, pw_y, OOBE_WEAK_PASS)
            _type_field(cf_x, cf_y, OOBE_WEAK_PASS)
            time.sleep(1.5)
            q.screendump(frame)
        finally:
            q.close()

        weak_info = analyze_desktop_or_oobe(frame)
        weak_btn = weak_info["orange_btn"]
        if weak_btn is None:
            print("OOBE_WEAK_PASSWORD_REJECTED=pre_submit_button_disabled", flush=True)
            shutil.copy2(frame, arts / f"{shot_prefix}_oobe_weak_rejected.png")
        else:
            q = QMP(work, port)
            try:
                q.click(weak_btn[4], weak_btn[5], w, h)
            finally:
                q.close()
            time.sleep(4.5)
            q = QMP(work, port)
            try:
                q.screendump(frame)
            finally:
                q.close()
            after_weak = analyze_desktop_or_oobe(frame)
            red_err = count_red_error_pixels(frame, 180, 420, 1100, 660)
            shutil.copy2(frame, arts / f"{shot_prefix}_oobe_weak_rejected.png")
            assert after_weak["oobe_step"] == 3 and not after_weak["is_plasma"], (
                "OOBE accepted weak password 'abcd' instead of rejecting!"
            )
            assert red_err >= 12, f"Expected visible red PAM/validation error banner for 'abcd', red_err={red_err}"
            print(f"OOBE_WEAK_PASSWORD_REJECTED=post_submit_error red_px={red_err}", flush=True)

        # Positive test: fill PAM-compliant password 'Kushagra@2026!'
        btn = None
        for _ in range(3):
            q = QMP(work, port)
            try:
                _type_field(pw_x, pw_y, OOBE_PASS)
                _type_field(cf_x, cf_y, OOBE_PASS)
                time.sleep(1.8)
                q.screendump(frame)
            finally:
                q.close()
            btn = analyze_desktop_or_oobe(frame)["orange_btn"]
            if btn:
                shutil.copy2(frame, arts / f"{shot_prefix}_oobe_acct_ready.png")
                break
        if not btn:
            shutil.copy2(frame, arts / f"{shot_prefix}_oobe_acct_fail.png")
            raise RuntimeError("OOBE Complete Setup button did not highlight for PAM password")

        q = QMP(work, port)
        try:
            q.click(btn[4], btn[5], w, h)
        finally:
            q.close()

        max_green = max(max_green, wait_plasma_desktop(work, port, frame, timeout_sec=360))
        shutil.copy2(frame, arts / f"{shot_prefix}_boot1_desktop.png")
        print(f"BOOT1_DESKTOP_READY max_green={max_green}", flush=True)

        q = QMP(work, port)
        try:
            vt3_banner = vt_login(q, ser, OOBE_USER, OOBE_PASS, vt=3)
            if verify_kmscon_ttys:
                assert "tty=/dev/pts/" in vt3_banner and "vt=3" in vt3_banner, (
                    f"Expected kmscon pts + XDG_VTNR=3 on tty3, got: {vt3_banner!r}"
                )
                vt5_banner = vt_login(q, ser, OOBE_USER, OOBE_PASS, vt=5)
                assert "tty=/dev/tty5" in vt5_banner, (
                    f"Expected fbcon rescue /dev/tty5 on tty5, got: {vt5_banner!r}"
                )
            poweroff_vm(q, proc)
        finally:
            q.close()
        return max_green
    finally:
        stop_qemu(proc)


def run_gate1(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> pathlib.Path:
    g1_work = work / "gate1"
    post_disk = work / "kushagra_v060_postinstall.qcow2"
    post_vars = work / "ovmf_vars_postinstall.fd"
    if args.skip_install and post_disk.is_file() and post_vars.is_file():
        print(f"=== [Gate 1] Reusing existing post-install disk: {post_disk} ===", flush=True)
        return post_disk

    create_clean_disk(post_disk, size_gb=40, vars_path=post_vars)
    live_green = run_live_install(
        pathlib.Path(args.iso), g1_work, arts, post_disk, post_vars,
        args.accel, args.smp, args.ram_mb, "v060_gate1",
    )
    print(f"GATE1_F45_INSTALL_PASS live_max_green={live_green}", flush=True)
    return post_disk


def run_gate2(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> None:
    g2_work = work / "gate2"
    post_disk = work / "kushagra_v060_postinstall.qcow2"
    post_vars = work / "ovmf_vars_postinstall.fd"
    main_disk = work / "kushagra_v060_main.qcow2"
    main_vars = work / "ovmf_vars_main.fd"

    if not post_disk.is_file() or not post_vars.is_file():
        raise FileNotFoundError("Gate 2 requires post-install image from Gate 1 (run --gate 1 first).")

    create_cow_overlay(post_disk, main_disk, post_vars, main_vars)
    b1_green = run_boot1_oobe(
        g2_work, arts, main_disk, main_vars, args.accel, args.smp, args.ram_mb,
        "v060_gate2", verify_kmscon_ttys=True,
    )

    print("=== [Gate 2] Boot 2 Offline (-nic none) F45/kmscon/ksecretd/Podman6/BadUSB Telemetry ===", flush=True)
    ser = g2_work / "gate2_boot2_serial.log"
    err = g2_work / "gate2_boot2_err.log"
    proc, port = start_qemu(
        g2_work, "disk", main_disk, main_vars, ser, err,
        accel=args.accel, ram_mb=args.ram_mb, smp=args.smp, offline=True,
    )
    try:
        frame = g2_work / "gate2_b2_desktop.png"
        b2_green = wait_plasma_desktop(g2_work, port, frame, timeout_sec=420)
        shutil.copy2(frame, arts / "v060_gate2_boot2_desktop.png")

        q = QMP(g2_work, port)
        try:
            vt_banner = vt_login(q, ser, OOBE_USER, OOBE_PASS, vt=3)
            assert "tty=/dev/pts/" in vt_banner and "vt=3" in vt_banner, (
                f"Expected kmscon pts + XDG_VTNR=3 on Boot 2 tty3, got {vt_banner!r}"
            )
            pw_q = shlex.quote(OOBE_PASS)
            script = textwrap.dedent(f"""\
                exec >/dev/ttyS0 2>&1
                S() {{ printf '%s\\n' {pw_q} | sudo -S -p '' "$@"; }}
                echo ==GATE2_V060_START==
                echo "# OS_RELEASE"
                cat /etc/os-release
                echo ""
                echo "# BOOTC_STATUS_START"
                S bootc status --json 2>&1; echo ""
                echo "# BOOTC_STATUS_END"
                echo "SELINUX_ENFORCE=$(getenforce 2>&1 || true)"
                echo "# FAILED_UNITS_START"
                systemctl --failed --no-legend --no-pager 2>&1 || true
                echo "# FAILED_UNITS_END"
                echo "# KMSCON_START"
                echo "KMSCON_TTY3=$(systemctl is-active kmsconvt@tty3.service 2>/dev/null || true)"
                echo "KMSCON_TTY5_MASKED=$(systemctl is-enabled kmsconvt@tty5.service 2>/dev/null || true)"
                cat /etc/kmscon/kmscon.conf 2>&1 || true
                echo "# KMSCON_END"
                echo "# PAM_KWALLET_START"
                grep -nE 'pam_kwallet|pam_gnome_keyring' /etc/pam.d/plasmalogin 2>&1 || true
                echo "GNOME_KEYRING_SOCK=$(systemctl --user is-enabled gnome-keyring-daemon.socket 2>/dev/null || true)"
                gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus \
                  --method org.freedesktop.DBus.GetNameOwner org.freedesktop.secrets 2>&1 || true
                echo "# PAM_KWALLET_END"
                echo "# PODMAN6_START"
                podman --version 2>&1 || true
                echo "PODMAN6_MIGRATE_UNIT=$(systemctl is-enabled kushagra-podman6-migrate.service 2>/dev/null || true)"
                podman info --format '{{{{.Store.GraphDriverName}}}}|{{{{.Host.NetworkBackend}}}}' 2>&1 || true
                echo "# PODMAN6_END"
                echo "# USB_LOCK_START"
                kushagra-usb-lock status 2>&1 || true
                S kushagra-usb-lock lock 2>&1 || true
                kushagra-usb-lock status 2>&1 || true
                S kushagra-usb-lock unlock 2>&1 || true
                kushagra-usb-lock status 2>&1 || true
                echo "# USB_LOCK_END"
                echo "GREENBOOT_CONF=$(grep -E '^GREENBOOT_MAX_BOOT_ATTEMPTS=' /etc/greenboot/greenboot.conf 2>/dev/null || true)"
                S kushagra-health-check 2>&1; echo "HEALTH_CHECK_RC=$?"
                echo "# COREDUMPS_START"
                S coredumpctl list --no-pager 2>&1 | tail -n 10 || true
                echo "# COREDUMPS_END"
                echo ==GATE2_V060_DONE==
            """)
            out = run_vt_script(q, ser, script, "==GATE2_V060_DONE==", timeout_sec=240)
            (g2_work / "gate2_telemetry.txt").write_text(out, encoding="utf-8")
            print(out, flush=True)
            poweroff_vm(q, proc)
        finally:
            q.close()
    finally:
        stop_qemu(proc)

    body = extract_block(out, "==GATE2_V060_START==", "==GATE2_V060_DONE==")
    assert "VERSION_ID=45" in body or 'VERSION_ID="45"' in body, f"Missing VERSION_ID=45 in /etc/os-release:\n{body}"
    bootc_blk = extract_block(body, "# BOOTC_STATUS_START", "# BOOTC_STATUS_END")
    assert f"kushagra-os:45" in bootc_blk and '"booted"' in bootc_blk, f"bootc status missing kushagra-os:45:\n{bootc_blk}"
    assert "SELINUX_ENFORCE=Enforcing" in body, "SELinux is not Enforcing!"

    failed_blk = extract_block(body, "# FAILED_UNITS_START", "# FAILED_UNITS_END")
    assert not [ln for ln in failed_blk.splitlines() if ln.strip()], f"Failed systemd units:\n{failed_blk}"

    kmscon_blk = extract_block(body, "# KMSCON_START", "# KMSCON_END")
    assert "KMSCON_TTY5_MASKED=masked" in kmscon_blk and "Noto Sans Devanagari" in kmscon_blk, (
        f"kmscon config/tty5 masking invalid:\n{kmscon_blk}"
    )

    pam_blk = extract_block(body, "# PAM_KWALLET_START", "# PAM_KWALLET_END")
    assert "pam_kwallet5.so" in pam_blk and "GNOME_KEYRING_SOCK=masked" in pam_blk, (
        f"PAM kwallet / gnome-keyring masking invalid:\n{pam_blk}"
    )
    kw_pos = pam_blk.find("pam_kwallet5.so")
    gk_pos = pam_blk.find("pam_gnome_keyring.so")
    assert gk_pos == -1 or kw_pos < gk_pos, f"pam_kwallet5.so must appear strictly above pam_gnome_keyring.so:\n{pam_blk}"

    pod_blk = extract_block(body, "# PODMAN6_START", "# PODMAN6_END")
    assert "PODMAN6_MIGRATE_UNIT=enabled" in pod_blk and "podman version" in pod_blk.lower(), (
        f"Podman 6 migration / version check failed:\n{pod_blk}"
    )

    usb_blk = extract_block(body, "# USB_LOCK_START", "# USB_LOCK_END")
    assert "[LOCKED]" in usb_blk and "[UNLOCKED]" in usb_blk, f"kushagra-usb-lock cycle failed:\n{usb_blk}"

    assert "GREENBOOT_MAX_BOOT_ATTEMPTS=2" in body, "Missing GREENBOOT_MAX_BOOT_ATTEMPTS=2"
    assert "HEALTH_CHECK_RC=0" in body, "kushagra-health-check returned non-zero!"

    cd_blk = extract_block(body, "# COREDUMPS_START", "# COREDUMPS_END")
    cd_lines = [ln.strip() for ln in cd_blk.splitlines() if ln.strip()]
    assert not cd_lines or (len(cd_lines) == 1 and "no coredumps found" in cd_lines[0].lower()), (
        f"Unexpected coredumps:\n{cd_blk}"
    )
    print(f"GATE2_OOBE_KMSCON_F45_PASS b1_green={b1_green} b2_green={b2_green}", flush=True)


def prepare_dualboot_qcow2(work: pathlib.Path, disk: pathlib.Path, vars_fd: pathlib.Path) -> pathlib.Path:
    """Create 40 GiB GPT disk with p1=100MiB FAT32 ESP(Microsoft), p2=2GiB NTFS, 37.9GiB free."""
    _, _, _, ovmf_vars_src = resolve_qemu_paths()
    work.mkdir(parents=True, exist_ok=True)
    if disk.exists():
        disk.unlink()
    shutil.copy2(ovmf_vars_src, vars_fd)

    raw_img = "/tmp/kushagra_v060_dualboot.raw"
    qcow_target = (
        "/mnt/" + disk.drive.rstrip(":").lower() + "/" + disk.relative_to(disk.anchor).as_posix()
        if IS_WINDOWS
        else str(disk)
    )
    meta_out = work / "dualboot_expected.json"

    prep_sh = textwrap.dedent(f"""\
        set -euo pipefail
        rm -f "{raw_img}"
        truncate -s 40G "{raw_img}"
        LOOP="$(losetup --find --show -P "{raw_img}")"
        trap 'umount -R /tmp/db6_esp /tmp/db6_ntfs 2>/dev/null || true; losetup -d "$LOOP" 2>/dev/null || true; rm -rf /tmp/db6_esp /tmp/db6_ntfs "{raw_img}"' EXIT

        parted -s "$LOOP" mklabel gpt
        parted -s "$LOOP" mkpart EFI fat32 1MiB 101MiB
        parted -s "$LOOP" set 1 esp on
        parted -s "$LOOP" mkpart Windows ntfs 101MiB 2149MiB
        partprobe "$LOOP"
        sleep 1

        mkfs.fat -F32 -n SYSTEM "${{LOOP}}p1"
        mkfs.ntfs -F -f -L Windows "${{LOOP}}p2"

        mkdir -p /tmp/db6_esp /tmp/db6_ntfs
        mount "${{LOOP}}p1" /tmp/db6_esp
        mkdir -p /tmp/db6_esp/EFI/Microsoft/Boot
        python3 - <<'PY'
        import hashlib, pathlib
        esp = pathlib.Path('/tmp/db6_esp/EFI/Microsoft/Boot')
        mgfw = esp / 'bootmgfw.efi'
        bcd = esp / 'BCD'
        mgfw.write_bytes(b'MZ-KUSHAGRA-V060-SIM-WINDOWS-BOOTMGFW-' * 128)
        bcd.write_bytes(b'REGF-V060-SIMULATED-WINDOWS-BCD-STORE-' * 64)
        print("ESP_MGFW_SHA=" + hashlib.sha256(mgfw.read_bytes()).hexdigest())
        print("ESP_BCD_SHA=" + hashlib.sha256(bcd.read_bytes()).hexdigest())
        PY
        umount /tmp/db6_esp

        mount "${{LOOP}}p2" /tmp/db6_ntfs
        mkdir -p /tmp/db6_ntfs/Windows/System32
        python3 - <<'PY'
        import hashlib, pathlib
        marker = pathlib.Path('/tmp/db6_ntfs/Windows/System32/ntfs_guard_marker.bin')
        marker.write_bytes(b'NTFS-V060-WIN11-PROTECTED-PAYLOAD-0123456789-' * 512)
        print("NTFS_MARKER_SHA=" + hashlib.sha256(marker.read_bytes()).hexdigest())
        PY
        umount /tmp/db6_ntfs

        sync
        NTFS_PART_SHA="$(sha256sum "${{LOOP}}p2" | awk '{{print $1}}')"
        echo "NTFS_PART_SHA=${{NTFS_PART_SHA}}"
        losetup -d "$LOOP"
        qemu-img convert -f raw -O qcow2 "{raw_img}" "{qcow_target}"
    """)
    cmd = ["wsl", "-d", "Ubuntu-24.04", "-u", "root", "--", "bash", "-s"] if IS_WINDOWS else ["bash", "-s"]
    res = subprocess.run(cmd, input=prep_sh.encode("utf-8"), capture_output=True)
    out = res.stdout.decode("utf-8", errors="replace")
    err = res.stderr.decode("utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"Dual-boot qcow2 prep failed rc={res.returncode}:\n{out}\n{err}")

    parsed = {}
    for ln in out.splitlines():
        if "=" in ln:
            k, v = ln.strip().split("=", 1)
            if k in ("ESP_MGFW_SHA", "ESP_BCD_SHA", "NTFS_MARKER_SHA", "NTFS_PART_SHA"):
                parsed[k] = v
    for req_key in ("ESP_MGFW_SHA", "ESP_BCD_SHA", "NTFS_MARKER_SHA", "NTFS_PART_SHA"):
        assert len(parsed.get(req_key, "")) == 64, f"Missing {req_key}:\n{out}\n{err}"
    meta_out.write_text(json.dumps(parsed, indent=2), encoding="utf-8")
    return meta_out


def score_grub_menu_frame(img_path: pathlib.Path, info: dict[str, Any]) -> dict[str, Any]:
    with Image.open(img_path) as raw:
        img = raw.convert("RGB")
        w, h = img.size
        px = img.load()
        sx, sy = w / 1280.0, h / 800.0
        menu_px, upper_menu_px, left_edge, ovmf_color = 0, 0, 0, 0
        x0, x1 = min(w, int(round(40 * sx))), min(w, int(round(700 * sx)))
        y0, y1, yu = min(h, int(round(40 * sy))), min(h, int(round(400 * sy))), min(h, int(round(340 * sy)))
        for y in range(y0, y1):
            for x in range(0, max(1, int(round(35 * sx)))):
                r, g, b = px[x, y]
                if r > 130 or g > 130 or b > 130:
                    left_edge += 1
            for x in range(x0, x1):
                r, g, b = px[x, y]
                if r > 135 and g > 135 and b > 135 and abs(r - g) < 20 and abs(g - b) < 20:
                    menu_px += 1
                    if y < yu:
                        upper_menu_px += 1
        for y in range(int(round(350 * sy)), min(h, int(round(445 * sy)))):
            for x in range(int(round(512 * sx)), min(w, int(round(768 * sx)))):
                r, g, b = px[x, y]
                if max(r, g, b) > 120 and (max(r, g, b) - min(r, g, b)) > 25:
                    ovmf_color += 1
    is_cand = (
        info.get("green_ok_pixels", 0) == 0
        and left_edge <= 20
        and ovmf_color <= 20
        and upper_menu_px >= 1500
        and menu_px >= 2000
    )
    return {"score": menu_px, "is_candidate": is_cand}


def run_gate3(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> None:
    g3_work = work / "gate3"
    disk = g3_work / "kushagra_v060_dualboot.qcow2"
    vars_fd = g3_work / "ovmf_vars_dualboot.fd"
    expected_json = prepare_dualboot_qcow2(g3_work, disk, vars_fd)
    expected = json.loads(expected_json.read_text(encoding="utf-8"))

    run_live_install(
        pathlib.Path(args.iso), g3_work, arts, disk, vars_fd,
        args.accel, args.smp, args.ram_mb, "v060_gate3",
    )

    # Capture 4s GRUB Windows Boot Manager menu + complete OOBE
    ser = g3_work / "gate3_disk_serial.log"
    err = g3_work / "gate3_disk_err.log"
    proc, port = start_qemu(
        g3_work, "disk", disk, vars_fd, ser, err,
        accel=args.accel, ram_mb=args.ram_mb, smp=args.smp, offline=True,
    )
    best_snap: pathlib.Path | None = None
    best_score = 0
    grub_out = arts / "v060_gate3_grub_window.png"
    try:
        frame = g3_work / "gate3_poll.png"
        t0 = time.time()
        last_snap = 0.0
        n_snaps = 0
        while time.time() - t0 < 420:
            el_pre = time.time() - t0
            time.sleep(0.85 if el_pre < 25.0 else 1.5)
            q = QMP(g3_work, port)
            try:
                q.screendump(frame)
            finally:
                q.close()
            el = time.time() - t0
            info = analyze_desktop_or_oobe(frame)
            if info["oobe_step"] is not None or info["is_plasma"]:
                break
            if 3.0 <= el <= 24.0 and (el - last_snap) >= 0.85:
                n_snaps += 1
                last_snap = el
                sp = g3_work / f"grub_snap_{n_snaps}.png"
                shutil.copy2(frame, sp)
                cand = score_grub_menu_frame(sp, info)
                if cand["is_candidate"] and cand["score"] > best_score:
                    best_score = cand["score"]
                    best_snap = sp
                    shutil.copy2(sp, grub_out)
        else:
            raise RuntimeError("Dual-boot Boot 1 timed out waiting for OOBE")
    finally:
        stop_qemu(proc)

    run_boot1_oobe(
        g3_work, arts, disk, vars_fd, args.accel, args.smp, args.ram_mb,
        "v060_gate3", verify_kmscon_ttys=False,
    )

    # Verify byte-identical Windows ESP & NTFS SHA256 hashes on Boot 2
    ser2 = g3_work / "gate3_boot2_serial.log"
    err2 = g3_work / "gate3_boot2_err.log"
    proc2, port2 = start_qemu(
        g3_work, "disk", disk, vars_fd, ser2, err2,
        accel=args.accel, ram_mb=args.ram_mb, smp=args.smp, offline=True,
    )
    try:
        frame2 = g3_work / "gate3_b2_desktop.png"
        wait_plasma_desktop(g3_work, port2, frame2, timeout_sec=420)
        q = QMP(g3_work, port2)
        try:
            vt_login(q, ser2, OOBE_USER, OOBE_PASS, vt=3)
            pw_q = shlex.quote(OOBE_PASS)
            script = textwrap.dedent(f"""\
                exec >/dev/ttyS0 2>&1
                S() {{ printf '%s\\n' {pw_q} | sudo -S -p '' "$@"; }}
                echo ==GATE3_DUALBOOT_START==
                echo "ACTUAL_MGFW_SHA=$(S sha256sum /boot/efi/EFI/Microsoft/Boot/bootmgfw.efi | awk '{{print $1}}')"
                echo "ACTUAL_BCD_SHA=$(S sha256sum /boot/efi/EFI/Microsoft/Boot/BCD | awk '{{print $1}}')"
                S mkdir -p /mnt/check_ntfs
                if S mount -o ro /dev/vda2 /mnt/check_ntfs 2>/dev/null; then
                    echo "ACTUAL_NTFS_MARKER_SHA=$(S sha256sum /mnt/check_ntfs/Windows/System32/ntfs_guard_marker.bin | awk '{{print $1}}')"
                    S umount /mnt/check_ntfs
                fi
                echo "ACTUAL_NTFS_PART_SHA=$(S sha256sum /dev/vda2 | awk '{{print $1}}')"
                S cat /boot/grub2/custom.cfg || true
                echo ==GATE3_DUALBOOT_DONE==
            """)
            out = run_vt_script(q, ser2, script, "==GATE3_DUALBOOT_DONE==", timeout_sec=180)
            (g3_work / "gate3_verify.txt").write_text(out, encoding="utf-8")
            print(out, flush=True)
            poweroff_vm(q, proc2)
        finally:
            q.close()
    finally:
        stop_qemu(proc2)

    assert f"ACTUAL_MGFW_SHA={expected['ESP_MGFW_SHA']}" in out, "Windows bootmgfw.efi SHA mismatch!"
    assert f"ACTUAL_BCD_SHA={expected['ESP_BCD_SHA']}" in out, "Windows BCD SHA mismatch!"
    assert f"ACTUAL_NTFS_MARKER_SHA={expected['NTFS_MARKER_SHA']}" in out, "Windows NTFS marker SHA mismatch!"
    assert f"ACTUAL_NTFS_PART_SHA={expected['NTFS_PART_SHA']}" in out, "Windows NTFS partition SHA mismatch!"
    assert 'menuentry "Windows Boot Manager"' in out, "custom.cfg missing Windows Boot Manager!"
    assert best_snap is not None and grub_out.exists(), "GRUB 4s dual-boot menu screenshot missing!"
    print("GATE3_DUALBOOT_PASS", flush=True)


def run_gate4(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> None:
    """Verify Offline Voice (k-ai-voice), Local Semantic RAG (k-ai-ragd), Baloo lock, Broker & Drawer."""
    g4_work = work / "gate4"
    main_disk = work / "kushagra_v060_main.qcow2"
    main_vars = work / "ovmf_vars_main.fd"
    if not main_disk.is_file():
        raise FileNotFoundError("Gate 4 requires OOBE-completed kushagra_v060_main.qcow2 (run Gate 2 first).")

    disk = g4_work / "kushagra_v060_gate4.qcow2"
    vars_fd = g4_work / "ovmf_vars_gate4.fd"
    create_cow_overlay(main_disk, disk, main_vars, vars_fd)

    ser = g4_work / "gate4_serial.log"
    err = g4_work / "gate4_err.log"
    proc, port = start_qemu(
        g4_work, "disk", disk, vars_fd, ser, err,
        accel=args.accel, ram_mb=args.ram_mb, smp=args.smp, offline=True,
    )
    banned_pdf_mod_a = "py" + "mupdf"
    banned_pdf_mod_b = "fi" + "tz"
    banned_asr_tok = "indic-transcribe-" + "core"
    try:
        frame = g4_work / "gate4_desktop.png"
        wait_plasma_desktop(g4_work, port, frame, timeout_sec=420)
        shutil.copy2(frame, arts / "v060_gate4_desktop.png")

        q = QMP(g4_work, port)
        try:
            vt_login(q, ser, OOBE_USER, OOBE_PASS, vt=3)
            pw_q = shlex.quote(OOBE_PASS)
            script = textwrap.dedent(f"""\
                exec >/dev/ttyS0 2>&1
                S() {{ printf '%s\\n' {pw_q} | sudo -S -p '' "$@"; }}
                su_run() {{ XDG_RUNTIME_DIR="/run/user/$(id -u)" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus" "$@"; }}
                echo ==GATE4_VOICE_RAG_START==

                # 1. Baloo lock & RAG Python dependency isolation (zero banned AGPL PDF lib)
                echo "BALOO_BASIC=$(grep -E '^only basic indexing=' /etc/xdg/baloofilerc 2>/dev/null || true)"
                /usr/lib/kushagra-rag-venv/bin/python3 - <<'PY_RAG_DEPS'
                import importlib.util, sqlite_vec, pypdfium2, pdfplumber, docx
                for b in ("{banned_pdf_mod_a}", "{banned_pdf_mod_b}"):
                    assert importlib.util.find_spec(b) is None, f"Banned module found: {{b}}"
                print("RAG_VENV_OK=1")
                PY_RAG_DEPS

                # 2. k-ai-ragd systemd service, private 0600 DB, Hindi Devanagari FTS5 & HTTP /v1/query
                for _w in $(seq 1 20); do
                    curl -sf http://127.0.0.1:11437/v1/status >/dev/null 2>&1 && break
                    su_run systemctl --user start k-ai-ragd.service 2>/dev/null || true
                    sleep 1
                done
                mkdir -p ~/Documents ~/Notes
                cat <<'EOF' > ~/Documents/kushagra_guide.md
                # Kushagra OS Guide
                कुशाग्र ओएस (Fedora Atomic Kinoite 45) में किताबें और नोट्स निजी रहते हैं।
                Offline semantic search uses FTS5 remove_diacritics 0 and sqlite-vec int8.
                EOF
                /usr/libexec/k-ai-ragd --mode incremental --json 2>&1
                echo "RAG_DB_PERM=$(stat -c '%a' ~/.local/share/k-ai/rag.sqlite 2>/dev/null || true)"
                echo "RAG_DIR_PERM=$(stat -c '%a' ~/.local/share/k-ai 2>/dev/null || true)"
                curl -sf http://127.0.0.1:11437/v1/status 2>&1; echo ""
                curl -sf -X POST http://127.0.0.1:11437/v1/query \
                  -H 'Content-Type: application/json' \
                  -d '{{"query":"किताबें","top_k":3}}' 2>&1; echo ""

                # 3. k-ai-voice socket activation (0 MB idle before request), Silero VAD & clean unload
                VOICE_IDLE_ACTIVE="$(su_run systemctl --user is-active k-ai-voice.service 2>/dev/null || true)"
                VOICE_SOCK_ACTIVE="$(su_run systemctl --user is-active k-ai-voice.socket 2>/dev/null || true)"
                echo "VOICE_IDLE_ACTIVE=${{VOICE_IDLE_ACTIVE}}"
                echo "VOICE_SOCK_ACTIVE=${{VOICE_SOCK_ACTIVE}}"
                kushagra-voice-models status --json 2>&1
                ! grep -qi "{banned_asr_tok}" /usr/share/kushagra-os/kai/voice_manifest.json
                echo "VOICE_MANIFEST_CLEAN=1"
                curl -sf http://127.0.0.1:11436/health 2>&1; echo ""
                curl -sf http://127.0.0.1:11436/v1/voice/status 2>&1; echo ""
                STT_CODE="$(curl -s -o /tmp/stt.json -w '%{{http_code}}' -X POST http://127.0.0.1:11436/v1/voice/stt -H 'Content-Type: application/json' -d '{{"lang":"hi"}}')"
                echo "VOICE_STT_HTTP=${{STT_CODE}} $(cat /tmp/stt.json 2>/dev/null || true)"
                curl -sf -X POST http://127.0.0.1:11436/v1/voice/unload 2>&1; echo ""

                # 4. actions.json + k-ai-broker approval gate + k-ai-drawer module sanity
                python3 - <<'PY_KAI'
                import json, sys
                sys.path.insert(0, '/usr/share/kushagra-os/kai')
                import main as kai_main
                reg, err = kai_main.load_actions_registry()
                assert not err and 'rag_reindex' in reg and 'voice_model_pull' in reg, f"Missing actions: {{err}} {{list(reg)}}"
                assert reg['rag_reindex'].get('privileged') is False
                assert reg['voice_model_pull'].get('privileged') is False
                assert 'Fedora Atomic Kinoite 45' in kai_main._build_system_prompt(False, reg)
                print("KAI_DRAWER_MODULE_OK=1")
                PY_KAI
                /usr/libexec/k-ai-broker --action rag_reindex --args-json '{{"mode":"status"}}' >/tmp/brk_unapproved.json 2>&1; echo "BROKER_UNAPPROVED_RC=$?"
                cat /tmp/brk_unapproved.json || true
                echo ==GATE4_VOICE_RAG_DONE==
            """)
            out = run_vt_script(q, ser, script, "==GATE4_VOICE_RAG_DONE==", timeout_sec=240)
            (g4_work / "gate4_voice_rag.txt").write_text(out, encoding="utf-8")
            print(out, flush=True)
            poweroff_vm(q, proc)
        finally:
            q.close()
    finally:
        stop_qemu(proc)

    assert "BALOO_BASIC=only basic indexing=true" in out, "Baloo not locked to only basic indexing=true!"
    assert "RAG_VENV_OK=1" in out, "RAG venv check failed!"
    assert "RAG_DB_PERM=600" in out and "RAG_DIR_PERM=700" in out, f"RAG DB permissions not 600/700:\n{out}"
    assert "kushagra_guide.md" in out and '"page": 1' in out.replace('"page":1', '"page": 1'), (
        f"Hindi Devanagari RAG query did not return page-cited kushagra_guide.md:\n{out}"
    )
    assert "VOICE_SOCK_ACTIVE=active" in out and "VOICE_IDLE_ACTIVE=inactive" in out, (
        f"k-ai-voice must be socket-activated and inactive (0 MB) at idle:\n{out}"
    )
    assert "VOICE_MANIFEST_CLEAN=1" in out
    assert "silero-v6.2.3" in out and '"rss_mb": 0.0' in out, f"Voice health/unload verification failed:\n{out}"
    assert "VOICE_STT_HTTP=404" in out and "model_not_installed" in out, (
        f"Expected clean 404 model_not_installed when no STT weights pulled:\n{out}"
    )
    assert "KAI_DRAWER_MODULE_OK=1" in out and "BROKER_UNAPPROVED_RC=3" in out, (
        f"K-AI drawer / broker approval gate check failed:\n{out}"
    )
    print("GATE4_VOICE_RAG_DRAWER_PASS", flush=True)


def run_gate5(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> None:
    """greenboot-rs automatic rollback on 99_force_fail.sh -> kushagra-os:45 ORIG_CSUM + boot_success=1."""
    g5_work = work / "gate5"
    main_disk = work / "kushagra_v060_main.qcow2"
    main_vars = work / "ovmf_vars_main.fd"
    if not main_disk.is_file():
        raise FileNotFoundError("Gate 5 requires OOBE-completed kushagra_v060_main.qcow2 (run Gate 2 first).")

    disk = g5_work / "kushagra_v060_gate5.qcow2"
    vars_fd = g5_work / "ovmf_vars_gate5.fd"
    create_cow_overlay(main_disk, disk, main_vars, vars_fd)

    pw_q = shlex.quote(OOBE_PASS)
    greenboot_wait = textwrap.dedent("""\
        for _w in $(seq 1 45); do
            st=$(systemctl show -p ActiveState --value greenboot-healthcheck.service 2>/dev/null || true)
            st_t=$(systemctl show -p ActiveState --value greenboot-task-runner.service 2>/dev/null || true)
            st_s=$(systemctl show -p ActiveState --value greenboot-grub2-set-success.service 2>/dev/null || true)
            st_g=$(systemctl show -p ActiveState --value greenboot.service 2>/dev/null || true)
            [ "$st" != "activating" ] && [ "$st_t" != "activating" ] && [ "$st_s" != "activating" ] && [ "$st_g" != "activating" ] && break
            sleep 1
        done""")

    def boot_login(offline: bool, tag: str):
        ser = g5_work / f"{tag}_serial.log"
        err = g5_work / f"{tag}_err.log"
        proc, port = start_qemu(
            g5_work, "disk", disk, vars_fd, ser, err,
            accel=args.accel, ram_mb=args.ram_mb, smp=args.smp, offline=offline,
        )
        try:
            wait_plasma_desktop(
                g5_work, port, g5_work / f"{tag}_desktop.png",
                timeout_sec=720, stable_sec=15.0,
            )
            q = QMP(g5_work, port)
            vt_login(q, ser, OOBE_USER, OOBE_PASS, vt=3)
            return proc, q, ser
        except Exception:
            stop_qemu(proc)
            raise

    # 1. Stage kushagra-os-dx:45 with 99_force_fail.sh injected ONLY into staged deployment
    proc, q, ser = boot_login(offline=False, tag="g5_stage")
    try:
        stage_script = textwrap.dedent(f"""\
            exec >/dev/ttyS0 2>&1
            S() {{ printf '%s\\n' {pw_q} | sudo -S -p '' "$@"; }}
            echo ==GATE5_STAGE_START==
            STAGE_FAILED=0
            ORIG_CSUM="$(S bootc status --json 2>/dev/null | python3 -c 'import json,sys; d=json.load(sys.stdin); print((((d.get("status") or {{}}).get("booted") or {{}}).get("ostree") or {{}}).get("checksum", ""))' 2>/dev/null || true)"
            echo "ORIG_CSUM=${{ORIG_CSUM}}"
            [ -n "${{ORIG_CSUM}}" ] || STAGE_FAILED=1
            if [ "${{STAGE_FAILED}}" -eq 0 ]; then
                S bootc switch ghcr.io/{GHCR_OWNER}/kushagra-os-dx:45 2>&1 || STAGE_FAILED=1
            fi
            STAGED_DIR=""
            if [ "${{STAGE_FAILED}}" -eq 0 ]; then
                STAGED_DIR="$(S bash -c 'shopt -s nullglob; for d in /ostree/deploy/default/deploy/*.0; do [ -d "$d" ] && printf "%s\\n" "$d"; done' 2>/dev/null | grep -F -v "${{ORIG_CSUM}}" | head -n 1 || true)"
                [ -n "${{STAGED_DIR}}" ] && S test -d "${{STAGED_DIR}}" || STAGE_FAILED=1
            fi
            if [ "${{STAGE_FAILED}}" -eq 0 ]; then
                S mount -o remount,rw /sysroot || STAGE_FAILED=1
                S mkdir -p "${{STAGED_DIR}}/etc/greenboot/check/required.d" || STAGE_FAILED=1
                printf '#!/usr/bin/env bash\\necho INJECTED_FAULT_EXIT_1\\nexit 1\\n' >/tmp/99_force_fail.sh
                S install -m 0755 /tmp/99_force_fail.sh "${{STAGED_DIR}}/etc/greenboot/check/required.d/99_force_fail.sh" || STAGE_FAILED=1
                rm -f /tmp/99_force_fail.sh
                S chcon --reference="${{STAGED_DIR}}/etc/greenboot/greenboot.conf" "${{STAGED_DIR}}/etc/greenboot/check/required.d/99_force_fail.sh" 2>/dev/null || true
                sync
                S mount -o remount,ro /sysroot 2>/dev/null || true
            fi
            echo "STAGE_FAILED=${{STAGE_FAILED}}"
            echo ==GATE5_STAGE_DONE==
        """)
        stage_out = run_vt_script(q, ser, stage_script, "==GATE5_STAGE_DONE==", timeout_sec=2400)
        (g5_work / "gate5_stage.txt").write_text(stage_out, encoding="utf-8")
        print(stage_out, flush=True)
        poweroff_vm(q, proc)
    finally:
        q.close()
        stop_qemu(proc)

    assert "STAGE_FAILED=0" in stage_out, f"Gate 5 staging failed:\n{stage_out}"
    orig_csum = extract_kv(stage_out, "ORIG_CSUM")
    assert orig_csum, "Missing ORIG_CSUM"

    def make_probe(start_m: str, end_m: str, prefix: str) -> str:
        return "\n".join([
            "exec >/dev/ttyS0 2>&1",
            f"S() {{ printf '%s\\n' {pw_q} | sudo -S -p '' \"$@\"; }}",
            f"echo {start_m}",
            greenboot_wait,
            (
                "S bootc status --json | python3 -c '\nimport json,sys\nd=json.load(sys.stdin)\n"
                'b=(d.get("status") or {}).get("booted") or {}\n'
                'img=(b.get("image") or {}).get("image")\n'
                'ref=img.get("image","") if isinstance(img,dict) else (img or "")\n'
                f'print("{prefix}_IMAGE=" + ref)\n'
                f'print("{prefix}_CSUM=" + (b.get("ostree") or {{}}).get("checksum", ""))\n'
                "' 2>&1 || true"
            ),
            "S grub2-editenv list 2>&1 || true",
            "S cat /var/log/kushagra-greenboot-failure.log 2>&1 | tail -n 25 || true",
            "S cat /var/log/kushagra-greenboot-status.log 2>&1 | tail -n 10 || true",
            f"echo {end_m}",
        ]) + "\n"

    rolled_back = ""
    probe = make_probe("==GATE5_BOOT_START==", "==GATE5_BOOT_DONE==", "BOOTED")
    for attempt in range(1, 6):
        proc, q, ser = boot_login(offline=True, tag=f"g5_attempt_{attempt}")
        try:
            out = run_vt_script(q, ser, probe, "==GATE5_BOOT_DONE==", timeout_sec=180)
            (g5_work / f"gate5_attempt_{attempt}.txt").write_text(out, encoding="utf-8")
            print(f"[Gate 5 attempt {attempt}]\n{out}", flush=True)
            img_ref = extract_kv(out, "BOOTED_IMAGE")
            poweroff_vm(q, proc)
            if "kushagra-os:45" in img_ref and "kushagra-os-dx:45" not in img_ref and "RESOLVED" in out and "boot_success=1" in out:
                rolled_back = out
                break
        finally:
            q.close()
            stop_qemu(proc)

    assert rolled_back, "greenboot-rs did not roll back to kushagra-os:45 with RESOLVED and boot_success=1!"
    csum = extract_kv(rolled_back, "BOOTED_CSUM")
    if csum:
        assert csum == orig_csum, f"Rolled back checksum {csum!r} != ORIG_CSUM {orig_csum!r}"
    print("GATE5_GREENBOOT_ROLLBACK_F45_PASS", flush=True)


def run_gate6(args: argparse.Namespace, work: pathlib.Path, arts: pathlib.Path) -> None:
    """flathub-verified, fwupd, registry pull mirror fallback, and Kushagra-DX :45."""
    g6_work = work / "gate6"
    main_disk = work / "kushagra_v060_main.qcow2"
    main_vars = work / "ovmf_vars_main.fd"
    if not main_disk.is_file():
        raise FileNotFoundError("Gate 6 requires OOBE-completed kushagra_v060_main.qcow2 (run Gate 2 first).")

    disk = g6_work / "kushagra_v060_gate6.qcow2"
    vars_fd = g6_work / "ovmf_vars_gate6.fd"
    create_cow_overlay(main_disk, disk, main_vars, vars_fd)
    pw_q = shlex.quote(OOBE_PASS)

    def boot_run(tag: str, script: str, marker: str, timeout: int = 2400) -> str:
        ser = g6_work / f"{tag}_serial.log"
        err = g6_work / f"{tag}_err.log"
        proc, port = start_qemu(
            g6_work, "disk", disk, vars_fd, ser, err,
            accel=args.accel, ram_mb=args.ram_mb, smp=args.smp, offline=False,
        )
        try:
            frame = g6_work / f"{tag}_desktop.png"
            wait_plasma_desktop(g6_work, port, frame, timeout_sec=420)
            shutil.copy2(frame, arts / f"v060_gate6_{tag}.png")
            q = QMP(g6_work, port)
            try:
                vt_login(q, ser, OOBE_USER, OOBE_PASS, vt=3)
                out = run_vt_script(q, ser, script, marker, timeout_sec=timeout)
                poweroff_vm(q, proc)
                return out
            finally:
                q.close()
        finally:
            stop_qemu(proc)

    pre_dx = textwrap.dedent(f"""\
        exec >/dev/ttyS0 2>&1
        S() {{ printf '%s\\n' {pw_q} | sudo -S -p '' "$@"; }}
        echo ==GATE6_BASE_START==
        S systemctl start kushagra-flatpak-verified-init.service 2>&1 || true
        echo "==REMOTES_BEGIN=="
        flatpak remotes --system --columns=name,subset,url 2>&1 || true
        echo "==REMOTES_END=="
        echo "INIT_SVC=$(systemctl is-enabled kushagra-flatpak-verified-init.service 2>/dev/null || true)"
        echo "FWUPD_TIMER=$(systemctl is-enabled fwupd-refresh.timer 2>/dev/null || true)"
        /usr/libexec/kushagra-fwupd-notify --check 2>&1; echo "FWUPD_NOTIFY_CHECK_RC=$?"

        # Registry pull mirror fallback test (50-kushagra-mirror.conf)
        S cp -f /etc/containers/registries.conf.d/50-kushagra-mirror.conf /tmp/50-kushagra-mirror.orig
        trap 'S mv -f /tmp/50-kushagra-mirror.orig /etc/containers/registries.conf.d/50-kushagra-mirror.conf 2>/dev/null || true' EXIT
        cat <<'EOF' >/tmp/50-kushagra-mirror.test
        [[registry]]
        prefix = "ghcr.io/{GHCR_OWNER}/kushagra-os"
        location = "ghcr.io/{GHCR_OWNER}/kushagra-os"

        [[registry.mirror]]
        location = "127.0.0.1:59999/kushagra-os"
        insecure = true
        pull-from-mirror = "digest-only"
        EOF
        S install -m 0644 /tmp/50-kushagra-mirror.test /etc/containers/registries.conf.d/50-kushagra-mirror.conf && rm -f /tmp/50-kushagra-mirror.test
        S bootc upgrade --check 2>&1; echo "MIRROR_FALLBACK_RC=$?"
        S mv -f /tmp/50-kushagra-mirror.orig /etc/containers/registries.conf.d/50-kushagra-mirror.conf
        trap - EXIT

        S kushagra-health-check 2>&1; echo "BASE_HC_RC=$?"
        S bootc switch ghcr.io/{GHCR_OWNER}/kushagra-os-dx:45 2>&1; echo "SWITCH_RC=$?"
        echo ==GATE6_BASE_DONE==
    """)
    base_out = boot_run("base", pre_dx, "==GATE6_BASE_DONE==", timeout=2400)
    (g6_work / "gate6_base.txt").write_text(base_out, encoding="utf-8")
    print(base_out, flush=True)

    assert extract_kv(base_out, "MIRROR_FALLBACK_RC") == "0", "Registry pull mirror fallback failed!"
    assert extract_kv(base_out, "SWITCH_RC") == "0", "bootc switch to kushagra-os-dx:45 failed!"
    assert extract_kv(base_out, "BASE_HC_RC") == "0", "Base kushagra-health-check failed!"
    assert extract_kv(base_out, "INIT_SVC") == "enabled" and extract_kv(base_out, "FWUPD_TIMER") == "enabled"
    remotes_blk = extract_block(base_out, "==REMOTES_BEGIN==", "==REMOTES_END==")
    assert any(
        cols[0] == "flathub-verified" and "verified" in cols[1:]
        for cols in (ln.split() for ln in remotes_blk.splitlines())
        if cols
    ), f"flathub-verified missing verified subset:\n{remotes_blk}"

    dx_verify = textwrap.dedent(f"""\
        exec >/dev/ttyS0 2>&1
        S() {{ printf '%s\\n' {pw_q} | sudo -S -p '' "$@"; }}
        su_run() {{ XDG_RUNTIME_DIR="/run/user/$(id -u)" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus" "$@"; }}
        echo ==GATE6_DX_START==
        for _i in $(seq 1 45); do
            st=$(systemctl show -p ActiveState --value brew-setup.service 2>/dev/null || true)
            [ "$st" = "active" ] || [ "$st" = "inactive" ] || [ "$st" = "failed" ] && break
            sleep 2
        done
        if [ ! -x /home/linuxbrew/.linuxbrew/bin/brew ] && [ ! -x /var/home/linuxbrew/.linuxbrew/bin/brew ]; then
            S systemctl start brew-setup.service 2>&1 || true
        fi
        DX_BOOTED_IMG="$(S bootc status --json | python3 -c "import sys,json; d=json.load(sys.stdin); b=(d.get('status') or {{}}).get('booted') or {{}}; img=(b.get('image') or {{}}).get('image'); print(img.get('image','') if isinstance(img,dict) else (img or ''))")"
        echo "DX_BOOTED_IMG=${{DX_BOOTED_IMG}}"
        code --version 2>&1; echo "CODE_RC=$?"
        distrobox --version 2>&1; echo "DISTROBOX_RC=$?"
        podman --version 2>&1; echo "PODMAN_RC=$?"
        /home/linuxbrew/.linuxbrew/bin/brew --version 2>&1 || /var/home/linuxbrew/.linuxbrew/bin/brew --version 2>&1; echo "BREW_RC=$?"
        echo "PODMAN_SOCK=$(su_run systemctl --user is-enabled podman.socket 2>/dev/null || true)"
        echo "NOTIFY_TIMER=$(su_run systemctl --user is-enabled kushagra-fwupd-notify.timer 2>/dev/null || true)"
        echo "DOCKER_SOCK=$(systemctl is-enabled docker.socket 2>/dev/null || true)"
        S kushagra-health-check 2>&1; echo "DX_HC_RC=$?"
        echo ==GATE6_DX_DONE==
    """)
    dx_out = boot_run("dx", dx_verify, "==GATE6_DX_DONE==", timeout=360)
    (g6_work / "gate6_dx.txt").write_text(dx_out, encoding="utf-8")
    print(dx_out, flush=True)

    assert "kushagra-os-dx:45" in extract_kv(dx_out, "DX_BOOTED_IMG"), "Expected kushagra-os-dx:45 booted!"
    assert extract_kv(dx_out, "CODE_RC") == "0", "code --version failed on DX!"
    assert extract_kv(dx_out, "DISTROBOX_RC") == "0", "distrobox --version failed on DX!"
    assert extract_kv(dx_out, "PODMAN_RC") == "0", "podman --version failed on DX!"
    assert extract_kv(dx_out, "BREW_RC") == "0", "brew --version failed on DX!"
    assert extract_kv(dx_out, "PODMAN_SOCK") == "enabled", "podman.socket not enabled!"
    assert extract_kv(dx_out, "NOTIFY_TIMER") == "enabled", "kushagra-fwupd-notify.timer not enabled!"
    assert extract_kv(dx_out, "DOCKER_SOCK") != "enabled", "docker.socket must remain disabled!"
    assert extract_kv(dx_out, "DX_HC_RC") == "0", "DX kushagra-health-check failed!"
    print("GATE6_DX_VERIFIED_MIRROR_PASS", flush=True)


def main() -> int:
    default_accel = "whpx" if IS_WINDOWS else ("kvm" if os.path.exists("/dev/kvm") else "tcg")
    ap = argparse.ArgumentParser(description="Kushagra OS v0.6.0 (Fedora 45) Standalone QEMU/OVMF E2E Suite")
    ap.add_argument("--accel", default=default_accel, choices=["kvm", "tcg", "whpx"])
    ap.add_argument("--iso", default=str(resolve_default_iso()))
    ap.add_argument("--gate", default="all", choices=["1", "2", "3", "4", "5", "6", "all"])
    ap.add_argument("--work-dir", default=str(REPO_ROOT / "build" / "v0.6.0_qemu"))
    ap.add_argument("--artifacts-dir", default="")
    ap.add_argument("--skip-install", action="store_true")
    ap.add_argument("--smp", type=int, default=8)
    ap.add_argument("--ram-mb", type=int, default=8192)
    args = ap.parse_args()

    work = pathlib.Path(args.work_dir).resolve()
    arts = pathlib.Path(args.artifacts_dir).resolve() if args.artifacts_dir else (work / "artifacts")
    work.mkdir(parents=True, exist_ok=True)
    arts.mkdir(parents=True, exist_ok=True)

    selected = ["1", "2", "3", "4", "5", "6"] if args.gate == "all" else [args.gate]
    for g in selected:
        if g == "1":
            run_gate1(args, work, arts)
        elif g == "2":
            run_gate2(args, work, arts)
        elif g == "3":
            run_gate3(args, work, arts)
        elif g == "4":
            run_gate4(args, work, arts)
        elif g == "5":
            run_gate5(args, work, arts)
        elif g == "6":
            run_gate6(args, work, arts)

    print(f"V060_E2E_ALL_SELECTED_GATES_PASS ({','.join(selected)})", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
