# Kushagra OS 45 (`v1.4.0` Public Beta)

> **An unbreakable, India-first universal desktop operating system built on Fedora Atomic Kinoite 45 + `bootc`, featuring Dual-Polarity Architectural Glass (`v1.2.0`), an edge-pinned Fitts's Law Dock, Native C++ `KDecoration3`, `0 MB` idle local AI (`Ai साथी`), `Alt+Space` Super Command HUD, Zero-Log Android Continuity, and Windows-safe dual-boot hardening.**

[![Build Kushagra OS](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/build.yml/badge.svg)](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/build.yml)
[![LiveCD ISO](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/iso.yml/badge.svg)](https://github.com/sgunjan2302-hash/kushagra-os/actions/workflows/iso.yml)

---

## v1.4.0 Public Beta Highlights

- **5.09 GiB (`~5.46 GB`) 8 GB USB LiveCD ISO & Windows-Friendly Distribution:**
  - Built via `ublue-os/titanoboa@main` with `-Xcompression-level 22 -b 1M` SquashFS and an offline seekable OCI payload (`/run/initramfs/live/kushagra-oci`).
  - Published via Cloudflare R2 direct `.iso` mirror (when configured) and zero-login `< 2 GiB` split GitHub Release parts with copy-paste **Windows (`copy /b` + `certutil -hashfile ... SHA256`)** and **Linux/macOS (`cat` + `sha256sum -c`)** verification.
- **Windows Dual-Boot ESP/BLS Hardening:**
  - Guided Qt6 `K-Installer` locks Windows `NTFS`/`BitLocker`/Recovery partitions, preserves `EFI/Microsoft` with RAM backup + byte-identical SHA-256 verification, guards `EFI/Linux` via `kushagra-esp-guard`, writes update-safe `/boot/grub2/custom.cfg` via `kushagra-dualboot-grub`, and provides one-time `ujust reboot-windows` (`efibootmgr --bootnext`) without altering `BootOrder`.
- **`0 MB` Idle AI (`Ai साथी`), `Alt+Space` Super Command HUD & Zero-Log Android Continuity:**
  - **`Ai साथी`:** Strictly socket-activated `llama-server` (`127.0.0.1:11435`), offline semantic RAG (`k-ai-ragd`, `sqlite-vec` + Devanagari-safe FTS5), offline Hindi/Hinglish voice (`k-ai-voice`), OCR (`k-ai-ocr`), and Socratic **Study Mode** — `0 MB` RSS when idle.
  - **Super Command HUD (`Alt+Space`):** Safe AST calculator, Indian GST & reverse-GST (`15000 + 18%`, `11800 - 18% gst`), unit & `lakh`/`crore` conversions, fuzzy app/Control Center search, and strictly isolated `? <query>` offline RAG.
  - **Android Continuity:** Control Center pairing QR (`qrencode`), virtual-display `scrcpy` (`ujust setup-phone-mirror`), and zero-disk/zero-journald in-memory OTP pill (`kushagra-otp-watch` / `kushagra-otp-bridge`) with 60s conditional `wl-copy` auto-wipe.
- **Architectural Glass (`v1.2.0`), Polkit Keep-Above KWin Rule & Multi-GPU 3-Tier VRAM Governor:**
  - Single-source token compiler (`tokens.json` -> `build_ui_tokens.py`) driving `KushagraLight` / `KushagraDeep` dual-polarity Mica, consolidated 4-plasmoid Plasma 6.8 Wayland shell, edge-pinned Fitts's Law dock, native C++ `KDecoration3` (`org.kushagra.decoration.so`), and **Polkit Keep-Above KWin rule** keeping authentication dialogs cleanly above fullscreen/glass windows.
  - **3-Tier VRAM Governor (`kushagra-vram-governor.service` / `kushagra-glass-guard`):** Automatically balances **Tier 1** (`Full Refraction FP16`), **Tier 2** (`Balanced Frost RGBA8` for `<= 4 GiB` GPUs like RX 570, iGPUs, battery, or active AI inference), and **Tier 3** (`Crisp Mica Opaque` for `< 3.5 GiB` RAM / software renderers).
- **Immutable `bootc` & India-First Reliability (`Kushagra Kavach`):**
  - Atomic `bootc` upgrades + `greenboot-rs` offline auto-rollback, `zstd` ZRAM (`vm.swappiness=133`), `earlyoom`, opportunistic DoT (Quad9, captive-portal safe), Fcitx5 + m17n Indic IME (`XMODIFIERS=@im=fcitx`), TallyPrime/WinApps (`kushagra-tally-setup`, `kushagra-winrun`), and USB DSC PKCS#11 (`ujust check-dsc-token`, `ujust setup-india-dpi`).

---

## Signed GHCR Image Variants (`bootc`)

All container images are built via BlueBuild, signed with `cosign.pub`, and checked to stay under the `96`-layer OSTree/bootc ceiling:

| Variant | OCI Reference | Included Stack |
| :--- | :--- | :--- |
| **Standard Desktop** | `ghcr.io/sgunjan2302-hash/kushagra-os:45` | Fedora Kinoite 45 + KDE Plasma 6.8 Wayland, AMD/Intel Vulkan/MESA, Architectural Glass, `Ai साथी`, Continuity & India DPI |
| **Developer Edition (DX)** | `ghcr.io/sgunjan2302-hash/kushagra-os-dx:45` | Standard + native VS Code RPM, Homebrew, Distrobox/Podman, and opt-in Docker/Libvirt (`ujust devmode`, `ujust dx-group`) |
| **NVIDIA Open** | `ghcr.io/sgunjan2302-hash/kushagra-os-nvidia:45` | Standard + signed `akmods` `nvidia-open` kernel modules & Wayland KMS kargs (`ujust enroll-secure-boot-key` for MOK) |
| **Developer + NVIDIA** | `ghcr.io/sgunjan2302-hash/kushagra-os-dx-nvidia:45` | Developer Edition + signed `nvidia-open` kernel modules |

Verify any image cryptographically using the repository's public key:

```bash
cosign verify --key cosign.pub ghcr.io/sgunjan2302-hash/kushagra-os:45
```

---

## Quickstart Commands (`ujust` & CLI)

```bash
# Open Kushagra Control Center (Qt6 / Kirigami 8-pillar dashboard)
ujust control-center

# Switch desktop layout, polarity, wallpaper, or GPU Glass tier
kushagra-ui-mode [mac-glass|windows-11|status] [--mica light|deep|dark] [--tier auto|tier1|tier2|tier3]
kushagra-liquid-glass [0..100|--get] [--tier auto|tier1|tier2|tier3]
ujust toggle-glass [on|off|auto|status]

# Low-RAM performance profile, AI & voice tools
ujust low-ram-mode [enable|disable|status]
ujust k-ai-status
ujust ai-bench
ujust rag-reindex

# India workflows, DSC tokens, TallyPrime & WinApps
ujust check-dsc-token
ujust setup-india-dpi
ujust setup-tally-bottles
ujust setup-winapps check
ujust setup-phone-mirror

# Beta diagnostics, dual-boot Windows & atomic updates
kushagra-bug-report
sudo kushagra-health-check
ujust reboot-windows
sudo bootc upgrade && sudo systemctl reboot
```

---

## Documentation Portal

### Public Beta Onboarding & Workflows
- [**Windows Dual-Boot & USB Install Guide**](docs/INSTALL_WINDOWS_DUALBOOT.md) — BitLocker suspension, `>= 40 GB` disk shrink, Windows `copy /b` + `certutil` ISO verification, Rufus DD Mode, `K-Installer` & `bootc rollback`.
- [**Hardware Compatibility & Beta Feedback**](docs/HARDWARE_COMPATIBILITY.md) — AMD/Intel/NVIDIA matrix, 3-Tier VRAM Governor, 8 GB baseline & 4 GB ZRAM stack, Secure Boot MOK, and zero-PII `kushagra-bug-report`.
- [**India Workflows, AI, Continuity & Lab Fleet**](docs/INDIA_WORKFLOWS.md) — Zero-log Android OTP bridge, `Alt+Space` Super Command HUD, `0 MB` idle `Ai साथी` Study Mode, Fcitx5 Indic typing, TallyPrime/WinApps, DSC tokens, and `ujust setup-lan-mirror`.

### Architecture & Reference Docs
- [**Honest Hardware & Compatibility Guide**](docs/HONEST-COMPATIBILITY.md) — VMware/VirtualBox/QEMU runbooks, Waydroid/Play Integrity hard limits, printers, and anti-cheat policy.
- [**MacBookPro14,3 Hardware Notes**](docs/HARDWARE_MACBOOKPRO14_3.md) — Polaris 11, BCM43602, CS8409, iBridge, and ACPI S3 deep sleep notes.
- [**Design System Specification**](DESIGN.md) — Architectural Glass tokens, APCA contrast math, Qt6 19-field Inter typography, native `KDecoration3`, and QML/A11y invariants.
- [**Changelog**](CHANGELOG.md) — Release notes across `v0.1.0` through `v1.4.0` (including `v1.2.0` Architectural Glass and `v1.3.0` Continuity/HUD).
- [**Project Constitution**](GEMINI.md) — Engineering invariants, security guardrails, and offline audit gates (`tests/audit_repo.py`, `tests/check_bash.sh`).
