#!/usr/bin/env bash
set -euo pipefail

# Kushagra OS - Cross-Machine Developer Workstation Bootstrap & Diagnostics
# Safely configures repo-local Git hygiene (LF endings + HTTP path credentials)
# and verifies local Linux/Distrobox/WSL tooling without hardcoded personal paths.

CHECK_ONLY=0
for arg in "$@"; do
    case "$arg" in
        --check)
            CHECK_ONLY=1
            ;;
        -h|--help)
            cat <<'EOF'
Usage: scripts/dev-bootstrap.sh [--check]

Configures repo-local Git settings (credential.useHttpPath=true, core.autocrlf=false,
core.eol=lf), resolves the repository root dynamically, verifies developer & VM tools
(git, gh, python3, PyQt6, /dev/kvm, OVMF firmware, qemu-system-x86_64, podman), and
prints IPv4-preferred GitHub SSH/HTTPS connectivity hints.
EOF
            exit 0
            ;;
        *)
            echo "ERROR: Unknown option: $arg" >&2
            exit 1
            ;;
    esac
done

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
FALLBACK_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
if command -v git >/dev/null 2>&1 && git_root="$(git -C "${FALLBACK_ROOT}" rev-parse --show-toplevel 2>/dev/null)"; then
    REPO_ROOT="${git_root}"
elif command -v git >/dev/null 2>&1 && git_root="$(git rev-parse --show-toplevel 2>/dev/null)"; then
    REPO_ROOT="${git_root}"
else
    REPO_ROOT="${FALLBACK_ROOT}"
fi

echo "================================================================================"
echo "               Kushagra OS Cross-Machine Developer Bootstrap                    "
echo "================================================================================"
echo "Repo root : ${REPO_ROOT}"

# 1. Configure repo-local Git hygiene
if command -v git >/dev/null 2>&1 && git -C "${REPO_ROOT}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    if [ "${CHECK_ONLY}" -eq 0 ]; then
        git -C "${REPO_ROOT}" config --local credential.useHttpPath true
        git -C "${REPO_ROOT}" config --local core.autocrlf false
        git -C "${REPO_ROOT}" config --local core.eol lf
        echo "[PASS] Configured repo-local Git settings:"
    else
        echo "[INFO] Checking repo-local Git settings (--check mode):"
    fi
    echo "       credential.useHttpPath = $(git -C "${REPO_ROOT}" config --local --get credential.useHttpPath 2>/dev/null || echo unset)"
    echo "       core.autocrlf          = $(git -C "${REPO_ROOT}" config --local --get core.autocrlf 2>/dev/null || echo unset)"
    echo "       core.eol               = $(git -C "${REPO_ROOT}" config --local --get core.eol 2>/dev/null || echo unset)"
else
    echo "[WARN] git unavailable or ${REPO_ROOT} is not a Git worktree; skipped repo-local git config."
fi

echo ""
echo "--- Toolchain & VM Readiness Checks ---"

check_cmd() {
    local bin_name="$1"
    local ver_flag="${2:---version}"
    if command -v "$bin_name" >/dev/null 2>&1; then
        local ver_line
        ver_line="$("$bin_name" "$ver_flag" 2>&1 | head -n1 || true)"
        echo "[PASS] ${bin_name}: ${ver_line:-installed}"
    else
        echo "[WARN] ${bin_name}: not found on PATH"
    fi
}

check_cmd git "--version"
check_cmd gh "--version"
if command -v gh >/dev/null 2>&1; then
    if gh auth status >/dev/null 2>&1; then
        echo "[PASS] gh auth: authenticated"
    else
        echo "[INFO] gh auth: not logged in (run: gh auth login --git-protocol https)"
    fi
fi
check_cmd python3 "--version"

if command -v python3 >/dev/null 2>&1; then
    if python3 -c "import PyQt6, PyQt6.QtQml" >/dev/null 2>&1; then
        pyqt_ver="$(python3 -c "from PyQt6.QtCore import PYQT_VERSION_STR; print(PYQT_VERSION_STR)" 2>/dev/null || echo ok)"
        echo "[PASS] PyQt6 (QtQml): ${pyqt_ver}"
    else
        echo "[WARN] PyQt6 (QtQml): missing (needed for offscreen UI/QML tests; install python3-pyqt6)"
    fi
fi

if [ -e /dev/kvm ]; then
    if [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
        echo "[PASS] /dev/kvm: present and read/write accessible"
    else
        echo "[WARN] /dev/kvm: present but lacks rw permission for $(id -un) (add user to 'kvm' group)"
    fi
else
    echo "[WARN] /dev/kvm: not present (nested/hardware KVM unavailable)"
fi

ovmf_found=""
for ovmf_cand in \
    /usr/share/edk2/ovmf/OVMF_CODE.fd \
    /usr/share/edk2/ovmf/OVMF_CODE_4M.fd \
    /usr/share/edk2/ovmf/OVMF_CODE.secboot.fd \
    /usr/share/OVMF/OVMF_CODE.fd \
    /usr/share/OVMF/OVMF_CODE_4M.fd \
    /usr/share/OVMF/OVMF_CODE_4M.ms.fd \
    /usr/share/OVMF/OVMF_CODE_4M.secboot.fd \
    /usr/share/qemu/ovmf-x86_64-code.bin \
    /usr/share/ovmf/OVMF.fd; do
    if [ -f "$ovmf_cand" ]; then
        ovmf_found="$ovmf_cand"
        break
    fi
done
if [ -n "$ovmf_found" ]; then
    echo "[PASS] OVMF firmware: ${ovmf_found}"
else
    echo "[WARN] OVMF firmware: not found (install edk2-ovmf on Fedora or ovmf on Ubuntu/Debian)"
fi

check_cmd qemu-system-x86_64 "--version"
check_cmd podman "--version"

cat <<'EOF'

--- Linux / Distrobox GitHub Connectivity Hints ---
1. IPv4-preferred GitHub SSH (avoids IPv6 stalls on dual-stack ISPs):
   Add to ~/.ssh/config:
     Host github.com
         HostName github.com
         User git
         AddressFamily inet
         ServerAliveInterval 30
         ServerAliveCountMax 4
   Verify: ssh -4 -T git@github.com

2. HTTPS Git / GitHub CLI (works cleanly behind proxies & multi-account tokens):
   - Repo-local credential.useHttpPath=true is set so GitHub tokens stay path-scoped.
   - Authenticate via: gh auth login --git-protocol https
   - If IPv6 HTTPS hangs on a flaky ISP: curl -4 / GIT_HTTP_VERSION=HTTP/1.1

3. Quick local verification gates:
   - bash tests/check_bash.sh
   - python3 tests/audit_repo.py
EOF
