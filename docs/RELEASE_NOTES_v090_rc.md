# Kushagra OS `v0.9.0` (`v1.0-RC`) Release Notes

**Base Image:** Fedora Atomic Kinoite 45 (`quay.io/fedora-ostree-desktops/kinoite:45`; variants: `kushagra-os`, `kushagra-os-dx`, `kushagra-os-nvidia`, `kushagra-os-dx-nvidia`)

## Summary of Capabilities

1. **Desktop UX (`kushagra-ui-mode` + `kushagra-control-center`):**
   - Two clean layouts (`mac-glass` default + `windows-11`), zero left-side panel by default, no broken Wayland Global Menu (`org.kde.plasma.appmenu` omitted).
   - Adaptive dock powered by `plasma-panel-colorizer` `v8.2.0` + `dodgewindows`, smoothly transitioning between floating capsule (`Kushagra-FloatingDock`) and full-width docked bar (`Kushagra-DockedBar`) on maximize.
   - Mica window opacity rules (`95%` active / `96%` inactive via `kwinrulesrc [kushagra-mica-apps]`) combined with frosted chrome (`kwin-effects-glass`: `BlurStrength=6`, `NoiseStrength=2`, `Contrast=1.15`, `BlurDecorations=true`).
   - Built-in Breeze-based accessibility controls (`Tinted`/`Clear`, `Reduce Transparency`, `Increase Contrast 1px`, `Light`/`Dark Mica`) plus 4 SVG wallpapers (`Aurora`, `Sunrise`, `Forest`, `Silver`) and `Inter` + `Noto Sans Devanagari` typography.
   - Pinned `kushagra-control-center` Qt6/Kirigami app unifying UI Style, Glass/Accessibility, K-AI Tuning/Bench, Flathub/Bazaar, Phone/OTP, India DPI/Tally, Containers, and `bootc`/Health controls.

2. **Option 5 Local AI Performance Tuning (AMD Radeon RX 570 4GB + 8–16 GB RAM):**
   - Persistent `bootc` kargs (`transparent_hugepage=madvise`, `amdgpu.lockup_timeout=600000`) in `20-kushagra-ai-tuning.toml`.
   - Dedicated `k-ai.slice` + socket-activated `k-ai-engine.service` (`0 MB` idle overhead) + dynamic Polkit `/usr/libexec/k-ai-gpu-profile` (`compute` during inference, `auto` on unload).
   - Hardware-aware `llama-server` tuning (`--device Vulkan0 -ngl 99 --split-mode none -fa on -ctk q8_0 -ctv q8_0 -c 4096 --ubatch-size 64 --cache-reuse 256` with RAM-gated `--load-mode none`/`mlock` and `GGML_VK_ALLOW_GRAPHICS_QUEUE=1` retry).
   - Shipped `/usr/bin/llama-bench` and `/usr/bin/kushagra-ai-bench` with DRM VRAM telemetry (`mem_info_vram_used`).

3. **Real-PC Distrobox & Dual-Boot Fixes:**
   - Normalized Podman 6.2 `:ro:rslave` -> `:ro,rslave` on Fedora 45 `composefs` hosts via `/usr/libexec/kushagra-podman-compat`, `/usr/libexec/kushagra-podman-compat-bin/podman`, and `/etc/distrobox/distrobox.conf`.
   - Added automatic `efibootmgr --create` UEFI NVRAM fallback inside `sealed_deploy.py` (`_install_systemd_boot()`).

## Verification Boundary (`[UNVERIFIED - NEEDS VM TEST]` Items)
Local static, schema, AST, and sandboxed unit checks (`check_bash.sh`, `audit_repo.py`, `e2e_v090_rc.py --unit-only`) run offline on Windows/WSL Ubuntu-24.04. The following runtime targets require the Fedora 45 OCI/ISO CI build and a live KVM or target PC test:
- Building `plasma-panel-colorizer` `v8.2.0` (`10-build-panel-colorizer.sh`) and `llama-bench` (`05-build-llama-vulkan.sh`) inside Fedora 45 container build.
- Live KDE Plasma 6.8.3 Wayland `evaluateScript`, `kwin-effects-glass` blur, and `kushagra-control-center` Kirigami window rendering.
- `20-kushagra-ai-tuning.toml` active `/proc/cmdline`, RX 570 Vulkan0 vs CPU live `kushagra-ai-bench` throughput, `distrobox create` on live `composefs` + Podman 6.2, dual-boot `efibootmgr` registration, and `bootc` upgrade/rollback on the built `v0.9.0` image/ISO.
