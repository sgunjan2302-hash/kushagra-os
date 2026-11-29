#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 08] Importing & verifying Fedora 45 (RPM 6.1) repository GPG keys..."

RELEASEVER="45"
if [ -r /etc/os-release ]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    if [ -n "${VERSION_ID:-}" ]; then
        RELEASEVER="${VERSION_ID}"
    fi
fi

if command -v rpm >/dev/null 2>&1; then
    echo "Detected RPM toolchain: $(rpm --version)"
else
    echo "ERROR: rpm command not found; cannot import GPG keys." >&2
    exit 1
fi

# Ensure distribution-gpg-keys is available when reading local Fedora/RPM Fusion keys
if command -v dnf5 >/dev/null 2>&1 && ! rpm -q distribution-gpg-keys >/dev/null 2>&1; then
    echo "Installing distribution-gpg-keys for local Fedora/RPM Fusion GPG key verification..."
    dnf5 install -y --setopt=install_weak_deps=False distribution-gpg-keys || true
fi

# Verify DNF5 global signature enforcement (never bypass via --nogpgcheck)
if command -v dnf5 >/dev/null 2>&1; then
    if dnf5 --dump-main-config 2>/dev/null | grep -Eq '^(gpgcheck|pkg_gpgcheck)[[:space:]]*=[[:space:]]*0'; then
        echo "ERROR: Global gpgcheck/pkg_gpgcheck is disabled in dnf5 configuration!" >&2
        exit 1
    fi
fi

# Reject any enabled repository that explicitly sets gpgcheck=0
if [ -d /etc/yum.repos.d ]; then
    shopt -s nullglob
    for repo_file in /etc/yum.repos.d/*.repo; do
        bad_sections="$(
            awk '
                /^[[:space:]]*\[[^]]+\]/ {
                    if (sec != "" && enabled != "0" && gpgcheck == "0") print sec
                    sec=$0; enabled="1"; gpgcheck=""
                    next
                }
                /^[[:space:]]*enabled[[:space:]]*=/ {
                    val=$0; sub(/^[^=]*=[[:space:]]*/, "", val); gsub(/[[:space:]]+$/, "", val)
                    enabled=val
                }
                /^[[:space:]]*gpgcheck[[:space:]]*=/ {
                    val=$0; sub(/^[^=]*=[[:space:]]*/, "", val); gsub(/[[:space:]]+$/, "", val)
                    gpgcheck=val
                }
                END {
                    if (sec != "" && enabled != "0" && gpgcheck == "0") print sec
                }
            ' "${repo_file}" || true
        )"
        if [ -n "${bad_sections}" ]; then
            echo "ERROR: Enabled repo section(s) in ${repo_file} disable gpgcheck=0: ${bad_sections}" >&2
            exit 1
        fi
    done
    shopt -u nullglob
fi

# Return 0 if any enabled .repo section in /etc/yum.repos.d matches regex
repo_is_enabled() {
    local pattern="$1"
    [ -d /etc/yum.repos.d ] || return 1
    shopt -s nullglob
    local repo_file
    for repo_file in /etc/yum.repos.d/*.repo; do
        if K_PAT="${pattern}" awk '
            BEGIN { pat=tolower(ENVIRON["K_PAT"]); matched=0; enabled="1"; hit=0 }
            /^[[:space:]]*\[[^]]+\]/ {
                if (matched && enabled != "0") hit=1
                sec=$0; matched=(tolower(sec) ~ pat); enabled="1"; next
            }
            /^[[:space:]]*#/ || /^[[:space:]]*$/ { next }
            {
                if (tolower($0) ~ /^[[:space:]]*(name|baseurl|metalink|mirrorlist|gpgkey)[[:space:]]*=/) {
                    if (tolower($0) ~ pat) matched=1
                }
                if (tolower($0) ~ /^[[:space:]]*enabled[[:space:]]*=/) {
                    val=$0; sub(/^[^=]*=[[:space:]]*/, "", val); gsub(/[[:space:]]+$/, "", val)
                    enabled=val
                }
            }
            END {
                if (matched && enabled != "0") hit=1
                exit(hit ? 0 : 1)
            }
        ' "${repo_file}"; then
            shopt -u nullglob
            return 0
        fi
    done
    shopt -u nullglob
    return 1
}

TMP_KEY_DIR="$(mktemp -d /tmp/kushagra-gpg-keys.XXXXXX)"
cleanup_keys() {
    rm -rf -- "${TMP_KEY_DIR}"
}
trap cleanup_keys EXIT

import_gpg_key() {
    local label="$1"
    local required="$2"
    shift 2

    local src=""
    local idx=0
    for src in "$@"; do
        idx=$((idx + 1))
        if [[ "${src}" == /* ]]; then
            if [ -r "${src}" ] && [ -s "${src}" ]; then
                if rpm --import "${src}"; then
                    echo "[PASS] Imported GPG key (${label}) from local file: ${src}"
                    return 0
                else
                    echo "WARN: rpm --import failed for local key ${src} (${label})." >&2
                fi
            fi
        elif [[ "${src}" == https://* ]]; then
            local tmp_file="${TMP_KEY_DIR}/${label}-${idx}.gpg"
            if command -v curl >/dev/null 2>&1; then
                if curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 25 -o "${tmp_file}" "${src}"; then
                    if [ -s "${tmp_file}" ] && ! grep -qiE '<html|<!doctype' "${tmp_file}"; then
                        if rpm --import "${tmp_file}"; then
                            echo "[PASS] Imported GPG key (${label}) from URL: ${src}"
                            return 0
                        else
                            echo "WARN: rpm --import rejected key from ${src} (${label})." >&2
                        fi
                    else
                        echo "WARN: Downloaded payload from ${src} is empty or HTML (${label})." >&2
                    fi
                else
                    echo "WARN: Failed to fetch GPG key from ${src} (${label})." >&2
                fi
            else
                echo "WARN: curl unavailable; cannot fetch ${src} (${label})." >&2
            fi
        fi
    done

    if [ "${required}" -eq 1 ]; then
        echo "ERROR: Required repository is enabled for '${label}', but GPG key import failed!" >&2
        return 1
    fi

    echo "Notice: Optional GPG key '${label}' not imported (repository not currently enabled); continuing cleanly."
    return 0
}

# 1. Fedora release primary key (local system / distribution-gpg-keys if present)
import_gpg_key "fedora-${RELEASEVER}-primary" 0 \
    "/etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-${RELEASEVER}-primary" \
    "/usr/share/distribution-gpg-keys/fedora/RPM-GPG-KEY-fedora-${RELEASEVER}-primary"

# 2. RPM Fusion Free & Nonfree (F45 / latest via distribution-gpg-keys + official HTTPS fallback)
REQ_RPMFUSION_FREE=0
REQ_RPMFUSION_NONFREE=0
repo_is_enabled 'rpmfusion-free' && REQ_RPMFUSION_FREE=1
repo_is_enabled 'rpmfusion-nonfree' && REQ_RPMFUSION_NONFREE=1

import_gpg_key "rpmfusion-free-fedora-${RELEASEVER}" "${REQ_RPMFUSION_FREE}" \
    "/etc/pki/rpm-gpg/RPM-GPG-KEY-rpmfusion-free-fedora-${RELEASEVER}" \
    "/usr/share/distribution-gpg-keys/rpmfusion/RPM-GPG-KEY-rpmfusion-free-fedora-${RELEASEVER}" \
    "/usr/share/distribution-gpg-keys/rpmfusion/RPM-GPG-KEY-rpmfusion-free-fedora-latest" \
    "/usr/share/distribution-gpg-keys/rpmfusion/RPM-GPG-KEY-rpmfusion-free-fedora-2020" \
    "https://rpmfusion.org/keys?action=AttachFile&do=get&target=RPM-GPG-KEY-rpmfusion-free-fedora-2020"

import_gpg_key "rpmfusion-nonfree-fedora-${RELEASEVER}" "${REQ_RPMFUSION_NONFREE}" \
    "/etc/pki/rpm-gpg/RPM-GPG-KEY-rpmfusion-nonfree-fedora-${RELEASEVER}" \
    "/usr/share/distribution-gpg-keys/rpmfusion/RPM-GPG-KEY-rpmfusion-nonfree-fedora-${RELEASEVER}" \
    "/usr/share/distribution-gpg-keys/rpmfusion/RPM-GPG-KEY-rpmfusion-nonfree-fedora-latest" \
    "/usr/share/distribution-gpg-keys/rpmfusion/RPM-GPG-KEY-rpmfusion-nonfree-fedora-2020" \
    "https://rpmfusion.org/keys?action=AttachFile&do=get&target=RPM-GPG-KEY-rpmfusion-nonfree-fedora-2020"

# 3. Negativo17 Fedora Multimedia
REQ_NEGATIVO17=0
repo_is_enabled 'negativo17|fedora-multimedia' && REQ_NEGATIVO17=1

import_gpg_key "negativo17-multimedia" "${REQ_NEGATIVO17}" \
    "/etc/pki/rpm-gpg/RPM-GPG-KEY-slaanesh" \
    "https://negativo17.org/repos/RPM-GPG-KEY-slaanesh"

# 4. Microsoft VS Code (both legacy release key and 2025 signing key)
REQ_VSCODE=0
repo_is_enabled 'packages\.microsoft\.com|vscode|\[code\]' && REQ_VSCODE=1

import_gpg_key "microsoft-release" "${REQ_VSCODE}" \
    "/usr/share/distribution-gpg-keys/microsoft/microsoft.asc" \
    "https://packages.microsoft.com/keys/microsoft.asc"

import_gpg_key "microsoft-2025" 0 \
    "/usr/share/distribution-gpg-keys/microsoft/microsoft-2025.asc" \
    "https://packages.microsoft.com/keys/microsoft-2025.asc"

# 5. Docker CE Fedora
REQ_DOCKER=0
repo_is_enabled 'download\.docker\.com|docker-ce' && REQ_DOCKER=1

import_gpg_key "docker-ce-fedora" "${REQ_DOCKER}" \
    "/usr/share/distribution-gpg-keys/docker/fedora.gpg" \
    "https://download.docker.com/linux/fedora/gpg"

# 6. Universal Blue COPR repositories (ublue-os/packages & ublue-os/akmods)
REQ_UBLUE_PACKAGES=0
REQ_UBLUE_AKMODS=0
repo_is_enabled 'ublue-os[:/_-]packages|ublue-os/packages' && REQ_UBLUE_PACKAGES=1
repo_is_enabled 'ublue-os[:/_-]akmods|ublue-os/akmods' && REQ_UBLUE_AKMODS=1

import_gpg_key "ublue-os-packages" "${REQ_UBLUE_PACKAGES}" \
    "/etc/pki/rpm-gpg/RPM-GPG-KEY-ublue-os-packages" \
    "https://download.copr.fedorainfracloud.org/results/ublue-os/packages/pubkey.gpg"

import_gpg_key "ublue-os-akmods" "${REQ_UBLUE_AKMODS}" \
    "/etc/pki/rpm-gpg/RPM-GPG-KEY-ublue-os-akmods" \
    "https://download.copr.fedorainfracloud.org/results/ublue-os/akmods/pubkey.gpg"

# Verify zero unsigned local .rpm files remain in temporary staging locations
for check_dir in /tmp /var/tmp; do
    if [ -d "${check_dir}" ]; then
        while IFS= read -r -d '' rpm_file; do
            if ! rpm -K "${rpm_file}" >/dev/null 2>&1; then
                echo "ERROR: Unsigned or unverifiable local RPM detected under RPM 6.1 policy: ${rpm_file}" >&2
                rpm -K "${rpm_file}" >&2 || true
                exit 1
            fi
        done < <(find "${check_dir}" -maxdepth 3 -type f -name '*.rpm' -print0 2>/dev/null)
    fi
done

echo "Active RPM GPG public keys in rpmdb:"
rpm -q gpg-pubkey --qf '  %{NAME}-%{VERSION}-%{RELEASE}\t%{SUMMARY}\n' || true

echo "==> [Hook 08] Fedora 45 RPM 6.1 GPG key verification complete."
