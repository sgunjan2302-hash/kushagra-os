#!/usr/bin/env bash
set -euo pipefail

# Kushagra OS v1.2.0 — Precompile PyQt6 QML/JS bytecode (.qmlc/.jsc) and package .rcc bundles.
# Usage:
#   compile_qml_rcc.sh [--root <kushagra-os-share-dir>] [--out <output-dir>] [--check]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_REPO_ROOT="$(cd "${SCRIPT_DIR}/../system/usr/share/kushagra-os" 2>/dev/null && pwd || true)"

ROOT_DIR=""
OUT_DIR=""
CHECK_ONLY=0

while [ "$#" -gt 0 ]; do
    case "$1" in
        --root)
            ROOT_DIR="${2:?Missing argument for --root}"
            shift 2
            ;;
        --out)
            OUT_DIR="${2:?Missing argument for --out}"
            shift 2
            ;;
        --check)
            CHECK_ONLY=1
            shift
            ;;
        -h|--help)
            cat <<'EOF'
Usage: compile_qml_rcc.sh [--root <dir>] [--out <dir>] [--check]
Compiles .qml/.js files into .qmlc/.jsc bytecode via qmlcachegen --only-bytecode
and packages per-app .rcc bundles via rcc --binary for control-center, kai,
this-pc, installer, and oobe plus shared ui/ singletons.
EOF
            exit 0
            ;;
        *)
            echo "ERROR: Unknown option: $1" >&2
            exit 2
            ;;
    esac
done

if [ -z "${ROOT_DIR}" ]; then
    if [ -d "/usr/share/kushagra-os/control-center" ]; then
        ROOT_DIR="/usr/share/kushagra-os"
    elif [ -n "${DEFAULT_REPO_ROOT}" ] && [ -d "${DEFAULT_REPO_ROOT}" ]; then
        ROOT_DIR="${DEFAULT_REPO_ROOT}"
    else
        echo "ERROR: Could not locate kushagra-os root directory." >&2
        exit 1
    fi
fi
ROOT_DIR="$(cd "${ROOT_DIR}" && pwd)"

TMP_WORK="$(mktemp -d)"
cleanup_tmp() {
    rm -rf -- "${TMP_WORK}"
}
trap cleanup_tmp EXIT

if [ "${CHECK_ONLY}" -eq 1 ] && [ -z "${OUT_DIR}" ]; then
    OUT_DIR="${TMP_WORK}/out"
elif [ -z "${OUT_DIR}" ]; then
    OUT_DIR="${ROOT_DIR}"
fi
mkdir -p "${OUT_DIR}"
OUT_DIR="$(cd "${OUT_DIR}" && pwd)"

# Locate Qt6 qmlcachegen & rcc
QMLCACHEGEN_BIN=""
for cand in \
    /usr/lib64/qt6/libexec/qmlcachegen \
    /usr/lib/qt6/libexec/qmlcachegen \
    /usr/libexec/qt6/qmlcachegen; do
    if [ -x "${cand}" ]; then
        QMLCACHEGEN_BIN="${cand}"
        break
    fi
done
if [ -z "${QMLCACHEGEN_BIN}" ]; then
    for cand_cmd in qmlcachegen-qt6 qmlcachegen pyside6-qmlcachegen; do
        if command -v "${cand_cmd}" >/dev/null 2>&1; then
            QMLCACHEGEN_BIN="$(command -v "${cand_cmd}")"
            break
        fi
    done
fi

RCC_BIN=""
for cand in \
    /usr/lib64/qt6/libexec/rcc \
    /usr/lib/qt6/libexec/rcc \
    /usr/libexec/qt6/rcc; do
    if [ -x "${cand}" ]; then
        RCC_BIN="${cand}"
        break
    fi
done
if [ -z "${RCC_BIN}" ]; then
    for cand_cmd in rcc-qt6 rcc pyside6-rcc; do
        if command -v "${cand_cmd}" >/dev/null 2>&1; then
            RCC_BIN="$(command -v "${cand_cmd}")"
            break
        fi
    done
fi

if [ -z "${QMLCACHEGEN_BIN}" ] || [ -z "${RCC_BIN}" ]; then
    echo "ERROR: Missing Qt6 tools (qmlcachegen='${QMLCACHEGEN_BIN}', rcc='${RCC_BIN}')." >&2
    exit 1
fi

echo "==> Using qmlcachegen: ${QMLCACHEGEN_BIN}"
echo "==> Using rcc        : ${RCC_BIN}"
echo "==> Source root      : ${ROOT_DIR}"
echo "==> Output root      : ${OUT_DIR}"

IMPORT_ARGS=(-I "${ROOT_DIR}")
for qdir in /usr/lib64/qt6/qml /usr/lib/qt6/qml; do
    if [ -d "${qdir}" ]; then
        IMPORT_ARGS+=(-I "${qdir}")
    fi
done
if [ -f "${ROOT_DIR}/ui/qmldir" ]; then
    IMPORT_ARGS+=(-i "${ROOT_DIR}/ui/qmldir")
fi

compile_one_file() {
    local src_file="$1"
    local dst_file="$2"
    local res_path="$3"
    local log_file="${TMP_WORK}/qmlcachegen.log"

    mkdir -p "$(dirname "${dst_file}")"
    if ! "${QMLCACHEGEN_BIN}" --only-bytecode "${IMPORT_ARGS[@]}" \
        --resource-path "${res_path}" \
        -o "${dst_file}" "${src_file}" >"${log_file}" 2>&1; then
        cat "${log_file}" >&2
        echo "ERROR: qmlcachegen failed for ${src_file}" >&2
        exit 1
    fi
    if grep -Eqi '(^|: )(warning|error):' "${log_file}"; then
        cat "${log_file}" >&2
        echo "ERROR: QML compiler warnings/errors detected for ${src_file}" >&2
        exit 1
    fi
    if [ ! -s "${dst_file}" ]; then
        echo "ERROR: Empty bytecode output ${dst_file}" >&2
        exit 1
    fi
}

# 1. Compile shared ui/ module (.qml -> .qmlc, .js -> .jsc)
UI_SRC="${ROOT_DIR}/ui"
UI_OUT="${OUT_DIR}/ui"
if [ ! -d "${UI_SRC}" ] || [ ! -f "${UI_SRC}/qmldir" ]; then
    echo "ERROR: Shared UI module missing at ${UI_SRC}" >&2
    exit 1
fi
mkdir -p "${UI_OUT}"
if [ "${UI_SRC}/qmldir" != "${UI_OUT}/qmldir" ]; then
    cp -f "${UI_SRC}/qmldir" "${UI_OUT}/qmldir"
fi

ui_entries=()
shopt -s nullglob
for qf in "${UI_SRC}"/*.qml; do
    base="$(basename "${qf}")"
    out_c="${UI_OUT}/${base}c"
    compile_one_file "${qf}" "${out_c}" "/kushagra-os/ui/${base}"
    ui_entries+=("${base}|${qf}|${base}c|${out_c}")
    echo "  [ui] ${base} -> ${base}c"
done
for jf in "${UI_SRC}"/*.js; do
    base="$(basename "${jf}")"
    out_c="${UI_OUT}/${base}c"
    compile_one_file "${jf}" "${out_c}" "/kushagra-os/ui/${base}"
    ui_entries+=("${base}|${jf}|${base}c|${out_c}")
    echo "  [ui] ${base} -> ${base}c"
done
shopt -u nullglob

# 2. Compile all 5 PyQt6 apps and package each app's .rcc resource bundle
APPS=(control-center kai this-pc installer oobe)
for app in "${APPS[@]}"; do
    app_src="${ROOT_DIR}/${app}"
    app_out="${OUT_DIR}/${app}"
    if [ ! -d "${app_src}" ] || [ ! -f "${app_src}/Main.qml" ]; then
        echo "ERROR: Missing Main.qml for app '${app}' under ${app_src}" >&2
        exit 1
    fi
    mkdir -p "${app_out}"

    qrc_file="${TMP_WORK}/${app}.qrc"
    {
        echo '<RCC>'
        echo "  <qresource prefix=\"/kushagra-os/${app}\">"
        if [ -f "${app_src}/qmldir" ]; then
            echo "    <file alias=\"qmldir\">${app_src}/qmldir</file>"
        fi
        while IFS= read -r -d '' qf; do
            rel="${qf#${app_src}/}"
            out_c="${app_out}/${rel}c"
            compile_one_file "${qf}" "${out_c}" "/kushagra-os/${app}/${rel}"
            echo "    <file alias=\"${rel}\">${qf}</file>"
            echo "    <file alias=\"${rel}c\">${out_c}</file>"
            echo "  [${app}] ${rel} -> ${rel}c" >&2
        done < <(find "${app_src}" -type f \( -name '*.qml' -o -name '*.js' \) -print0 | sort -z)
        echo '  </qresource>'
        echo '  <qresource prefix="/kushagra-os/ui">'
        echo "    <file alias=\"qmldir\">${UI_SRC}/qmldir</file>"
        for entry in "${ui_entries[@]}"; do
            IFS='|' read -r src_name src_path comp_name comp_path <<<"${entry}"
            echo "    <file alias=\"${src_name}\">${src_path}</file>"
            echo "    <file alias=\"${comp_name}\">${comp_path}</file>"
        done
        echo '  </qresource>'
        echo '</RCC>'
    } > "${qrc_file}"

    rcc_out="${app_out}/${app}.rcc"
    rcc_log="${TMP_WORK}/rcc_${app}.log"
    if ! "${RCC_BIN}" --binary -o "${rcc_out}" "${qrc_file}" >"${rcc_log}" 2>&1; then
        cat "${rcc_log}" >&2
        echo "ERROR: rcc failed for ${app}" >&2
        exit 1
    fi
    if grep -Eqi '(warning|error):' "${rcc_log}"; then
        cat "${rcc_log}" >&2
        echo "ERROR: rcc warnings/errors detected for ${app}" >&2
        exit 1
    fi
    if [ ! -s "${rcc_out}" ]; then
        echo "ERROR: Generated .rcc bundle is empty: ${rcc_out}" >&2
        exit 1
    fi
    chmod 0644 "${rcc_out}"
    echo "  [${app}] Packaged ${rcc_out} ($(stat -c%s "${rcc_out}") bytes)"
done

echo "==> QML bytecode precompilation and .rcc packaging succeeded with 0 warnings."
