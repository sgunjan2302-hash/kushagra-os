#!/usr/bin/env bash
set -euo pipefail

for s in \
    files/scripts/*.sh \
    scripts/*.sh \
    files/system/usr/bin/kushagra-* \
    files/system/usr/bin/k-ai-drawer \
    files/system/usr/libexec/kushagra-setup-bootutil \
    files/system/usr/libexec/kushagra-oobe-apply \
    files/system/usr/libexec/kushagra-apply-user-layout \
    files/system/usr/libexec/kushagra-ux-migrate \
    files/system/usr/libexec/kushagra-esp-guard \
    files/system/usr/libexec/kushagra-installer-autostart \
    files/system/usr/libexec/kushagra-dualboot-grub \
    files/system/usr/libexec/kushagra-flatpak-verified-init \
    files/system/usr/libexec/kushagra-fwupd-notify \
    files/system/usr/libexec/kushagra-kavach-dns \
    files/system/usr/libexec/kushagra-usbguard-setup \
    files/system/usr/libexec/kushagra-lan-mirror \
    files/system/usr/libexec/kushagra-resolve-setup \
    files/system/usr/libexec/kushagra-winapps-setup \
    files/system/usr/libexec/kushagra-podman6-migrate \
    files/system/usr/libexec/kushagra-podman-compat \
    files/system/usr/libexec/kushagra-podman-compat-bin/podman \
    files/system/usr/libexec/kushagra-battery-limit \
    files/system/usr/share/kushagra-os/dpi/p11-kit-flatpak-setup.sh \
    files/system/usr/share/kushagra-os/power/amd-abm-hook.sh \
    files/system/usr/lib/greenboot/check/required.d/*.sh \
    files/system/usr/lib/greenboot/check/wanted.d/*.sh \
    files/system/usr/lib/greenboot/red.d/*.sh \
    files/system/usr/lib/greenboot/green.d/*.sh \
    files/system/usr/lib/systemd/system-generators/kushagra-live-plymouth-generator \
    files/system/usr/share/kushagra-os/livesys/livesys-session-extra; do
    if head -n1 "$s" | grep -qi "python"; then
        continue
    fi
    bash -n "$s"
    echo "PASS bash -n: $s"
done

if command -v python3 >/dev/null 2>&1 && python3 -c "import sys" >/dev/null 2>&1; then
    PY_BIN="python3"
elif command -v python >/dev/null 2>&1 && python -c "import sys" >/dev/null 2>&1; then
    PY_BIN="python"
else
    echo "FAIL: neither python3 nor python interpreter found" >&2
    exit 1
fi

TMP_PYCACHE="$(mktemp -d)"
trap 'rm -rf "$TMP_PYCACHE"' EXIT
export PYTHONPYCACHEPREFIX="$TMP_PYCACHE"

for py in \
    files/scripts/*.py \
    files/system/usr/libexec/kushagra-build-ui-tokens \
    files/system/usr/bin/k-ai-detect \
    files/system/usr/bin/k-ai-engine \
    files/system/usr/bin/k-ai-followalong \
    files/system/usr/bin/k-ai-ocr \
    files/system/usr/bin/kushagra-voice-models \
    files/system/usr/bin/kushagra-dpi-doctor \
    files/system/usr/bin/kushagra-s0ix-audit \
    files/system/usr/libexec/kushagra-otp-watch \
    files/system/usr/libexec/kushagra-otp-bridge \
    files/system/usr/libexec/kushagra_otp_parser.py \
    files/system/usr/libexec/kushagra-hud-cli \
    files/system/usr/libexec/k-ai-broker \
    files/system/usr/libexec/k-ai-krunner \
    files/system/usr/libexec/k-ai-ragd \
    files/system/usr/libexec/k-ai-voice \
    files/system/usr/share/kushagra-os/oobe/*.py \
    files/system/usr/share/kushagra-os/installer/*.py \
    files/system/usr/share/kushagra-os/winrun/*.py \
    files/system/usr/share/kushagra-os/apkrun/*.py \
    files/system/usr/share/kushagra-os/kai/*.py \
    files/system/usr/share/kushagra-os/hud/*.py \
    files/system/usr/libexec/kushagra-installer-backend \
    files/system/usr/bin/kushagra-voice-bench \
    files/system/usr/bin/kushagra-ai-bench \
    files/system/usr/bin/kushagra-liquid-glass \
    files/system/usr/bin/kushagra-sealed-upgrade \
    files/system/usr/libexec/k-ai-gpu-profile \
    files/system/usr/share/kushagra-os/control-center/*.py \
    files/system/usr/share/kushagra-os/this-pc/*.py \
    files/system/usr/share/kconf_update/*.py \
    tests/audit_repo.py \
    tests/e2e_v060_f45.py \
    tests/e2e_v070_india_dpi.py \
    tests/e2e_v080_sealed_boot.py \
    tests/e2e_v090_rc.py \
    tests/test_v130_features.py \
    tests/test_v140_beta.py; do
    "$PY_BIN" -m py_compile "$py"
    echo "PASS py_compile: $py"
done
