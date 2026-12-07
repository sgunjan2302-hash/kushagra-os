#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 12] Building Native C++ KDecoration3 Window Chrome (org.kushagra.decoration)..."

PRE_RPMS="/tmp/pre_kushagra_deco_rpms.txt"
BUILD_DIR="/tmp/kushagra-decoration-build"
PLUGIN_DIR="/usr/lib64/qt6/plugins/org.kde.kdecoration3"
TARGET_SO="${PLUGIN_DIR}/org.kushagra.decoration.so"

cleanup_tmp() {
    rm -rf -- "${PRE_RPMS}" "${BUILD_DIR}"
if [ -d /usr/src/kushagra-decoration ]; then
    rm -rf -- /usr/src/kushagra-decoration || true
fi
}
trap cleanup_tmp EXIT

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR=""
for candidate in \
    "${KUSHAGRA_DECORATION_SRC:-}" \
    "${SCRIPT_DIR}/../src/kushagra-decoration" \
    "/usr/src/kushagra-decoration" \
    "${CONFIG_DIRECTORY:-/tmp/files}/src/kushagra-decoration" \
    "/src/files/src/kushagra-decoration"; do
    if [ -n "${candidate}" ] && [ -f "${candidate}/CMakeLists.txt" ]; then
        SRC_DIR="$(cd "${candidate}" && pwd)"
        break
    fi
done

if [ -z "${SRC_DIR}" ]; then
    echo "ERROR: Could not locate files/src/kushagra-decoration CMakeLists.txt" >&2
    exit 1
fi

# 1. Snapshot pre-installed RPM package names before installing ephemeral build dependencies
if command -v rpm >/dev/null 2>&1; then
    rpm -qa --qf '%{NAME}\n' | sort -u > "${PRE_RPMS}"
else
    : > "${PRE_RPMS}"
fi

# 2. Install minimal Fedora 45 -devel/build dependencies via dnf5 (strictly NO COPR repos)
BUILD_DEPS=(
    cmake
    ninja-build
    gcc-c++
    extra-cmake-modules
    kdecoration-devel
    kf6-kcoreaddons-devel
    kf6-kconfig-devel
    qt6-qtbase-devel
)

if command -v dnf5 >/dev/null 2>&1; then
    echo "Installing KDecoration3 build dependencies via dnf5..."
    dnf5 install -y --setopt=install_weak_deps=False "${BUILD_DEPS[@]}"
else
    echo "Notice: dnf5 not available; assuming pre-installed toolchain in container."
fi

# 3. Configure, compile with -Wall -Wextra -Werror, install, and strip
rm -rf -- "${BUILD_DIR}"
mkdir -p "${PLUGIN_DIR}"

echo "Configuring ${SRC_DIR} with CMake + Ninja..."
cmake -S "${SRC_DIR}" -B "${BUILD_DIR}" \
    -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr

echo "Compiling org.kushagra.decoration.so..."
ninja -C "${BUILD_DIR}"

echo "Installing org.kushagra.decoration.so into ${PLUGIN_DIR}..."
DESTDIR="" ninja -C "${BUILD_DIR}" install

if [ ! -f "${TARGET_SO}" ]; then
    echo "ERROR: Expected KDecoration3 plugin not installed at ${TARGET_SO}" >&2
    exit 1
fi

if command -v strip >/dev/null 2>&1; then
    strip --strip-unneeded "${TARGET_SO}"
fi
chmod 0755 "${TARGET_SO}"

# 4. Remove ONLY newly added build/-devel/toolchain RPMs while protecting jq and runtime Qt6/KDecoration/KF6 libs
if command -v rpm >/dev/null 2>&1 && command -v dnf5 >/dev/null 2>&1 && [ -s "${PRE_RPMS}" ]; then
    RUNTIME_KEEP_RE='^(jq|bash|glibc|glibc-common|glibc-all-langpacks|systemd|systemd-libs|systemd-udev|systemd-pam|systemd-resolved|kwin|kwin-libs|kwin-common|plasma-desktop|qt6-qtbase|qt6-qtbase-common|qt6-qtbase-gui|qt6-qtdeclarative|qt6-qtwayland|kdecoration|kdecoration3|kf6-kcoreaddons|kf6-kconfig|kf6-kconfig-core|kf6-kcolorscheme|kf6-ki18n|libstdc\+\+|libgcc)$'
    mapfile -t NEW_BUILD_RPMS < <(
        comm -13 "${PRE_RPMS}" <(rpm -qa --qf '%{NAME}\n' | sort -u) | \
        grep -E '(-devel$|-headers$|-static$|-rpm-macros$|^cmake$|^cmake-data$|^cmake-filesystem$|^ninja-build$|^extra-cmake-modules$|^gcc$|^gcc-c\+\+$|^cpp$|^binutils$|^pkgconf.*|^annobin.*|^gcc-plugin-annobin$|^dwz$|^redhat-rpm-config$|^rhash$|^make$)' | \
        grep -Ev "${RUNTIME_KEEP_RE}" || true
    )
    if [ "${#NEW_BUILD_RPMS[@]}" -gt 0 ]; then
        echo "Removing ${#NEW_BUILD_RPMS[@]} newly added build/-devel RPMs..."
        dnf5 remove -y "${NEW_BUILD_RPMS[@]}" || true
    fi

    mapfile -t LEFTOVER_DEVEL < <(
        comm -13 "${PRE_RPMS}" <(rpm -qa --qf '%{NAME}\n' | sort -u) | \
        grep -E '(-devel$|-headers$|-static$|-rpm-macros$)' | \
        grep -Ev "${RUNTIME_KEEP_RE}" || true
    )
    if [ "${#LEFTOVER_DEVEL[@]}" -gt 0 ]; then
        echo "Removing ${#LEFTOVER_DEVEL[@]} leftover -devel/build packages: ${LEFTOVER_DEVEL[*]}"
        dnf5 remove -y "${LEFTOVER_DEVEL[@]}" || true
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

# 5. Verify shared library linkage post-cleanup
if command -v ldd >/dev/null 2>&1; then
    echo "Verifying shared library linkage for ${TARGET_SO}..."
    if ldd "${TARGET_SO}" | grep -q 'not found'; then
        echo "ERROR: Missing shared library dependency in ${TARGET_SO} after cleanup!" >&2
        ldd "${TARGET_SO}" >&2
        exit 1
    fi
fi

rm -rf -- "${PRE_RPMS}" "${BUILD_DIR}"
if [ -d /usr/src/kushagra-decoration ]; then
    rm -rf -- /usr/src/kushagra-decoration || true
fi
if command -v dnf5 >/dev/null 2>&1; then
    dnf5 clean all || true
fi

echo "==> [Hook 12] Native C++ KDecoration3 plugin installed cleanly (${TARGET_SO})."
