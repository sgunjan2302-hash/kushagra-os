#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 10] Building Plasma Panel Colorizer (v8.2.0) Plasmoid & QML C++ Plugin..."

PRE_RPMS="/tmp/pre_panel_colorizer_rpms.txt"
SRC_DIR="/tmp/plasma-panel-colorizer-src"
BACKEND_FILE="/etc/kushagra-panel-colorizer-backend"
COLORIZER_REPO="https://github.com/luisbocanegra/plasma-panel-colorizer.git"
COLORIZER_TAG="v8.2.0"
PLASMOID_ID="luisbocanegra.panel.colorizer"
PLASMOID_DIR="/usr/share/plasma/plasmoids/${PLASMOID_ID}"

cleanup_tmp() {
    rm -rf -- "${PRE_RPMS}" "${SRC_DIR}"
}
trap cleanup_tmp EXIT

# 1. Snapshot pre-installed RPM package names before installing ephemeral build dependencies
if command -v rpm >/dev/null 2>&1; then
    rpm -qa --qf '%{NAME}\n' | sort -u > "${PRE_RPMS}"
else
    : > "${PRE_RPMS}"
fi

# 2. Install Fedora 45 -devel/build dependencies (strictly NO COPR repos)
BUILD_DEPS=(
    cmake
    extra-cmake-modules
    gcc-c++
    git
    gettext
    make
    kf6-kcoreaddons-devel
    kf6-kconfig-devel
    libplasma-devel
    layer-shell-qt-devel
    qt6-qtbase-devel
    qt6-qtdeclarative-devel
)

DEPS_INSTALLED=0
if command -v dnf5 >/dev/null 2>&1; then
    echo "Installing Plasma Panel Colorizer build dependencies via dnf5..."
    if dnf5 install -y --setopt=install_weak_deps=False "${BUILD_DEPS[@]}"; then
        DEPS_INSTALLED=1
    else
        echo "Notice: dnf5 build dependency install failed; falling back to stock Plasma panels."
    fi
else
    echo "Notice: dnf5 not available; falling back to stock Plasma panels."
fi

INSTALLED_SO=""
BUILD_OK=0

find_installed_plugin_so() {
    local candidate=""
    for dir in \
        /usr/lib64/qt6/qml/org/kde/plasma/panelcolorizer \
        /usr/lib/qt6/qml/org/kde/plasma/panelcolorizer \
        /usr/lib64/qml/org/kde/plasma/panelcolorizer \
        /usr/lib/qml/org/kde/plasma/panelcolorizer; do
        if [ -d "${dir}" ]; then
            candidate="$(find "${dir}" -maxdepth 2 -type f -name '*.so' | head -n1 || true)"
            if [ -n "${candidate}" ]; then
                printf '%s' "${candidate}"
                return 0
            fi
        fi
    done
    return 1
}

try_build_panel_colorizer() {
    rm -rf -- "${SRC_DIR}"
    echo "Attempting shallow clone (${COLORIZER_REPO} @ ${COLORIZER_TAG})..."
    if ! GIT_TERMINAL_PROMPT=0 git clone --depth 1 --branch "${COLORIZER_TAG}" "${COLORIZER_REPO}" "${SRC_DIR}"; then
        echo "Notice: git clone failed for ${COLORIZER_REPO} (${COLORIZER_TAG})."
        rm -rf -- "${SRC_DIR}"
        return 1
    fi

    echo "Configuring plasma-panel-colorizer with CMake (-DINSTALL_PLASMOID=ON -DBUILD_PLUGIN=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr)..."
    if ! cmake -S "${SRC_DIR}" -B "${SRC_DIR}/build" \
        -DINSTALL_PLASMOID=ON \
        -DBUILD_PLUGIN=ON \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX=/usr; then
        echo "Notice: CMake configuration failed for plasma-panel-colorizer."
        rm -rf -- "${SRC_DIR}"
        return 1
    fi

    echo "Building plasma-panel-colorizer..."
    if ! cmake --build "${SRC_DIR}/build" -j"$(nproc)"; then
        echo "Notice: Compilation failed for plasma-panel-colorizer."
        rm -rf -- "${SRC_DIR}"
        return 1
    fi

    echo "Installing plasma-panel-colorizer into /usr..."
    if ! DESTDIR="" cmake --install "${SRC_DIR}/build"; then
        echo "Notice: cmake --install failed for plasma-panel-colorizer."
        rm -rf -- "${SRC_DIR}"
        return 1
    fi

    # plasma_install_package does not always preserve executable bits on helper scripts
    if [ -d "${PLASMOID_DIR}/contents/ui/tools" ]; then
        for tool_sh in "${PLASMOID_DIR}/contents/ui/tools/"*.sh; do
            if [ -f "${tool_sh}" ]; then
                chmod 0755 "${tool_sh}"
            fi
        done
        for tool_py in "${PLASMOID_DIR}/contents/ui/tools/"*.py; do
            if [ -f "${tool_py}" ]; then
                chmod 0755 "${tool_py}"
            fi
        done
    fi

    # Patch upstream Panel Colorizer QML binding loop, dropArea null return, and compact main.xml JSON
    if command -v python3 >/dev/null 2>&1; then
        python3 - "${PLASMOID_DIR}" <<'PYPATCH'
import re, sys
from pathlib import Path

pdir = Path(sys.argv[1])
main_qml = pdir / "contents/ui/main.qml"
main_xml = pdir / "contents/config/main.xml"

if main_qml.is_file():
    src = main_qml.read_text(encoding="utf-8")
    # 1. Break binding loop in property var configurationOverrides
    loop_re = re.compile(
        r"(if\s*\(\s*Plasmoid\.configuration\.configurationOverrides\s*!==\s*configStr\s*\)\s*\{\n"
        r"([ \t]*))(Plasmoid\.configuration\.configurationOverrides\s*=\s*configStr;\n"
        r"\2Plasmoid\.configuration\.writeConfig\(\);)"
    )
    if loop_re.search(src):
        src = loop_re.sub(
            lambda m: (
                f"{m.group(1)}Qt.callLater(() => {{\n"
                f"{m.group(2)}    Plasmoid.configuration.configurationOverrides = configStr;\n"
                f"{m.group(2)}    Plasmoid.configuration.writeConfig();\n"
                f"{m.group(2)}}});"
            ),
            src,
            count=1,
        )
    else:
        print("Notice: configurationOverrides patch pattern not found cleanly", file=sys.stderr)

    # 2. Ensure dropArea returns null when no DropArea ancestor exists
    drop_re = re.compile(
        r"(property var dropArea:\s*\{[\s\S]*?while\s*\(candidate\)\s*\{[\s\S]*?candidate\s*=\s*candidate\.parent;\n"
        r"([ \t]*)\}\n)([ \t]*\})"
    )
    if drop_re.search(src) and "return null;" not in (drop_re.search(src).group(1)):
        src = drop_re.sub(lambda m: f"{m.group(1)}{m.group(2)}return null;\n{m.group(3)}", src, count=1)
    else:
        print("Notice: dropArea return-null patch pattern not matched or already patched", file=sys.stderr)

    main_qml.write_text(src, encoding="utf-8")

if main_xml.is_file():
    xml_src = main_xml.read_text(encoding="utf-8")
    xml_src = xml_src.replace(
        '<default>{"overrides": {}, "associations":[]}</default>',
        '<default>{"overrides":{},"associations":[]}</default>',
    )
    main_xml.write_text(xml_src, encoding="utf-8")
PYPATCH
    fi

    INSTALLED_SO="$(find_installed_plugin_so || true)"
    if [ -f "${PLASMOID_DIR}/metadata.json" ] && [ -n "${INSTALLED_SO}" ] && [ -f "${INSTALLED_SO}" ]; then
        if command -v strip >/dev/null 2>&1; then
            strip --strip-unneeded "${INSTALLED_SO}" || true
        fi
        rm -rf -- "${SRC_DIR}"
        return 0
    fi

    echo "Notice: plasma-panel-colorizer install incomplete (plasmoid or plugin .so missing); rolling back manifest."
    if [ -f "${SRC_DIR}/build/install_manifest.txt" ]; then
        while IFS= read -r installed_file; do
            if [ -n "${installed_file}" ] && [ -f "${installed_file}" ]; then
                rm -f -- "${installed_file}" || true
            fi
        done < "${SRC_DIR}/build/install_manifest.txt"
    fi
    INSTALLED_SO=""
    rm -rf -- "${SRC_DIR}"
    return 1
}

if [ "${DEPS_INSTALLED}" -eq 1 ] && command -v git >/dev/null 2>&1 && command -v cmake >/dev/null 2>&1; then
    if try_build_panel_colorizer; then
        BUILD_OK=1
        echo "Compiled and installed plasma-panel-colorizer (${COLORIZER_TAG}) with plugin (${INSTALLED_SO})."
    fi
fi

mkdir -p "$(dirname "${BACKEND_FILE}")"
if [ "${BUILD_OK}" -eq 1 ] && [ -n "${INSTALLED_SO}" ]; then
    cat <<EOF > "${BACKEND_FILE}"
backend=plasma-panel-colorizer
tag=${COLORIZER_TAG}
plasmoid_id=${PLASMOID_ID}
plasmoid_dir=${PLASMOID_DIR}
plugin_path=${INSTALLED_SO}
EOF
    echo "Recorded Panel Colorizer backend in ${BACKEND_FILE}: backend=plasma-panel-colorizer (${COLORIZER_TAG})"
else
    echo "Notice: plasma-panel-colorizer build unavailable; recording stock-panel-fallback in ${BACKEND_FILE}."
    cat <<EOF > "${BACKEND_FILE}"
backend=stock-panel-fallback
tag=${COLORIZER_TAG}
EOF
fi
chmod 0644 "${BACKEND_FILE}"

# 4. Remove ALL newly added build/-devel/toolchain RPMs while protecting core OS runtime packages & jq
if command -v rpm >/dev/null 2>&1 && command -v dnf5 >/dev/null 2>&1 && [ -s "${PRE_RPMS}" ]; then
    RUNTIME_KEEP_RE='^(jq|bash|glibc|glibc-common|glibc-all-langpacks|systemd|systemd-libs|systemd-udev|systemd-pam|systemd-resolved|systemd-oomd-defaults|kwin|kwin-libs|kwin-common|plasma-desktop|plasma-workspace|libplasma|layer-shell-qt|kf6-kcoreaddons|kf6-kconfig|kf6-kconfig-core|kf6-kconfig-gui|qt6-qtbase|qt6-qtbase-common|qt6-qtbase-gui|qt6-qtdeclarative|qt6-qtwayland|python3|libstdc\+\+|libgcc|zlib-ng-compat)$'
    mapfile -t NEW_BUILD_RPMS < <(
        comm -13 "${PRE_RPMS}" <(rpm -qa --qf '%{NAME}\n' | sort -u) | \
        grep -E '(-devel$|-headers$|-static$|-rpm-macros$|^cmake$|^cmake-data$|^cmake-filesystem$|^ninja-build$|^extra-cmake-modules$|^gcc$|^gcc-c\+\+$|^cpp$|^binutils$|^git$|^git-core$|^perl-Git$|^gettext$|^doxygen$|^clang-libs$|^clang-resource-filesystem$|^graphviz.*|^gts$|^lasi$|^netpbm$|^poppler-glib$|^kde-qdoc-common$|^qt6-designer$|^qt6-doctools$|^qt6-linguist$|^qt6-qtbase-(ibase|odbc|postgresql)$|^qt6-qttools-.*|^libfbclient2$|^libpq$|^unixODBC$|^pkgconf.*|^annobin.*|^gcc-plugin-annobin$|^dwz$|^redhat-rpm-config$|^rhash$|^spdlog$|^make$)' | \
        grep -Ev "${RUNTIME_KEEP_RE}" || true
    )
    if [ "${#NEW_BUILD_RPMS[@]}" -gt 0 ]; then
        echo "Removing ${#NEW_BUILD_RPMS[@]} newly added build/-devel RPMs..."
        dnf5 remove -y "${NEW_BUILD_RPMS[@]}" || true
    fi

    mapfile -t LEFTOVER_DEVEL < <(
        comm -13 "${PRE_RPMS}" <(rpm -qa --qf '%{NAME}\n' | sort -u) | \
        grep -Ev "${RUNTIME_KEEP_RE}" || true
    )
    if [ "${#LEFTOVER_DEVEL[@]}" -gt 0 ]; then
        echo "Removing ${#LEFTOVER_DEVEL[@]} leftover newly added build packages: ${LEFTOVER_DEVEL[*]}"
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

rm -rf -- "${PRE_RPMS}" "${SRC_DIR}"
if command -v dnf5 >/dev/null 2>&1; then
    dnf5 clean all || true
fi
ldconfig || true

# 5. Verify shared library linkage on installed plugin .so AFTER cleanup
if [ -n "${INSTALLED_SO}" ] && [ -f "${INSTALLED_SO}" ] && command -v ldd >/dev/null 2>&1; then
    echo "Verifying shared library linkage for ${INSTALLED_SO}..."
    if ldd "${INSTALLED_SO}" | grep -q 'not found'; then
        echo "ERROR: Missing shared library dependency in ${INSTALLED_SO} after cleanup!" >&2
        ldd "${INSTALLED_SO}" >&2
        exit 1
    fi
    ldd "${INSTALLED_SO}"
fi

echo "==> [Hook 10] Plasma Panel Colorizer configuration complete."
