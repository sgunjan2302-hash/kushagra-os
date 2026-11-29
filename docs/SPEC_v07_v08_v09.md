# Kushagra OS Locked Architecture Spec (`v0.7.0` – `v0.9.0`, ₹0 Bootstrap Track)

> Persistent engineering spec for Waves 1–3 following `v0.6.0` (`d06b5c79a0d6e0bb33aac21a3642bbf84e3182dc`, Fedora 45 Kinoite + GCC 16 + `k-ai-voice` + `k-ai-ragd`). All rules 1–14 from `.agents/rules/kushagra-architecture.md` and `GEMINI.md` apply.

---

## Wave 1: `v0.7.0` — India DPI, Device Continuity, TallyPrime & S0ix Power

### W1.1 Device Continuity (`scrcpy`, KDE Connect OTP Toast, `rust_binder` Guard)
- `kushagra-phone-mirror` (`/usr/bin/kushagra-phone-mirror`, `ujust setup-phone-mirror`): `scrcpy` virtual-display wrapper (`--hwdec=vaapi` w/ SW fallback, Opus audio, `--turn-screen-off`) + KDE Connect pairing + explicit advisory that Android Developer Options / Wireless Debugging can trigger Indian banking/UPI app blocks.
- `kushagra-otp-watch` (`/usr/libexec/kushagra-otp-watch`, `k-ai` user systemd unit `kushagra-otp-watch.service`): D-Bus listener on `org.kde.kdeconnect` matching 4–8 digit Indian bank/portal SMS OTPs -> Plasma notification + 1-click `wl-copy` "Copy OTP" action. **HARD PRIVACY RULE:** strictly in-memory only; ZERO disk logging of SMS contents, phone numbers, or personal IDs.
- `/etc/xdg/kdeconnect/kushagra-continuity-defaults.conf`: opt-in clipboard auto-sync per trusted device (never broadcast to shared devices).
- Runtime Linux 7.4 `rust_binder` (`CONFIG_ANDROID_BINDER_IPC_RUST` / `/dev/binderfs`) guard for Waydroid on 8 GB AMD/Intel while promoting `scrcpy` as primary path.

### W1.2 Zero-Friction India DPI (`PKCS#11` USB DSC + Sidecar + CCA Root CA)
- `kushagra-india-dpi` (`ujust setup-india-dpi`): enables `pcscd.socket` + user `p11-kit-server.socket` (`/run/user/$UID/p11-kit/pkcs11`) for OpenSC tokens (`ePass2003`/`HYP2003`).
- Flatpak bridge (`p11-kit-flatpak-setup.sh`): `--filesystem=xdg-run/p11-kit/pkcs11` on Firefox/Chromium Flatpaks, **Flatpak `#6740`** workaround registering `p11-kit-client.so`, **`RHBZ 1745920`** scoping `opensc-onepin` strictly to Firefox (preventing multi-PIN lockouts), and Okular Flatpak KDE Bug `510008` PDF validation disclosure.
- CCA India Root CA trust import helper for eSign & DigiLocker.
- `Containerfile.dpi-sidecar`: `--net=host` Distrobox/Podman sidecar isolating proprietary **Watchdata ProxKey** (`pcscd_wd` isolated from host `pcscd` and immutable `/usr`), `mToken`, GST/MCA V3 `emSigner`, Income Tax/DGFT `emBridge` (Java-free x64), `NICDSign` (Java 8), and EPFO.
- `kushagra-dpi-doctor --json`: verifies `pcscd.socket`, `p11-kit-server.socket`, `opensc-tool -l`, localhost port collisions (`1585`, fallbacks `2095, 2568, 2868, 4587`), and Chromium localhost TLS / Private Network Access guidance.

### W1.3 Indian Business Productivity (`TallyPrime 7.2` & WinApps CA Tier)
- `ujust setup-tally-bottles` (`kushagra-tally-setup`): 8 GB Standard Wine/Bottles profile (`vcrun2015`, `dotnet48`, fonts, CUPS bridge) + `--dry-run` QA mode + honest disclosure (no Windows Excel COM export, no MS Print to PDF DSC signing).
- `ujust setup-winapps`: 16 GB Pro CA guide for Connected GST, e-Invoicing/IRP, Excel COM, USB DSC passthrough, and PDF signing (user-supplied valid Windows license).

### W1.4 Laptop Battery (`S0ix`), PowerDevil Persistence & Linux 7.4 Display
- `kushagra-s0ix-audit --json`: inspects `amd_pmc`/`intel_pmc_core`, `/sys/power/mem_sleep`, AMDGPU HDMI 2.1 FRL / AMD PerfOpt capability, and warns on Secure Boot lockdown restricting debugfs/`suspend-then-hibernate`.
- `kushagra-battery-tune` (`ujust tune-laptop-battery`): `tuned-ppd` + PowerDevil + opt-in `amd-abm-hook.sh` + cursor-blink reduction for GPU RC6 residency. **HARD GUARDS:** NEVER force `mem_sleep_default=deep` on AMD S0ix laptops; NEVER blacklist `e1000e` on Intel laptops.
- **KDE Bug `450551` Fix:** `kushagra-battery-limit.service` + `kushagra-battery-limit` (`/etc/kushagra-battery-limit.conf`) persisting `/sys/class/power_supply/BAT*/charge_control_end_threshold` across reboots.

### W1.5 KDE AT-SPI2 Accessibility, Passkeys Preview & `v0.7.0` E2E
- `kushagra-accessibility` (`ujust setup-accessibility`): Qt6/Plasma 6 AT-SPI2 Wayland + Orca + `speech-dispatcher` + high-contrast/magnifier (honest: no unshipped Newton protocol).
- `kushagra-passkeys-preview` (`ujust enable-passkeys-preview`): opt-in `credentialsd` + `libwebauthn` preview (honest: TPM 2.0 platform authenticator is upstream `#4` WIP).
- `tests/e2e_v070_india_dpi.py`: KVM verification suite (`0 FAIL`).

---

## Wave 2: `v0.8.0` — Sealed Verified Boot (`composefs` + UKI + `XBOOTLDR` + `systemd-pcrlock`)

### W2.1 Sealed UKI `composefs` Build Pipeline (`bootc container ukify`)
- Configure `09-configure-composefs-uki.sh` (`bootc` + `systemd-ukify`), sealed UKI (`composefs.digest=` SHA-512 V1, `.linux`, `.initrd`, `.cmdline`, `.sbat`, `.pcrsig`, `.pcrpkey`), `fs-verity` Merkle compatibility (`ext4 -O verity` / `btrfs`), keeping Fedora dual-signed `shim` + Universal Blue keys (`₹0`).

### W2.2 K-Installer Dual-Track & `XBOOTLDR` Dual-Boot Partitioner
- Preserve default GRUB2 + `ostree` + `greenboot-rs` upgrade path for v0.5–v0.7 hosts AND add opt-in Fresh-Install Sealed Verified Boot (`--sealed-uki` / `sealed_deploy.py` in UI & CLI).
- `XBOOTLDR` coexistence: mount untouched existing Windows ESP strictly at **`/efi`** (NEVER `/boot/efi`, byte-identical `EFI/Microsoft/Boot/bootmgfw.efi`), create dedicated **`1.5 GiB` VFAT `XBOOTLDR`** at `/boot` with GPT GUID **`BC13C2FF-59E6-4262-A352-B275FD6F7172`** (`bls_boot`), `systemd-boot` `loader.conf` (`default @saved`, `timeout 4` dual-boot / `0` single-OS), and BIOS Fast Boot preflight warning.

### W2.3 Update-Resilient TPM2 LUKS2 (`systemd-pcrlock`) & Recovery Key QR
- `kushagra-tpm-unlock` (`ujust setup-tpm-unlock`): **NEVER bind raw `--tpm2-pcrs=7+11`**. Use `systemd-pcrlock` + signed UKI PCR 11 policy + `--tpm2-public-key-policyref=initrd` (when supported in F45) + optional Argon2id PIN + graceful passphrase fallback on PCR 7 UEFI `db`/`dbx` changes or `NV_DefineSpace()` failures.
- `kushagra-recovery-qr` (`ujust recovery-qr`): mandatory offline LUKS2 Recovery Key + terminal/PNG QR backup before TPM enrollment.

### W2.4 Clean `IndicVoices-R` (`CC-BY-4.0`) TTS Slot & Voice Benchmark Harness
- Add `IndicVoices-R` (`CC-BY-4.0`) VITS/ONNX Hindi slot in `voice_manifest.json` alongside default `Kokoro-82M Q8 ONNX` (Apache 2.0) and optional `Indic Parler-TTS` (Apache 2.0); NC Piper voices strictly excluded.
- `kushagra-voice-bench`: offline RTF + peak RSS profiler (`< 71%` RAM on 8 GB sequential load).

### W2.5 `swtpm` + `XBOOTLDR` + `composefs` KVM E2E (`tests/e2e_v080_sealed_boot.py`)
- Verify `--sealed-uki` dual-boot layout (`/efi` untouched Windows ESP + `/boot` `BC13C2FF-59E6-4262-A352-B275FD6F7172` VFAT `XBOOTLDR` + `bootctl status`), `swtpm` TPM 2.0 + `kushagra-recovery-qr` + `kushagra-tpm-unlock --dry-run` / `systemd-pcrlock`, and GRUB2/`ostree` default track regression-free (`0 FAIL`).

---

## Wave 3: `v0.9.0` (`v1.0-RC`) — Public GA Pipeline, `bcvk` QA, DPDP Privacy & R2

### W3.1 Hardened `:testing` -> `:stable` CI, Trivy CVE, SBOM, SLSA & Channel Switcher
- Add Trivy CVE SARIF scan, SBOM + SLSA L2 attestation, Cosign `--new-bundle-format=false`, `promote-stable.yml` (`cosign verify --key cosign.pub` + QA gate -> `:stable` + 90-day digest archive), and `kushagra-channel` (`ujust switch-channel`).

### W3.2 DPDP Act 2023 / Rules 2025 Privacy Center, PII Scrubber & DRM Panic QR
- **Telemetry & crash reporting strictly OFF by default** (`~/.config/kushagra/privacy-consent.json`, `0600`).
- `kushagra-privacy-consent` + `oobe/PrivacyStep.qml` + `DPDP_NOTICE.md`: plain-language EN/HI consent toggles, 1-click withdrawal, verifiable under-18 parental-consent notice.
- `kushagra-crash-scrub` + `/etc/xdg/drkonqirc`: scrubs usernames, hostnames, `/home/*`, client IPs, and 12-digit ID patterns before optional local bundle or self-hosted GlitchTip/Sentry export + F45 opt-in DRM Panic QR toggle.

### W3.3 `bcvk` KVM QA Matrix & Zero-Budget CI Detection
- `tests/bcvk_qa_matrix.sh`, `.github/workflows/qa-kvm.yml` (`/dev/kvm` fail-fast detection, skips cleanly if hosted KVM unavailable), and `tests/e2e_v090_ga_rc.py`.

### W3.4 R2 Free-Tier / GitHub Releases Mirror Sync & `libkrun` 16 GB Android Preview
- Hardened `files/scripts/r2-sync-oci.sh` + `50-kushagra-mirror.conf`, `kushagra-android-microvm-preview` (`ujust setup-android-microvm-preview`, `libkrun` + `virtio-gpu` Venus check; noting `crosvm` unpackaged and `scrcpy`/Waydroid primary), and `docs/WEBSITE_LANDING.md`.

### W3.5 Unified `v1.0-RC` Health Check & `docs/RELEASE_NOTES_v07_v09.md`
- Expand `kushagra-health-check` across DPI, S0ix/battery-limit, Sealed UKI/GRUB track, DPDP default-OFF, and R2 mirror.
- Compile `docs/RELEASE_NOTES_v07_v09.md`; STOP BEFORE TAGGING `v0.9.0`.
