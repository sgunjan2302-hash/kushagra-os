#!/usr/bin/env bash
set -euo pipefail

# Kushagra OS — UEFI (OVMF) QEMU/KVM LiveCD ISO Smoke-Test & Verification Harness
# Works on stock Kushagra OS host (uses qemu-img qcow2 if available, else truncate sparse raw).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

ISO_PATH=""
WORK_DIR="/var/tmp/kushagra-kvm-smoke"
RAM_MB=4096
DISK_GB=25
TIMEOUT_SEC=120
DRY_RUN=0
KEEP_WORK=0

QEMU_PID=""
DISK_PATH=""
DISK_FORMAT=""
OVMF_CODE=""
OVMF_VARS_SRC=""
OVMF_VARS_WORK=""
QMP_SOCK=""
TMP_PPM=""
SERIAL_LOG=""
QEMU_LOG=""
FINAL_PNG=""
TIMEOUT_PNG=""
CLEANUP_DONE=0

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Boot a Kushagra OS LiveCD ISO headlessly under QEMU/KVM + UEFI (OVMF), monitor
serial output for kernel panics, poll QMP screendumps until a stabilized
graphical Wayland + K-Installer frame (>50% non-black pixels) appears, save a
PNG screenshot in --work-dir, and shut down cleanly via QMP quit.

Options:
  --iso <path>          Path to KushagraOS LiveCD ISO (required unless --dry-run)
  --work-dir <dir>      Working directory (default: /var/tmp/kushagra-kvm-smoke)
  --ram-mb <mb>         Guest RAM in MiB (default: 4096)
  --disk-gb <gb>        Virtual disk size in GiB (default: 25)
  --timeout-sec <sec>   Boot smoke timeout in seconds (default: 120)
  --dry-run             Verify /dev/kvm, QEMU, OVMF, and 25G disk staging without booting
  --keep-work           Preserve staged virtual disk and OVMF_VARS.fd on exit
  -h, --help            Show this help message and exit

Examples:
  $(basename "$0") --dry-run
  $(basename "$0") --iso /var/tmp/KushagraOS-45.iso
  $(basename "$0") --iso /var/tmp/KushagraOS-45.iso --ram-mb 4096 --disk-gb 25 --timeout-sec 120 --keep-work
EOF
}

require_pos_int() {
    local flag="$1"
    local val="$2"
    if ! [[ "${val}" =~ ^[1-9][0-9]*$ ]]; then
        echo "ERROR: ${flag} must be a positive integer (got '${val}')." >&2
        exit 2
    fi
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --iso)
            [ "$#" -ge 2 ] || { echo "ERROR: Missing argument for --iso" >&2; exit 2; }
            ISO_PATH="$2"
            shift 2
            ;;
        --work-dir)
            [ "$#" -ge 2 ] || { echo "ERROR: Missing argument for --work-dir" >&2; exit 2; }
            WORK_DIR="$2"
            shift 2
            ;;
        --ram-mb)
            [ "$#" -ge 2 ] || { echo "ERROR: Missing argument for --ram-mb" >&2; exit 2; }
            RAM_MB="$2"
            require_pos_int "--ram-mb" "${RAM_MB}"
            shift 2
            ;;
        --disk-gb)
            [ "$#" -ge 2 ] || { echo "ERROR: Missing argument for --disk-gb" >&2; exit 2; }
            DISK_GB="$2"
            require_pos_int "--disk-gb" "${DISK_GB}"
            shift 2
            ;;
        --timeout-sec)
            [ "$#" -ge 2 ] || { echo "ERROR: Missing argument for --timeout-sec" >&2; exit 2; }
            TIMEOUT_SEC="$2"
            require_pos_int "--timeout-sec" "${TIMEOUT_SEC}"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        --keep-work)
            KEEP_WORK=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: Unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

cleanup() {
    local rc=$?
    if [ "${CLEANUP_DONE}" -eq 1 ]; then
        return "${rc}"
    fi
    CLEANUP_DONE=1

    if [ -n "${QEMU_PID}" ] && kill -0 "${QEMU_PID}" 2>/dev/null; then
        if [ -n "${QMP_SOCK}" ] && [ -S "${QMP_SOCK}" ] && command -v python3 >/dev/null 2>&1; then
            python3 - "${QMP_SOCK}" <<'PY' >/dev/null 2>&1 || true
import json, socket, sys
sock_path = sys.argv[1]
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(2.0)
s.connect(sock_path)
s.recv(4096)
s.sendall(b'{"execute":"qmp_capabilities"}\n')
s.recv(4096)
s.sendall(b'{"execute":"quit"}\n')
s.recv(4096)
s.close()
PY
            for _ in 1 2 3 4 5 6; do
                kill -0 "${QEMU_PID}" 2>/dev/null || break
                sleep 0.25
            done
        fi
        if kill -0 "${QEMU_PID}" 2>/dev/null; then
            kill -TERM "${QEMU_PID}" 2>/dev/null || true
            for _ in 1 2 3 4; do
                kill -0 "${QEMU_PID}" 2>/dev/null || break
                sleep 0.25
            done
        fi
        if kill -0 "${QEMU_PID}" 2>/dev/null; then
            kill -KILL "${QEMU_PID}" 2>/dev/null || true
        fi
        wait "${QEMU_PID}" 2>/dev/null || true
    fi

    rm -f -- "${QMP_SOCK}" "${TMP_PPM}" 2>/dev/null || true

    if [ "${KEEP_WORK}" -eq 0 ]; then
        rm -f -- "${DISK_PATH}" "${OVMF_VARS_WORK}" 2>/dev/null || true
        if [ "${DRY_RUN}" -eq 1 ] && [ -d "${WORK_DIR}" ]; then
            rmdir --ignore-fail-on-non-empty -- "${WORK_DIR}" 2>/dev/null || true
        fi
    fi

    return "${rc}"
}

on_signal() {
    local sig="$1"
    echo "" >&2
    echo "[ABORT] Caught signal ${sig}; terminating QEMU and cleaning up..." >&2
    cleanup
    exit 130
}

trap cleanup EXIT
trap 'on_signal INT' INT
trap 'on_signal TERM' TERM

# 1. Validate ISO path requirement
if [ -n "${ISO_PATH}" ]; then
    if [ ! -f "${ISO_PATH}" ] || [ ! -r "${ISO_PATH}" ]; then
        echo "ERROR: ISO file not found or unreadable: ${ISO_PATH}" >&2
        exit 1
    fi
    ISO_PATH="$(readlink -f "${ISO_PATH}")"
    if [ ! -s "${ISO_PATH}" ]; then
        echo "ERROR: ISO file is empty (0 bytes): ${ISO_PATH}" >&2
        exit 1
    fi
elif [ "${DRY_RUN}" -eq 0 ]; then
    echo "ERROR: --iso <path> is required when running live KVM smoke test." >&2
    echo "Hint: run '$(basename "$0") --dry-run' to preflight host KVM/OVMF/disk readiness." >&2
    exit 2
fi

# 2. Check KVM, QEMU, and Python3 readiness
if [ ! -e /dev/kvm ]; then
    echo "ERROR: /dev/kvm does not exist. Enable CPU virtualization (VT-x / AMD-V) in BIOS/UEFI." >&2
    exit 1
fi
if [ ! -r /dev/kvm ] || [ ! -w /dev/kvm ]; then
    echo "ERROR: /dev/kvm is not read/write accessible for $(id -un). Run: sudo usermod -aG kvm $(id -un)" >&2
    exit 1
fi
if ! command -v qemu-system-x86_64 >/dev/null 2>&1; then
    echo "ERROR: qemu-system-x86_64 not found in PATH." >&2
    exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 not found in PATH." >&2
    exit 1
fi

# 3. Locate matched OVMF_CODE.fd / OVMF_VARS.fd pair
find_ovmf_pair() {
    local code_cand vars_cand
    local pairs=(
        "/usr/share/OVMF/OVMF_CODE.fd:/usr/share/OVMF/OVMF_VARS.fd"
        "/usr/share/edk2/ovmf/OVMF_CODE.fd:/usr/share/edk2/ovmf/OVMF_VARS.fd"
        "/usr/share/OVMF/OVMF_CODE_4M.fd:/usr/share/OVMF/OVMF_VARS_4M.fd"
        "/usr/share/edk2/ovmf/OVMF_CODE_4M.fd:/usr/share/edk2/ovmf/OVMF_VARS_4M.fd"
    )
    for pair in "${pairs[@]}"; do
        code_cand="${pair%%:*}"
        vars_cand="${pair##*:}"
        if [ -r "${code_cand}" ] && [ -r "${vars_cand}" ]; then
            OVMF_CODE="$(readlink -f "${code_cand}")"
            OVMF_VARS_SRC="$(readlink -f "${vars_cand}")"
            return 0
        fi
    done
    return 1
}

if ! find_ovmf_pair; then
    echo "ERROR: Could not find matched OVMF_CODE.fd / OVMF_VARS.fd under /usr/share/OVMF/ or /usr/share/edk2/ovmf/." >&2
    exit 1
fi

# 4. Prepare work directory and stage 25 GB virtual disk + OVMF_VARS.fd
mkdir -p "${WORK_DIR}"
WORK_DIR="$(readlink -f "${WORK_DIR}")"

OVMF_VARS_WORK="${WORK_DIR}/OVMF_VARS.fd"
QMP_SOCK="${WORK_DIR}/qmp.sock"
TMP_PPM="${WORK_DIR}/screendump.ppm"
SERIAL_LOG="${WORK_DIR}/serial.log"
QEMU_LOG="${WORK_DIR}/qemu.log"
FINAL_PNG="${WORK_DIR}/kushagra-live-kinstaller.png"
TIMEOUT_PNG="${WORK_DIR}/kushagra-timeout-last.png"

rm -f -- \
    "${WORK_DIR}/kushagra-disk.qcow2" \
    "${WORK_DIR}/kushagra-disk.img" \
    "${OVMF_VARS_WORK}" \
    "${QMP_SOCK}" \
    "${TMP_PPM}" \
    "${SERIAL_LOG}" \
    "${QEMU_LOG}" \
    "${FINAL_PNG}" \
    "${TIMEOUT_PNG}"

cp -fL "${OVMF_VARS_SRC}" "${OVMF_VARS_WORK}"
chmod 0644 "${OVMF_VARS_WORK}"

if command -v qemu-img >/dev/null 2>&1; then
    DISK_FORMAT="qcow2"
    DISK_PATH="${WORK_DIR}/kushagra-disk.qcow2"
    qemu-img create -f qcow2 "${DISK_PATH}" "${DISK_GB}G" >/dev/null
else
    DISK_FORMAT="raw"
    DISK_PATH="${WORK_DIR}/kushagra-disk.img"
    truncate -s "${DISK_GB}G" "${DISK_PATH}"
fi

DISK_BYTES="$(stat -c '%s' "${DISK_PATH}")"
DISK_ALLOC="$(du -h "${DISK_PATH}" | awk '{print $1}')"
VARS_BYTES="$(stat -c '%s' "${OVMF_VARS_WORK}")"
QEMU_VERSION="$(qemu-system-x86_64 --version | head -n1)"
ISO_DISPLAY="${ISO_PATH:-/path/to/KushagraOS-45.iso}"

QEMU_CMD=(
    qemu-system-x86_64
    -enable-kvm
    -machine q35
    -cpu host
    -m "${RAM_MB}"
    -smp 4
    -vga virtio
    -display none
    -nic none
    -drive "if=pflash,format=raw,readonly=on,file=${OVMF_CODE}"
    -drive "if=pflash,format=raw,file=${OVMF_VARS_WORK}"
    -drive "file=${DISK_PATH},if=virtio,format=${DISK_FORMAT}"
    -cdrom "${ISO_DISPLAY}"
    -boot order=d
    -serial "file:${SERIAL_LOG}"
    -qmp "unix:${QMP_SOCK},server=on,wait=off"
)

print_followup_instructions() {
    local iso_ref="${ISO_PATH:-/path/to/KushagraOS-45.iso}"
    cat <<EOF

=== Full Install -> Reboot -> OOBE -> plasma-login-manager -> Desktop Verification ===

1. Automated Full E2E Verification (tests/e2e_v090_rc.py):
   Note: Full automated verification invokes tests/e2e_v080_sealed_boot.py + tests/e2e_v090_rc.py
   and requires 'qemu-img' + 'swtpm' (for qcow2 overlays & TPM 2.0 Sealed Boot).
   Command (Sealed UKI + TPM2 path):
     python3 "${REPO_ROOT}/tests/e2e_v090_rc.py" \\
       --iso "${iso_ref}" \\
       --work-dir /var/tmp/kushagra-e2e-v090 \\
       --accel kvm --track sealed --ram 8192 --smp 4
   Command (Legacy GRUB fallback path):
     python3 "${REPO_ROOT}/tests/e2e_v090_rc.py" \\
       --iso "${iso_ref}" \\
       --work-dir /var/tmp/kushagra-e2e-v090 \\
       --accel kvm --track grub --ram 8192 --smp 4

2. Interactive QEMU/KVM GTK Verification (works on stock Kushagra host):
   Step A — Stage a persistent 25 GB disk + writable OVMF_VARS.fd:
     mkdir -p /var/tmp/kushagra-manual
     cp -fL "${OVMF_VARS_SRC}" /var/tmp/kushagra-manual/OVMF_VARS.fd
     chmod 0644 /var/tmp/kushagra-manual/OVMF_VARS.fd
     truncate -s ${DISK_GB}G /var/tmp/kushagra-manual/disk.img   # or: qemu-img create -f qcow2 /var/tmp/kushagra-manual/disk.qcow2 ${DISK_GB}G

   Step B — Boot LiveCD ISO & complete K-Installer onto the 25 GB VirtIO disk:
     qemu-system-x86_64 -enable-kvm -machine q35 -cpu host -m ${RAM_MB} -smp 4 \\
       -vga virtio -display gtk,gl=on \\
       -drive if=pflash,format=raw,readonly=on,file="${OVMF_CODE}" \\
       -drive if=pflash,format=raw,file=/var/tmp/kushagra-manual/OVMF_VARS.fd \\
       -drive file=/var/tmp/kushagra-manual/disk.img,if=virtio,format=raw \\
       -cdrom "${iso_ref}" -boot order=d
     (In K-Installer: select target disk -> deploy -> shut down VM when install completes.)

   Step C — Reboot from installed disk & verify OOBE -> plasma-login-manager -> Desktop:
     qemu-system-x86_64 -enable-kvm -machine q35 -cpu host -m ${RAM_MB} -smp 4 \\
       -vga virtio -display gtk,gl=on \\
       -drive if=pflash,format=raw,readonly=on,file="${OVMF_CODE}" \\
       -drive if=pflash,format=raw,file=/var/tmp/kushagra-manual/OVMF_VARS.fd \\
       -drive file=/var/tmp/kushagra-manual/disk.img,if=virtio,format=raw \\
       -boot order=c
     (Verify Plymouth handoff -> OOBE user setup -> reboot/login -> plasma-login-manager -> Plasma 6.8.4 Wayland Desktop.)

3. Interactive virt-manager Verification:
   - File -> New Virtual Machine -> Local install media (ISO image): "${iso_ref}"
   - Choose OS: Fedora Linux -> Memory: ${RAM_MB} MiB, CPUs: 4, Disk: ${DISK_GB} GiB
   - Check "Customize configuration before install":
     * Overview -> Firmware: UEFI x86_64 (${OVMF_CODE})
     * Video -> Model: Virtio
   - Click "Begin Installation", complete K-Installer -> reboot -> verify OOBE -> plasma-login-manager -> Desktop.
EOF
}

if [ "${DRY_RUN}" -eq 1 ]; then
    echo "=== Kushagra OS KVM LiveCD Smoke Test (--dry-run) ==="
    echo "KVM Device     : /dev/kvm ($(ls -l /dev/kvm | awk '{print $1, $3":"$4}'))"
    echo "QEMU Binary    : $(command -v qemu-system-x86_64) (${QEMU_VERSION})"
    echo "OVMF Code      : ${OVMF_CODE}"
    echo "OVMF Vars      : ${OVMF_VARS_WORK} (${VARS_BYTES} bytes, copied from ${OVMF_VARS_SRC})"
    echo "Disk Backend   : ${DISK_FORMAT} ($(command -v qemu-img >/dev/null 2>&1 && echo 'qemu-img' || echo 'truncate sparse raw fallback'))"
    echo "Staged Disk    : ${DISK_PATH} (apparent=${DISK_BYTES} bytes / ${DISK_GB}G, allocated=${DISK_ALLOC})"
    echo "Target ISO     : ${ISO_PATH:-(not specified; dry-run preflight only)}"
    echo "Work Dir       : ${WORK_DIR} (keep-work=${KEEP_WORK})"
    echo "RAM / Timeout  : ${RAM_MB} MiB / ${TIMEOUT_SEC}s"
    echo -n "Planned Command: "
    python3 -c 'import shlex, sys; print(" ".join(shlex.quote(a) for a in sys.argv[1:]))' "${QEMU_CMD[@]}"
    print_followup_instructions
    echo ""
    echo "PASS: KVM/OVMF/25G disk staging dry-run preflight succeeded."
    exit 0
fi

echo "=== Kushagra OS KVM LiveCD Smoke Test ==="
echo "ISO            : ${ISO_PATH} ($(stat -c '%s' "${ISO_PATH}") bytes)"
echo "Work Dir       : ${WORK_DIR}"
echo "OVMF Code      : ${OVMF_CODE}"
echo "OVMF Vars      : ${OVMF_VARS_WORK}"
echo "Virtual Disk   : ${DISK_PATH} (format=${DISK_FORMAT}, size=${DISK_GB}G, allocated=${DISK_ALLOC})"
echo "RAM / Timeout  : ${RAM_MB} MiB / ${TIMEOUT_SEC}s"

"${QEMU_CMD[@]}" >"${QEMU_LOG}" 2>&1 &
QEMU_PID=$!
echo "QEMU PID       : ${QEMU_PID}"

if ! python3 - "${QMP_SOCK}" "${SERIAL_LOG}" "${QEMU_LOG}" "${TMP_PPM}" "${FINAL_PNG}" "${TIMEOUT_PNG}" "${QEMU_PID}" "${TIMEOUT_SEC}" <<'PY'
import json
import os
import re
import socket
import struct
import sys
import time
import zlib
from pathlib import Path

qmp_sock_path = sys.argv[1]
serial_path = Path(sys.argv[2])
qemu_log_path = Path(sys.argv[3])
ppm_path = Path(sys.argv[4])
final_png_path = Path(sys.argv[5])
timeout_png_path = Path(sys.argv[6])
qemu_pid = int(sys.argv[7])
timeout_sec = int(sys.argv[8])

PANIC_PATTERNS = [
    re.compile(r"Kernel panic - not syncing"),
    re.compile(r"end Kernel panic"),
    re.compile(r"VFS: Unable to mount root fs"),
    re.compile(r"dracut: FATAL:"),
    re.compile(r'Generating "/run/initramfs/rdsosreport\.txt"'),
    re.compile(r"BdsDxe: failed to load Boot"),
]


def qemu_is_alive(pid: int) -> bool:
    stat_file = Path(f"/proc/{pid}/stat")
    if not stat_file.exists():
        return False
    try:
        content = stat_file.read_text(encoding="utf-8", errors="ignore")
        rparen = content.rfind(")")
        if rparen == -1:
            return False
        state = content[rparen + 2 : rparen + 3]
        return state not in ("Z", "X")
    except OSError:
        return False


class QMPClient:
    def __init__(self, sock_path: str) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(10.0)
        self.sock.connect(sock_path)
        self.f = self.sock.makefile("r", encoding="utf-8", errors="replace")
        self._read_reply()
        self.execute("qmp_capabilities")

    def _read_reply(self) -> dict:
        while True:
            line = self.f.readline()
            if not line:
                raise EOFError("QMP socket closed unexpectedly")
            msg = json.loads(line)
            if "event" not in msg:
                return msg

    def execute(self, cmd: str, arguments: dict | None = None) -> object:
        payload: dict = {"execute": cmd}
        if arguments is not None:
            payload["arguments"] = arguments
        self.sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
        res = self._read_reply()
        if "error" in res:
            raise RuntimeError(f"QMP error executing {cmd}: {res['error']}")
        return res.get("return")

    def close(self) -> None:
        try:
            self.f.close()
        except Exception:
            pass
        try:
            self.sock.close()
        except Exception:
            pass


def read_ppm_p6(path: Path) -> tuple[int, int, int, bytes]:
    raw = path.read_bytes()
    pos = 0
    tokens: list[bytes] = []
    n = len(raw)

    def skip_ws_and_comments(idx: int) -> int:
        while idx < n:
            b = raw[idx]
            if b in (9, 10, 13, 32):
                idx += 1
            elif b == 35:  # '#'
                nl = raw.find(b"\n", idx)
                if nl == -1:
                    return n
                idx = nl + 1
            else:
                break
        return idx

    while len(tokens) < 4:
        pos = skip_ws_and_comments(pos)
        if pos >= n:
            raise ValueError("Truncated PPM header")
        start = pos
        while pos < n and raw[pos] not in (9, 10, 13, 32, 35):
            pos += 1
        tokens.append(raw[start:pos])

    if tokens[0] != b"P6":
        raise ValueError(f"Unsupported PPM format: {tokens[0]!r}")
    width = int(tokens[1])
    height = int(tokens[2])
    maxval = int(tokens[3])
    if pos >= n or raw[pos] not in (9, 10, 13, 32):
        raise ValueError("Malformed PPM header separator")
    pos += 1  # single whitespace byte before binary raster

    if maxval <= 0 or maxval > 65535:
        raise ValueError(f"Invalid PPM maxval: {maxval}")
    bpp = 3 if maxval < 256 else 6
    expected = width * height * bpp
    pixels = raw[pos : pos + expected]
    if len(pixels) < expected:
        raise ValueError(f"Truncated PPM pixel payload ({len(pixels)} < {expected})")
    if maxval != 255:
        if maxval < 256:
            pixels = bytes((v * 255) // maxval for v in pixels)
        else:
            # Convert 16-bit big-endian samples to 8-bit
            out = bytearray(width * height * 3)
            j = 0
            for i in range(0, expected, 2):
                val = (pixels[i] << 8) | pixels[i + 1]
                out[j] = (val * 255) // maxval
                j += 1
            pixels = bytes(out)
    return width, height, 255, pixels


def save_png(width: int, height: int, rgb: bytes, out_path: Path) -> None:
    try:
        from PIL import Image  # type: ignore

        img = Image.frombytes("RGB", (width, height), rgb)
        img.save(out_path, format="PNG")
        return
    except ImportError:
        pass

    # Pure-Python PNG fallback if Pillow is absent
    def png_chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    stride = width * 3
    scanlines = bytearray((stride + 1) * height)
    src_mv = memoryview(rgb)
    for y in range(height):
        dst_off = y * (stride + 1)
        scanlines[dst_off] = 0
        src_off = y * stride
        scanlines[dst_off + 1 : dst_off + 1 + stride] = src_mv[src_off : src_off + stride]

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(scanlines), level=6)
    png_bytes = b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", idat) + png_chunk(b"IEND", b"")
    out_path.write_bytes(png_bytes)


def analyze_frame(width: int, height: int, rgb: bytes) -> tuple[float, float, bytes]:
    total_pixels = width * height
    step_pixels = max(1, total_pixels // 20000)
    step_bytes = step_pixels * 3
    mv = memoryview(rgb)

    sampled = 0
    non_black = 0
    luma_sum = 0
    sig = bytearray()

    for off in range(0, len(mv) - 2, step_bytes):
        r = mv[off]
        g = mv[off + 1]
        b = mv[off + 2]
        sampled += 1
        if r > 16 or g > 16 or b > 16:
            non_black += 1
        luma_sum += (r + g + b) // 3
        sig.append(r)
        sig.append(g)
        sig.append(b)

    non_black_pct = (100.0 * non_black / sampled) if sampled else 0.0
    mean_luma = (luma_sum / sampled) if sampled else 0.0
    return non_black_pct, mean_luma, bytes(sig)


def frame_delta_pct(sig_a: bytes | None, sig_b: bytes) -> float:
    if sig_a is None or len(sig_a) != len(sig_b) or not sig_b:
        return 100.0
    changed = 0
    total = len(sig_b) // 3
    for off in range(0, len(sig_b) - 2, 3):
        if (
            abs(sig_a[off] - sig_b[off]) > 8
            or abs(sig_a[off + 1] - sig_b[off + 1]) > 8
            or abs(sig_a[off + 2] - sig_b[off + 2]) > 8
        ):
            changed += 1
    return (100.0 * changed / total) if total else 100.0


def check_serial_panics(last_pos: int) -> tuple[int, str | None]:
    if not serial_path.exists():
        return last_pos, None
    with serial_path.open("r", encoding="utf-8", errors="replace") as f:
        f.seek(last_pos)
        chunk = f.read()
        new_pos = f.tell()
    if chunk:
        for line in chunk.splitlines():
            for pat in PANIC_PATTERNS:
                if pat.search(line):
                    return new_pos, line.strip()
    return new_pos, None


# Wait for QMP Unix socket
t_start = time.monotonic()
while time.monotonic() - t_start < 20.0:
    if not qemu_is_alive(qemu_pid):
        err_txt = qemu_log_path.read_text(encoding="utf-8", errors="replace") if qemu_log_path.exists() else ""
        print(f"ERROR: QEMU exited early before QMP became ready:\n{err_txt}", file=sys.stderr)
        sys.exit(1)
    if os.path.exists(qmp_sock_path):
        break
    time.sleep(0.25)

if not os.path.exists(qmp_sock_path):
    print(f"ERROR: Timed out waiting for QMP socket: {qmp_sock_path}", file=sys.stderr)
    sys.exit(1)

qmp = QMPClient(qmp_sock_path)
required_stable = 2 if timeout_sec < 30 else 3
stable_count = 0
prev_sig: bytes | None = None
last_frame: tuple[int, int, bytes, float, float] | None = None
serial_pos = 0

try:
    while True:
        elapsed = time.monotonic() - t_start
        if elapsed >= timeout_sec:
            break

        if not qemu_is_alive(qemu_pid):
            err_txt = qemu_log_path.read_text(encoding="utf-8", errors="replace") if qemu_log_path.exists() else ""
            print(f"ERROR: QEMU terminated unexpectedly at {elapsed:.1f}s:\n{err_txt}", file=sys.stderr)
            sys.exit(1)

        serial_pos, panic_line = check_serial_panics(serial_pos)
        if panic_line:
            print(f"ERROR: Boot panic/failure marker detected in serial.log: {panic_line}", file=sys.stderr)
            sys.exit(1)

        if ppm_path.exists():
            ppm_path.unlink()
        qmp.execute("screendump", {"filename": str(ppm_path)})
        for _ in range(30):
            if ppm_path.exists() and ppm_path.stat().st_size > 64:
                break
            time.sleep(0.1)

        if ppm_path.exists() and ppm_path.stat().st_size > 64:
            try:
                w, h, _, rgb = read_ppm_p6(ppm_path)
                non_black_pct, mean_luma, sig = analyze_frame(w, h, rgb)
                delta = frame_delta_pct(prev_sig, sig)
                prev_sig = sig
                last_frame = (w, h, rgb, non_black_pct, mean_luma)

                if w >= 800 and h >= 600 and non_black_pct > 50.0:
                    if stable_count == 0:
                        stable_count = 1
                    elif delta <= 2.0:
                        stable_count += 1
                    else:
                        stable_count = 1
                else:
                    stable_count = 0

                print(
                    f"[{elapsed:5.1f}s] screen={w}x{h} non_black={non_black_pct:5.1f}% "
                    f"luma={mean_luma:5.1f} delta={delta:5.1f}% stable={stable_count}/{required_stable}",
                    flush=True,
                )

                if stable_count >= required_stable:
                    save_png(w, h, rgb, final_png_path)
                    qmp.execute("quit")
                    print(
                        f"SMOKE_PASS elapsed={elapsed:.1f}s resolution={w}x{h} "
                        f"non_black={non_black_pct:.1f}% screenshot={final_png_path}",
                        flush=True,
                    )
                    sys.exit(0)
            except Exception as exc:
                print(f"[{elapsed:5.1f}s] WARN: screendump parse retry: {exc}", flush=True)

        time.sleep(3.0)

    # Timed out
    if last_frame is not None:
        w, h, rgb, non_black_pct, mean_luma = last_frame
        save_png(w, h, rgb, timeout_png_path)
        print(
            f"ERROR: Timed out after {timeout_sec}s waiting for stabilized >50% non-black Wayland/K-Installer frame "
            f"(last={w}x{h}, non_black={non_black_pct:.1f}%, luma={mean_luma:.1f}, saved={timeout_png_path}).",
            file=sys.stderr,
        )
    else:
        print(f"ERROR: Timed out after {timeout_sec}s with no valid screendump captured.", file=sys.stderr)

    if serial_path.exists():
        tail = serial_path.read_text(encoding="utf-8", errors="replace")[-2000:]
        if tail.strip():
            print("=== serial.log tail ===", file=sys.stderr)
            print(tail, file=sys.stderr)
    if qemu_log_path.exists():
        qtail = qemu_log_path.read_text(encoding="utf-8", errors="replace")[-1000:]
        if qtail.strip():
            print("=== qemu.log tail ===", file=sys.stderr)
            print(qtail, file=sys.stderr)

    try:
        qmp.execute("quit")
    except Exception:
        pass
    sys.exit(1)
finally:
    qmp.close()
PY
then
    exit 1
fi

wait "${QEMU_PID}" 2>/dev/null || true
QEMU_PID=""

echo ""
echo "=== Smoke Test Summary ==="
echo "Result         : PASS (LiveCD reached stabilized graphical Wayland + K-Installer session)"
echo "Screenshot     : ${FINAL_PNG} ($(stat -c '%s' "${FINAL_PNG}") bytes)"
echo "Serial Log     : ${SERIAL_LOG}"
echo "QEMU Log       : ${QEMU_LOG}"
print_followup_instructions
