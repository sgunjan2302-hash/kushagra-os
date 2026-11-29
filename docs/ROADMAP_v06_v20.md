# Kushagra OS Strategic Roadmap (`v0.6.0` -> `v2.0`) — Zero-Budget Bootstrap Track

This document preserves our phased, zero-cost (`₹0` bootstrap) engineering track so subsequent implementation and verification turns remain strictly aligned with Rules 1–14 in `.agents/rules/kushagra-architecture.md`.

---

## `v0.6.0` — Fedora 45 Kinoite Rebase, GCC 16 Native Rebuilds, Offline Hindi Voice & Local Semantic RAG
- **Direct OS Rebase:** Switch all 4 image flavors (`kushagra-os`, `-dx`, `-nvidia`, `-dx-nvidia`) to `quay.io/fedora-ostree-desktops/kinoite:45` (`:45` tags), layering Negativo17/RPM Fusion codecs cleanly in `recipes/packages.yml`.
- **RPM 6.1 & GCC 16 Tooling:** Enforce explicit `rpm --import` GPG verification (`08-f45-repo-keys.sh`), rebuild `kwin-effects-glass` against Fedora 45 Plasma `6.8.3` + GCC 16 headers (`stock-blur-fallback` preserved), rebuild Vulkan `llama-server` (`-DGGML_NATIVE=OFF`), and add stripped Vulkan `whisper-cli` (`whisper.cpp >= 1.8.3`).
- **Fedora 45 Base Compat:** PAM password-strength validation in OOBE (`FESCo #3589`), `pam_kwallet5.so` strictly ordered above `pam_gnome_keyring.so` with `gnome-keyring-daemon.socket` masked (`ksecretd` owns `org.freedesktop.secrets`), `kmscon` (`FESCo #3513`) with Devanagari-capable fonts + `tty5` rescue, Podman 6.x BoltDB -> SQLite auto-migration (`FESCo #3530`, `pasta` default), and zero-dependency udev BadUSB lock (`kushagra-usb-lock`).
- **License-Clean Offline Voice (`k-ai-voice`):** Socket-activated (`0 MB` idle RSS) `pw-record` -> Silero VAD v6.2.3 (MIT) -> AI4Bharat IndicConformer-120M/600M INT8 ONNX (MIT/CC-BY-4.0) & fine-tuned Hindi `whisper.cpp` (MIT) -> Kokoro-82M Q8 ONNX (Apache 2.0) via out-of-process `espeak-ng` CLI (`Indic Parler-TTS Q8` optional on 16 GB Pro). Strictly exclude Piper Hindi voices and `bodhan-ai/indic-transcribe-core`.
- **Privacy-First Semantic RAG (`k-ai-ragd`) & Baloo Lock:** Lock KDE Baloo to `only basic indexing=true`, index opt-in `~/Documents` & `~/Notes` into `~/.local/share/k-ai/rag.sqlite` (`chmod 600`, `FTS5 remove_diacritics 0` + `sqlite-vec` `int8` + RRF `k=60`) using EmbeddingGemma 2 270M `bfloat16`/Q8 GGUF (`pypdfium2`, `pdfplumber`, `python-docx`, `tesseract hin+eng`; strictly exclude `PyMuPDF`/`fitz`).

---

## `v0.7.0` — India DPI Hardware, GST/Tally Workflows & Mobile Continuity
- India DPI PKCS#11 USB DSC sidecar (`ePass2003` / `ProxKey` / `emSigner` / `emBridge` containerized isolation).
- TallyPrime support via Bottles / WinApps bridges.
- `scrcpy` + KDE Connect OTP & SMS clipboard continuity.
- Linux 7.4+ HDMI 2.1 + S0ix modern standby laptop battery tuning.

---

## `v0.8.0` -> `v1.0` — Sealed Verified Boot, `bcvk` KVM CI & Privacy Telemetry
- Fresh-install Sealed Verified Boot (`composefs` + signed UKI + `systemd-boot` + `XBOOTLDR` + `systemd-pcrlock` TPM2 PCR policy).
- Automated `bcvk` KVM CI matrix for hardware/boot regression testing.
- DPDP Act compliant strictly opt-in crash diagnostics.

---

## `v1.5` — Open-Source Fleet OS
- FleetDM OSS enrollment + KDE `[$i]` Kiosk lockdown profiles.
- Zero-egress LAN Zot container pull-through mirror for schools/offices.
- CERT-In / DPDP compliance verification pack.

---

## `v2.0` — OEM Factory Provisioning
- `bootc install to-disk --generic-image` + `systemd-repart` first-boot auto-grow partitioning.
- Preserve free Fedora + Universal Blue Secure Boot keys until hardware revenue/OEM contracts fund a custom Microsoft UEFI CA 2023 shim.
