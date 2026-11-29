# Kushagra OS v0.8.0 — `systemd-pcrlock` & Recovery Key QR Security Policy

> Target path: `/usr/share/kushagra-os/security/pcrlock-policy.md`  
> Verified tooling baseline: Fedora 45 (`systemd 262.1-1.fc45`, `qrencode 4.1.1`)

## 1. Why Raw `--tpm2-pcrs=7+11` Binding Is Forbidden

Binding a LUKS2 keyslot directly to raw static PCR 7 + PCR 11 measurements is brittle and causes unexpected boot prompts or broken auto-unlock during routine system maintenance:
- **OS & UKI Upgrades (`PCR 11`):** Every `bootc upgrade` or kernel/initrd update changes the Unified Kernel Image (UKI) measurement in PCR 11, immediately invalidating static PCR 11 bindings.
- **UEFI Secure Boot Database & MOK Updates (`PCR 7`):** Vendor UEFI `db`/`dbx` revocation updates (via `fwupd`/LVFS) or Secure Boot MOK enrollment (`kushagra-mok-enroll`) alter PCR 7, breaking static PCR 7 locks.

For this reason, `kushagra-tpm-unlock` explicitly rejects raw `--tpm2-pcrs` arguments and enforces predictive or cryptographically signed policies.

## 2. Update-Resilient Architecture (`kushagra-tpm-unlock`)

1. **Mandatory Offline Recovery Key Gate:**
   - Before any TPM2 token can be enrolled, `kushagra-tpm-unlock enroll` requires either `/var/lib/kushagra-security/recovery-key-confirmed` (created by `kushagra-recovery-qr generate`) or an existing `systemd-recovery` LUKS2 token in `cryptsetup luksDump`.
2. **Predictive `systemd-pcrlock` Policy (`/usr/lib/systemd/systemd-pcrlock`):**
   - Runs `lock-firmware-code`, `lock-firmware-config`, `lock-secureboot-policy`, `lock-secureboot-authority`, and `lock-uki --pcrlock=/var/lib/pcrlock.d/650-uki.pcrlock.d/<name>.pcrlock <UKI>` across staged UKIs (`/boot/EFI/Linux/*.efi`, `/efi/EFI/Linux/*.efi`).
   - Compiles `/var/lib/systemd/pcrlock.json` and writes the authorized digest into a TPM2 NV index via `make-policy`.
   - Enrolls via `systemd-cryptenroll --tpm2-device=auto --tpm2-pcrlock=/var/lib/systemd/pcrlock.json`.
3. **Signed UKI PCR 11 Policy (`--tpm2-public-key-policyref=initrd`):**
   - When a signed UKI PCR public key is provided (`--pcr-pubkey <PEM>`, `/etc/systemd/tpm2-pcr-public-key.pem`), `kushagra-tpm-unlock` binds with:
     `--tpm2-public-key=<PEM> --tpm2-public-key-policyref=initrd --tpm2-public-key-pcrs=11`
   - Scoping `policyref=initrd` guarantees the LUKS2 slot can only be unlocked inside the verified initrd boot phase.
4. **Optional Argon2id TPM PIN Hardening (`--with-pin`):**
   - Uses Fedora 45 `systemd 262.1` Argon2id PIN derivation (`--tpm2-with-pin=yes --tpm2-argon2id-memory=64M`, tunable via `--pin-memory <BYTES>`) rather than weak direct PINs, defending against offline brute-force or discrete TPM bus sniffing.

## 3. Mandatory Offline Recovery QR Workflow (`kushagra-recovery-qr`)

- Wraps `systemd-cryptenroll --recovery-key` to enroll a high-entropy 8x8 ModHex LUKS2 recovery key.
- Renders a UTF-8 terminal QR code (`qrencode -t UTF8`) via **stdin** so the secret never appears in process `argv` (`ps`).
- Optional `--out-png <PATH>` creates a `0600` PNG (recommended on removable media under `/run/media/...` or `/mnt/...`) and **strictly refuses** `/etc`, `/tmp`, `/var/tmp`, `/dev/shm`, `/usr`, `/var/log`, and `/run/lock`. Plaintext recovery keys are never written to `/etc` or `/tmp`.

## 4. Graceful Firmware / UEFI Fallback & Re-Prediction

- **`NV_DefineSpace()` Rejection:** Certain consumer laptop firmware TPM2 implementations reject `NV_DefineSpace()` during `systemd-pcrlock make-policy`. If a signed UKI key (`--pcr-pubkey`) is configured, `kushagra-tpm-unlock` falls back to `--tpm2-public-key=... --tpm2-public-key-policyref=initrd --tpm2-public-key-pcrs=11`. Otherwise it reports a clear diagnostic while leaving standard LUKS2 passphrases and the offline Recovery Key QR untouched.
- **UEFI `db`/`dbx` PCR 7 Shift:** If a BIOS or LVFS `db`/`dbx` update shifts PCR 7 before re-prediction, unlock at boot with your LUKS2 passphrase or offline Recovery Key QR (no lockout), then run:
  ```bash
  sudo kushagra-tpm-unlock enroll
  ```
  to refresh `/var/lib/systemd/pcrlock.json` predictions.
