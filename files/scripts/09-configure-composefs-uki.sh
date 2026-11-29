#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 09-UKI] Configuring composefs / UKI dracut support & sealed boot tooling..."

# Ensure /efi mountpoint directory exists in the immutable composefs rootfs for XBOOTLDR + /efi dual-boot
mkdir -p /efi
chmod 0755 /efi

# Enable 51bootc dracut module so fresh --composefs-backend --bootloader=systemd installs
# carry the bootc initramfs root-setup hooks alongside default ostree+GRUB2 upgrades.
mkdir -p /usr/lib/dracut/dracut.conf.d
cat <<'EOF' > /usr/lib/dracut/dracut.conf.d/51-kushagra-composefs.conf
# Kushagra OS v0.8.0: enable bootc 51bootc module in initramfs for dual-track
# ostree (GRUB2 upgrade) + composefs (fresh sealed UKI + systemd-boot) support.
add_dracutmodules+=" bootc "
EOF
chmod 0644 /usr/lib/dracut/dracut.conf.d/51-kushagra-composefs.conf

if [ -f /etc/kernel/uki-cmdline.d/10-kushagra-sealed.conf ]; then
    chmod 0644 /etc/kernel/uki-cmdline.d/10-kushagra-sealed.conf
fi
if [ -f /usr/lib/kernel/install.d/95-kushagra-uki-check.install ]; then
    chmod 0755 /usr/lib/kernel/install.d/95-kushagra-uki-check.install
fi

# Verify systemd-boot, ukify, and systemd-pcrlock binaries without calling bootc container ukify --rootfs /
# (bootc 1.17.1+ requires a separate bind/target rootfs mount when computing EROFS composefs digests).
if command -v bootc >/dev/null 2>&1; then
    bootc --version || true
    bootc container compute-composefs-digest --help >/dev/null 2>&1 || true
    bootc container ukify --help >/dev/null 2>&1 || true
    bootc container lint --rootfs / >/dev/null 2>&1 || true
fi

if command -v ukify >/dev/null 2>&1; then
    echo "[PASS] systemd-ukify staged: $(command -v ukify)"
else
    echo "[WARN] systemd-ukify not found on PATH yet."
fi

if [ -x /usr/lib/systemd/systemd-pcrlock ] || command -v systemd-pcrlock >/dev/null 2>&1; then
    echo "[PASS] systemd-pcrlock staged for update-resilient TPM2 enrollment."
else
    echo "[WARN] systemd-pcrlock binary not found yet."
fi

for efi_cand in \
    /usr/lib/systemd/boot/efi/systemd-bootx64.efi.signed \
    /usr/lib/systemd/boot/efi/systemd-bootx64.efi \
    /usr/lib/systemd/boot/efi/linuxx64.efi.stub; do
    if [ -f "${efi_cand}" ]; then
        echo "[PASS] Found systemd-boot artifact: ${efi_cand}"
    fi
done

echo "==> [Hook 09-UKI] Dual-track composefs / UKI readiness check complete."
