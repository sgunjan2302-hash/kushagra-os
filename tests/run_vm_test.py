#!/usr/bin/env python3
from pathlib import Path
import os
import shlex
import subprocess
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]


def _to_wsl_path(raw_path: str | Path) -> str:
    text = str(raw_path).strip()
    if text.startswith("/"):
        return text
    resolved = Path(text).resolve()
    s = str(resolved)
    if len(s) >= 2 and s[1] == ":":
        drive = s[0].lower()
        rest = s[2:].replace("\\", "/")
        return f"/mnt/{drive}{rest}"
    return s.replace("\\", "/")


def main() -> None:
    if len(sys.argv) > 1:
        target_iso_wsl = _to_wsl_path(sys.argv[1])
    else:
        cand_45 = REPO_ROOT / "build" / "KushagraOS-45.iso"
        cand_v015 = REPO_ROOT / "build" / "v0.1.5" / "KushagraOS-44.iso"
        cand_legacy = REPO_ROOT / "build" / "KushagraOS-44.iso"
        if cand_45.exists():
            target_iso_wsl = _to_wsl_path(cand_45)
        elif cand_v015.exists():
            target_iso_wsl = _to_wsl_path(cand_v015)
        elif cand_legacy.exists():
            target_iso_wsl = _to_wsl_path(cand_legacy)
        else:
            target_iso_wsl = _to_wsl_path(cand_45)

    screenshots_wsl = _to_wsl_path(REPO_ROOT / "build" / "screenshots")
    artifacts_env = os.environ.get("KUSHAGRA_ARTIFACTS_DIR", "").strip()
    artifact_wsl = _to_wsl_path(artifacts_env) if artifacts_env else ""
    wsl_distro = os.environ.get("KUSHAGRA_WSL_DISTRO", "Ubuntu-24.04")

    print(f"[1/5] Setting up VM environment in WSL2 for {target_iso_wsl}...")
    setup_cmd = (
        "mkdir -p /tmp/kushagra_test\n"
        f"mkdir -p {shlex.quote(screenshots_wsl)}\n"
        "rm -f /tmp/kushagra_test/monitor.sock /tmp/kushagra_test/serial.log /tmp/kushagra_test/screen.ppm\n"
        "cp -f /usr/share/OVMF/OVMF_VARS_4M.fd /tmp/kushagra_test/ovmf_vars.fd\n"
    )
    subprocess.run(["wsl", "-d", wsl_distro, "-u", "root", "--", "bash", "-c", setup_cmd], check=True)

    print("[2/5] Creating runner script in WSL2...")
    wsl_script = f"""#!/usr/bin/env python3
import os
import socket
import subprocess
import sys
import tempfile
import time
from PIL import Image

iso_path = {target_iso_wsl!r}
artifact_dir = {artifact_wsl!r} or os.environ.get("KUSHAGRA_ARTIFACTS_DIR", "").strip() or tempfile.gettempdir()
screenshots_dir = {screenshots_wsl!r}
sock_path = '/tmp/kushagra_test/monitor.sock'
ppm_path = '/tmp/kushagra_test/screen.ppm'
serial_path = '/tmp/kushagra_test/serial.log'

qemu_cmd = [
    'qemu-system-x86_64',
    '-enable-kvm',
    '-cpu', 'host',
    '-m', '4096',
    '-smp', '2',
    '-drive', 'if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd',
    '-drive', 'if=pflash,format=raw,file=/tmp/kushagra_test/ovmf_vars.fd',
    '-cdrom', iso_path,
    '-boot', 'd',
    '-vga', 'std',
    '-chardev', 'socket,id=mon0,path=/tmp/kushagra_test/monitor.sock,server=on,wait=off',
    '-mon', 'chardev=mon0,mode=readline',
    '-serial', f'file:{{serial_path}}',
    '-display', 'none'
]

print("Launching QEMU process...")
proc = subprocess.Popen(qemu_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

for _ in range(30):
    if os.path.exists(sock_path):
        break
    time.sleep(0.5)

if not os.path.exists(sock_path):
    print("ERROR: QEMU monitor socket did not appear!")
    proc.kill()
    sys.exit(1)

print("QEMU monitor socket connected. Monitoring boot...")

def send_mon_cmd(cmd):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(sock_path)
        time.sleep(0.1)
        s.recv(4096)
        s.sendall(cmd.encode() + b'\\n')
        time.sleep(0.2)
        resp = s.recv(4096)
        s.close()
        return resp.decode(errors='replace')
    except Exception as e:
        return f"ERR: {{e}}"

def capture_screen(name):
    if os.path.exists(ppm_path):
        os.remove(ppm_path)
    send_mon_cmd(f"screendump {{ppm_path}}")
    time.sleep(0.4)
    if os.path.exists(ppm_path) and os.path.getsize(ppm_path) > 0:
        try:
            img = Image.open(ppm_path)
            os.makedirs(screenshots_dir, exist_ok=True)
            png_local = os.path.join(screenshots_dir, f"{{name}}.png")
            img.save(png_local)
            if artifact_dir:
                os.makedirs(artifact_dir, exist_ok=True)
                img.save(os.path.join(artifact_dir, f"{{name}}.png"))
            colors = img.getcolors(maxcolors=256)
            num_c = len(colors) if colors else ">256"
            print(f"[{{name}}] {{img.size[0]}}x{{img.size[1]}} ({{num_c}} colors) -> saved {{name}}.png")
            return True
        except Exception as e:
            print(f"[{{name}}] Image conversion failed: {{e}}")
            return False
    else:
        print(f"[{{name}}] PPM not found or empty")
        return False

start_time = time.time()
sent_enter = False
step = 0

while time.sleep(5) or (time.time() - start_time < 90):
    elapsed = int(time.time() - start_time)
    step += 1
    tag = f"boot_{{elapsed:02d}}s"
    capture_screen(tag)

    if elapsed >= 10 and not sent_enter:
        print(f"[{{elapsed}}s] Sending ENTER key to select default GRUB entry...")
        send_mon_cmd("sendkey ret")
        sent_enter = True

    if proc.poll() is not None:
        print(f"QEMU exited prematurely with code {{proc.returncode}} at {{elapsed}}s")
        break

print("[Serial log snippet]")
if os.path.exists(serial_path):
    with open(serial_path, 'r', errors='replace') as sf:
        serial_content = sf.read()
        print(serial_content[-2000:] if serial_content else "(empty serial log)")
else:
    print("No serial log file.")

print("Terminating QEMU...")
proc.terminate()
try:
    proc.wait(timeout=5)
except subprocess.TimeoutExpired:
    proc.kill()

print("Boot test finished cleanly.")
"""
    runner_win = REPO_ROOT / "tests" / "wsl_runner.py"
    with runner_win.open("w", encoding="utf-8", newline="\n") as f:
        f.write(wsl_script)

    print("[3/5] Starting boot test in WSL2...")
    res = subprocess.run(["wsl", "-d", wsl_distro, "-u", "root", "--", "python3", _to_wsl_path(runner_win)])
    print(f"Runner completed with exit code {res.returncode}")


if __name__ == "__main__":
    main()
