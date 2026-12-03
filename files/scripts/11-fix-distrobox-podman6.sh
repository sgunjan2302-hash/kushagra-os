#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 11] Configuring Distrobox Podman 6.2 composefs (:ro:rslave -> :ro,rslave) compat..."

COMPAT_MAIN="/usr/libexec/kushagra-podman-compat"
COMPAT_BIN_DIR="/usr/libexec/kushagra-podman-compat-bin"
COMPAT_PODMAN="${COMPAT_BIN_DIR}/podman"
DISTROBOX_CONF="/etc/distrobox/distrobox.conf"

mkdir -p "${COMPAT_BIN_DIR}" /etc/distrobox
chmod 0755 "${COMPAT_BIN_DIR}" /etc/distrobox

for exec_path in "${COMPAT_MAIN}" "${COMPAT_PODMAN}"; do
    if [ ! -f "${exec_path}" ]; then
        echo "[FAIL] Missing required Podman compat binary: ${exec_path}" >&2
        exit 1
    fi
    chmod 0755 "${exec_path}"
done

if [ ! -f "${DISTROBOX_CONF}" ]; then
    echo "[FAIL] Missing required Distrobox configuration: ${DISTROBOX_CONF}" >&2
    exit 1
fi
chmod 0644 "${DISTROBOX_CONF}"

wrap_distrobox_bin() {
    local bin_path="$1"
    local real_path="$2"
    local bin_dir
    bin_dir="$(dirname "${bin_path}")"

    [ -e "${bin_path}" ] || return 0

    if ! grep -q 'KUSHAGRA_DISTROBOX_COMPAT_WRAPPER' "${bin_path}" 2>/dev/null; then
        mv "${bin_path}" "${real_path}"
        chmod 0755 "${real_path}"
        cat <<EOF > "${bin_path}"
#!/usr/bin/env bash
# KUSHAGRA_DISTROBOX_COMPAT_WRAPPER
set -euo pipefail
COMPAT_BIN="${COMPAT_BIN_DIR}"
case ":\${PATH:-}:" in
    ":\${COMPAT_BIN}:"*) ;;
    *) export PATH="\${COMPAT_BIN}\${PATH:+:\${PATH}}" ;;
esac
export DBX_CONTAINER_MANAGER="\${DBX_CONTAINER_MANAGER:-podman}"
exec -a "${bin_path}" "${real_path}" "\$@"
EOF
        chmod 0755 "${bin_path}"
        echo "[PASS] Wrapped ${bin_path} -> ${real_path} with ${COMPAT_BIN_DIR} PATH shim"
    else
        chmod 0755 "${bin_path}"
        echo "[INFO] ${bin_path} already wrapped"
    fi

    # Kernel shebang execution overrides $0 to real_path (/usr/libexec/...), ignoring exec -a.
    # Pin moved distrobox scripts to their original bin_dir (/usr/bin) so sibling lookups succeed.
    if [ -f "${real_path}" ] && LC_ALL=C grep -Iq . "${real_path}" 2>/dev/null; then
        sed -i \
            -e 's|distrobox_path="$(dirname "${0}")"|distrobox_path="'"${bin_dir}"'"|g' \
            -e 's|$(cd "$(dirname "${0}")" && pwd)|'"${bin_dir}"'|g' \
            -e 's|self_dir="$(dirname "$(realpath "$0")")"|self_dir="'"${bin_dir}"'"|g' \
            "${real_path}"
    fi
}

patch_rslave_mounts() {
    local target="$1"
    if [ ! -f "${target}" ] || [ -L "${target}" ]; then
        return 0
    fi
    if grep -q 'KUSHAGRA_DISTROBOX_COMPAT_WRAPPER' "${target}" 2>/dev/null; then
        return 0
    fi
    if LC_ALL=C grep -Iq . "${target}" 2>/dev/null; then
        if grep -qE ':(ro|rw):rslave' "${target}" 2>/dev/null; then
            sed -i -E 's/:(ro|rw):rslave/:\1,rslave/g' "${target}"
            echo "[PASS] Patched :(ro|rw):rslave mount syntax in ${target}"
        fi
    fi
}

wrap_distrobox_bin "/usr/bin/distrobox" "/usr/libexec/kushagra-distrobox-real"
wrap_distrobox_bin "/usr/bin/distrobox-create" "/usr/libexec/kushagra-distrobox-create-real"

for dbx_file in /usr/bin/distrobox* /usr/libexec/kushagra-distrobox*-real; do
    patch_rslave_mounts "${dbx_file}"
done

echo "==> [Hook 11] Running ${COMPAT_MAIN} --self-test..."
"${COMPAT_MAIN}" --self-test

echo "==> [Hook 11] Distrobox Podman 6.2 compatibility configuration complete."
