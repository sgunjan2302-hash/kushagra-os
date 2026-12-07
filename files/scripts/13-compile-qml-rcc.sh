#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 13] Precompiling PyQt6 QML/JS bytecode (.qmlc/.jsc) & .rcc resource bundles..."

PRE_RPMS="/tmp/pre_qml_rcc_rpms.txt"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cleanup_tmp() {
    rm -rf -- "${PRE_RPMS}"
}
trap cleanup_tmp EXIT

# 1. Snapshot pre-installed RPM package names before installing build-only Qt6 devel tools
if command -v rpm >/dev/null 2>&1; then
    rpm -qa --qf '%{NAME}\n' | sort -u > "${PRE_RPMS}"
else
    : > "${PRE_RPMS}"
fi

# 2. Install minimal Qt6 QML compiler tools only if qmlcachegen or rcc is absent
NEED_TOOLS=0
if [ ! -x /usr/lib64/qt6/libexec/qmlcachegen ] && ! command -v pyside6-qmlcachegen >/dev/null 2>&1; then
    NEED_TOOLS=1
fi
if [ ! -x /usr/lib64/qt6/libexec/rcc ] && ! command -v rcc >/dev/null 2>&1; then
    NEED_TOOLS=1
fi

if [ "${NEED_TOOLS}" -eq 1 ]; then
    if command -v dnf5 >/dev/null 2>&1; then
        echo "Installing minimal Qt6 QML bytecode build dependencies (qt6-qtbase-devel qt6-qtdeclarative-devel)..."
        dnf5 install -y --setopt=install_weak_deps=False qt6-qtbase-devel qt6-qtdeclarative-devel
    else
        echo "ERROR: qmlcachegen/rcc missing and dnf5 unavailable." >&2
        exit 1
    fi
fi

# 3. Run compile_qml_rcc.sh against /usr/share/kushagra-os/
COMPILE_SCRIPT=""
for cand in \
    "${SCRIPT_DIR}/compile_qml_rcc.sh" \
    "/tmp/scripts/compile_qml_rcc.sh" \
    "/usr/share/kushagra-os/scripts/compile_qml_rcc.sh"; do
    if [ -f "${cand}" ]; then
        COMPILE_SCRIPT="${cand}"
        break
    fi
done

if [ -z "${COMPILE_SCRIPT}" ]; then
    echo "ERROR: compile_qml_rcc.sh not found alongside Hook 13." >&2
    exit 1
fi

bash "${COMPILE_SCRIPT}" --root /usr/share/kushagra-os

# 4. Strip only newly added build/-devel RPMs while protecting core OS runtime & jq
if command -v rpm >/dev/null 2>&1 && command -v dnf5 >/dev/null 2>&1 && [ -s "${PRE_RPMS}" ]; then
    RUNTIME_KEEP_RE='^(jq|bash|glibc|glibc-common|glibc-all-langpacks|systemd|systemd-libs|systemd-udev|systemd-pam|systemd-resolved|systemd-oomd-defaults|qt6-qtbase|qt6-qtbase-common|qt6-qtbase-gui|qt6-qtdeclarative|qt6-qtwayland|qt6-qtsvg|qt6-qtshadertools|python3|python3-pyqt6|python3-pyqt6-base|kf6-kirigami|kf6-qqc2-desktop-style)$'
    mapfile -t NEW_BUILD_RPMS < <(
        comm -13 "${PRE_RPMS}" <(rpm -qa --qf '%{NAME}\n' | sort -u) | \
        grep -Ev "${RUNTIME_KEEP_RE}" || true
    )
    if [ "${#NEW_BUILD_RPMS[@]}" -gt 0 ]; then
        echo "Removing ${#NEW_BUILD_RPMS[@]} newly added Qt6 build-only RPMs..."
        dnf5 remove -y "${NEW_BUILD_RPMS[@]}" || true
    fi

    mapfile -t REMAINING_DEVEL < <(
        comm -13 "${PRE_RPMS}" <(rpm -qa --qf '%{NAME}\n' | sort -u) | \
        grep -E '(-devel$|-headers$|-static$|-rpm-macros$)' || true
    )
    if [ "${#REMAINING_DEVEL[@]}" -gt 0 ]; then
        echo "ERROR: Leaked -devel/build RPMs remain after cleanup: ${REMAINING_DEVEL[*]}" >&2
        exit 1
    fi
    if grep -qx 'jq' "${PRE_RPMS}" && ! rpm -q jq >/dev/null 2>&1; then
        echo "ERROR: Core package jq was unexpectedly removed during cleanup!" >&2
        exit 1
    fi
fi

if command -v dnf5 >/dev/null 2>&1; then
    dnf5 clean all || true
fi

echo "==> [Hook 13] QML bytecode & .rcc packaging complete."
