#!/usr/bin/env bash
set -euo pipefail

# Kushagra OS LiveCD ISO Public Distribution Publisher
# Supports:
#   1) Optional Cloudflare R2 / S3-compatible direct ISO upload ($0 egress)
#   2) Zero-login, zero-expiry GitHub Release fallback using <2 GiB split
#      .part.* archives, SHA256SUMS, cosign.pub, and reassembly instructions.
#
# Environment variables:
#   ISO_FILE              Path to built ISO (default: ${GITHUB_WORKSPACE:-.}/KushagraOS-45.iso)
#   CHECKSUM_FILE         Path to checksum file (default: ${ISO_FILE}-CHECKSUM)
#   RELEASE_TAG           Git tag / release tag (e.g. v1.2.0 or refs/tags/v1.2.0)
#   GITHUB_REPOSITORY     owner/repo override for gh CLI
#   R2_ACCOUNT_ID         Cloudflare R2 account ID (used if R2_ENDPOINT/AWS_ENDPOINT_URL unset)
#   R2_ENDPOINT           Optional custom S3-compatible endpoint URL
#   AWS_ENDPOINT_URL      Optional fallback S3-compatible endpoint URL if R2_ENDPOINT unset
#   R2_BUCKET             Cloudflare R2 / S3 bucket name
#   R2_PUBLIC_URL         Optional public HTTPS base URL for R2 bucket downloads
#   R2_UPLOAD_ROOT        Set to 0 to skip mirroring root <ISO_BASENAME> (default: 1)
#   AWS_ACCESS_KEY_ID     S3/R2 access key
#   AWS_SECRET_ACCESS_KEY S3/R2 secret key
#   IMAGE_REF             Container image ref used to build the ISO (for cosign verify)
#   COSIGN_PUB            Path to cosign public key (default: ./cosign.pub or repo root)
#   COSIGN_STRICT         Set to 1 to fail if cosign verify fails (default: 0)
#   WORK_DIR              Optional staging directory (defaults to temporary mktemp dir)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

DEFAULT_ISO_DIR="${GITHUB_WORKSPACE:-.}"
ISO_FILE="${ISO_FILE:-${DEFAULT_ISO_DIR}/KushagraOS-45.iso}"
CHECKSUM_FILE="${CHECKSUM_FILE:-${ISO_FILE}-CHECKSUM}"
RELEASE_TAG="${RELEASE_TAG:-}"
case "${RELEASE_TAG}" in
    refs/tags/*)
        RELEASE_TAG="${RELEASE_TAG#refs/tags/}"
        ;;
    refs/*)
        echo "[INFO] Non-tag ref '${RELEASE_TAG}'; treating as non-release staging run."
        RELEASE_TAG=""
        ;;
esac
GITHUB_REPOSITORY="${GITHUB_REPOSITORY:-}"
R2_UPLOAD_ROOT="${R2_UPLOAD_ROOT:-1}"
COSIGN_STRICT="${COSIGN_STRICT:-0}"

if [ ! -f "${ISO_FILE}" ]; then
    echo "[FAIL] ISO_FILE not found: ${ISO_FILE}" >&2
    exit 1
fi

ISO_DIR="$(cd "$(dirname "${ISO_FILE}")" && pwd)"
ISO_BASENAME="$(basename "${ISO_FILE}")"
ISO_ABS_PATH="${ISO_DIR}/${ISO_BASENAME}"
CHECKSUM_BASENAME="${ISO_BASENAME}-CHECKSUM"

COSIGN_PUB="${COSIGN_PUB:-}"
if [ -z "${COSIGN_PUB}" ]; then
    if [ -f "cosign.pub" ]; then
        COSIGN_PUB="cosign.pub"
    elif [ -f "${REPO_ROOT}/cosign.pub" ]; then
        COSIGN_PUB="${REPO_ROOT}/cosign.pub"
    fi
fi

AUTO_WORK_DIR=0
if [ -z "${WORK_DIR:-}" ]; then
    WORK_DIR="$(mktemp -d)"
    AUTO_WORK_DIR=1
else
    mkdir -p -- "${WORK_DIR}"
fi

cleanup() {
    if [ "${AUTO_WORK_DIR}" -eq 1 ] && [ -n "${WORK_DIR:-}" ] && [ -d "${WORK_DIR}" ]; then
        rm -rf -- "${WORK_DIR}"
    fi
}
trap cleanup EXIT

# Compute authoritative SHA256 of the ISO and validate CHECKSUM_FILE if present
ISO_SHA256="$(sha256sum "${ISO_ABS_PATH}" | awk '{print $1}')"
ISO_SIZE_BYTES="$(wc -c < "${ISO_ABS_PATH}" | tr -d '[:space:]')"

if [ -f "${CHECKSUM_FILE}" ]; then
    EXISTING_SHA="$(awk 'NR==1 {print $1}' "${CHECKSUM_FILE}")"
    if [ -n "${EXISTING_SHA}" ] && [ "${EXISTING_SHA}" != "${ISO_SHA256}" ]; then
        echo "[FAIL] Checksum mismatch between ${CHECKSUM_FILE} (${EXISTING_SHA}) and ${ISO_ABS_PATH} (${ISO_SHA256})." >&2
        exit 1
    fi
fi

STAGED_CHECKSUM="${WORK_DIR}/${CHECKSUM_BASENAME}"
printf '%s  %s\n' "${ISO_SHA256}" "${ISO_BASENAME}" > "${STAGED_CHECKSUM}"

# ---------------------------------------------------------------------------
# Path A: Optional Cloudflare R2 / S3-Compatible Direct Upload ($0 Egress)
# ---------------------------------------------------------------------------
R2_UPLOADED=0
R2_ISO_PUBLIC_URL="${R2_ISO_PUBLIC_URL:-}"
R2_CHECKSUM_PUBLIC_URL="${R2_CHECKSUM_PUBLIC_URL:-}"
R2_RELEASE_PREFIX="releases/${RELEASE_TAG:-latest}"
R2_EFFECTIVE_ENDPOINT="${R2_ENDPOINT:-${AWS_ENDPOINT_URL:-}}"
if [ -z "${R2_EFFECTIVE_ENDPOINT}" ] && [ -n "${R2_ACCOUNT_ID:-}" ]; then
    R2_EFFECTIVE_ENDPOINT="https://${R2_ACCOUNT_ID}.r2.cloudflarestorage.com"
fi

if [ -n "${R2_BUCKET:-}" ] && [ -n "${AWS_ACCESS_KEY_ID:-}" ] && [ -n "${AWS_SECRET_ACCESS_KEY:-}" ] \
    && [ -n "${R2_EFFECTIVE_ENDPOINT}" ]; then
    if ! command -v aws >/dev/null 2>&1; then
        echo "[FAIL] Cloudflare R2 credentials configured, but 'aws' CLI is not installed." >&2
        exit 1
    fi

    export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-auto}"
    ENDPOINT="${R2_EFFECTIVE_ENDPOINT}"

    echo "==> Uploading ${ISO_BASENAME} and ${CHECKSUM_BASENAME} to S3/R2 (${ENDPOINT})..."
    aws s3 cp "${ISO_ABS_PATH}" "s3://${R2_BUCKET}/${R2_RELEASE_PREFIX}/${ISO_BASENAME}" --endpoint-url "${ENDPOINT}"
    aws s3 cp "${STAGED_CHECKSUM}" "s3://${R2_BUCKET}/${R2_RELEASE_PREFIX}/${CHECKSUM_BASENAME}" --endpoint-url "${ENDPOINT}"

    if [ "${R2_UPLOAD_ROOT}" = "1" ]; then
        aws s3 cp "${ISO_ABS_PATH}" "s3://${R2_BUCKET}/${ISO_BASENAME}" --endpoint-url "${ENDPOINT}"
        aws s3 cp "${STAGED_CHECKSUM}" "s3://${R2_BUCKET}/${CHECKSUM_BASENAME}" --endpoint-url "${ENDPOINT}"
    fi

    R2_UPLOADED=1
    if [ -n "${R2_PUBLIC_URL:-}" ]; then
        R2_PUBLIC_BASE="${R2_PUBLIC_URL%/}"
        R2_ISO_PUBLIC_URL="${R2_PUBLIC_BASE}/${R2_RELEASE_PREFIX}/${ISO_BASENAME}"
        R2_CHECKSUM_PUBLIC_URL="${R2_PUBLIC_BASE}/${R2_RELEASE_PREFIX}/${CHECKSUM_BASENAME}"
        echo "[PASS] R2 public ISO URL     : ${R2_ISO_PUBLIC_URL}"
        echo "[PASS] R2 public checksum URL: ${R2_CHECKSUM_PUBLIC_URL}"
    else
        echo "[PASS] Uploaded to s3://${R2_BUCKET}/${R2_RELEASE_PREFIX}/${ISO_BASENAME} (set R2_PUBLIC_URL to emit HTTPS download links)"
    fi
else
    if [ -n "${R2_PUBLIC_URL:-}" ] && [ -n "${R2_EFFECTIVE_ENDPOINT}" ] && [ -z "${R2_ISO_PUBLIC_URL}" ]; then
        echo "[SKIP] R2_PUBLIC_URL/endpoint set without bucket or S3 credentials; skipping direct R2 upload."
    else
        echo "[SKIP] Cloudflare R2 credentials not configured; skipping direct R2 upload."
    fi
fi

# ---------------------------------------------------------------------------
# Path B: Zero-Login GitHub Release Fallback (<2 GiB Split Parts + Checksums)
# ---------------------------------------------------------------------------
echo "==> Splitting ${ISO_BASENAME} (${ISO_SIZE_BYTES} bytes) into 1.9 GiB (1996M) release chunks..."
split -b 1996M -d -a 2 "${ISO_ABS_PATH}" "${WORK_DIR}/${ISO_BASENAME}.part."

shopt -s nullglob
PART_FILES=("${WORK_DIR}/${ISO_BASENAME}".part.*)
shopt -u nullglob

if [ "${#PART_FILES[@]}" -eq 0 ]; then
    echo "[FAIL] No split .part.* archives were produced for ${ISO_ABS_PATH}." >&2
    exit 1
fi

# Defensively verify every part strictly fits under GitHub's 2 GiB (2147483648 B) asset limit
GITHUB_ASSET_LIMIT_BYTES=2147483648
for part in "${PART_FILES[@]}"; do
    part_bytes="$(wc -c < "${part}" | tr -d '[:space:]')"
    if [ "${part_bytes}" -ge "${GITHUB_ASSET_LIMIT_BYTES}" ]; then
        echo "[FAIL] Chunk $(basename "${part}") is ${part_bytes} bytes (>= 2 GiB GitHub Release limit)." >&2
        exit 1
    fi
done

SHA256SUMS_FILE="${WORK_DIR}/SHA256SUMS"
(
    cd "${WORK_DIR}"
    printf '%s  %s\n' "${ISO_SHA256}" "${ISO_BASENAME}" > SHA256SUMS
    sha256sum "${ISO_BASENAME}".part.* >> SHA256SUMS
)

# Copy cosign.pub and check signature of source container image when available
STAGED_COSIGN_PUB=""
COSIGN_STATUS="not checked (cosign or IMAGE_REF not provided)"
COSIGN_NOTE_DETAIL=""

if [ -n "${COSIGN_PUB}" ] && [ -f "${COSIGN_PUB}" ]; then
    STAGED_COSIGN_PUB="${WORK_DIR}/cosign.pub"
    cp -f "${COSIGN_PUB}" "${STAGED_COSIGN_PUB}"
fi

if [ -n "${IMAGE_REF:-}" ]; then
    if command -v cosign >/dev/null 2>&1 && [ -n "${STAGED_COSIGN_PUB}" ]; then
        echo "==> Verifying container image signature: cosign verify --key ${STAGED_COSIGN_PUB} ${IMAGE_REF}..."
        COSIGN_OUT=""
        if COSIGN_OUT="$(cosign verify --key "${STAGED_COSIGN_PUB}" "${IMAGE_REF}" 2>&1)"; then
            VERIFIED_DIGEST="$(printf '%s\n' "${COSIGN_OUT}" | grep -oE 'sha256:[0-9a-f]{64}' | head -n 1 || true)"
            if [ -n "${VERIFIED_DIGEST}" ]; then
                COSIGN_STATUS="VERIFIED (${IMAGE_REF}, digest ${VERIFIED_DIGEST})"
            else
                COSIGN_STATUS="VERIFIED (${IMAGE_REF})"
            fi
            echo "[PASS] Cosign signature ${COSIGN_STATUS}"
        else
            COSIGN_STATUS="FAILED (${IMAGE_REF})"
            COSIGN_NOTE_DETAIL="$(printf '%s\n' "${COSIGN_OUT}" | tail -n 3)"
            echo "[WARN] Cosign signature verification failed for ${IMAGE_REF}." >&2
            if [ "${COSIGN_STRICT}" = "1" ]; then
                echo "${COSIGN_OUT}" >&2
                exit 1
            fi
        fi
    else
        COSIGN_STATUS="skipped (cosign CLI or cosign.pub unavailable for ${IMAGE_REF})"
        echo "[WARN] ${COSIGN_STATUS}"
    fi
fi

WINDOWS_PARTS_JOINED=""
for part in "${PART_FILES[@]}"; do
    part_base="$(basename "${part}")"
    if [ -z "${WINDOWS_PARTS_JOINED}" ]; then
        WINDOWS_PARTS_JOINED="${part_base}"
    else
        WINDOWS_PARTS_JOINED="${WINDOWS_PARTS_JOINED} + ${part_base}"
    fi
done
WINDOWS_REASSEMBLE_CMD="copy /b ${WINDOWS_PARTS_JOINED} ${ISO_BASENAME}"
WINDOWS_VERIFY_CMD="certutil -hashfile ${ISO_BASENAME} SHA256"
REASSEMBLE_CMD="cat ${ISO_BASENAME}.part.* > ${ISO_BASENAME} && sha256sum -c SHA256SUMS"
NOTES_FILE="${WORK_DIR}/release-notes.md"
SECTION_MARKER="<!-- kushagra-iso-distribution -->"

{
    echo "${SECTION_MARKER}"
    echo "## Kushagra OS LiveCD ISO Download & Verification"
    echo ""
    echo "- **ISO File:** \`${ISO_BASENAME}\` (${ISO_SIZE_BYTES} bytes)"
    echo "- **ISO SHA-256:** \`${ISO_SHA256}\`"
    echo "- **Split Chunks:** ${#PART_FILES[@]} archive part(s) (< 2 GiB each)"
    echo "- **Container Signature Status:** ${COSIGN_STATUS}"
    echo ""
    echo "### Direct Single-File \`.iso\` Mirror (Cloudflare R2 / S3)"
    if [ -n "${R2_ISO_PUBLIC_URL}" ]; then
        echo "- **Direct ISO:** ${R2_ISO_PUBLIC_URL}"
        if [ -n "${R2_CHECKSUM_PUBLIC_URL}" ]; then
            echo "- **SHA-256 Checksum:** ${R2_CHECKSUM_PUBLIC_URL}"
        else
            echo "- **SHA-256 Checksum:** Use attached \`${CHECKSUM_BASENAME}\` (\`${ISO_SHA256}\`)"
        fi
    elif [ "${R2_UPLOADED}" -eq 1 ]; then
        echo "- Uploaded to \`s3://${R2_BUCKET}/${R2_RELEASE_PREFIX}/${ISO_BASENAME}\` (configure \`R2_PUBLIC_URL\` to emit public HTTPS download links)."
    else
        echo "- Not configured for this build; use the zero-login GitHub Release split parts below."
    fi
    echo ""
    echo "### Windows 1-Step Reassembly & SHA-256 Verification"
    echo "Download all \`${ISO_BASENAME}.part.*\` parts, \`${CHECKSUM_BASENAME}\`, and \`SHA256SUMS\` into the same folder, open **Command Prompt (\`cmd.exe\`)** in that folder, and run:"
    echo ""
    echo '```cmd'
    echo "${WINDOWS_REASSEMBLE_CMD}"
    echo "${WINDOWS_VERIFY_CMD}"
    echo '```'
    echo ""
    echo "Compare the SHA-256 digest from \`certutil\` with \`${CHECKSUM_BASENAME}\` / \`SHA256SUMS\` (\`${ISO_SHA256}\`), then write to an 8 GB+ USB drive using **Rufus in DD Image mode** (NOT ISO mode) — see \`docs/INSTALL_WINDOWS_DUALBOOT.md\`."
    echo ""
    echo "### Linux / macOS 1-Step Reassembly"
    echo "Download all \`${ISO_BASENAME}.part.*\` files and \`SHA256SUMS\` into the same directory, then run:"
    echo ""
    echo '```bash'
    echo "${REASSEMBLE_CMD}"
    echo '```'
    echo ""
    echo "> macOS users without GNU \`sha256sum\` can verify with \`shasum -a 256 -c SHA256SUMS\`."
    if [ -n "${STAGED_COSIGN_PUB}" ] && [ -n "${IMAGE_REF:-}" ]; then
        echo ""
        echo "Verify the underlying OCI image signature with the attached \`cosign.pub\`:"
        echo ""
        echo '```bash'
        echo "cosign verify --key cosign.pub \"${IMAGE_REF}\""
        echo '```'
    fi
    if [ -n "${COSIGN_NOTE_DETAIL}" ]; then
        echo ""
        echo "> Note: Cosign verification exited non-zero during build; inspect CI logs before trusting unsigned test artifacts."
    fi
} > "${NOTES_FILE}"

UPLOAD_ASSETS=("${PART_FILES[@]}" "${SHA256SUMS_FILE}" "${STAGED_CHECKSUM}")
if [ -n "${STAGED_COSIGN_PUB}" ]; then
    UPLOAD_ASSETS+=("${STAGED_COSIGN_PUB}")
fi

echo "==> Prepared release assets in ${WORK_DIR}:"
ls -lh "${UPLOAD_ASSETS[@]}"
echo "==> Generated SHA256SUMS:"
cat "${SHA256SUMS_FILE}"

if [ -n "${RELEASE_TAG}" ] && command -v gh >/dev/null 2>&1; then
    GH_REPO_ARGS=()
    if [ -n "${GITHUB_REPOSITORY}" ]; then
        GH_REPO_ARGS=(-R "${GITHUB_REPOSITORY}")
    fi

    echo "==> Publishing LiveCD ISO assets to GitHub Release '${RELEASE_TAG}'..."
    if gh release view "${RELEASE_TAG}" ${GH_REPO_ARGS[@]+"${GH_REPO_ARGS[@]}"} >/dev/null 2>&1; then
        EXISTING_BODY="$(gh release view "${RELEASE_TAG}" ${GH_REPO_ARGS[@]+"${GH_REPO_ARGS[@]}"} --json body -q .body 2>/dev/null || true)"
        EXISTING_BODY_FILE="${WORK_DIR}/existing-body.md"
        printf '%s' "${EXISTING_BODY}" > "${EXISTING_BODY_FILE}"
        MERGED_NOTES="${WORK_DIR}/merged-release-notes.md"
        if grep -qF "${SECTION_MARKER}" "${EXISTING_BODY_FILE}"; then
            # Replace prior generated section cleanly without duplicating it
            python3 - "${EXISTING_BODY_FILE}" "${NOTES_FILE}" "${MERGED_NOTES}" "${SECTION_MARKER}" <<'PYEOF'
import sys
existing_path, new_path, out_path, marker = sys.argv[1:5]
existing = open(existing_path, "r", encoding="utf-8").read()
prefix = existing.split(marker, 1)[0].rstrip()
new_sec = open(new_path, "r", encoding="utf-8").read().strip()
combined = (prefix + "\n\n" + new_sec).strip() + "\n"
with open(out_path, "w", encoding="utf-8") as fp:
    fp.write(combined)
PYEOF
        elif [ -s "${EXISTING_BODY_FILE}" ]; then
            {
                cat "${EXISTING_BODY_FILE}"
                printf '\n\n'
                cat "${NOTES_FILE}"
            } > "${MERGED_NOTES}"
        else
            cp -f "${NOTES_FILE}" "${MERGED_NOTES}"
        fi
        gh release edit "${RELEASE_TAG}" --notes-file "${MERGED_NOTES}" ${GH_REPO_ARGS[@]+"${GH_REPO_ARGS[@]}"}
        gh release upload "${RELEASE_TAG}" "${UPLOAD_ASSETS[@]}" --clobber ${GH_REPO_ARGS[@]+"${GH_REPO_ARGS[@]}"}
    else
        gh release create "${RELEASE_TAG}" "${UPLOAD_ASSETS[@]}" \
            --title "Kushagra OS ${RELEASE_TAG}" \
            --notes-file "${NOTES_FILE}" \
            ${GH_REPO_ARGS[@]+"${GH_REPO_ARGS[@]}"}
    fi
    echo "[PASS] GitHub Release '${RELEASE_TAG}' updated with ${#UPLOAD_ASSETS[@]} asset(s)."
else
    if [ -z "${RELEASE_TAG}" ]; then
        echo "[DRY-RUN] RELEASE_TAG not set (non-tag build); skipping GitHub Release upload."
    else
        echo "[DRY-RUN] 'gh' CLI not available; skipping GitHub Release upload for '${RELEASE_TAG}'."
    fi
    echo "[INFO] Staged ${#UPLOAD_ASSETS[@]} asset(s) that would publish for a tagged release."
    echo "[INFO] Windows reassembly command   : ${WINDOWS_REASSEMBLE_CMD}"
    echo "[INFO] Linux/macOS reassembly command: ${REASSEMBLE_CMD}"
fi

if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    cat "${NOTES_FILE}" >> "${GITHUB_STEP_SUMMARY}" || true
fi
