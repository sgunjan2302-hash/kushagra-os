# Kushagra OS Changelog

All notable releases and engineering milestones of Kushagra OS (Fedora Atomic Kinoite + BlueBuild).

---

## `v0.9.0` (`v1.0-RC`) — World-Class Desktop UX, Option 5 Local AI Tuning & Distrobox Podman 6.2 Compat

### Pillar 1: Desktop UX (`kushagra-ui-mode` + `kushagra-control-center`)
- **Two Clean Plasma 6 Layouts (No Broken Wayland AppMenu):**
  - Replaced legacy defaults with **`mac-glass` (Default)** (`38px` top system HUD + `56px` centered floating dock with `dodgewindows` + Panel Colorizer autoloading) and **`windows-11`** (centered `48px` bottom taskbar); removed left vertical bar by default and intentionally omitted `org.kde.plasma.appmenu`.
  - Built `luisbocanegra/plasma-panel-colorizer` `v8.2.0` (`files/scripts/10-build-panel-colorizer.sh`) with CMake/KF6 (`layer-shell-qt-devel`, `kf6-kcoreaddons-devel`, `kf6-kconfig-devel`, `libplasma-devel`) + offline fallback `/etc/kushagra-panel-colorizer-backend`, and staged `Kushagra-FloatingDock` + `Kushagra-DockedBar` presets under `/etc/skel/.config/panel-colorizer/presets/`.
- **Mica Windows, Tinted Glass Chrome, Wallpapers & Accessibility:**
  - Added 4 SVG wallpaper packages (`KushagraAurora` default, `KushagraSunrise`, `KushagraForest`, `KushagraSilver`) under `/usr/share/wallpapers/`.
  - Added 4 color schemes (`KushagraMicaDark`, `KushagraMicaLight`, `KushagraMicaDarkHC`, `KushagraMicaLightHC`) preserving Breeze base (`LookAndFeelPackage` / `widgetStyle=Breeze`; zero `Union` to prevent Plasma 6.8.3 System Settings crashes).
  - Updated `etc/xdg/kwinrulesrc` with `[kushagra-mica-apps]` (`opacityactive=95`, `opacityinactive=96`) while keeping `opacityactive=100` for GTK4/Chromium/Flatpak rules.
  - Enhanced `kushagra-glass-toggle` and `kushagra-ui-mode` with `BlurStrength=6`, `NoiseStrength=2`, `Contrast=1.15`, `BlurDecorations=true` defaults, `--tint tinted|clear`, `--reduce-transparency on|off`, `--high-contrast on|off`, `--mica light|dark`, and `--wallpaper` switches.
  - Added `rsms-inter-fonts`, `files/system/etc/fonts/conf.d/65-kushagra-typography.conf` (`Inter` + `Noto Sans Devanagari`), enforced `SingleClick=false`, `Edit Tiles=Meta+T`, and `Files` naming.
  - Installed `/usr/share/icons/hicolor/scalable/apps/kushagra-logo.svg` alongside `/usr/share/pixmaps/kushagra-logo.png`.
- **`kushagra-control-center` (Qt6 / Kirigami 8-Pillar GUI):**
  - Added `kf6-kirigami` and `kf6-qqc2-desktop-style` to `recipes/packages.yml`.
  - Shipped `/usr/bin/kushagra-control-center`, `control-center/main.py`, `Main.qml` (using `Kirigami.Units`, `Inter` / `Noto Sans Devanagari`, `tnum` tabular numerals, zero `Union`), and `kushagra-control-center.desktop`, pinned on both docks.

### Pillar 2: Option 5 — OS-Level Local AI Performance Tuning (RX 570 4GB + 8–16 GB RAM)
- Added persistent bootc kernel arguments (`files/system/usr/lib/bootc/kargs.d/20-kushagra-ai-tuning.toml`): `transparent_hugepage=madvise` and `amdgpu.lockup_timeout=600000`.
- Added dedicated user slice `files/system/usr/lib/systemd/user/k-ai.slice` (`CPUWeight=500`, `IOWeight=500`, `MemoryHigh=85%`, `ManagedOOMMemoryPressure=auto`) bound to socket-activated `k-ai-engine.service` (`LimitMEMLOCK=infinity`, `0 MB` idle RSS).
- Added dynamic Polkit-permitted helper `/usr/libexec/k-ai-gpu-profile` + `etc/polkit-1/rules.d/49-kushagra-kai-gpu.rules` (`COMPUTE` index parsed dynamically from `pp_power_profile_mode`, reset to `auto` on stop).
- Updated `files/scripts/05-build-llama-vulkan.sh` (`-DLLAMA_BUILD_TOOLS=ON`) to compile and ship `/usr/bin/llama-bench` alongside `/usr/bin/llama-server`.
- Updated `k-ai-engine` with dynamic `--load-mode` (`none` under 16 GiB RAM, `mlock` at `>= 15.5 GiB`) / legacy `--no-mmap`/`--mlock` fallback, `--device Vulkan0 -ngl 99 --split-mode none -fa on -ctk q8_0 -ctv q8_0 -c 4096 --ubatch-size 64 --cache-reuse 256`, `GGML_VK_ALLOW_GRAPHICS_QUEUE=1` retry on Vulkan startup failure, and added `/usr/bin/kushagra-ai-bench`.

### Pillar 3: Real-PC `distrobox` Podman 6.2 `:ro:rslave` Fix & Dual-Boot UEFI NVRAM Fallback
- Added `/usr/libexec/kushagra-podman-compat`, `/usr/libexec/kushagra-podman-compat-bin/podman`, `/etc/distrobox/distrobox.conf` (`container_manager="podman"`), and `files/scripts/11-fix-distrobox-podman6.sh` rewriting `:ro:rslave` / `:rw:rslave` -> `:ro,rslave` / `:rw,rslave`.
- Updated `_install_systemd_boot()` in `sealed_deploy.py` with `_resolve_esp_disk_and_part()` and automatic `efibootmgr --create` UEFI BootOrder registration fallback on dual-boot PCs.

### Pillar 4: Verification & Release Candidate Gates
- Expanded `kushagra-health-check` (#30–#35) and `60-custom.just` (`ui-mode`, `control-center`, `ai-bench`, `containers-compat-check`).
- Expanded `tests/check_bash.sh` and `tests/audit_repo.py` (#31 + directory guard for `kushagra-podman-compat-bin`), and added `tests/e2e_v090_rc.py`.

---

## Previous Releases
- **`v0.8.0`:** Sealed Verified Boot (`composefs` + `ukify` UKI + `systemd-boot` `XBOOTLDR` `/efi`), `systemd-pcrlock` + Recovery QR, `IndicVoices-R` (CC-BY-4.0) offline Hindi TTS + `kushagra-voice-bench`, DPDP privacy scrubber, verified on real PC (`PASS: 32 | WARN: 0 | FAIL: 0`).
- **`v0.7.0`:** India DPI PKCS#11 USB DSC sidecar (`ePass2003` / `ProxKey` / `emSigner`), TallyPrime via Bottles/WinApps, `scrcpy` + KDE Connect in-memory OTP watch, S0ix/HDMI battery tuning.
- **`v0.6.0`:** Fedora 45 Kinoite rebase, GCC 16 native `kwin-effects-glass` & Vulkan `llama-server`/`whisper-cli` builds, offline Hindi voice (`k-ai-voice`), local semantic RAG (`k-ai-ragd`), Podman 6 BoltDB->SQLite migration.
- **`v0.1.0` – `v0.5.0`:** Initial Universal Blue Kinoite base, Fcitx5 Indic IME, OOBE & K-Installer, Liquid Glass prototyping, and signed image/ISO CI pipelines.
