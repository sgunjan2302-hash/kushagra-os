#!/usr/bin/env bash
set -euo pipefail

# Kushagra OS - Flatpak & Host p11-kit Bridge Helper for Indian DSC Tokens
#
# Mitigations implemented by this helper:
#   1. Flatpak Bug #6740 (flatpak/flatpak#6740):
#      Inside Flatpak sandboxes, p11-kit-proxy.so fails to enumerate smartcard
#      tokens automatically over the sandbox boundary. We configure persistent
#      `--filesystem=xdg-run/p11-kit/pkcs11` overrides for org.mozilla.firefox
#      and org.chromium.Chromium, write ~/.config/pkcs11/modules/p11-kit-proxy.module
#      pointing to /usr/lib64/pkcs11/p11-kit-client.so, and provide explicit
#      Firefox NSS pkcs11.txt guidance targeting /run/user/$UID/p11-kit/pkcs11.
#   2. Red Hat Bugzilla RHBZ 1745920:
#      Strictly scopes opensc-onepin.module with `enable-in: firefox` and
#      separates full OpenSC (/usr/lib64/opensc-pkcs11.so) with `disable-in: firefox`
#      so multi-PIN Indian DSC tokens (ePass2003 / HYP2003) are NOT locked out or
#      broken by one-PIN-only filtering in CLI tools, NSS, or p11-kit-server.
#   3. KDE Bug 510008 Advisory:
#      Flatpak Okular hits KDE Bug 510008 when validating DSC PDF signatures
#      unless an NSS/Flatpak bridge or native Firefox / Acrobat-bridge / WinApps
#      workflow is used.

DRY_RUN=0
XDG_CFG="${XDG_CONFIG_HOME:-${HOME:-/tmp}/.config}"
P11_MODULES_DIR="${XDG_CFG}/pkcs11/modules"
PROXY_MODULE_FILE="${P11_MODULES_DIR}/p11-kit-proxy.module"
ONEPIN_MODULE_FILE="${P11_MODULES_DIR}/opensc-onepin.module"
OPENSC_MODULE_FILE="${P11_MODULES_DIR}/opensc.module"
USER_UID="$(id -u 2>/dev/null || echo 1000)"
HOST_SOCKET="${XDG_RUNTIME_DIR:-/run/user/${USER_UID}}/p11-kit/pkcs11"
FLATPAK_RUNTIME_SOCKET="/run/user/${USER_UID}/p11-kit/pkcs11"

FLATPAK_APPS=(
    "org.mozilla.firefox"
    "org.chromium.Chromium"
)

usage() {
    cat <<'EOF'
Usage: p11-kit-flatpak-setup.sh [OPTIONS]

Options:
  --dry-run, -n   Print planned Flatpak overrides, p11-kit module files, and
                  browser NSS guidance without modifying user configuration.
  -h, --help      Show this help message.
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run|-n)
            DRY_RUN=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "[FAIL] Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

PROXY_MODULE_CONTENT="$(cat <<'EOF'
# Kushagra OS - Flatpak Bug #6740 Fix
# Ensures PKCS#11 client proxy uses p11-kit-client.so to bridge sandboxed
# Flatpak applications to host ${XDG_RUNTIME_DIR}/p11-kit/pkcs11
# (/run/user/$UID/p11-kit/pkcs11 inside the Flatpak runtime).
module: /usr/lib64/pkcs11/p11-kit-client.so
disable-in: p11-kit-server, p11-kit-remote
EOF
)"

ONEPIN_MODULE_CONTENT="$(cat <<'EOF'
# Kushagra OS - RHBZ 1745920 Fix
# Strictly scopes opensc-onepin to Firefox so one-PIN-only slot filtering
# never locks out or hides slots on multi-PIN DSC tokens outside Firefox.
module: onepin-opensc-pkcs11.so
enable-in: firefox
EOF
)"

OPENSC_MODULE_CONTENT="$(cat <<'EOF'
# Kushagra OS - RHBZ 1745920 Companion
# Keeps full multi-PIN OpenSC (/usr/lib64/opensc-pkcs11.so) active for
# p11-kit-server, pkcs11-tool, and Chromium/NSS while separated from Firefox.
module: /usr/lib64/opensc-pkcs11.so
disable-in: firefox
EOF
)"

echo "=== Kushagra OS Flatpak & p11-kit PKCS#11 Bridge Setup ==="

if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] Would create directory: ${P11_MODULES_DIR}"
    echo "[DRY-RUN] Would write ${PROXY_MODULE_FILE} (Flatpak Bug #6740 p11-kit-client.so proxy):"
    printf '%s\n' "$PROXY_MODULE_CONTENT" | sed 's/^/  /'
    echo ""
    echo "[DRY-RUN] Would write ${ONEPIN_MODULE_FILE} (RHBZ 1745920 opensc-onepin Firefox scope):"
    printf '%s\n' "$ONEPIN_MODULE_CONTENT" | sed 's/^/  /'
    echo ""
    echo "[DRY-RUN] Would write ${OPENSC_MODULE_FILE} (RHBZ 1745920 full OpenSC separation):"
    printf '%s\n' "$OPENSC_MODULE_CONTENT" | sed 's/^/  /'
    echo ""
else
    mkdir -p "$P11_MODULES_DIR"
    printf '%s\n' "$PROXY_MODULE_CONTENT" > "$PROXY_MODULE_FILE"
    chmod 0644 "$PROXY_MODULE_FILE"
    echo "[PASS] Wrote Flatpak #6740 client proxy module: ${PROXY_MODULE_FILE}"

    printf '%s\n' "$ONEPIN_MODULE_CONTENT" > "$ONEPIN_MODULE_FILE"
    chmod 0644 "$ONEPIN_MODULE_FILE"
    echo "[PASS] Wrote RHBZ 1745920 scoped module: ${ONEPIN_MODULE_FILE} (enable-in: firefox)"

    printf '%s\n' "$OPENSC_MODULE_CONTENT" > "$OPENSC_MODULE_FILE"
    chmod 0644 "$OPENSC_MODULE_FILE"
    echo "[PASS] Wrote separated full OpenSC module: ${OPENSC_MODULE_FILE} (disable-in: firefox)"
fi

echo ""
echo "Configuring Flatpak user socket overrides (xdg-run/p11-kit/pkcs11)..."
if [ "$DRY_RUN" -eq 1 ]; then
    for app in "${FLATPAK_APPS[@]}"; do
        echo "[DRY-RUN] Would run: flatpak override --user --filesystem=xdg-run/p11-kit/pkcs11 ${app}"
    done
elif command -v flatpak >/dev/null 2>&1; then
    for app in "${FLATPAK_APPS[@]}"; do
        if flatpak override --user --filesystem=xdg-run/p11-kit/pkcs11 "$app"; then
            echo "[PASS] Applied Flatpak override (--filesystem=xdg-run/p11-kit/pkcs11) for ${app}"
        else
            echo "[WARN] Failed to apply Flatpak override for ${app}" >&2
        fi
    done
else
    echo "[WARN] 'flatpak' command not found; skipping Flatpak overrides."
    echo "       Run manually once Flatpak is available:"
    for app in "${FLATPAK_APPS[@]}"; do
        echo "         flatpak override --user --filesystem=xdg-run/p11-kit/pkcs11 ${app}"
    done
fi

cat <<EOF

--------------------------------------------------------------------------------
BROWSER PKCS#11 & NSS GUIDANCE (Flatpak Bug #6740 & RHBZ 1745920):
--------------------------------------------------------------------------------
  Host p11-kit server socket : ${HOST_SOCKET}
  Flatpak runtime socket     : ${FLATPAK_RUNTIME_SOCKET}

  1. Firefox (Flatpak org.mozilla.firefox / Native RPM):
     In Settings -> Privacy & Security -> Security Devices -> Load, add:
       - Fedora RPM / Fedora Flatpak runtime:
           /usr/lib64/pkcs11/p11-kit-client.so
         (Native non-Flatpak Firefox may also use /usr/lib64/p11-kit-proxy.so)
       - Flathub Freedesktop runtime (if /usr/lib64/pkcs11 is absent inside sandbox):
           /usr/lib/x86_64-linux-gnu/pkcs11/p11-kit-client.so

     Or append to your Firefox profile's pkcs11.txt (while Firefox is closed):
       ~/.var/app/org.mozilla.firefox/.mozilla/firefox/<profile>/pkcs11.txt
         library=/usr/lib64/pkcs11/p11-kit-client.so
         name=Kushagra p11-kit Client (Flatpak #6740)

  2. System-wide RHBZ 1745920 Option (/etc/pkcs11/modules/opensc-onepin.module):
     User-level scoping is already active in ${ONEPIN_MODULE_FILE}.
     If an admin needs system-wide enforcement, /etc/pkcs11/modules/opensc-onepin.module
     must carry 'enable-in: firefox' so multi-PIN DSC tokens do not fail outside Firefox.

  3. Chromium / Chrome / Edge (Flatpak org.chromium.Chromium or Native):
     Register p11-kit-client in NSS DB (with browser closed):
       modutil -dbdir "sql:\${HOME}/.var/app/org.chromium.Chromium/.pki/nssdb" \\
         -add "Kushagra-p11-kit" -libfile /usr/lib64/pkcs11/p11-kit-client.so
     For local GST/MCA/Income Tax/DGFT HTTPS loopback signers (ports 1585/2095/...),
     enable: chrome://flags/#allow-insecure-localhost

--------------------------------------------------------------------------------
KDE BUG 510008 ADVISORY (PDF DSC Signature Validation):
--------------------------------------------------------------------------------
  Flatpak Okular (org.kde.okular) hits KDE Bug 510008 when validating DSC PDF
  digital signatures unless an NSS/Flatpak bridge or native Firefox / Acrobat-
  bridge / WinApps workflow is used. For critical GST/MCA/ITR/GeM PDF signing
  and signature verification, prefer native Firefox PDF viewer or WinApps.
--------------------------------------------------------------------------------
EOF
