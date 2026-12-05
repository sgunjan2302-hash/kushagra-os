#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 09] Installing Privacy-First K-AI RAG Python dependencies into /usr/lib/kushagra-rag-venv..."

VENV_DIR="/usr/lib/kushagra-rag-venv"
PRE_RPMS="/tmp/pre_rag_rpms.txt"

cleanup_tmp() {
    rm -rf -- "${PRE_RPMS}" /root/.cache/pip /tmp/pip-*
}
trap cleanup_tmp EXIT

# Never pollute /usr/local (symlinked to /var/usrlocal on Fedora Atomic)
unset PIP_PREFIX PYTHONUSERBASE PYTHONPATH || true
export PIP_NO_CACHE_DIR=1
export PYTHONDONTWRITEBYTECODE=0

if command -v rpm >/dev/null 2>&1; then
    rpm -qa --qf '%{NAME}\n' | sort -u > "${PRE_RPMS}"
else
    : > "${PRE_RPMS}"
fi

# Install python3-pip ephemerally only if venv/pip bootstrap is absent
if ! python3 -m pip --version >/dev/null 2>&1 && ! python3 -m ensurepip --version >/dev/null 2>&1; then
    if command -v dnf5 >/dev/null 2>&1; then
        echo "Installing ephemeral python3-pip via dnf5..."
        dnf5 install -y --setopt=install_weak_deps=False python3-pip
    else
        echo "ERROR: Neither python3-pip/ensurepip nor dnf5 is available." >&2
        exit 1
    fi
fi

rm -rf -- "${VENV_DIR}"
mkdir -p "$(dirname "${VENV_DIR}")"
python3 -m venv --system-site-packages "${VENV_DIR}"

VENV_PY="${VENV_DIR}/bin/python3"
if [ ! -x "${VENV_PY}" ]; then
    echo "ERROR: Virtualenv python interpreter missing at ${VENV_PY}" >&2
    exit 1
fi

# Guarantee pip inside venv even if --system-site-packages relied on system python3-pip
if ! "${VENV_PY}" -m pip --version >/dev/null 2>&1; then
    "${VENV_PY}" -m ensurepip --upgrade
fi

# Install pure Apache/MIT/BSD wheel dependencies strictly inside /usr/lib/kushagra-rag-venv
echo "Installing pypdfium2, pdfplumber, python-docx, and sqlite-vec wheels into ${VENV_DIR}..."
"${VENV_PY}" -m pip install --no-cache-dir --prefer-binary --upgrade \
    pypdfium2 \
    pdfplumber \
    python-docx \
    sqlite-vec

# Strictly verify excluded AGPL PDF package is NEVER installed in venv or system site-packages
echo "Verifying banned AGPL PDF packages are absent..."
if "${VENV_PY}" - <<'PY_CHECK_BAN'
import importlib.util
import subprocess
import sys

banned_mods = ("fitz", "pymupdf", "pymupdf4llm")
for name in banned_mods:
    if importlib.util.find_spec(name) is not None:
        print(f"ERROR: Forbidden module '{name}' detected!", file=sys.stderr)
        sys.exit(1)

pip_out = subprocess.check_output(
    [sys.executable, "-m", "pip", "list", "--format=freeze"],
    text=True,
).lower()
for line in pip_out.splitlines():
    pkg = line.split("==", 1)[0].strip()
    if pkg in ("pymupdf", "pymupdf4llm", "fitz"):
        print(f"ERROR: Forbidden package '{pkg}' installed!", file=sys.stderr)
        sys.exit(1)

print("Verified: PyMuPDF/fitz/pymupdf4llm are completely absent.")
PY_CHECK_BAN
then
    :
else
    exit 1
fi

# Verify /usr/local was untouched
if find /usr/local -maxdepth 4 \( -name '*pypdfium2*' -o -name '*pdfplumber*' -o -name '*sqlite_vec*' -o -name '*docx*' \) 2>/dev/null | grep -q .; then
    echo "ERROR: RAG Python packages leaked into /usr/local!" >&2
    exit 1
fi

# Verify all required imports + sqlite-vec int8 vec0 + FTS5 Devanagari matra preservation
echo "Verifying imports, sqlite-vec vec0 int8 cosine, and FTS5 unicode61 remove_diacritics 0..."
"${VENV_PY}" - <<'PY_VERIFY'
import json
import sqlite3
import sqlite_vec
import pypdfium2
import pdfplumber
import docx

print("Imports OK:", {
    "sqlite3": sqlite3.sqlite_version,
    "sqlite_vec": getattr(sqlite_vec, "__version__", "loaded"),
    "pypdfium2": getattr(pypdfium2, "__version__", "loaded"),
    "pdfplumber": getattr(pdfplumber, "__version__", "loaded"),
    "docx": getattr(docx, "__version__", "loaded"),
})

conn = sqlite3.connect(":memory:")
conn.enable_load_extension(True)
sqlite_vec.load(conn)
conn.enable_load_extension(False)

vec_ver = conn.execute("SELECT vec_version()").fetchone()[0]
print("sqlite-vec extension version:", vec_ver)

conn.execute("CREATE VIRTUAL TABLE _t_vec USING vec0(embedding int8[4] distance_metric=cosine)")
conn.execute("INSERT INTO _t_vec(rowid, embedding) VALUES (1, vec_int8(?))", [json.dumps([127, 0, 0, 0])])
hits = conn.execute(
    "SELECT rowid, distance FROM _t_vec WHERE embedding MATCH vec_int8(?) AND k = 1",
    [json.dumps([127, 0, 0, 0])],
).fetchall()
assert hits and hits[0][0] == 1, f"Unexpected vec0 query result: {hits}"

conn.execute("CREATE VIRTUAL TABLE _t_fts USING fts5(text, tokenize='unicode61 remove_diacritics 0')")
conn.execute("INSERT INTO _t_fts(rowid, text) VALUES (1, ?)", ("किताबें कुशाग्र",))
fts_hits = conn.execute("SELECT rowid FROM _t_fts WHERE _t_fts MATCH ?", ('"किताबें"',)).fetchall()
assert fts_hits == [(1,)], f"Unexpected FTS5 Devanagari result: {fts_hits}"
print("Smoke verification PASSED.")
PY_VERIFY

# Ensure system /usr/bin/python3 can also load packages from /usr/lib/kushagra-rag-venv via site.addsitedir
python3 - <<'PY_SYSPATH'
import glob
import site

for sp in sorted(glob.glob("/usr/lib*/kushagra-rag-venv/lib*/python*/site-packages")):
    site.addsitedir(sp)

import sqlite_vec
import pypdfium2
import pdfplumber
import docx
print("System python3 addsitedir verification PASSED.")
PY_SYSPATH

# Clean up ephemeral RPMs installed during bootstrap while keeping core OS runtime & jq
if command -v rpm >/dev/null 2>&1 && command -v dnf5 >/dev/null 2>&1 && [ -s "${PRE_RPMS}" ]; then
    RUNTIME_KEEP_RE='^(jq|bash|glibc.*|systemd.*|python3|python3-libs|python3-pip-wheel|python3-setuptools-wheel|sqlite.*|zlib-ng-compat)$'
    mapfile -t NEW_RPMS < <(
        comm -13 "${PRE_RPMS}" <(rpm -qa --qf '%{NAME}\n' | sort -u) | \
        grep -Ev "${RUNTIME_KEEP_RE}" || true
    )
    if [ "${#NEW_RPMS[@]}" -gt 0 ]; then
        echo "Removing ${#NEW_RPMS[@]} ephemeral bootstrap RPMs: ${NEW_RPMS[*]}"
        dnf5 remove -y "${NEW_RPMS[@]}" || true
    fi
fi

# Clean pip cache, build artifacts, and enforce world-readable immutable permissions
rm -rf -- /root/.cache/pip /tmp/pip-* "${VENV_DIR}"/share/doc "${VENV_DIR}"/share/man || true
if command -v dnf5 >/dev/null 2>&1; then
    dnf5 clean all || true
fi

chmod -R a+rX "${VENV_DIR}"

for f in \
    /usr/share/kushagra-os/kai/rag_schema.sql \
    /usr/share/kushagra-os/kai/rag_parsers.py \
    /usr/lib/systemd/user/k-ai-ragd.socket \
    /usr/lib/systemd/user/k-ai-ragd.service \
    /etc/xdg/baloofilerc; do
    if [ -f "$f" ]; then
        chmod 0644 "$f"
    fi
done

if [ -f /usr/libexec/k-ai-ragd ]; then
    chmod 0755 /usr/libexec/k-ai-ragd
fi

echo "==> [Hook 09] K-AI RAG Python dependencies installed cleanly in ${VENV_DIR}."
