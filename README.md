# Kushagra OS 45 (`v1.1.1` — Golden Gate)

> **An unbreakable, India-first universal desktop operating system combining macOS 27 "Golden Gate" Liquid Glass ergonomics, 0 MB idle local AI (`Ai साथी`), low-RAM resilience, and immutable `bootc` + `composefs` reliability.**

[![Build Kushagra OS](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/build.yml/badge.svg)](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/build.yml)
[![LiveCD ISO](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/iso.yml/badge.svg)](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/iso.yml)

---

## Highlights

- **Base System:** Built on **Fedora Atomic Kinoite 45** (`quay.io/fedora-ostree-desktops/kinoite:45`) with **KDE Plasma 6.8 Wayland**, `bootc` image-as-OS updates, signed UEFI UKI + `composefs` (`systemd-pcrlock`), and automatic `greenboot-rs` rollback.
- **macOS 27 "Golden Gate" Liquid Glass UI (Dark & Light):**
  - 2-panel desktop layout (`mac-glass` default): `28px` transparent-to-frosted global menu top bar (`org.kushagra.tophud`, `appmenu`, `spotlight`, `aiorb`, `controlpill`, tray, `digitalclock`) + `68px` dodge-windows Liquid Glass bottom dock (`Kushagra-GG27-Dock` with `KushagraSpatial` G2 squircle icons, `dockdivider`, and `docktrash`).
  - Live `0..100` glass transparency controller (`kushagra-liquid-glass`) synchronized between the top-bar Control Pill and **Kushagra Control Center** (`kushagra-control-center`), plus seamless Dark/Light (`KushagraGoldenGateDark` / `KushagraGoldenGateLight`) polarity and Aurorae `Kushagra-GoldenGate-27` traffic lights.
  - Also includes **Familiar Mode (`windows-11`)** bottom taskbar switcher via `kushagra-ui-mode`.
- **`Ai साथी` (0 MB Idle Local AI & RAG):** Hardware-tiered `llama-server` (Vulkan / CPU), local semantic document RAG (`k-ai-ragd`), offline Indic/Hindi voice (`k-ai-voice` / `IndicVoices-R` CC-BY-4.0), Socratic Tutor **Study Mode**, and OCR (`k-ai-ocr`)—all strictly systemd socket-activated (`0 MB` RSS when idle).
- **Resilience & Security (`Kushagra Kavach`):** Pre-tuned `zstd` ZRAM (`vm.swappiness=133`), `earlyoom`, opportunistic DNS-over-TLS, opt-in HID-safe `usbguard`, on-demand `clamav`, Fcitx5 + m17n Wayland phonetic Indic IME, and India DPI / PKCS#11 DSC token diagnostics.
- **Universal App Stack:** Curated Flatpaks via `flathub-verified` (**Bazaar**, OnlyOffice, Kdenlive, Bottles, Flatseal, Warehouse, Mission Center), Podman 6.2-safe **Distrobox**, `WinRun`, `kushagra-apkrun` / Waydroid, and dedicated `kushagra-os-dx` / `-nvidia` OCI variants.

---

## Quickstart Commands (`ujust` & CLI)

```bash
# Open Kushagra Control Center (Qt6 / Kirigami 8-pillar dashboard)
ujust control-center

# Switch desktop mode, theme, wallpaper, or Liquid Glass level (0..100)
kushagra-ui-mode [mac-glass|windows-11|status] [--mica light|dark] [--wallpaper goldengate|aurora|sunrise|forest|silver]
kushagra-liquid-glass [0..100|--get]
ujust toggle-glass [on|off|auto|status]

# Low-RAM performance profile & AI benchmarking
ujust low-ram-mode [enable|disable|status]
ujust k-ai-status
ujust ai-bench

# Developer mode, Podman/Distrobox checks, security & India DPI tools
ujust devmode
ujust containers-compat-check
ujust check-dsc-token
ujust setup-accessibility

# Full OS health audit & atomic updates
sudo kushagra-health-check
sudo bootc upgrade
```

---

## Verifying Container Signatures (`cosign`)

```bash
cosign verify \
  --key cosign.pub \
  ghcr.io/sgunjan2302-hash/kushagra-os:45
```

---

## Documentation Links

- [Design System Specification](DESIGN.md) — Golden Gate palette, APCA contrast floors, 19-field Qt6 Inter typography, and QML/A11y invariants.
- [Changelog](CHANGELOG.md) — Release notes across `v0.1.0` through `v1.1.1`.
- [Honest Hardware & Compatibility Guide](docs/HONEST-COMPATIBILITY.md) — LiveCD USB flashing, VM runbooks, Global Menu app behavior, Waydroid/UPI, and DSC boundaries.
- [MacBookPro14,3 Hardware Notes](docs/HARDWARE_MACBOOKPRO14_3.md) — Polaris 11, BCM43602, CS8409, iBridge, and S3 deep sleep specifics.
- [Project Constitution](GEMINI.md) — Architectural guardrails and offline audit gates (`tests/audit_repo.py`, `tests/check_bash.sh`, `tests/e2e_v090_rc.py`).
