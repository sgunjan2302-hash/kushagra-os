#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 02] Applying Kushagra OS system tuning, security & OOBE isolation..."

# 1. Configure firewalld DefaultZone to kushagra-workstation
FIREWALLD_CONF="/etc/firewalld/firewalld.conf"
if [ -f "${FIREWALLD_CONF}" ]; then
    echo "Updating DefaultZone in ${FIREWALLD_CONF} to kushagra-workstation..."
    sed -i 's/^DefaultZone=.*/DefaultZone=kushagra-workstation/' "${FIREWALLD_CONF}"
    if ! grep -q "^DefaultZone=kushagra-workstation" "${FIREWALLD_CONF}"; then
        echo "DefaultZone=kushagra-workstation not matched by sed, appending directly..."
        echo "DefaultZone=kushagra-workstation" >> "${FIREWALLD_CONF}"
    fi
    echo "Verified firewalld DefaultZone setting:"
    grep "^DefaultZone=" "${FIREWALLD_CONF}"
else
    echo "Notice: ${FIREWALLD_CONF} not present at build-time; creating directory and file..."
    mkdir -p /etc/firewalld
    echo "DefaultZone=kushagra-workstation" > "${FIREWALLD_CONF}"
    chmod 0644 "${FIREWALLD_CONF}"
fi

# 2. Enforce strict permissions on hardware, sysctl, polkit, and systemd overlays
if compgen -G "/etc/modprobe.d/*.conf" > /dev/null; then
    chmod 0644 /etc/modprobe.d/*.conf
fi

if compgen -G "/etc/sysctl.d/*.conf" > /dev/null; then
    chmod 0644 /etc/sysctl.d/*.conf
fi

for cfg in \
    /etc/systemd/zram-generator.conf \
    /etc/environment \
    /usr/share/polkit-1/rules.d/50-kushagra-oobe.rules \
    /usr/share/polkit-1/rules.d/50-kushagra-installer.rules \
    /usr/share/polkit-1/rules.d/50-kushagra-kavach.rules \
    /usr/share/polkit-1/rules.d/50-kushagra-kai.rules \
    /etc/anaconda/profile.d/kushagra-os.conf \
    /etc/modules-load.d/90-kushagra-ntsync.conf \
    /etc/udev/rules.d/90-kushagra-ntsync.rules \
    /etc/xdg/mimeapps.list \
    /etc/xdg/kwinrc \
    /etc/xdg/kwinrulesrc \
    /etc/xdg/breezerc \
    /etc/xdg/kscreenlockerrc \
    /etc/xdg/plasmanotifyrc \
    /etc/environment.d/50-kushagra-wayland.conf \
    /etc/flatpak/overrides/global \
    /etc/xdg/gtk-3.0/settings.ini \
    /etc/xdg/gtk-3.0/gtk.css \
    /etc/xdg/gtk-4.0/settings.ini \
    /etc/xdg/gtk-4.0/gtk.css \
    /usr/lib/plasmalogin/defaults.conf \
    /usr/lib/systemd/system/plasmalogin.service.d/plymouth-handoff.conf \
    /usr/lib/systemd/user/kushagra-circadian.service \
    /usr/lib/systemd/user/kushagra-circadian.timer \
    /etc/plasmalogin.conf.d/20-kushagra-branding.conf \
    /etc/xdg/kdeglobals \
    /etc/xdg/kglobalshortcutsrc \
    /etc/xdg/kded6rc \
    /etc/xdg/plasmarc \
    /etc/xdg/konsolerc \
    /etc/xdg/dolphinrc \
    /etc/xdg/plasma-welcomerc \
    /etc/xdg/autostart/org.kde.plasma-welcome.desktop \
    /etc/systemd/resolved.conf.d/10-dot-opportunistic.conf \
    /etc/systemd/system/system-flatpak-setup.service.d/10-skip-livecd.conf \
    /etc/systemd/system/system-flatpak-setup.service.d/20-kushagra-offline-safe.conf \
    /etc/systemd/system/system-flatpak-setup.timer.d/10-skip-livecd.conf \
    /etc/systemd/system/bootloader-update.service.d/10-kushagra-live-guard.conf \
    /etc/systemd/system/usbguard.service.d/10-kushagra-safe.conf \
    /etc/plymouth/plymouthd.conf \
    /etc/dracut.conf.d/plymouth-kms.conf \
    /usr/lib/bootc/kargs.d/10-kushagra-boot.toml \
    /usr/lib/systemd/user/kushagra-installer.service \
    /usr/lib/systemd/user/kushagra-oobe-ui.service \
    /usr/lib/systemd/user/kushagra-glass-guard.service \
    /usr/lib/systemd/user/k-ai-engine.socket \
    /usr/lib/systemd/user/k-ai-engine.service \
    /usr/lib/systemd/user/k-ai-voice.socket \
    /usr/lib/systemd/user/k-ai-voice.service \
    /usr/lib/systemd/user/k-ai-ragd.socket \
    /usr/lib/systemd/user/k-ai-ragd.service \
    /usr/lib/systemd/system/kushagra-dualboot-detect.service \
    /usr/lib/systemd/system/kushagra-podman6-migrate.service \
    /usr/lib/systemd/system/logrotate.service.d/10-kushagra-bootlog-selinux.conf \
    /usr/lib/tmpfiles.d/kushagra-bootlog.conf \
    /usr/lib/tmpfiles.d/kushagra-kavach.conf \
    /usr/share/plymouth/themes/kushagra/kushagra.plymouth \
    /usr/share/plymouth/themes/kushagra/watermark.png \
    /usr/share/pixmaps/kushagra-logo.png \
    /usr/share/kushagra-os/tokens.json \
    /usr/share/kushagra-os/ui/KushagraMotion.qml \
    /usr/share/kushagra-os/ui/KushagraTokens.qml \
    /usr/share/kushagra-os/ui/tokens.js \
    /usr/share/kushagra-os/ui/qmldir \
    /usr/share/sounds/kushagra/index.theme \
    /usr/share/kushagra-os/kai/actions.json \
    /usr/share/kushagra-os/kai/main.py \
    /usr/share/kushagra-os/kai/Main.qml \
    /usr/share/kushagra-os/kai/modes/socratic-tutor.md \
    /usr/share/kushagra-os/kai/voice_manifest.json \
    /usr/share/kushagra-os/kai/rag_schema.sql \
    /usr/share/kushagra-os/kai/rag_parsers.py \
    /etc/pam.d/plasmalogin \
    /etc/kmscon/kmscon.conf \
    /etc/udev/rules.d/85-kushagra-usb-lock.rules \
    /etc/udev/rules.d/88-kushagra-storage.rules \
    /etc/xdg/baloofilerc \
    /etc/xdg/kdeconnect/kushagra-continuity-defaults.conf \
    /etc/kushagra-battery-limit.conf \
    /usr/lib/systemd/system/kushagra-battery-limit.service \
    /usr/lib/systemd/system/kushagra-esp-guard.service \
    /usr/lib/systemd/user/kushagra-otp-watch.service \
    /usr/lib/systemd/user-preset/86-kushagra-dpi.preset \
    /usr/share/kushagra-os/continuity/README.md \
    /usr/share/kushagra-os/dpi/Containerfile.dpi-sidecar \
    /usr/share/kushagra-os/dpi/README.md \
    /usr/share/kushagra-os/business/tally-bottles-profile.yaml \
    /usr/share/kushagra-os/business/winapps-ca-guide.md \
    /usr/share/kio/servicemenus/kushagra-kavach-scan.desktop \
    /usr/share/kio/servicemenus/kushagra-resolve-convert.desktop \
    /usr/share/applications/kushagra-apkrun.desktop \
    /usr/share/applications/k-ai-drawer.desktop \
    /usr/share/applications/k-ai-followalong.desktop \
    /usr/share/applications/k-ai-ocr.desktop \
    /usr/share/applications/kushagra-reboot-windows.desktop \
    /usr/share/krunner/dbusplugins/k-ai-krunner.desktop \
    /usr/share/dbus-1/services/org.kushagraos.KAI.Runner.service \
    /etc/skel/.config/kwinrc \
    /etc/skel/.config/kglobalshortcutsrc \
    /etc/skel/.config/fcitx5/profile \
    /etc/skel/.config/plasma-localerc \
    /etc/skel/.config/plasma-welcomerc \
    /etc/skel/.config/ksplashrc \
    /etc/greenboot/greenboot.conf \
    /usr/lib/systemd/system/greenboot-set-rollback-trigger.service.d/10-kushagra-shutdown.conf \
    /etc/containers/registries.conf.d/50-kushagra-mirror.conf \
    /usr/share/kushagra-os/bazaar/config.yaml \
    /usr/share/kushagra-os/bazaar/blocklist.yaml \
    /usr/lib/systemd/system/kushagra-flatpak-verified-init.service \
    /usr/lib/systemd/user/kushagra-fwupd-notify.service \
    /usr/lib/systemd/user/kushagra-fwupd-notify.timer \
    /usr/lib/systemd/user-preset/85-kushagra-dx.preset \
    /usr/share/color-schemes/KushagraLight.colors \
    /usr/share/color-schemes/KushagraDeep.colors \
    /usr/share/color-schemes/KushagraLightHC.colors \
    /usr/share/color-schemes/KushagraDeepHC.colors \
    /usr/share/konsole/KushagraLight.colorscheme \
    /usr/share/konsole/KushagraLight.profile \
    /usr/share/konsole/KushagraDeep.colorscheme \
    /usr/share/konsole/KushagraDeep.profile \
    /etc/skel/.config/gtk-3.0/settings.ini \
    /etc/skel/.config/gtk-3.0/gtk.css \
    /etc/skel/.config/gtk-4.0/settings.ini \
    /etc/skel/.config/gtk-4.0/gtk.css \
    /etc/skel/.local/share/kxmlgui6/konsole/konsoleui.rc \
    /etc/skel/.local/share/kxmlgui6/konsole/sessionui.rc \
    /etc/fonts/conf.d/55-kushagra-font-priority.conf \
    /etc/fonts/conf.d/65-kushagra-typography.conf \
    /etc/xdg/kwinrulesrc \
    /etc/skel/.config/panel-colorizer/presets/Kushagra-TopHUD/settings.json \
    /etc/skel/.config/panel-colorizer/presets/Kushagra-FloatingDock/settings.json \
    /etc/skel/.config/panel-colorizer/presets/Kushagra-DockedBar/settings.json \
    /usr/lib/systemd/user/grub-boot-success.service.d/10-sealed-boot-guard.conf \
    /usr/lib/systemd/user/kushagra-ux-pre-shell.service \
    /usr/lib/systemd/user/wireplumber.service.d/10-kushagra-restart.conf \
    /usr/lib/systemd/system-preset/80-kushagra-desktop.preset \
    /usr/share/kconf_update/kushagra-ux-101.upd \
    /etc/xdg/autostart/kushagra-ux-migrate.desktop \
    /usr/share/icons/hicolor/scalable/apps/kushagra-control-center.svg \
    /usr/share/icons/hicolor/scalable/apps/k-ai-assistant.svg \
    /usr/share/icons/hicolor/scalable/apps/k-ai-followalong.svg \
    /usr/share/icons/hicolor/scalable/apps/k-ai-ocr.svg \
    /usr/share/icons/hicolor/scalable/apps/io.github.kolunmi.Bazaar.svg \
    /usr/share/kushagra-os/theme/widgets/tasks.svg \
    /usr/share/kushagra-os/icons/squircle/firefox.svg \
    /usr/share/kushagra-os/icons/squircle/org.kde.dolphin.svg \
    /usr/share/kushagra-os/icons/squircle/utilities-terminal.svg \
    /usr/share/kushagra-os/icons/squircle/systemsettings.svg \
    /usr/lib/bootc/kargs.d/20-kushagra-ai-tuning.toml \
    /usr/lib/systemd/user/k-ai.slice \
    /usr/lib/systemd/user/k-ai-engine.service \
    /usr/share/polkit-1/rules.d/49-kushagra-kai-gpu.rules \
    /etc/distrobox/distrobox.conf \
    /usr/share/applications/kushagra-control-center.desktop \
    /usr/share/applications/kushagra-this-pc.desktop \
    /usr/share/kushagra-os/control-center/Main.qml \
    /usr/share/kushagra-os/this-pc/Main.qml \
    /usr/share/kushagra-os/layouts/mac-glass.js \
    /usr/share/kushagra-os/layouts/modern-floating.js \
    /usr/share/kushagra-os/layouts/windows-11.js \
    /usr/share/kushagra-os/layouts/windows-classic.js; do
    if [ -f "$cfg" ]; then
        chmod 0644 "$cfg"
    fi
done

for shared_dir in \
    /usr/share/kushagra-os/kai \
    /usr/share/kushagra-os/kai/modes \
    /usr/share/kushagra-os/continuity \
    /usr/share/kushagra-os/dpi \
    /usr/share/kushagra-os/business \
    /usr/share/kushagra-os/power \
    /usr/share/kushagra-os/control-center \
    /usr/share/kushagra-os/this-pc \
    /usr/share/kushagra-os/installer \
    /usr/share/kushagra-os/oobe \
    /usr/share/kushagra-os/ui \
    /usr/share/kushagra-os/layouts \
    /usr/libexec/kushagra-podman-compat-bin \
    /etc/distrobox \
    /etc/environment.d \
    /etc/flatpak/overrides \
    /etc/xdg/gtk-3.0 \
    /etc/xdg/gtk-4.0 \
    /etc/skel/.config/panel-colorizer \
    /etc/skel/.config/panel-colorizer/presets \
    /etc/skel/.config/panel-colorizer/presets/Kushagra-TopHUD \
    /etc/skel/.config/panel-colorizer/presets/Kushagra-FloatingDock \
    /etc/skel/.config/panel-colorizer/presets/Kushagra-DockedBar \
    /etc/skel/.local/share/kxmlgui6 \
    /etc/skel/.local/share/kxmlgui6/konsole \
    /usr/share/konsole \
    /usr/lib/plasmalogin \
    /usr/lib/systemd/system/plasmalogin.service.d \
    /etc/plasmalogin.conf.d \
    /usr/lib/systemd/user/grub-boot-success.service.d \
    /usr/share/wallpapers/KushagraSpatial \
    /usr/share/wallpapers/KushagraAurora \
    /usr/share/wallpapers/KushagraSunrise \
    /usr/share/wallpapers/KushagraForest \
    /usr/share/wallpapers/KushagraSilver; do
    if [ -d "$shared_dir" ]; then
        chmod 0755 "$shared_dir"
    fi
done

for wp_name in KushagraSpatial KushagraAurora KushagraSunrise KushagraForest KushagraSilver; do
    wp_dir="/usr/share/wallpapers/${wp_name}"
    if [ -d "${wp_dir}" ]; then
        find "${wp_dir}" -type d -exec chmod 0755 {} +
        find "${wp_dir}" -type f -exec chmod 0644 {} +
    fi
done

for pl_id in \
    org.kushagra.tophud \
    org.kushagra.controlpill \
    org.kushagra.dock \
    org.kushagra.launchpad; do
    pl_dir="/usr/share/plasma/plasmoids/${pl_id}"
    if [ -d "${pl_dir}" ]; then
        find "${pl_dir}" -type d -exec chmod 0755 {} +
        find "${pl_dir}" -type f -exec chmod 0644 {} +
    fi
done

for gg_dir in \
    /usr/share/icons/KushagraSpatial \
    /usr/share/icons/KushagraSpatialLight \
    /usr/share/sounds/kushagra \
    /usr/share/plasma/desktoptheme/kushagra-spatial; do
    if [ -d "${gg_dir}" ]; then
        find "${gg_dir}" -type d -exec chmod 0755 {} +
        find "${gg_dir}" -type f -exec chmod 0644 {} +
    fi
done

if [ -f /usr/share/kushagra-os/branding/logo-symbol.svg ]; then
    install -D -m 0644 /usr/share/kushagra-os/branding/logo-symbol.svg /usr/share/icons/hicolor/scalable/apps/kushagra-logo.svg
fi

# Ensure Papirus resolves Kushagra first-party icons cleanly without overriding original app logos
for sq_src in \
    /usr/share/icons/hicolor/scalable/apps/kushagra-control-center.svg \
    /usr/share/icons/hicolor/scalable/apps/k-ai-assistant.svg \
    /usr/share/icons/hicolor/scalable/apps/k-ai-followalong.svg \
    /usr/share/icons/hicolor/scalable/apps/k-ai-ocr.svg \
    /usr/share/icons/hicolor/scalable/apps/kushagra-logo.svg; do
    [ -f "$sq_src" ] || continue
    sq_name="$(basename "$sq_src")"
    for icon_size in 32x32 48x48 64x64; do
        target_dir="/usr/share/icons/Papirus/${icon_size}/apps"
        if [ -d "$target_dir" ]; then
            dst="${target_dir}/${sq_name}"
            if [ -L "$dst" ]; then
                resolved_dst="$(readlink -f "$dst" 2>/dev/null || true)"
                [ -n "$resolved_dst" ] && [ -e "$resolved_dst" ] && dst="$resolved_dst"
            fi
            install -D -m 0644 "$sq_src" "$dst"
        fi
    done
done
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    for icon_theme in KushagraSpatial KushagraSpatialLight hicolor Papirus Papirus-Dark Papirus-Light; do
        [ -f "/usr/share/icons/${icon_theme}/index.theme" ] && gtk-update-icon-cache -f -t "/usr/share/icons/${icon_theme}" >/dev/null 2>&1 || true
    done
fi

# Install frosted Kushagra active task indicator pill over Plasma default/widgets/tasks.svgz
if [ -f /usr/share/kushagra-os/theme/widgets/tasks.svg ] && [ -d /usr/share/plasma/desktoptheme/default/widgets ]; then
    gzip -cn /usr/share/kushagra-os/theme/widgets/tasks.svg > /usr/share/plasma/desktoptheme/default/widgets/tasks.svgz
    chmod 0644 /usr/share/plasma/desktoptheme/default/widgets/tasks.svgz
fi

# Keep default Mac-Glass desktop canvas calm & clutter-free (~/Desktop shortcuts remain intact)
if [ -f /usr/share/plasma/shells/org.kde.plasma.desktop/contents/defaults ]; then
    sed -i -E 's/^Containment=org\.kde\.(plasma\.folder|plasma\.desktop)$/Containment=org.kde.desktopcontainment/' /usr/share/plasma/shells/org.kde.plasma.desktop/contents/defaults || true
fi

# 3. Enforce executable permissions on Kushagra OS system binaries & OOBE/Installer helpers
echo "Setting executable permissions on Kushagra OS scripts..."
for bin in \
    /usr/bin/kushagra-layout-switch \
    /usr/bin/kushagra-health-check \
    /usr/bin/kushagra-setup \
    /usr/bin/kushagra-installer \
    /usr/bin/kushagra-winrun \
    /usr/bin/kushagra-apkrun \
    /usr/bin/kushagra-kavach-scan \
    /usr/bin/kushagra-glass-toggle \
    /usr/bin/kushagra-liquid-glass \
    /usr/bin/kushagra-glass-guard \
    /usr/bin/k-ai-detect \
    /usr/bin/k-ai-engine \
    /usr/bin/k-ai-drawer \
    /usr/bin/k-ai-followalong \
    /usr/bin/k-ai-ocr \
    /usr/bin/kushagra-resolve-convert \
    /usr/bin/kushagra-reboot-windows \
    /usr/libexec/kushagra-setup-bootutil \
    /usr/libexec/kushagra-oobe-apply \
    /usr/libexec/kushagra-apply-user-layout \
    /usr/libexec/kushagra-ux-migrate \
    /usr/libexec/kushagra-installer-autostart \
    /usr/libexec/kushagra-installer-backend \
    /usr/libexec/kushagra-kavach-dns \
    /usr/libexec/kushagra-usbguard-setup \
    /usr/libexec/kushagra-lan-mirror \
    /usr/libexec/k-ai-broker \
    /usr/libexec/k-ai-krunner \
    /usr/libexec/kushagra-resolve-setup \
    /usr/libexec/kushagra-winapps-setup \
    /usr/libexec/kushagra-dualboot-grub \
    /usr/libexec/kushagra-esp-guard \
    /usr/libexec/kushagra-flatpak-verified-init \
    /usr/libexec/kushagra-fwupd-notify \
    /usr/bin/kushagra-mok-enroll \
    /usr/bin/kushagra-eac-status \
    /usr/bin/kushagra-eac-mode \
    /usr/bin/kushagra-usb-lock \
    /usr/bin/kushagra-voice-models \
    /usr/libexec/kushagra-podman6-migrate \
    /usr/libexec/k-ai-voice \
    /usr/libexec/k-ai-ragd \
    /usr/bin/kushagra-phone-mirror \
    /usr/libexec/kushagra-otp-watch \
    /usr/bin/kushagra-india-dpi \
    /usr/bin/kushagra-dpi-doctor \
    /usr/share/kushagra-os/dpi/p11-kit-flatpak-setup.sh \
    /usr/bin/kushagra-tally-setup \
    /usr/bin/kushagra-s0ix-audit \
    /usr/bin/kushagra-battery-tune \
    /usr/libexec/kushagra-battery-limit \
    /usr/share/kushagra-os/power/amd-abm-hook.sh \
    /usr/bin/kushagra-accessibility \
    /usr/bin/kushagra-passkeys-preview \
    /usr/bin/kushagra-tpm-unlock \
    /usr/bin/kushagra-recovery-qr \
    /usr/bin/kushagra-voice-bench \
    /usr/bin/kushagra-ui-mode \
    /usr/libexec/kushagra-build-ui-tokens \
    /usr/bin/kushagra-control-center \
    /usr/share/kushagra-os/control-center/main.py \
    /usr/bin/kushagra-this-pc \
    /usr/share/kushagra-os/this-pc/main.py \
    /usr/bin/kushagra-ai-bench \
    /usr/libexec/k-ai-gpu-profile \
    /usr/libexec/kushagra-podman-compat \
    /usr/libexec/kushagra-podman-compat-bin/podman \
    /usr/lib/kernel/install.d/95-kushagra-uki-check.install \
    /usr/lib/greenboot/check/required.d/10_kushagra_core.sh \
    /usr/lib/greenboot/check/required.d/20_kushagra_graphics.sh \
    /usr/lib/greenboot/check/wanted.d/10_kushagra_desktop_sanity.sh \
    /usr/lib/greenboot/red.d/10_kushagra_failure_log.sh \
    /usr/lib/greenboot/green.d/10_kushagra_boot_ok.sh \
    /usr/lib/systemd/system-generators/kushagra-live-plymouth-generator \
    /usr/share/kconf_update/kushagra-ux-101.py; do
    if [ -f "$bin" ]; then
        chmod 0755 "$bin"
        echo "Set 0755 permissions on $bin"
    fi
done

# Enable on-demand freshclam execution by neutralizing sample Example sentinel without baking /var DB
if [ -f /etc/freshclam.conf ]; then
    sed -i -E 's/^[[:space:]]*Example([[:space:]]|$)/#Example\1/' /etc/freshclam.conf
fi

# Strictly keep USBGuard opt-in (disabled by default until HID whitelist generated via ujust setup-usbguard)
systemctl disable usbguard.service 2>/dev/null || true

# Wire Bazaar Verified Flathub config + hide Flatpak VS Code (DX ships native code RPM)
mkdir -p /etc/bazaar /usr/share/ublue-os/bazaar
if [ -f /usr/share/kushagra-os/bazaar/config.yaml ]; then
    cp -f /usr/share/kushagra-os/bazaar/config.yaml /etc/bazaar/config.yaml
    cp -f /usr/share/kushagra-os/bazaar/config.yaml /usr/share/ublue-os/bazaar/main.yaml
    chmod 0644 /etc/bazaar/config.yaml /usr/share/ublue-os/bazaar/main.yaml
fi
if [ -f /usr/share/kushagra-os/bazaar/blocklist.yaml ]; then
    cp -f /usr/share/kushagra-os/bazaar/blocklist.yaml /etc/bazaar/blocklist.yaml
    chmod 0644 /etc/bazaar/blocklist.yaml
fi

# Disable DiscoverNotifier autostart (KDE Bug 509180 RAM leak & Bug 522169 fwupd hang);
# replaced by lightweight kushagra-fwupd-notify.timer
mkdir -p /etc/xdg/autostart
cat <<'EOF' > /etc/xdg/autostart/org.kde.discover.notifier.desktop
[Desktop Entry]
Type=Application
Name=Discover Notifier
Hidden=true
NoDisplay=true
EOF
chmod 0644 /etc/xdg/autostart/org.kde.discover.notifier.desktop

# Keep nouveau unblacklisted in base/DX images lacking NVIDIA kernel modules;
# recipe-nvidia.yml / recipe-dx-nvidia.yml install NVIDIA akmods and copy 10-kushagra-nvidia.toml before initramfs.
if [ -z "$(find /usr/lib/modules -maxdepth 4 \( -name 'nvidia.ko*' -o -name 'nvidia-open*' \) -print -quit 2>/dev/null || true)" ]; then
    rm -f /usr/lib/bootc/kargs.d/10-kushagra-nvidia.toml
fi

# Enable K-AI lazy inference & voice sockets globally (0 MB idle RSS; never enable services directly),
# keep gnome-keyring-daemon.socket masked so ksecretd owns org.freedesktop.secrets,
# enable Podman 6 BoltDB->SQLite migration & kmscon with tty5 fbcon rescue.
if command -v systemctl >/dev/null 2>&1; then
    systemctl --global enable k-ai-engine.socket k-ai-voice.socket k-ai-ragd.socket 2>/dev/null || true
    systemctl --global disable k-ai-engine.service k-ai-voice.service k-ai-ragd.service 2>/dev/null || true
    systemctl --global enable kushagra-ux-pre-shell.service 2>/dev/null || true
    systemctl --global mask gnome-keyring-daemon.socket 2>/dev/null || true
    systemctl enable kushagra-dualboot-detect.service 2>/dev/null || true
    systemctl enable kushagra-esp-guard.service 2>/dev/null || true
    systemctl enable kushagra-flatpak-verified-init.service 2>/dev/null || true
    systemctl enable kushagra-podman6-migrate.service 2>/dev/null || true
    systemctl enable kushagra-battery-limit.service 2>/dev/null || true
    systemctl --global enable kushagra-otp-watch.service 2>/dev/null || true
    systemctl --global enable p11-kit-server.socket 2>/dev/null || true
    systemctl --global preset p11-kit-server.socket 2>/dev/null || true
    systemctl unmask fwupd.service 2>/dev/null || true
    systemctl enable fwupd.service fwupd-refresh.timer 2>/dev/null || true
    systemctl --global enable kushagra-fwupd-notify.timer 2>/dev/null || true
    systemctl disable NetworkManager-wait-online.service 2>/dev/null || true
    if [ -f /usr/lib/systemd/system/kmsconvt@.service ]; then
        mkdir -p /etc/systemd/system
        ln -sf /usr/lib/systemd/system/kmsconvt@.service /etc/systemd/system/autovt@.service
        ln -sf /dev/null /etc/systemd/system/kmsconvt@tty5.service
        systemctl enable getty@tty5.service 2>/dev/null || true
    fi
fi

# Enforce clean "Files" display naming on stock Dolphin desktop launcher (matching Preview 02 HIG)
if [ -f /usr/share/applications/org.kde.dolphin.desktop ]; then
    sed -i -E 's/^Name=Dolphin$/Name=Files/' /usr/share/applications/org.kde.dolphin.desktop
    sed -i -E 's/^GenericName=File Manager$/GenericName=Files/' /usr/share/applications/org.kde.dolphin.desktop || true
fi

# Refresh desktop & MIME association caches for .exe/.msi WinRun and K-Installer handlers
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database /usr/share/applications || true
fi
if command -v update-mime-database >/dev/null 2>&1; then
    update-mime-database /usr/share/mime || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t /usr/share/icons/hicolor 2>/dev/null || true
fi

# 4. Security & LiveCD Isolation (Strictly activated ONLY under rd.live.image)
echo "Locking root password in base image (no baked blank-password backdoors)..."
passwd -l root || true

# Configure livesys-scripts strictly for LiveCD-only liveuser + plasmalogin autologin
mkdir -p /etc/sysconfig /var/lib/livesys
echo 'livesys_session="kde"' > /etc/sysconfig/livesys
chmod 0644 /etc/sysconfig/livesys

# Configure LiveCD-only NOPASSWD sudoers via livesys-session-extra (sourced ONLY when rd.live.image)
# Source template is also materialized via /usr/lib/tmpfiles.d/kushagra-oobe.conf for bootc images.
if [ -f /usr/share/kushagra-os/livesys/livesys-session-extra ]; then
    chmod 0755 /usr/share/kushagra-os/livesys/livesys-session-extra
    cp -f /usr/share/kushagra-os/livesys/livesys-session-extra /var/lib/livesys/livesys-session-extra
    chmod 0755 /var/lib/livesys/livesys-session-extra
fi

# Enable LiveCD-only livesys services (both gated on ConditionKernelCommandLine=rd.live.image)
systemctl enable livesys.service livesys-late.service || true

# 5. Prepare Kushagra First-Boot OOBE Wizard & Inhibit Upstream Plasma Setup
echo "Preparing Kushagra OS First-Boot OOBE Wizard..."
# Do not bake runtime /var/lib/kushagra-oobe-pending state into the container image; K-Installer %post creates it on install
mkdir -p /etc/plasmalogin.conf.d
# Default India Standard Time (Asia/Kolkata) in base image if /etc/localtime is unset
if [ ! -e /etc/localtime ] && [ -f /usr/share/zoneinfo/Asia/Kolkata ]; then
    ln -sfn /usr/share/zoneinfo/Asia/Kolkata /etc/localtime
fi

# Inhibit Fedora upstream plasma-setup.service so kushagra-oobe runs exclusively
touch /etc/plasma-setup-done
systemctl disable plasma-setup.service 2>/dev/null || true
systemctl enable kushagra-oobe.service || true

# Create sysuser/tmpfiles if systemd-sysusers is available at build-time
if command -v systemd-sysusers >/dev/null 2>&1 && [ -f /usr/lib/sysusers.d/kushagra-oobe.conf ]; then
    systemd-sysusers /usr/lib/sysusers.d/kushagra-oobe.conf || true
fi

# Ensure Desktop liveinst shortcut permission for skeleton / LiveCD compatibility
mkdir -p /etc/skel/Desktop
if [ -f "/etc/skel/Desktop/liveinst.desktop" ]; then
    chmod 0755 /etc/skel/Desktop/liveinst.desktop
fi

# 6. Kernel Modules Hygiene for BlueBuild initramfs & LiveCD dracut
# Upstream base images occasionally carry an orphan/partial /usr/lib/modules/<kver> directory
# (e.g., an out-of-tree module remnant) lacking vmlinuz or core modules like overlay.
# BlueBuild's initramfs module runs dracut on every /usr/lib/modules/* directory; remove only
# incomplete/orphan directories while strictly verifying at least one complete kernel remains.
echo "Auditing /usr/lib/modules for BlueBuild initramfs compatibility..."
ls -la /usr/lib/modules || true
rpm -qa 'kernel*' || true

COMPLETE_KERNELS=()
INCOMPLETE_KERNELS=()
for kdir in /usr/lib/modules/*/; do
    [ -d "$kdir" ] || continue
    kver="$(basename "${kdir%/}")"
    has_overlay=0
    if [ -n "$(find "$kdir" -name 'overlay.ko*' -print -quit 2>/dev/null || true)" ] || \
       { [ -f "${kdir}modules.builtin" ] && grep -q 'overlay\.ko' "${kdir}modules.builtin" 2>/dev/null; }; then
        has_overlay=1
    fi
    if [ -f "${kdir}vmlinuz" ] && [ "$has_overlay" -eq 1 ]; then
        COMPLETE_KERNELS+=("$kdir")
    else
        INCOMPLETE_KERNELS+=("$kdir")
        echo "Warning: Detected incomplete/orphan kernel module directory: ${kver}"
    fi
done

if [ "${#COMPLETE_KERNELS[@]}" -ge 1 ] && [ "${#INCOMPLETE_KERNELS[@]}" -ge 1 ]; then
    for kdir in "${INCOMPLETE_KERNELS[@]}"; do
        echo "Pruning incomplete kernel module directory to prevent initramfs/dracut failure: ${kdir}"
        rm -rf -- "$kdir"
    done
elif [ "${#COMPLETE_KERNELS[@]}" -eq 0 ]; then
    echo "Notice: No complete vmlinuz+overlay kernel detected; skipping pruning for safety."
fi

echo "==> [Hook 02] System tuning, security isolation & OOBE configuration complete."
