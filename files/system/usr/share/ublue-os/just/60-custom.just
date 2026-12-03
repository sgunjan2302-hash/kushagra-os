# Kushagra OS - Custom ujust Command Recipes
# Universal Blue entry imports this file automatically as 60-custom.just

# Switch desktop layout between Familiar (Windows bottom panel) and Studio (macOS top bar + dock)
switch-layout LAYOUT="":
    @/usr/bin/kushagra-layout-switch {{LAYOUT}}

# 4 GB Low-RAM survival mode toggle (disables Baloo indexing, KWin blur, and optimizes animation duration)
low-ram-mode ACTION="status":
    #!/usr/bin/env bash
    set -euo pipefail
    case "{{ACTION}}" in
        enable|on)
            echo "Enabling Low-RAM Mode optimizations..."
            kwriteconfig6 --file baloofilerc --group "Basic Settings" --key "Indexing-Enabled" false
            kwriteconfig6 --file kwinrc --group "Plugins" --key "blurEnabled" false
            kwriteconfig6 --file kwinrc --group "KWin" --key "AnimationDurationFactor" 0.5
            if [ -x /usr/bin/kushagra-glass-toggle ]; then
                /usr/bin/kushagra-glass-toggle off >/dev/null 2>&1 || true
            fi
            echo "Low-RAM Mode enabled: Baloo indexing disabled, KWin blur disabled, animations accelerated."
            echo "Please log out and log back in for Plasma settings to take full effect."
            ;;
        disable|off)
            echo "Restoring standard Plasma visual defaults..."
            kwriteconfig6 --file baloofilerc --group "Basic Settings" --key "Indexing-Enabled" true
            kwriteconfig6 --file kwinrc --group "Plugins" --key "blurEnabled" true
            kwriteconfig6 --file kwinrc --group "KWin" --key "AnimationDurationFactor" 1.0
            if [ -x /usr/bin/kushagra-glass-toggle ]; then
                /usr/bin/kushagra-glass-toggle auto >/dev/null 2>&1 || true
            fi
            echo "Standard visual defaults restored."
            ;;
        status|*)
            echo "=== Low-RAM Mode Status ==="
            echo -n "Baloo Indexing: "
            kreadconfig6 --file baloofilerc --group "Basic Settings" --key "Indexing-Enabled" || echo "Default"
            echo -n "KWin Blur: "
            kreadconfig6 --file kwinrc --group "Plugins" --key "blurEnabled" || echo "Default"
            echo -n "Animation Factor: "
            kreadconfig6 --file kwinrc --group "KWin" --key "AnimationDurationFactor" || echo "1.0"
            echo ""
            echo "Usage: ujust low-ram-mode [enable|disable|status]"
            ;;
    esac

# Initialize Waydroid container network routing, multi-window mode, and CPU-matched ARM translation
setup-waydroid ACTION="setup":
    #!/usr/bin/env bash
    set -euo pipefail
    echo "=== Kushagra OS Smart Waydroid Setup ==="

    if grep -qw "rd.live.image" /proc/cmdline; then
        echo "[BLOCKED] Waydroid cannot run inside a LiveCD USB session."
        echo "Install Kushagra OS to disk first, then run 'ujust setup-waydroid'."
        exit 1
    fi

    # Detect x86_64 CPU vendor to select optimal ARM binary translation library
    CPU_VENDOR="$(grep -m1 '^vendor_id' /proc/cpuinfo | awk -F: '{print $2}' | xargs || true)"
    case "${CPU_VENDOR}" in
        GenuineIntel)
            ARM_LAYER="libhoudini"
            CPU_LABEL="Intel (${CPU_VENDOR})"
            ;;
        AuthenticAMD)
            ARM_LAYER="libndk"
            CPU_LABEL="AMD (${CPU_VENDOR})"
            ;;
        *)
            ARM_LAYER="libndk"
            CPU_LABEL="Unknown (${CPU_VENDOR:-generic}) — defaulting to libndk"
            ;;
    esac
    echo "Detected CPU Vendor: ${CPU_LABEL} -> Recommended ARM layer: ${ARM_LAYER}"

    if [ "{{ACTION}}" = "multi-window" ]; then
        echo "Enabling Waydroid multi-window desktop integration..."
        sudo waydroid prop set persist.waydroid.multi_windows true || {
            echo "Start your Waydroid session first ('waydroid session start &'), then re-run 'ujust setup-waydroid multi-window'."
            exit 1
        }
        sudo systemctl restart waydroid-container.service || true
        echo "Multi-window mode enabled (apps open as native Plasma windows)."
        exit 0
    fi

    echo "Configuring firewalld trusted zone for Waydroid..."
    sudo firewall-cmd --zone=trusted --add-interface=waydroid0 --permanent 2>/dev/null || true
    sudo firewall-cmd --zone=trusted --add-port=67/udp --permanent 2>/dev/null || true
    sudo firewall-cmd --zone=trusted --add-port=53/udp --permanent 2>/dev/null || true
    sudo firewall-cmd --zone=trusted --add-forward --permanent 2>/dev/null || true
    sudo firewall-cmd --reload

    echo "Initializing Waydroid system container..."
    sudo waydroid init || echo "Waydroid already initialized or requires network access."
    sudo systemctl enable --now waydroid-container.service 2>/dev/null || sudo systemctl restart waydroid-container.service || true

    # Check for NVIDIA graphics after waydroid init so waydroid.cfg exists to patch
    if ! command -v lspci >/dev/null 2>&1; then
        echo "Note: 'lspci' not found; skipping automatic NVIDIA Waydroid GPU check."
    elif lspci -nn | grep -Ei "vga|3d|display" | grep -iq "nvidia"; then
        echo "NVIDIA GPU detected: Configuring SwiftShader software rendering fallback for Waydroid..."
        if [ -f "/var/lib/waydroid/waydroid.cfg" ]; then
            if grep -Eq '^ro\.hardware\.gralloc[[:space:]]*=' /var/lib/waydroid/waydroid.cfg; then
                sudo sed -i -E 's/^ro\.hardware\.gralloc[[:space:]]*=.*/ro.hardware.gralloc=default/' /var/lib/waydroid/waydroid.cfg
            else
                if ! grep -Eq '^\[properties\][[:space:]]*$' /var/lib/waydroid/waydroid.cfg; then
                    printf '\n[properties]\n' | sudo tee -a /var/lib/waydroid/waydroid.cfg >/dev/null
                fi
                sudo sed -i -E '/^\[properties\][[:space:]]*$/a ro.hardware.gralloc=default' /var/lib/waydroid/waydroid.cfg
            fi
            if grep -Eq '^ro\.hardware\.egl[[:space:]]*=' /var/lib/waydroid/waydroid.cfg; then
                sudo sed -i -E 's/^ro\.hardware\.egl[[:space:]]*=.*/ro.hardware.egl=swiftshader/' /var/lib/waydroid/waydroid.cfg
            else
                if ! grep -Eq '^\[properties\][[:space:]]*$' /var/lib/waydroid/waydroid.cfg; then
                    printf '\n[properties]\n' | sudo tee -a /var/lib/waydroid/waydroid.cfg >/dev/null
                fi
                sudo sed -i -E '/^\[properties\][[:space:]]*$/a ro.hardware.egl=swiftshader' /var/lib/waydroid/waydroid.cfg
            fi
            sudo waydroid upgrade --offline 2>/dev/null || true
            sudo systemctl restart waydroid-container.service || true
        else
            echo "Warning: /var/lib/waydroid/waydroid.cfg does not exist yet; initialize Waydroid with network access and re-run 'ujust setup-waydroid'."
        fi
    fi

    # Apply multi-window property when container session property daemon responds
    if waydroid prop set persist.waydroid.multi_windows true 2>/dev/null || sudo waydroid prop set persist.waydroid.multi_windows true 2>/dev/null; then
        echo "Enabled persist.waydroid.multi_windows = true for native desktop app windows."
    else
        echo "Note: After launching Waydroid once, run 'ujust setup-waydroid multi-window' to enable floating app windows."
    fi

    echo ""
    echo "=== CPU-Matched ARM Translation Helper (${ARM_LAYER}) ==="
    if command -v git >/dev/null 2>&1; then
        read -r -p "Download & run casualsnek/waydroid_script to install ${ARM_LAYER}? [y/N]: " REPLY_ARM
        if [[ "${REPLY_ARM:-N}" =~ ^[Yy]$ ]]; then
            WS_DIR="${HOME}/.cache/kushagra-waydroid/waydroid_script"
            rm -rf "${WS_DIR}"
            mkdir -p "$(dirname "${WS_DIR}")"
            git clone --depth 1 https://github.com/casualsnek/waydroid_script "${WS_DIR}"
            python3 -m venv "${WS_DIR}/.venv"
            "${WS_DIR}/.venv/bin/pip" install -q -r "${WS_DIR}/requirements.txt"
            sudo "${WS_DIR}/.venv/bin/python" "${WS_DIR}/main.py" install "${ARM_LAYER}"
            sudo systemctl restart waydroid-container.service || true
            echo "Installed ${ARM_LAYER} ARM translation cleanly."
        else
            echo "Skipped ARM translation download. To install ${ARM_LAYER} manually later:"
            echo "  git clone --depth 1 https://github.com/casualsnek/waydroid_script ~/.cache/kushagra-waydroid/waydroid_script"
            echo "  sudo python3 ~/.cache/kushagra-waydroid/waydroid_script/main.py install ${ARM_LAYER}"
        fi
    fi

    echo "--------------------------------------------------------------------------------"
    echo "CRITICAL COMPATIBILITY NOTICE:"
    echo "1. Waydroid does NOT run in LiveCD mode; disk installation is mandatory."
    echo "2. Indian UPI and Banking apps (GPay, PhonePe, Paytm, DigiLocker) require"
    echo "   hardware Google Play Integrity (MEETS_STRONG_INTEGRITY) which Waydroid"
    echo "   cannot pass. Do NOT rely on Waydroid for financial transactions."
    echo "--------------------------------------------------------------------------------"

# Display hardware-tiered setup guide for Indic Speech & AI models
setup-indic-ai:
    #!/usr/bin/env bash
    echo "=== Kushagra OS Indic AI & Language Stack ==="
    echo ""
    echo "Hardware Tiering Recommendations:"
    echo "  [Tier 1: 4 GB RAM Budget Laptops]"
    echo "    - Speech Recognition: AI4Bharat IndicConformer (120M quantized Hindi model, ~130 MB)"
    echo "    - Transliteration: IndicXlit (~11M parameters)"
    echo "    - Translation / Chat: Use BHASHINI / ULCA public APIs (0 local RAM footprint)"
    echo ""
    echo "  [Tier 2: 8 GB+ RAM Systems]"
    echo "    - Offline Local LLM: Dhīr 5B MoE (Q4_K_M GGUF, ~3.4 GB) via llama.cpp"
    echo "    - Translation: IndicTrans2 (22 Indian languages)"
    echo ""
    echo "WARNING ON SARVAM-1:"
    echo "  Sarvam-1 (1.5 GB) is a base text-completion model, NOT an instruction-tuned"
    echo "  conversational chatbot. Kushagra OS does not ship it as a desktop assistant."

# Diagnose connected Indian DSC (Digital Signature) tokens and smart cards
check-dsc-token:
    #!/usr/bin/env bash
    echo "=== Kushagra OS Digital Signature Token Diagnostics ==="
    echo "Checking PC/SC smart card daemon status..."
    systemctl is-active pcscd.socket && echo "pcscd.socket: ACTIVE" || echo "pcscd.socket: INACTIVE"
    echo ""
    echo "Scanning connected USB tokens..."
    if command -v opensc-tool >/dev/null 2>&1; then
        opensc-tool -l || true
    fi
    if command -v pkcs11-tool >/dev/null 2>&1; then
        echo "Querying PKCS#11 slots (/usr/lib64/opensc-pkcs11.so)..."
        pkcs11-tool --module /usr/lib64/opensc-pkcs11.so -L || true
    fi
    echo ""
    echo "Hardware Compatibility Matrix:"
    echo "  - Feitian ePass2003: Fully supported via OpenSC / CCID."
    echo "  - Watchdata ProxKey: Incompatible with default OpenSC (requires vendor pcscd_wd daemon)."
    echo "  - Mantra MFS110 / Morpho 1300 E3: L1 Aadhaar RD services do not provide verified Fedora Atomic drivers."

# Run Kushagra OS system health verification suite
health-check:
    @/usr/bin/kushagra-health-check

# Launch Graphical Installer for Kushagra OS
install-to-disk:
    #!/usr/bin/env bash
    if command -v kushagra-installer >/dev/null 2>&1; then
        echo "Launching Kushagra OS OEM Installer (K-Installer)..."
        kushagra-installer &
    elif command -v liveinst >/dev/null 2>&1; then
        echo "Launching Anaconda Live graphical installer..."
        sudo liveinst
    elif command -v calamares >/dev/null 2>&1; then
        echo "Launching Calamares graphical installer..."
        sudo calamares
    elif command -v partitionmanager >/dev/null 2>&1; then
        echo "Launching KDE Partition Manager..."
        partitionmanager &
    else
        echo "Error: No graphical installer binary found in PATH."
        exit 1
    fi

# Install Windows Gaming Stack (Steam, Heroic, MangoHud, Gamescope)
install-gaming:
    #!/usr/bin/env bash
    set -euo pipefail
    echo "=== Installing Kushagra OS Windows Gaming Stack ==="
    if flatpak remotes --system --columns=name,subset 2>/dev/null | grep -E '^flathub[[:space:]]+verified([[:space:]]|$)' >/dev/null; then
        echo "Notice: System remote 'flathub' currently has subset=verified; unfiltering 'flathub' so community-packaged com.valvesoftware.Steam can install (leaving 'flathub-verified' untouched)..."
        echo "Tip: Run 'ujust flathub-unfilter' to keep unfiltered Flathub across reboots."
        sudo flatpak remote-modify --system --subset= flathub || true
    fi
    echo "Staging Steam, Heroic Games Launcher, MangoHud & Gamescope via Flathub..."
    flatpak install --system -y flathub \
        com.valvesoftware.Steam \
        com.heroicgames.launcher \
        org.freedesktop.Platform.VulkanLayer.MangoHud \
        com.valvesoftware.Steam.Utility.gamescope
    echo "Gaming stack staged successfully."
    echo "Proton-GE and Wine translation layers are ready via Steam and Bottles."

# Provision isolated Ubuntu LTS container environment via Distrobox
box-ubuntu:
    #!/usr/bin/env bash
    set -euo pipefail
    BOX_NAME="kushagra-ubuntu"
    if ! distrobox list | grep -q "${BOX_NAME}"; then
        echo "Creating new ${BOX_NAME} container (Ubuntu 24.04 LTS)..."
        distrobox create --name "${BOX_NAME}" --image quay.io/toolbx-images/ubuntu-toolbox:24.04 --yes
    fi
    echo "Entering ${BOX_NAME}..."
    distrobox enter "${BOX_NAME}"

# Provision isolated Arch Linux container environment via Distrobox (AUR access)
box-arch:
    #!/usr/bin/env bash
    set -euo pipefail
    BOX_NAME="kushagra-arch"
    if ! distrobox list | grep -q "${BOX_NAME}"; then
        echo "Creating new ${BOX_NAME} container (Arch Linux)..."
        distrobox create --name "${BOX_NAME}" --image quay.io/toolbx-images/archlinux-toolbox:latest --yes
    fi
    echo "Entering ${BOX_NAME}..."
    distrobox enter "${BOX_NAME}"

# Storage hygiene optimizer tailored for the ~68.8 GB installation footprint
clean-disk:
    #!/usr/bin/env bash
    set -euo pipefail
    echo "=== Kushagra OS Storage Hygiene Optimizer (~68.8 GB Footprint) ==="
    echo "1. Pruning unused Flatpak runtimes and residual cache..."
    flatpak uninstall --unused -y || true
    rm -rf ~/.var/app/*/cache/* 2>/dev/null || true
    echo "2. Pruning dangling Podman and container layers..."
    podman system prune -f 2>/dev/null || true
    echo "3. Vacuuming systemd journal logs beyond 7 days..."
    sudo journalctl --vacuum-time=7d || true
    echo "4. Checking current Btrfs filesystem free space..."
    df -h / /var /home 2>/dev/null || df -h /
    echo "Disk hygiene routine complete."

# Check game anti-cheat compatibility matrix & Proton boundaries
check-anti-cheat:
    #!/usr/bin/env bash
    echo "=== Windows Gaming Anti-Cheat Compatibility Matrix ==="
    echo "Supported Anti-Cheat Categories on Kushagra OS (Linux / Proton):"
    echo "  [COMPATIBLE] Server-Side Anti-Cheat & Linux-Enabled EAC/BattlEye:"
    echo "    - Counter-Strike 2 (VAC)"
    echo "    - Apex Legends (Easy Anti-Cheat - Proton enabled)"
    echo "    - Elden Ring (Easy Anti-Cheat - Proton enabled)"
    echo "    - Baldur's Gate 3 / Cyberpunk 2077 / GTA V (No kernel ring-0 requirement)"
    echo ""
    echo "  [INCOMPATIBLE BY DESIGN] Proprietary Ring-0 Kernel Anti-Cheat:"
    echo "    - Valorant (Riot Vanguard - requires Windows kernel driver)"
    echo "    - League of Legends (Vanguard)"
    echo "    - Fortnite (Epic Easy Anti-Cheat - Linux flag disabled by Epic)"
    echo "    - Call of Duty: Warzone (Ricochet)"
    echo ""
    echo "Honesty Policy: Kushagra OS will never claim compatibility with proprietary"
    echo "Windows kernel rootkit anti-cheat engines. For unsupported titles, dual-booting"
    echo "into your coexisting Windows partition is the officially recommended path."

# Toggle Quad9 malware-blocking DNS / Indian captive-portal compatibility (on|off|status)
kavach-dns ACTION="status":
    @/usr/libexec/kushagra-kavach-dns "{{ACTION}}"

# On-demand ClamAV malware scan without always-on clamd daemon
scan-path PATH=".":
    @/usr/bin/kushagra-kavach-scan "{{PATH}}"

# Configure opt-in HID-safe USBGuard protection with 15s lockout rollback (enable|disable|allow-connected|status)
setup-usbguard ACTION="status":
    @/usr/libexec/kushagra-usbguard-setup "{{ACTION}}"

# Configure school/office local LAN update mirror (set <host:port> [--insecure] | reset | status)
setup-lan-mirror *ARGS:
    @/usr/libexec/kushagra-lan-mirror {{ARGS}}

# Toggle safe Liquid Glass blur effect on Plasma 6.8.3 (on|off|auto|force-on|status)
toggle-glass ACTION="status":
    @/usr/bin/kushagra-glass-toggle "{{ACTION}}"

# Show K-AI hardware tier profile, lazy inference status, and Cloud keyring readiness
k-ai-status:
    @/usr/bin/k-ai-detect
    @echo ""
    @/usr/bin/k-ai-engine status || true

# Run DaVinci Resolve GPU/VRAM/codec preflight or install into davincibox (--check | --dry-run | -i <installer>)
install-resolve *ARGS:
    @/usr/libexec/kushagra-resolve-setup {{ARGS}}

# Check prerequisites or configure opt-in KVM/FreeRDP3 WinApps bridge (check | status | install --yes)
setup-winapps *ARGS:
    @/usr/libexec/kushagra-winapps-setup {{ARGS}}

# One-time reboot into dual-boot Windows Boot Manager without modifying BootOrder (--check | --dry-run)
reboot-windows *ARGS:
    @/usr/bin/kushagra-reboot-windows {{ARGS}}

# Opt-in developer mode: switch to Kushagra-DX (`-dx`) image or configure DX containers
devmode:
    #!/usr/bin/env bash
    set -euo pipefail
    echo "Kushagra OS Developer Mode (-dx):"
    echo "  Current OS image:"
    bootc status 2>/dev/null || true
    echo ""
    if command -v code >/dev/null 2>&1; then
        echo "[PASS] Kushagra-DX native VS Code RPM ('code') is already installed."
        echo "Run 'ujust dx-group' to opt into docker/libvirt developer groups and docker.socket."
    else
        echo "To rebase onto Kushagra-DX (native VS Code RPM, Podman/Distrobox/Docker opt-in, Homebrew):"
        echo "  sudo bootc switch ghcr.io/sgunjan2302-hash/kushagra-os-dx:45"
        echo "For NVIDIA + DX:"
        echo "  sudo bootc switch ghcr.io/sgunjan2302-hash/kushagra-os-dx-nvidia:45"
    fi

# Opt-in developer hardware/container groups (docker, libvirt, incus-admin) & docker.socket
dx-group:
    #!/usr/bin/env bash
    set -euo pipefail
    TARGET_USER="${SUDO_USER:-${USER}}"
    echo "Configuring DX container & virtualization group membership for user '${TARGET_USER}'..."
    for grp in docker libvirt incus-admin; do
        if getent group "$grp" >/dev/null 2>&1; then
            sudo usermod -aG "$grp" "$TARGET_USER"
            echo "[PASS] Added '${TARGET_USER}' to group '${grp}'."
        fi
    done
    if systemctl list-unit-files docker.socket >/dev/null 2>&1; then
        sudo systemctl enable --now docker.socket
        echo "[PASS] Enabled opt-in docker.socket."
    fi
    if systemctl --user list-unit-files podman.socket >/dev/null 2>&1; then
        systemctl --user enable --now podman.socket || true
    fi
    echo "Log out and back in for new group memberships to take effect."

# Re-expose unfiltered Flathub system repository (reversing verified-subset focus cleanly)
flathub-unfilter:
    #!/usr/bin/env bash
    set -euo pipefail
    echo "Removing verified-only subset filter on Flathub system remotes..."
    sudo flatpak remote-add --if-not-exists --system flathub https://dl.flathub.org/repo/flathub.flatpakrepo
    sudo flatpak remote-modify --system --enable --subset= flathub || true
    if flatpak remotes --system --columns=name 2>/dev/null | grep -qx "flathub-verified"; then
        sudo flatpak remote-modify --system --subset= flathub-verified || true
    fi
    sudo mkdir -p /var/lib
    sudo touch /var/lib/kushagra-flathub-unfiltered
    echo "[PASS] Unfiltered Flathub system remote is now active in Flatpak and Bazaar."

# Enroll Universal Blue akmods MOK certificate into UEFI Secure Boot (BitLocker/LUKS PCR 7 warning)
enroll-secure-boot-key *ARGS:
    @/usr/bin/kushagra-mok-enroll {{ARGS}}

# Inspect Secure Boot, TPM 2.0, kernel lockdown, IOMMU, kexec & SELinux+BPF posture for Linux EAC v2
eac-status *ARGS:
    @/usr/bin/kushagra-eac-status {{ARGS}}

# Enable, disable, or inspect Linux Anti-Cheat (EAC v2) kernel hardening posture (status|enable|disable)
eac-mode *ARGS:
    @/usr/bin/kushagra-eac-mode {{ARGS}}

# Manage license-clean offline Hindi/Hinglish Voice models (list|status|pull|verify|rm)
voice-models *ARGS:
    @/usr/bin/kushagra-voice-models {{ARGS}}

# Re-index opt-in local documents (~/Documents, ~/Notes) for K-AI semantic RAG search
rag-reindex *ARGS:
    @/usr/libexec/k-ai-ragd --reindex {{ARGS}}

# Inspect local K-AI RAG index status, chunk counts, and vector readiness
rag-status *ARGS:
    @/usr/libexec/k-ai-ragd --status --json {{ARGS}}

# Toggle or inspect zero-dependency udev BadUSB lock (lock|unlock|status) preserving active HID
usb-lock *ARGS:
    @/usr/bin/kushagra-usb-lock {{ARGS}}

# Android phone screen/app continuity via scrcpy + KDE Connect + rust_binder guard
setup-phone-mirror *ARGS:
    @/usr/bin/kushagra-phone-mirror {{ARGS}}

# Configure Zero-Friction India DPI PKCS#11 USB DSC tokens, Flatpak bridge (#6740/1745920) & sidecar
setup-india-dpi *ARGS:
    @/usr/bin/kushagra-india-dpi {{ARGS}}

# Configure TallyPrime 7.2 Wine/Bottles profile (8 GB Standard) with honest WinApps CA guidance
setup-tally-bottles *ARGS:
    @/usr/bin/kushagra-tally-setup {{ARGS}}

# Audit S0ix sleep, enforce KDE Bug 450551 battery charge-limit persistence & power tuning
tune-laptop-battery *ARGS:
    @/usr/bin/kushagra-battery-tune {{ARGS}}

# Configure KDE Plasma 6 Wayland AT-SPI2 accessibility, Orca, speech-dispatcher & magnifier
setup-accessibility *ARGS:
    @/usr/bin/kushagra-accessibility {{ARGS}}

# Configure opt-in FIDO2/Passkeys desktop portal preview (with honest TPM platform status)
enable-passkeys-preview *ARGS:
    @/usr/bin/kushagra-passkeys-preview {{ARGS}}

# Enroll update-resilient TPM 2.0 LUKS2 unlock via systemd-pcrlock (never raw static PCR 7+11)
setup-tpm-unlock *ARGS:
    @/usr/bin/kushagra-tpm-unlock {{ARGS}}

# Generate offline LUKS2 Recovery Key and printable QR code (never persisted to /etc or /tmp)
recovery-qr *ARGS:
    @/usr/bin/kushagra-recovery-qr {{ARGS}}

# Benchmark offline Hindi/Hinglish voice latency & 8 GB RSS ceiling and audit CC-BY-NC exclusion
voice-bench *ARGS:
    @/usr/bin/kushagra-voice-bench {{ARGS}}

# Switch UI layout (mac-glass | windows-11), wallpapers, Mica Light/Dark, Glass tint, or accessibility toggles
ui-mode *ARGS:
    @/usr/bin/kushagra-ui-mode {{ARGS}}

# Launch Kushagra Control Center (Qt6 / Kirigami 8-pillar GUI)
control-center *ARGS:
    @/usr/bin/kushagra-control-center {{ARGS}}

# Benchmark Option 5 Vulkan0 LLM inference speed & RX 570 VRAM telemetry (use --synthetic offline)
ai-bench *ARGS:
    @/usr/bin/kushagra-ai-bench {{ARGS}}

# Verify Distrobox + Podman 6.2 composefs (:ro:rslave -> :ro,rslave) compatibility shim
containers-compat-check *ARGS:
    @/usr/libexec/kushagra-podman-compat --self-test {{ARGS}}

# Safe OS upgrade helper (handles Sealed Verified Boot XBOOTLDR + UKI rebuild or standard bootc)
sealed-upgrade *ARGS:
    @sudo /usr/bin/kushagra-sealed-upgrade {{ARGS}}
