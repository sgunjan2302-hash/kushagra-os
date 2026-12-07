# Kushagra OS 45 (`v1.2.0` — Architectural Glass)

> **An unbreakable, India-first universal desktop operating system featuring original Dual-Polarity Architectural Glass UI, a Fitts's Law Floating Liquid Glass Bottom Dock, Native C++ `KDecoration3` Window Chrome, `0 MB` idle local AI (`Ai साथी`), and immutable `bootc` + `composefs` reliability.**

[![Build Kushagra OS](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/build.yml/badge.svg)](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/build.yml)
[![LiveCD ISO](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/iso.yml/badge.svg)](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/iso.yml)

---

## Highlights

- **Base System:** Built on **Fedora Atomic Kinoite 45** (`quay.io/fedora-ostree-desktops/kinoite:45`) with **KDE Plasma 6.8 Wayland**, `bootc` image-as-OS updates, signed UEFI UKI + `composefs` (`systemd-pcrlock`), and automatic `greenboot-rs` rollback.
- **Kushagra Architectural Glass UI (`v1.2.0`, Light Daytime Default & Circadian Deep Mode):**
  - **Single-Source Token Pipeline:** [`tokens.json`](files/system/usr/share/kushagra-os/tokens.json) + `build_ui_tokens.py` compile Indigo-Sapphire (`#3B82F6` / `#5B9CF6`) + Saffron-Bronze (`#D97706` / `#E89B4C`) tokens into APCA-verified Light (`95%` Mica / `84%` glass) & Deep (`94%` Mica / `80%` glass) color schemes, 3 Panel Colorizer presets (`Kushagra-TopHUD`, `Kushagra-FloatingDock`, `Kushagra-DockedBar`), unified `@media` GTK3/GTK4 CSS, Konsole Light/Deep profiles, and 4K-supersampled `KushagraSpatial` dual-polarity wallpapers.
  - **Consolidated 4-Plasmoid Shell (`mac-glass` default):**
    - **`org.kushagra.tophud`:** Original `32px` Spatial Top HUD (`क` emblem -> Launchpad, interactive workspaces `1 · 2 · 3`, active window title, `tabular-nums` clock, `0 MB` idle / Active `Ai साथी` trigger, bilingual `अ/A` indicator, filtered monochrome tray, Control Pill trigger).
    - **`org.kushagra.dock`:** Edge-pinned Fitts's Law **Floating Liquid Glass Dock** (`68px` capsule, `0 px` bottom hit strip flush to `screenBottom`, `<= 1.08x` crisp vertical lift with zero lateral wave shift, internal `4×4 px` running dots, G2 squircles + reverse-DNS Flatpak IDs).
    - **`org.kushagra.controlpill` & `org.kushagra.launchpad`:** One-click Light/Deep + Auto Circadian (`07:00`/`19:00`) toggle, clamped Liquid Glass Clarity slider (`66%`/`72%` APCA floor), 3-tier VRAM Glass governor (`tier1`/`tier2`/`tier3`), Acoustic Sound Mute, and unified KRunner + G2 Launchpad + `0 MB` AI quick prompt.
  - **Native C++ `KDecoration3` (`org.kushagra.decoration.so`):** Compiled `-Werror` C++ window decoration plugin replacing legacy Aurorae SVGs (`14px` rounded / `0px` maximized corners, `1.25x` HiDPI pixel snapping, geometric Kushagra window buttons).
  - **AOT `.qmlc`/`.rcc` Cold-Start & Acoustic Polish:** Precompiled `.qmlc`/`.rcc` bundles across all 5 PyQt6 apps, 13-cue 48kHz Vorbis sound theme (`kushagra`), and continuous `--retain-splash` Plymouth -> `plasmalogin` -> Plasma Light boot continuity.
- **`Ai साथी` (0 MB Idle Local AI & RAG):** Hardware-tiered `llama-server` (Vulkan / CPU), local semantic document RAG (`k-ai-ragd`), offline Indic/Hindi voice (`k-ai-voice` / `IndicVoices-R` CC-BY-4.0), Socratic Tutor **Study Mode**, and OCR (`k-ai-ocr`)—all strictly systemd socket-activated (`0 MB` RSS when idle).
- **Resilience & Security (`Kushagra Kavach`):** Pre-tuned `zstd` ZRAM (`vm.swappiness=133`), `earlyoom`, opportunistic DNS-over-TLS, opt-in HID-safe `usbguard`, on-demand `clamav`, Fcitx5 + m17n Wayland phonetic Indic IME (`XMODIFIERS=@im=fcitx`), Electron Ozone Wayland, and India DPI / PKCS#11 DSC token diagnostics.

---

## Quickstart Commands (`ujust` & CLI)

```bash
# Open Kushagra Control Center (Qt6 / Kirigami 8-pillar dashboard)
ujust control-center

# Switch desktop mode, circadian polarity, wallpaper, or GPU Glass tier
kushagra-ui-mode [mac-glass|windows-11|status] [--mica light|deep|dark] [--wallpaper spatial|aurora|sunrise|forest|silver] [--tier auto|tier1|tier2|tier3]
kushagra-ui-mode theme [light|deep]
kushagra-ui-mode circadian [on|off|sync|status]
kushagra-liquid-glass [0..100|--get] [--tier auto|tier1|tier2|tier3]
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
sudo bootc upgrade && sudo systemctl reboot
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

- [Design System Specification](DESIGN.md) — Architectural Glass tokens, APCA contrast math, Qt6 19-field Inter typography, native `KDecoration3`, and QML/A11y invariants.
- [Changelog](CHANGELOG.md) — Release notes across `v0.1.0` through `v1.2.0`.
- [Honest Hardware & Compatibility Guide](docs/HONEST-COMPATIBILITY.md) — LiveCD USB flashing, VM runbooks, Waydroid/UPI, and DSC boundaries.
- [MacBookPro14,3 Hardware Notes](docs/HARDWARE_MACBOOKPRO14_3.md) — Polaris 11, BCM43602, CS8409, iBridge, and S3 deep sleep specifics.
- [Project Constitution](GEMINI.md) — Architectural guardrails and offline audit gates (`tests/audit_repo.py`, `tests/check_bash.sh`, `tests/e2e_v090_rc.py`).
