#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 07] Building lightweight Vulkan + CPU whisper-cli (whisper.cpp)..."

WHISPER_REPO="https://github.com/ggml-org/whisper.cpp.git"
WHISPER_TAG="v1.9.6"
PRE_RPMS="/tmp/pre_whisper_rpms.txt"
SRC_DIR="/tmp/whisper-cpp-src"

cleanup_tmp() {
    rm -rf -- "${PRE_RPMS}" "${SRC_DIR}"
}
trap cleanup_tmp EXIT

# 1. Snapshot pre-existing RPM packages before installing ephemeral build tools
if command -v rpm >/dev/null 2>&1; then
    rpm -qa --qf '%{NAME}\n' | sort -u > "${PRE_RPMS}"
else
    : > "${PRE_RPMS}"
fi

# 2. Install minimal Vulkan + C++ build dependencies (strictly NO COPR, NO ROCm/CUDA)
BUILD_DEPS=(
    cmake
    ninja-build
    gcc-c++
    git
    binutils
    vulkan-headers
    vulkan-loader-devel
    spirv-headers-devel
    glslc
)

echo "Installing ephemeral Vulkan whisper.cpp build dependencies via dnf5..."
dnf5 install -y --setopt=install_weak_deps=False "${BUILD_DEPS[@]}"

# 3. Shallow-clone pinned ggml-org/whisper.cpp release tag
rm -rf -- "${SRC_DIR}"
echo "Cloning ${WHISPER_REPO} (${WHISPER_TAG})..."
GIT_TERMINAL_PROMPT=0 git clone --depth 1 --branch "${WHISPER_TAG}" "${WHISPER_REPO}" "${SRC_DIR}"

# 4. Configure ONLY whisper-cli with Vulkan + CPU backends
# Keep whisper's matched libggml* in /usr/lib64/whisper so it never clobbers llama-server's newer libggml* ABI
echo "Configuring whisper.cpp (${WHISPER_TAG}) with CMake..."
cmake -S "${SRC_DIR}" -B "${SRC_DIR}/build" \
    -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr \
    -DCMAKE_INSTALL_LIBDIR=lib64 \
    -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON \
    -DCMAKE_INSTALL_RPATH=/usr/lib64/whisper:/usr/lib64 \
    -DGGML_VULKAN=ON \
    -DGGML_NATIVE=OFF \
    -DGGML_HIP=OFF \
    -DGGML_CUDA=OFF \
    -DWHISPER_BUILD_TESTS=OFF \
    -DWHISPER_BUILD_EXAMPLES=ON \
    -DBUILD_SHARED_LIBS=ON

echo "Building whisper-cli target with Ninja..."
cmake --build "${SRC_DIR}/build" --target whisper-cli -j"$(nproc)"

# 5. Install stripped /usr/bin/whisper-cli, /usr/lib64/libwhisper*.so*, and /usr/lib64/whisper/libggml*.so*
BIN_OUT="${SRC_DIR}/build/bin"
if [ ! -x "${BIN_OUT}/whisper-cli" ]; then
    echo "ERROR: ${BIN_OUT}/whisper-cli was not produced!" >&2
    exit 1
fi

install -d -m 0755 /usr/bin /usr/lib64 /usr/lib64/whisper
install -m 0755 "${BIN_OUT}/whisper-cli" /usr/bin/whisper-cli
strip --strip-unneeded /usr/bin/whisper-cli

INSTALLED_LIBS=()
install_lib_into() {
    local src="$1"
    local dest_dir="$2"
    local base
    base="$(basename "${src}")"
    cp -a "${src}" "${dest_dir}/${base}"
    if [ ! -L "${dest_dir}/${base}" ] && [ -f "${dest_dir}/${base}" ]; then
        strip --strip-unneeded "${dest_dir}/${base}" || true
        chmod 0755 "${dest_dir}/${base}"
    fi
    INSTALLED_LIBS+=("${dest_dir}/${base}")
}

WHISPER_LIB_COUNT=0
while IFS= read -r -d '' libpath; do
    install_lib_into "${libpath}" /usr/lib64
    WHISPER_LIB_COUNT=$((WHISPER_LIB_COUNT + 1))
done < <(find "${BIN_OUT}" -maxdepth 1 -name 'libwhisper*.so*' -print0 | sort -z)

if [ "${WHISPER_LIB_COUNT}" -eq 0 ]; then
    echo "ERROR: No libwhisper*.so* shared libraries found in ${BIN_OUT}!" >&2
    exit 1
fi

GGML_LIB_COUNT=0
HAS_SYSTEM_GGML=0
if [ -e /usr/lib64/libggml.so.1 ]; then
    HAS_SYSTEM_GGML=1
fi
while IFS= read -r -d '' libpath; do
    install_lib_into "${libpath}" /usr/lib64/whisper
    # If whisper is built standalone without Hook 05, also expose libggml*.so* in /usr/lib64
    if [ "${HAS_SYSTEM_GGML}" -eq 0 ]; then
        install_lib_into "${libpath}" /usr/lib64
    fi
    GGML_LIB_COUNT=$((GGML_LIB_COUNT + 1))
done < <(find "${BIN_OUT}" -maxdepth 1 -name 'libggml*.so*' -print0 | sort -z)

if [ "${GGML_LIB_COUNT}" -eq 0 ]; then
    echo "ERROR: No libggml*.so* shared libraries found in ${BIN_OUT}!" >&2
    exit 1
fi

ldconfig

echo "Installed stripped whisper-cli and runtime libraries:"
du -ch /usr/bin/whisper-cli "${INSTALLED_LIBS[@]}" || true

# 6. Remove newly added build/-devel RPMs while preserving jq, vulkan-loader, libgomp, and OS runtime libraries
if command -v rpm >/dev/null 2>&1 && command -v dnf5 >/dev/null 2>&1 && [ -s "${PRE_RPMS}" ]; then
    RUNTIME_KEEP_RE='^(jq|bash|glibc.*|systemd.*|python3|vulkan-loader|libgomp|libstdc\+\+|libgcc|zlib-ng-compat)$'
    mapfile -t NEW_BUILD_RPMS < <(
        comm -13 "${PRE_RPMS}" <(rpm -qa --qf '%{NAME}\n' | sort -u) | \
        grep -E '(-devel$|-headers$|-static$|-rpm-macros$|^cmake.*|^ninja-build$|^gcc.*|^cpp$|^binutils.*|^git$|^git-core$|^perl-Git$|^glslc$|^libshaderc$|^spirv-.*|^rhash$|^pkgconf.*|^annobin.*|^dwz$|^redhat-rpm-config$|^make$)' | \
        grep -Ev "${RUNTIME_KEEP_RE}" || true
    )
    if [ "${#NEW_BUILD_RPMS[@]}" -gt 0 ]; then
        echo "Removing ${#NEW_BUILD_RPMS[@]} newly added build/-devel RPMs..."
        dnf5 remove -y "${NEW_BUILD_RPMS[@]}" || true
    fi

    mapfile -t LEFTOVER_BUILD_RPMS < <(
        comm -13 "${PRE_RPMS}" <(rpm -qa --qf '%{NAME}\n' | sort -u) | \
        grep -Ev "${RUNTIME_KEEP_RE}" || true
    )
    if [ "${#LEFTOVER_BUILD_RPMS[@]}" -gt 0 ]; then
        echo "Removing ${#LEFTOVER_BUILD_RPMS[@]} leftover newly added build RPMs: ${LEFTOVER_BUILD_RPMS[*]}"
        dnf5 remove -y "${LEFTOVER_BUILD_RPMS[@]}" || true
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
dnf5 clean all || true
ldconfig

# 7. Verify post-cleanup dynamic linkage & whisper-cli CLI execution
echo "Verifying post-cleanup shared library linkage for /usr/bin/whisper-cli..."
if ldd -r /usr/bin/whisper-cli 2>&1 | grep -qE 'not found|undefined symbol'; then
    echo "ERROR: Missing or unresolved runtime shared library symbol in /usr/bin/whisper-cli!" >&2
    ldd -r /usr/bin/whisper-cli >&2 || true
    exit 1
fi
ldd /usr/bin/whisper-cli

echo "Verifying /usr/bin/whisper-cli --help..."
/usr/bin/whisper-cli --help | head -n 20

echo "==> [Hook 07] Lightweight Vulkan whisper-cli installation complete."
