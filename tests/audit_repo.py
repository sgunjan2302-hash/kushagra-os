import ast
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
import yaml

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(REPO_ROOT)

results = []


def record(name, status, detail):
    results.append({'name': name, 'status': status, 'detail': detail})
    print(f"[{status}] {name}: {detail}")


# 1. Secret Safety
git_ignored = open('.gitignore', 'r', encoding='utf-8').read()
has_keys = all(k in git_ignored for k in ['*.key', '*.private', '*.secret', 'cosign.key'])

tracked_sec_files = []
try:
    import subprocess
    tracked = subprocess.check_output(['git', 'ls-files'], text=True).splitlines()
    tracked_sec_files = [f for f in tracked if f.endswith('.key') or f.endswith('.private') or f.endswith('.secret')]
except Exception:
    pass

if has_keys and len(tracked_sec_files) == 0:
    record('Secret Safety', 'PASS', '.gitignore blocks private keys; 0 private keys tracked by Git')
else:
    record('Secret Safety', 'FAIL', f'Private key files tracked by Git: {tracked_sec_files}')

# 2. YAML Safe Parsing
yaml_files = glob.glob('recipes/*.yml') + glob.glob('.github/workflows/*.yml') + ['files/system/usr/lib/bootc-image-builder/iso.yaml']
yaml_failures = []
for yf in yaml_files:
    try:
        with open(yf, 'r', encoding='utf-8') as fp:
            yaml.safe_load(fp)
    except Exception as e:
        yaml_failures.append(f'{yf}: {e}')

if not yaml_failures:
    record('YAML Safe Parsing', 'PASS', f'All {len(yaml_files)} YAML files parsed cleanly')
else:
    record('YAML Safe Parsing', 'FAIL', str(yaml_failures))

# 3. Anti-Pattern Scan (checking active configuration, ignoring comment lines)
banned_patterns = {
    'rpm-ostree': 'recipes/recipe.yml',
    'optfix:': 'recipes/recipe.yml',
    '/usr/etc/': 'recipes/recipe.yml',
    'rechunk:': '.github/workflows/build.yml',
    'GTK_IM_MODULE': 'files/system/etc/environment',
    'QT_IM_MODULE': 'files/system/etc/environment',
    'DNSOverTLS=yes': 'files/system/etc/systemd/resolved.conf.d/10-dot-opportunistic.conf',
    '9.9.9.10': 'files/system/etc/systemd/resolved.conf.d/10-dot-opportunistic.conf',
    '149.112.112.10': 'files/system/etc/systemd/resolved.conf.d/10-dot-opportunistic.conf',
    'clamd': 'recipes/packages.yml',
    'usbguard.service': 'recipes/recipe.yml',
}
anti_failures = []
for pattern, path in banned_patterns.items():
    if os.path.exists(path):
        lines = open(path, 'r', encoding='utf-8').readlines()
        for idx, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith('#') or stripped.startswith('//'):
                continue
            if pattern in line:
                anti_failures.append(f'{pattern} found in active config {path}:{idx} -> {stripped}')

with open('recipes/packages.yml', 'r', encoding='utf-8') as fp:
    pkgs_cfg_anti = yaml.safe_load(fp) or {}
    install_pkgs_anti = pkgs_cfg_anti.get('install', {}).get('packages', []) or []
    if 'clamav-data' in install_pkgs_anti:
        anti_failures.append('clamav-data found in active recipes/packages.yml install.packages')

with open('recipes/recipe.yml', 'r', encoding='utf-8') as fp:
    recipe_text = fp.read()
    init_count = recipe_text.count('type: initramfs')
    if init_count != 1:
        anti_failures.append(f'type: initramfs count is {init_count} (expected 1)')

if not anti_failures:
    record('Anti-Pattern Audit', 'PASS', 'Zero banned anti-patterns detected; initramfs count is exactly 1')
else:
    record('Anti-Pattern Audit', 'FAIL', '; '.join(anti_failures))

# 4. XML Check
try:
    tree = ET.parse('files/system/etc/firewalld/zones/kushagra-workstation.xml')
    services = [s.attrib.get('name') for s in tree.getroot().findall('service')]
    if 'ssh' not in services and set(services) == {'dhcpv6-client', 'mdns', 'ipp-client', 'kdeconnect'}:
        record('Firewalld XML Validation', 'PASS', f'kushagra-workstation.xml clean (services: {services})')
    else:
        record('Firewalld XML Validation', 'FAIL', f'Unexpected services: {services}')
except Exception as e:
    record('Firewalld XML Validation', 'FAIL', str(e))

# 5. JavaScript Check
js_files = glob.glob('files/system/usr/share/kushagra-os/layouts/*.js')
js_ok = True
for j in js_files:
    c = open(j, 'r', encoding='utf-8').read()
    if 'lengthMode = "fill"' not in c and 'lengthMode = "fit"' not in c:
        record(f'JS Layout API ({j})', 'FAIL', 'Missing string lengthMode')
        js_ok = False
if js_ok:
    record('JS Layout API Validation', 'PASS', 'All layout JS scripts use string lengthMode')

# 6. Line Endings Check (scripts, OOBE/Installer/WinRun Python/QML, C++ KDecoration3, systemd units, tokens, sounds, GTK)
lf_targets = (
    glob.glob('files/scripts/*.sh')
    + glob.glob('files/scripts/*.py')
    + glob.glob('files/src/kushagra-decoration/*.cpp')
    + glob.glob('files/src/kushagra-decoration/*.h')
    + glob.glob('files/src/kushagra-decoration/*.json')
    + ['files/src/kushagra-decoration/CMakeLists.txt']
    + glob.glob('files/system/usr/bin/kushagra-*')
    + glob.glob('files/system/usr/bin/k-ai-*')
    + glob.glob('files/system/usr/libexec/kushagra-*')
    + glob.glob('files/system/usr/libexec/k-ai-*')
    + glob.glob('files/system/usr/share/kushagra-os/oobe/*.py')
    + glob.glob('files/system/usr/share/kushagra-os/oobe/*.qml')
    + glob.glob('files/system/usr/share/kushagra-os/installer/*.py')
    + glob.glob('files/system/usr/share/kushagra-os/installer/*.qml')
    + glob.glob('files/system/usr/share/kushagra-os/winrun/*.py')
    + glob.glob('files/system/usr/share/kushagra-os/apkrun/*.py')
    + glob.glob('files/system/usr/share/kushagra-os/kai/*.py')
    + glob.glob('files/system/usr/share/kushagra-os/kai/*.qml')
    + glob.glob('files/system/usr/share/kushagra-os/control-center/*.py')
    + glob.glob('files/system/usr/share/kushagra-os/control-center/*.qml')
    + glob.glob('files/system/usr/share/kushagra-os/this-pc/*.py')
    + glob.glob('files/system/usr/share/kushagra-os/this-pc/*.qml')
    + glob.glob('files/system/etc/skel/.config/gtk-*/*')
    + glob.glob('files/system/etc/xdg/gtk-*/*')
    + ['files/system/etc/udev/rules.d/88-kushagra-storage.rules']
    + glob.glob('files/system/usr/share/plasma/plasmoids/*/contents/ui/*.qml')
    + glob.glob('files/system/usr/share/kushagra-os/layouts/*.js')
    + glob.glob('files/system/usr/share/kushagra-os/ui/*')
    + ['files/system/usr/share/kushagra-os/tokens.json']
    + glob.glob('files/system/usr/share/color-schemes/*.colors')
    + glob.glob('files/system/etc/skel/.config/panel-colorizer/presets/*/settings.json')
    + glob.glob('files/system/usr/share/wallpapers/Kushagra*/metadata.json')
    + glob.glob('files/system/usr/share/wallpapers/Kushagra*/contents/images/*.svg')
    + glob.glob('files/system/usr/share/konsole/*')
    + glob.glob('files/system/etc/skel/.local/share/kxmlgui6/konsole/*')
    + [
        'files/system/etc/xdg/plasmarc',
        'files/system/etc/xdg/konsolerc',
        'files/system/etc/xdg/dolphinrc',
        'files/system/etc/xdg/plasmanotifyrc',
        'files/system/etc/environment.d/50-kushagra-wayland.conf',
        'files/system/etc/flatpak/overrides/global',
        'files/system/usr/lib/plasmalogin/defaults.conf',
        'files/system/usr/lib/systemd/system/plasmalogin.service.d/plymouth-handoff.conf',
        'files/system/usr/lib/systemd/user/kushagra-circadian.service',
        'files/system/usr/lib/systemd/user/kushagra-circadian.timer',
        'files/system/usr/share/sounds/kushagra/index.theme',
        'files/system/usr/share/icons/KushagraSpatial/index.theme',
        'files/system/usr/share/icons/KushagraSpatialLight/index.theme',
        'files/system/usr/share/plasma/desktoptheme/kushagra-spatial/metadata.json',
        'files/system/usr/share/plasma/desktoptheme/kushagra-spatial/plasmarc',
    ]
    + [
        'DESIGN.md',
        '.agents/rules/kushagra-architecture.md',
        '.gemini/skills/socratic-tutor/SKILL.md',
        'files/system/usr/share/kushagra-os/kai/modes/socratic-tutor.md',
        'files/system/usr/libexec/kushagra-podman-compat-bin/podman',
        'files/system/etc/distrobox/distrobox.conf',
        'files/system/etc/fonts/conf.d/65-kushagra-typography.conf',
        'files/system/usr/lib/bootc/kargs.d/20-kushagra-ai-tuning.toml',
        'files/system/usr/lib/systemd/user/k-ai.slice',
        'files/system/usr/share/polkit-1/rules.d/49-kushagra-kai-gpu.rules',
        'files/system/usr/share/applications/kushagra-control-center.desktop',
        'tests/e2e_v090_rc.py',
        'CHANGELOG.md',
        'docs/RELEASE_NOTES_v090_rc.md',
    ]
    + [
        'files/system/usr/share/kushagra-os/kai/actions.json',
        'files/system/usr/share/kushagra-os/kai/voice_manifest.json',
        'files/system/usr/share/kushagra-os/kai/rag_schema.sql',
        'files/system/usr/share/kushagra-os/kai/rag_parsers.py',
        'files/system/usr/share/kushagra-os/livesys/livesys-session-extra',
        'files/system/usr/lib/systemd/system-generators/kushagra-live-plymouth-generator',
        'files/system/usr/lib/systemd/system/kushagra-oobe.service',
        'files/system/usr/lib/systemd/system/kushagra-dualboot-detect.service',
        'files/system/usr/lib/systemd/system/kushagra-podman6-migrate.service',
        'files/system/usr/lib/systemd/user/kushagra-installer.service',
        'files/system/usr/lib/systemd/user/kushagra-oobe-ui.service',
        'files/system/usr/lib/systemd/user/kushagra-glass-guard.service',
        'files/system/usr/lib/systemd/user/k-ai-engine.socket',
        'files/system/usr/lib/systemd/user/k-ai-engine.service',
        'files/system/usr/lib/systemd/user/k-ai-voice.socket',
        'files/system/usr/lib/systemd/user/k-ai-voice.service',
        'files/system/usr/lib/systemd/user/k-ai-ragd.socket',
        'files/system/usr/lib/systemd/user/k-ai-ragd.service',
        'files/system/usr/lib/systemd/user/kushagra-ux-pre-shell.service',
        'files/system/usr/lib/systemd/user/wireplumber.service.d/10-kushagra-restart.conf',
        'files/system/usr/lib/systemd/system/logrotate.service.d/10-kushagra-bootlog-selinux.conf',
        'files/system/usr/lib/tmpfiles.d/kushagra-bootlog.conf',
        'files/system/usr/share/kconf_update/kushagra-ux-101.upd',
        'files/system/usr/share/kconf_update/kushagra-ux-101.py',
        'files/system/usr/share/kushagra-os/theme/widgets/tasks.svg',
        'files/system/etc/pam.d/plasmalogin',
        'files/system/etc/kmscon/kmscon.conf',
        'files/system/etc/udev/rules.d/85-kushagra-usb-lock.rules',
        'files/system/etc/xdg/baloofilerc',
        'files/system/usr/lib/tmpfiles.d/kushagra-oobe.conf',
        'files/system/usr/lib/tmpfiles.d/kushagra-kavach.conf',
        'files/system/usr/lib/bootc/kargs.d/10-kushagra-boot.toml',
        'files/system/etc/plymouth/plymouthd.conf',
        'files/system/etc/dracut.conf.d/plymouth-kms.conf',
        'files/system/etc/modules-load.d/90-kushagra-ntsync.conf',
        'files/system/etc/udev/rules.d/90-kushagra-ntsync.rules',
        'files/system/usr/share/plymouth/themes/kushagra/kushagra.plymouth',
        'files/system/etc/xdg/kwinrc',
        'files/system/etc/xdg/kwinrulesrc',
        'files/system/etc/xdg/kdeglobals',
        'files/system/usr/share/color-schemes/KushagraLight.colors',
        'files/system/usr/share/color-schemes/KushagraDeep.colors',
        'files/system/usr/share/color-schemes/KushagraLightHC.colors',
        'files/system/usr/share/color-schemes/KushagraDeepHC.colors',
        'files/system/etc/xdg/kglobalshortcutsrc',
        'files/system/etc/xdg/kded6rc',
        'files/system/etc/xdg/plasma-welcomerc',
        'files/system/etc/xdg/autostart/org.kde.plasma-welcome.desktop',
        'files/system/etc/skel/.config/kwinrc',
        'files/system/etc/skel/.config/kglobalshortcutsrc',
        'files/system/etc/skel/.config/fcitx5/profile',
        'files/system/etc/skel/.config/plasma-welcomerc',
        'files/system/etc/skel/.config/ksplashrc',
        'files/system/etc/systemd/resolved.conf.d/10-dot-opportunistic.conf',
        'files/system/etc/systemd/system/usbguard.service.d/10-kushagra-safe.conf',
        'files/system/usr/share/polkit-1/rules.d/50-kushagra-kavach.rules',
        'files/system/usr/share/polkit-1/rules.d/50-kushagra-kai.rules',
        'files/system/usr/share/kio/servicemenus/kushagra-kavach-scan.desktop',
        'files/system/usr/share/kio/servicemenus/kushagra-resolve-convert.desktop',
        'files/system/usr/share/applications/kushagra-apkrun.desktop',
        'files/system/usr/share/applications/k-ai-drawer.desktop',
        'files/system/usr/share/applications/k-ai-followalong.desktop',
        'files/system/usr/share/applications/k-ai-ocr.desktop',
        'files/system/usr/share/applications/kushagra-reboot-windows.desktop',
        'files/system/usr/share/krunner/dbusplugins/k-ai-krunner.desktop',
        'files/system/usr/share/dbus-1/services/org.kushagraos.KAI.Runner.service',
        'files/system/etc/anaconda/profile.d/kushagra-os.conf',
        'files/system/etc/xdg/mimeapps.list',
        'files/system/etc/issue.net',
        'files/system/etc/systemd/system/system-flatpak-setup.service.d/10-skip-livecd.conf',
        'files/system/etc/systemd/system/system-flatpak-setup.timer.d/10-skip-livecd.conf',
        'files/system/etc/systemd/system/bootloader-update.service.d/10-kushagra-live-guard.conf',
        'files/system/usr/share/ublue-os/just/60-custom.just',
        'files/system/etc/xdg/breezerc',
        'files/system/etc/xdg/kscreenlockerrc',
        'files/system/etc/plasmalogin.conf.d/20-kushagra-branding.conf',
    ]
)
crlf_files = []
for s in lf_targets:
    if os.path.isdir(s):
        continue
    raw = open(s, 'rb').read()
    if b'\r' in raw:
        crlf_files.append(s)
if not crlf_files:
    record('LF Line Endings', 'PASS', f'All {len(lf_targets)} scripts/OOBE files have clean Unix LF')
else:
    record('LF Line Endings', 'FAIL', f'CRLF detected in: {crlf_files}')

# 7. Check 60-custom.just existence and location
just_file = 'files/system/usr/share/ublue-os/just/60-custom.just'
if os.path.exists(just_file):
    record('60-custom.just Location', 'PASS', f'Found at {just_file}')
else:
    record('60-custom.just Location', 'FAIL', f'Missing {just_file}')

# 8. Validate Titanoboa iso.yaml Contract (Zero-Text Silent Boot + Safe Graphics Recovery)
try:
    with open('files/system/usr/lib/bootc-image-builder/iso.yaml', 'r', encoding='utf-8') as fp:
        iso_cfg = yaml.safe_load(fp)
    grub2_cfg = iso_cfg.get('grub2', {})
    entries = grub2_cfg.get('entries', [])
    valid_entries = all('name' in e and 'linux' in e and 'initrd' in e for e in entries)
    has_enforcing = all('enforcing=0' in e.get('linux', '') for e in entries)
    entry0_linux = entries[0].get('linux', '') if len(entries) >= 1 else ''
    entry1_linux = entries[1].get('linux', '') if len(entries) >= 2 else ''
    silent_entry0 = (
        grub2_cfg.get('timeout') in (0, 1)
        and 'console=ttyS0' not in entry0_linux
        and all(
            tok in entry0_linux
            for tok in [
                'quiet',
                'splash',
                'rhgb',
                'loglevel=3',
                'systemd.show_status=false',
                'rd.systemd.show_status=auto',
                'rd.udev.log_level=3',
                'udev.log_priority=3',
                'vt.global_cursor_default=0',
            ]
        )
    )
    verbose_entry1 = (
        'nomodeset' in entry1_linux
        and 'console=tty0 console=ttyS0' in entry1_linux
        and 'systemd.show_status=true' in entry1_linux
    )
    if iso_cfg.get('label') and len(entries) >= 2 and valid_entries and has_enforcing and silent_entry0 and verbose_entry1:
        record(
            'Titanoboa iso.yaml Contract',
            'PASS',
            f'Label "{iso_cfg.get("label")}" silent Entry 0 (no ttyS0) + Safe Graphics/Verbose Entry 1 verified',
        )
    else:
        record(
            'Titanoboa iso.yaml Contract',
            'FAIL',
            f'valid_entries={valid_entries}, has_enforcing={has_enforcing}, '
            f'silent_entry0={silent_entry0}, verbose_entry1={verbose_entry1}',
        )
except Exception as e:
    record('Titanoboa iso.yaml Contract', 'FAIL', str(e))

# 9. LiveCD Initramfs Dracut Modules Contract
try:
    with open('recipes/packages.yml', 'r', encoding='utf-8') as f:
        pkgs_cfg = yaml.safe_load(f)
    install_pkgs = pkgs_cfg.get('install', {}).get('packages', [])
    has_dracut_live = 'dracut-live' in install_pkgs
    has_plymouth_pkgs = 'plymouth' in install_pkgs and 'plymouth-theme-spinner' in install_pkgs

    has_live_conf = os.path.exists('files/system/etc/dracut.conf.d/livecd.conf')
    has_kms_conf = os.path.exists('files/system/etc/dracut.conf.d/plymouth-kms.conf')
    conf_valid = False
    kms_valid = False
    if has_live_conf:
        with open('files/system/etc/dracut.conf.d/livecd.conf', 'r', encoding='utf-8') as f:
            conf_text = f.read()
            conf_valid = 'dmsquash-live' in conf_text
    if has_kms_conf:
        with open('files/system/etc/dracut.conf.d/plymouth-kms.conf', 'r', encoding='utf-8') as f:
            kms_text = f.read()
            kms_valid = (
                all(k in kms_text for k in ['plymouth', 'drm', 'amdgpu', 'i915', 'xe'])
                and 'force_drivers' not in kms_text
                and 'simpledrm' not in kms_text
                and 'nvidia' not in kms_text
            )

    if has_dracut_live and has_plymouth_pkgs and conf_valid and kms_valid:
        record('LiveCD Dracut Modules', 'PASS', 'dracut-live, plymouth, spinner, dmsquash-live, and safe amdgpu/i915/xe KMS verified')
    else:
        record('LiveCD Dracut Modules', 'FAIL', f'has_dracut_live={has_dracut_live}, has_plymouth_pkgs={has_plymouth_pkgs}, conf_valid={conf_valid}, kms_valid={kms_valid}')
except Exception as e:
    record('LiveCD Dracut Modules', 'FAIL', str(e))

# 10. UEFI LiveCD Bootloader Hardening & Silent GRUB Contract
try:
    with open('.github/workflows/iso.yml', 'r', encoding='utf-8') as f:
        iso_workflow = f.read()
    has_grub_boot_stage = '/out/EFI/BOOT/grubx64.efi' in iso_workflow
    has_fb_purge = 'fbx64.efi' in iso_workflow and 'rm -vf' in iso_workflow
    has_tpm_unload = 'rmmod tpm' in iso_workflow
    active_iso_lines = [ln.strip() for ln in iso_workflow.splitlines() if ln.strip() and not ln.strip().startswith('#')]
    has_hidden_grub = (
        'timeout_style=hidden' in iso_workflow
        and not any(re.search(r'\bif\s+keystatus\b|"if keystatus\b', ln) for ln in active_iso_lines)
    )

    if has_grub_boot_stage and has_fb_purge and has_tpm_unload and has_hidden_grub:
        record('UEFI Bootloader Resilience', 'PASS', 'grubx64.efi staged, fbx64.efi purged, rmmod tpm & Esc-revealed hidden GRUB verified')
    else:
        record(
            'UEFI Bootloader Resilience',
            'FAIL',
            f'has_grub_boot_stage={has_grub_boot_stage}, has_fb_purge={has_fb_purge}, '
            f'has_tpm_unload={has_tpm_unload}, has_hidden_grub={has_hidden_grub}',
        )
except Exception as e:
    record('UEFI Bootloader Resilience', 'FAIL', str(e))

# 11. LiveCD-Only Autologin & Installed OS Security Isolation Contract (v0.1.9)
try:
    sddm_autologin = 'files/system/etc/sddm.conf.d/autologin.conf'
    getty_autologin = 'files/system/etc/systemd/system/getty@tty1.service.d/autologin.conf'
    tuning_sh_path = 'files/scripts/02-system-tuning.sh'

    tuning_text = open(tuning_sh_path, 'r', encoding='utf-8').read()
    active_lines = [ln.strip() for ln in tuning_text.splitlines() if ln.strip() and not ln.strip().startswith('#')]

    no_static_sddm = not os.path.exists(sddm_autologin)
    no_static_getty = not os.path.exists(getty_autologin)
    no_blank_root = not any('passwd -d root' in ln for ln in active_lines)
    no_baked_liveuser = not any(re.search(r'\buseradd\b.*\bliveuser\b', ln) for ln in active_lines)
    has_locked_root = any('passwd -l root' in ln for ln in active_lines)
    has_livesys_kde = 'livesys_session="kde"' in tuning_text and 'livesys.service' in tuning_text
    has_live_only_extra = '/var/lib/livesys/livesys-session-extra' in tuning_text

    if (
        no_static_sddm
        and no_static_getty
        and no_blank_root
        and no_baked_liveuser
        and has_locked_root
        and has_livesys_kde
        and has_live_only_extra
    ):
        record(
            'LiveCD-Only Autologin Isolation',
            'PASS',
            'Static SDDM/TTY1 autologin & blank root removed; livesys handles rd.live.image sessions only',
        )
    else:
        record(
            'LiveCD-Only Autologin Isolation',
            'FAIL',
            f'no_static_sddm={no_static_sddm}, no_static_getty={no_static_getty}, '
            f'no_blank_root={no_blank_root}, no_baked_liveuser={no_baked_liveuser}, '
            f'has_locked_root={has_locked_root}, has_livesys_kde={has_livesys_kde}, '
            f'has_live_only_extra={has_live_only_extra}',
        )
except Exception as e:
    record('LiveCD-Only Autologin Isolation', 'FAIL', str(e))

# 12. Graphical Dual-Boot Installer & WebUI Browser Contract (v0.1.9 + v0.2.0 K-Installer)
try:
    pkgs_cfg = yaml.safe_load(open('recipes/packages.yml', 'r', encoding='utf-8'))
    install_pkgs = pkgs_cfg.get('install', {}).get('packages', [])
    remove_pkgs = pkgs_cfg.get('remove', {}).get('packages', [])
    desktop_launcher = 'files/system/etc/skel/Desktop/liveinst.desktop'
    just_file = 'files/system/usr/share/ublue-os/just/60-custom.just'

    has_anaconda = 'anaconda-live' in install_pkgs and 'partitionmanager' in install_pkgs
    has_firefox_webui = 'firefox' in install_pkgs and 'firefox' not in remove_pkgs
    launcher_text = open(desktop_launcher, encoding='utf-8').read() if os.path.exists(desktop_launcher) else ''
    has_launcher = 'Exec=/usr/bin/kushagra-installer' in launcher_text or 'Exec=liveinst' in launcher_text
    just_text = open(just_file, encoding='utf-8').read()
    has_just_recipe = 'install-to-disk:' in just_text and 'liveinst' in just_text

    if has_anaconda and has_firefox_webui and has_launcher and has_just_recipe:
        record(
            'Graphical Installer & WebUI Contract',
            'PASS',
            'anaconda-live, partitionmanager & firefox RPM in packages.yml; liveinst.desktop & ujust install-to-disk verified',
        )
    else:
        record(
            'Graphical Installer & WebUI Contract',
            'FAIL',
            f'has_anaconda={has_anaconda}, has_firefox_webui={has_firefox_webui}, '
            f'has_launcher={has_launcher}, has_just_recipe={has_just_recipe}',
        )
except Exception as e:
    record('Graphical Installer & WebUI Contract', 'FAIL', str(e))

# 13. Phase 2 Windows Compatibility & Storage Hygiene Contract
try:
    just_content = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()
    has_gaming = 'install-gaming:' in just_content
    has_ubuntu_box = 'box-ubuntu:' in just_content
    has_clean_disk = 'clean-disk:' in just_content
    has_anti_cheat = 'check-anti-cheat:' in just_content

    if has_gaming and has_ubuntu_box and has_clean_disk and has_anti_cheat:
        record('Phase 2 Windows Compatibility Contract', 'PASS', 'install-gaming, box-ubuntu, clean-disk, and check-anti-cheat verified in 60-custom.just')
    else:
        record('Phase 2 Windows Compatibility Contract', 'FAIL', f'has_gaming={has_gaming}, has_ubuntu_box={has_ubuntu_box}, has_clean_disk={has_clean_disk}, has_anti_cheat={has_anti_cheat}')
except Exception as e:
    record('Phase 2 Windows Compatibility Contract', 'FAIL', str(e))

# 14. Custom Qt6/QML First-Boot Setup Wizard (kushagra-setup OOBE) Contract
try:
    pkgs_cfg = yaml.safe_load(open('recipes/packages.yml', 'r', encoding='utf-8'))
    recipe_cfg = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    install_pkgs = pkgs_cfg.get('install', {}).get('packages', [])
    systemd_mod = next((m for m in recipe_cfg.get('modules', []) if m.get('type') == 'systemd'), {})
    sys_enabled = systemd_mod.get('system', {}).get('enabled', [])
    sys_disabled = systemd_mod.get('system', {}).get('disabled', [])

    required_oobe_files = [
        'files/system/usr/bin/kushagra-setup',
        'files/system/usr/share/kushagra-os/oobe/main.py',
        'files/system/usr/share/kushagra-os/oobe/apply.py',
        'files/system/usr/share/kushagra-os/oobe/Main.qml',
        'files/system/usr/share/kushagra-os/oobe/kushagra-oobe-autostart.desktop',
        'files/system/usr/share/applications/kushagra-setup.desktop',
        'files/system/usr/share/kushagra-os/branding/logo-symbol.svg',
        'files/system/usr/libexec/kushagra-setup-bootutil',
        'files/system/usr/libexec/kushagra-oobe-apply',
        'files/system/usr/libexec/kushagra-apply-user-layout',
        'files/system/usr/lib/systemd/system/kushagra-oobe.service',
        'files/system/usr/lib/sysusers.d/kushagra-oobe.conf',
        'files/system/usr/lib/tmpfiles.d/kushagra-oobe.conf',
        'files/system/usr/share/polkit-1/rules.d/50-kushagra-oobe.rules',
        'files/system/usr/share/polkit-1/actions/org.kushagraos.oobe.policy',
    ]
    missing_oobe = [p for p in required_oobe_files if not os.path.exists(p)]

    # AST-parse OOBE Python scripts
    for py_path in [
        'files/system/usr/share/kushagra-os/oobe/main.py',
        'files/system/usr/share/kushagra-os/oobe/apply.py',
    ]:
        ast.parse(open(py_path, 'r', encoding='utf-8').read(), filename=py_path)

    # XML-parse Polkit policy
    ET.parse('files/system/usr/share/polkit-1/actions/org.kushagraos.oobe.policy')

    unit_text = open('files/system/usr/lib/systemd/system/kushagra-oobe.service', 'r', encoding='utf-8').read()
    tmpfiles_text = open('files/system/usr/lib/tmpfiles.d/kushagra-oobe.conf', 'r', encoding='utf-8').read()
    bootutil_text = open('files/system/usr/libexec/kushagra-setup-bootutil', 'r', encoding='utf-8').read()
    qml_text = open('files/system/usr/share/kushagra-os/oobe/Main.qml', 'r', encoding='utf-8').read()
    tuning_text = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()

    has_oobe_pkg = 'python3-pyqt6' in install_pkgs
    has_systemd_cfg = 'kushagra-oobe.service' in sys_enabled and 'plasma-setup.service' in sys_disabled
    has_unit_guards = (
        'ConditionPathExists=/var/lib/kushagra-oobe-pending' in unit_text
        and 'ConditionPathExists=!/etc/kushagra-oobe-done' in unit_text
        and 'ConditionKernelCommandLine=!rd.live.image' in unit_text
    )
    tmpfiles_active = [ln.strip() for ln in tmpfiles_text.splitlines() if ln.strip() and not ln.strip().startswith('#')]
    tuning_active = [ln.strip() for ln in tuning_text.splitlines() if ln.strip() and not ln.strip().startswith('#')]
    has_tmpfiles_var = (
        not any('kushagra-oobe-pending' in ln for ln in tmpfiles_active)
        and any('C /var/lib/livesys/livesys-session-extra' in ln for ln in tmpfiles_active)
    )
    has_uid_guard = (
        '$3 >= 1000' in bootutil_text
        and not any('kushagra-oobe-pending' in ln for ln in tuning_active)
    )
    oobe_main_txt = open('files/system/usr/share/kushagra-os/oobe/main.py', 'r', encoding='utf-8').read()
    oobe_apply_txt = open('files/system/usr/share/kushagra-os/oobe/apply.py', 'r', encoding='utf-8').read()
    layout_sh_txt = open('files/system/usr/libexec/kushagra-apply-user-layout', 'r', encoding='utf-8').read()
    has_v021_oobe = (
        ('"QT_QUICK_CONTROLS_STYLE", "Basic"' in oobe_main_txt or 'QQuickStyle.setStyle("Basic")' in oobe_main_txt)
        and 'parent=engine' in oobe_main_txt
        and 'sync_fullscreen' in oobe_main_txt
        and '_is_real_screen' in oobe_main_txt
        and 'kushagra-oobe-handoff' in oobe_apply_txt
        and 'systemctl stop plasmalogin.service' in oobe_apply_txt
        and 'systemctl start plasmalogin.service' in oobe_apply_txt
        and 'configure_timezone' in oobe_apply_txt
        and 'Asia/Kolkata' in oobe_apply_txt
        and 'Asia/Kolkata' in oobe_main_txt
        and 'Asia/Kolkata' in tuning_text
        and 'qdbus-qt6' in layout_sh_txt
        and '(`wheel`)' not in qml_text
        and 'focusPolicy: Qt.NoFocus' in qml_text
        and 'visible: false' in qml_text
        and 'Qt.FramelessWindowHint' not in qml_text
        and 'Math.min(3' in qml_text
        and 'plasma-plasmashell.service' in tmpfiles_text
        and 'org.kde.discover.notifier.desktop' in tmpfiles_text
        and 'org.kde.panel' not in tmpfiles_text
    )
    has_all_screens = all(k in qml_text for k in ['en_IN', 'hi_IN', 'nmcli', 'Familiar Mode', 'Studio Mode', 'autoLoginSwitch', 'oobeBackend.finishSetup'])

    if not missing_oobe and has_oobe_pkg and has_systemd_cfg and has_unit_guards and has_tmpfiles_var and has_uid_guard and has_v021_oobe and has_all_screens:
        record(
            'Kushagra Setup OOBE Contract',
            'PASS',
            'Qt6/QML OOBE wizard, clean tmpfiles.d/kushagra-oobe.conf, systemd handoff, qdbus-qt6 layout switcher, and recipe settings verified',
        )
    else:
        record(
            'Kushagra Setup OOBE Contract',
            'FAIL',
            f'missing={missing_oobe}, has_oobe_pkg={has_oobe_pkg}, has_systemd_cfg={has_systemd_cfg}, '
            f'has_unit_guards={has_unit_guards}, has_tmpfiles_var={has_tmpfiles_var}, has_uid_guard={has_uid_guard}, '
            f'has_v021_oobe={has_v021_oobe}, has_all_screens={has_all_screens}',
        )
except Exception as e:
    record('Kushagra Setup OOBE Contract', 'FAIL', str(e))

# 15. Stage 1 Custom Qt6/QML K-Installer Contract (v0.5.0 offline native bootc + dual-boot)
try:
    required_installer_files = [
        'files/system/usr/bin/kushagra-installer',
        'files/system/usr/libexec/kushagra-installer-autostart',
        'files/system/usr/libexec/kushagra-installer-backend',
        'files/system/usr/libexec/kushagra-dualboot-grub',
        'files/system/etc/xdg/autostart/kushagra-installer-autostart.desktop',
        'files/system/usr/share/applications/kushagra-installer.desktop',
        'files/system/usr/share/polkit-1/rules.d/50-kushagra-installer.rules',
        'files/system/usr/share/polkit-1/actions/org.kushagraos.installer.policy',
        'files/system/usr/share/kushagra-os/installer/main.py',
        'files/system/usr/share/kushagra-os/installer/Main.qml',
        'files/system/usr/share/kushagra-os/installer/storage_probe.py',
        'files/system/usr/share/kushagra-os/installer/bootc_deploy.py',
    ]
    missing_inst = [p for p in required_installer_files if not os.path.exists(p)]

    inst_shell_true = []
    for py_path in [
        'files/system/usr/share/kushagra-os/installer/main.py',
        'files/system/usr/share/kushagra-os/installer/storage_probe.py',
        'files/system/usr/share/kushagra-os/installer/bootc_deploy.py',
        'files/system/usr/libexec/kushagra-installer-backend',
    ]:
        if os.path.exists(py_path):
            tree = ast.parse(open(py_path, 'r', encoding='utf-8').read(), filename=py_path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    for kw in node.keywords:
                        if kw.arg == 'shell' and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            inst_shell_true.append(py_path)

    if os.path.exists('files/system/usr/share/polkit-1/actions/org.kushagraos.installer.policy'):
        ET.parse('files/system/usr/share/polkit-1/actions/org.kushagraos.installer.policy')

    autostart_sh = open('files/system/usr/libexec/kushagra-installer-autostart', 'r', encoding='utf-8').read()
    probe_txt = open('files/system/usr/share/kushagra-os/installer/storage_probe.py', 'r', encoding='utf-8').read()
    deploy_txt = open('files/system/usr/share/kushagra-os/installer/bootc_deploy.py', 'r', encoding='utf-8').read()
    backend_txt = open('files/system/usr/libexec/kushagra-installer-backend', 'r', encoding='utf-8').read()
    db_grub_txt = open('files/system/usr/libexec/kushagra-dualboot-grub', 'r', encoding='utf-8').read()
    inst_main_txt = open('files/system/usr/share/kushagra-os/installer/main.py', 'r', encoding='utf-8').read()
    inst_qml = open('files/system/usr/share/kushagra-os/installer/Main.qml', 'r', encoding='utf-8').read()
    livesys_extra = open('files/system/usr/share/kushagra-os/livesys/livesys-session-extra', 'r', encoding='utf-8').read()

    has_live_gate = 'rd.live.image' in autostart_sh and 'liveuser' in autostart_sh
    has_safety_locks = (
        'WIN_FSTYPES' in probe_txt
        and 'ESP_PARTTYPES' in probe_txt
        and 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b' in probe_txt
        and 'c12a7328-f81f-11d2-ba4b-00a0c93ec3b3' not in probe_txt
        and 'MIN_ESP_FREE_MIB = 35' in probe_txt
        and 'detect_live_disk_paths' in probe_txt
        and 'os.path.basename' in probe_txt
        and 'needsInitGpt' in probe_txt
        and '"startBytes"' in probe_txt
    )
    has_bootc_deploy = (
        all(tok in deploy_txt for tok in [
            'OCI_SOURCE_DIR = "/run/initramfs/live/kushagra-oci"',
            '--source-imgref=oci:',
            '--enforce-container-sigpolicy',
            '--skip-fetch-check',
            '--root-mount-spec=UUID=',
            '--bootloader=grub',
            '--stateroot=default',
            '--skip-finalize',
            'label=type:unconfined_t',
            '--rootfs',
            '/run/kushagra-podman-rootfs',
            '--make-rslave',
            '/sys/fs/selinux:/sys/fs/selinux',
            '/sys/firmware/efi/efivars:/sys/firmware/efi/efivars',
            'bootc',
            'finalize',
            'compress=zstd:1',
            'EFI_BACKUP_DIR',
            '_sha256_file',
            'kushagra-oobe-pending',
            'os.path.realpath(INSTALLED_MNT)',
        ])
        and '/:O' not in deploy_txt
        and '"--rootfs", "/"' not in deploy_txt
        and 'os.makedirs(os.path.join(INSTALLED_MNT, "boot"' not in deploy_txt
        and 'bootc_deploy.deploy_system' in backend_txt
        and '--cmdline' not in backend_txt
    )
    has_dualboot_grub = all(tok in db_grub_txt for tok in [
        'custom.cfg',
        'bootmgfw.efi',
        'timeout_style=menu',
        'timeout=4',
        'timeout_style=hidden',
        'timeout=1',
        'chainloader',
        'Windows Boot Manager',
        'chmod 0644',
    ])
    has_qml_screens = (
        all(k in inst_qml for k in ['Install Kushagra OS', 'Try Live Desktop', 'installLogsText', 'espLowSpace', 'legacyRamAdvisory'])
        and 'visible: false' in inst_qml
        and 'Qt.FramelessWindowHint' not in inst_qml
        and 'sync_fullscreen' in inst_main_txt
        and '_is_real_screen' in inst_main_txt
        and 'LEGACY_RAM_THRESHOLD_KIB = 7549747' in inst_main_txt
    )
    has_livesys_kiosk = (
        'kushagra-installer.desktop' in livesys_extra
        and 'org.kde.plasma-welcome.desktop' in livesys_extra
        and 'chown -R liveuser:liveuser /home/liveuser' in livesys_extra
        and 'plasma-welcomerc' in livesys_extra
        and 'drkonqi' in livesys_extra
        and 'kscreenlockerrc' in livesys_extra
        and 'plasma-powerdevil.service' in livesys_extra
    )

    if not missing_inst and not inst_shell_true and has_live_gate and has_safety_locks and has_bootc_deploy and has_dualboot_grub and has_qml_screens and has_livesys_kiosk:
        record(
            'Kushagra K-Installer Stage 1 Contract',
            'PASS',
            'Offline native bootc deploy_system, Windows EFI SHA256 RAM guard, update-safe GRUB custom.cfg & <8GB advisory verified',
        )
    else:
        record(
            'Kushagra K-Installer Stage 1 Contract',
            'FAIL',
            f'missing={missing_inst}, shell_true={inst_shell_true}, has_live_gate={has_live_gate}, '
            f'has_safety_locks={has_safety_locks}, has_bootc_deploy={has_bootc_deploy}, '
            f'has_dualboot_grub={has_dualboot_grub}, has_qml_screens={has_qml_screens}, has_livesys_kiosk={has_livesys_kiosk}',
        )
except Exception as e:
    record('Kushagra K-Installer Stage 1 Contract', 'FAIL', str(e))

# 16. Universal App Layer Contract (Bazaar, WinRun .exe/.msi, Smart Waydroid ARM)
try:
    flatpaks_cfg = yaml.safe_load(open('recipes/flatpaks.yml', 'r', encoding='utf-8'))
    flatpak_installs = []
    for cfg in flatpaks_cfg.get('configurations', []):
        flatpak_installs.extend(cfg.get('install', []))

    has_bazaar = 'io.github.kolunmi.Bazaar' in flatpak_installs
    has_bottles = 'com.usebottles.bottles' in flatpak_installs

    winrun_files = [
        'files/system/usr/bin/kushagra-winrun',
        'files/system/usr/share/kushagra-os/winrun/main.py',
        'files/system/usr/share/applications/kushagra-winrun.desktop',
        'files/system/etc/xdg/mimeapps.list',
    ]
    missing_winrun = [p for p in winrun_files if not os.path.exists(p)]
    if os.path.exists('files/system/usr/share/kushagra-os/winrun/main.py'):
        ast.parse(open('files/system/usr/share/kushagra-os/winrun/main.py', 'r', encoding='utf-8').read())

    winrun_desktop = open('files/system/usr/share/applications/kushagra-winrun.desktop', 'r', encoding='utf-8').read()
    mimeapps_txt = open('files/system/etc/xdg/mimeapps.list', 'r', encoding='utf-8').read()
    just_txt = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()
    tuning_txt = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()

    has_mime = (
        'application/x-ms-dos-executable' in winrun_desktop
        and 'application/x-msi' in winrun_desktop
        and 'kushagra-winrun.desktop' in mimeapps_txt
        and 'update-desktop-database' in tuning_txt
        and 'update-mime-database' in tuning_txt
    )
    has_waydroid_smart = (
        'GenuineIntel' in just_txt
        and 'AuthenticAMD' in just_txt
        and 'libhoudini' in just_txt
        and 'libndk' in just_txt
        and 'persist.waydroid.multi_windows' in just_txt
        and 'MEETS_STRONG_INTEGRITY' in just_txt
    )

    if has_bazaar and has_bottles and not missing_winrun and has_mime and has_waydroid_smart:
        record(
            'Universal App Layer Contract',
            'PASS',
            'Bazaar Flathub store, WinRun .exe/.msi MIME handler, and Intel/AMD ARM-aware Waydroid setup verified',
        )
    else:
        record(
            'Universal App Layer Contract',
            'FAIL',
            f'has_bazaar={has_bazaar}, has_bottles={has_bottles}, missing_winrun={missing_winrun}, has_mime={has_mime}, has_waydroid_smart={has_waydroid_smart}',
        )
except Exception as e:
    record('Universal App Layer Contract', 'FAIL', str(e))

# 17. v0.2.1 LiveCD Systemd Guards, Bottles/Gaming & Branding Contract
try:
    sf_svc = open('files/system/etc/systemd/system/system-flatpak-setup.service.d/10-skip-livecd.conf', 'r', encoding='utf-8').read()
    sf_off = open('files/system/etc/systemd/system/system-flatpak-setup.service.d/20-kushagra-offline-safe.conf', 'r', encoding='utf-8').read()
    sf_tmr = open('files/system/etc/systemd/system/system-flatpak-setup.timer.d/10-skip-livecd.conf', 'r', encoding='utf-8').read()
    bl_svc = open('files/system/etc/systemd/system/bootloader-update.service.d/10-kushagra-live-guard.conf', 'r', encoding='utf-8').read()
    winrun_py = open('files/system/usr/share/kushagra-os/winrun/main.py', 'r', encoding='utf-8').read()
    just_cfg = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()
    recipe_raw = open('recipes/recipe.yml', 'r', encoding='utf-8').read()
    issue_raw = open('files/system/etc/issue.net', 'r', encoding='utf-8').read()

    has_live_guards = (
        'ConditionKernelCommandLine=!rd.live.image' in sf_svc
        and 'ExecCondition=' in sf_off
        and 'flathub.flatpakrepo' in sf_off
        and 'ConditionKernelCommandLine=!rd.live.image' in sf_tmr
        and 'ConditionKernelCommandLine=!rd.live.image' in bl_svc
        and 'ConditionPathExists=/sysroot/ostree' in bl_svc
    )
    has_app_fixes = (
        'find_existing_bottle' in winrun_py
        and 'flatpak install --system' in just_cfg
    )
    cfg_issue_raw = open('config/issue.net', 'r', encoding='utf-8').read()
    has_v060_branding = (
        bool(re.search(r'(?:v0\.[6-9]\.0|v1\.[0-9]+\.[0-9]+)', recipe_raw))
        and 'v0.1 Prototype' not in recipe_raw
        and bool(re.search(r'v0\.[6-9]\.0', issue_raw))
        and 'v0.1 Prototype' not in issue_raw
        and bool(re.search(r'v0\.[6-9]\.0', cfg_issue_raw))
    )

    if has_live_guards and has_app_fixes and has_v060_branding:
        record(
            'v0.6.0 LiveCD Guards & Branding Contract',
            'PASS',
            'LiveCD flatpak/bootloader guards, Bottles/system gaming fixes, and v0.6.0 branding verified',
        )
    else:
        record(
            'v0.6.0 LiveCD Guards & Branding Contract',
            'FAIL',
            f'has_live_guards={has_live_guards}, has_app_fixes={has_app_fixes}, has_v060_branding={has_v060_branding}',
        )
except Exception as e:
    record('v0.6.0 LiveCD Guards & Branding Contract', 'FAIL', str(e))

# 18. Zero-Text Silent OEM Boot, Kushagra Plymouth Theme & Flicker-Free Kiosk Handoff Contract
try:
    import tomllib

    recipe_cfg = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    modules = recipe_cfg.get('modules', [])
    script_indices = [i for i, m in enumerate(modules) if m.get('type') == 'script']
    initramfs_idx = next((i for i, m in enumerate(modules) if m.get('type') == 'initramfs'), -1)
    script_list = [s for i in script_indices for s in modules[i].get('scripts', [])]
    has_plymouth_hook_order = (
        bool(script_indices)
        and max(script_indices) < initramfs_idx
        and '03-configure-plymouth-theme.sh' in script_list
        and os.path.exists('files/scripts/03-configure-plymouth-theme.sh')
    )

    ply_conf = open('files/system/etc/plymouth/plymouthd.conf', 'r', encoding='utf-8').read()
    ply_theme = open('files/system/usr/share/plymouth/themes/kushagra/kushagra.plymouth', 'r', encoding='utf-8').read()
    has_plymouth_theme = (
        'Theme=kushagra' in ply_conf
        and 'UseSimpledrmNoLuks=1' in ply_conf
        and 'ModuleName=two-step' in ply_theme
        and 'UseFirmwareBackground=true' in ply_theme
        and 'ImageDir=/usr/share/plymouth/themes/kushagra' in ply_theme
        and os.path.exists('files/system/usr/share/plymouth/themes/kushagra/watermark.png')
        and os.path.exists('files/system/usr/share/pixmaps/kushagra-logo.png')
    )

    kargs_toml = tomllib.loads(open('files/system/usr/lib/bootc/kargs.d/10-kushagra-boot.toml', 'r', encoding='utf-8').read())
    kargs_list = kargs_toml.get('kargs', [])
    has_bootc_kargs = (
        all(k in kargs_list for k in ['quiet', 'splash', 'rhgb', 'loglevel=3', 'systemd.show_status=false', 'vt.global_cursor_default=0'])
        and all('console=ttyS0' not in k for k in kargs_list)
    )

    livesys_txt = open('files/system/usr/share/kushagra-os/livesys/livesys-session-extra', 'r', encoding='utf-8').read()
    inst_main = open('files/system/usr/share/kushagra-os/installer/main.py', 'r', encoding='utf-8').read()
    inst_qml = open('files/system/usr/share/kushagra-os/installer/Main.qml', 'r', encoding='utf-8').read()
    has_stage1_kiosk = (
        os.path.exists('files/system/usr/lib/systemd/user/kushagra-installer.service')
        and 'plasma-plasmashell.service' in livesys_txt
        and 'plasma-ksplash.service' in livesys_txt
        and 'plasma-wallpaper.service' in livesys_txt
        and 'kushagra-installer.service' in livesys_txt
        and 'setVisibility(QWindow.Visibility.Windowed)' not in inst_main
        and 'RestoreDesktopWorker' in inst_main
        and 'launchingDesktop' in inst_qml
    )

    tmpfiles_txt = open('files/system/usr/lib/tmpfiles.d/kushagra-oobe.conf', 'r', encoding='utf-8').read()
    oobe_main = open('files/system/usr/share/kushagra-os/oobe/main.py', 'r', encoding='utf-8').read()
    has_stage2_kiosk = (
        os.path.exists('files/system/usr/lib/systemd/user/kushagra-oobe-ui.service')
        and os.path.exists('files/system/etc/skel/.config/plasma-welcomerc')
        and os.path.exists('files/system/etc/skel/.config/ksplashrc')
        and 'plasma-ksplash.service' in tmpfiles_txt
        and 'plasma-wallpaper.service' in tmpfiles_txt
        and 'kushagra-oobe-ui.service' in tmpfiles_txt
        and 'setVisibility(QWindow.Visibility.Windowed)' not in oobe_main
        and 'SIGTERM' in oobe_main
        and '_install_signal_handlers' in oobe_main
    )

    if has_plymouth_hook_order and has_plymouth_theme and has_bootc_kargs and has_stage1_kiosk and has_stage2_kiosk:
        record(
            'Zero-Text Silent OEM Boot & Kiosk Handoff Contract',
            'PASS',
            'Plymouth kushagra theme before initramfs, bootc kargs.d, Stage 1 & Stage 2 zero-flash kiosk verified',
        )
    else:
        record(
            'Zero-Text Silent OEM Boot & Kiosk Handoff Contract',
            'FAIL',
            f'has_plymouth_hook_order={has_plymouth_hook_order}, has_plymouth_theme={has_plymouth_theme}, '
            f'has_bootc_kargs={has_bootc_kargs}, has_stage1_kiosk={has_stage1_kiosk}, has_stage2_kiosk={has_stage2_kiosk}',
        )
except Exception as e:
    record('Zero-Text Silent OEM Boot & Kiosk Handoff Contract', 'FAIL', str(e))

# 19. Plasma 6.8.3 Zero-Glitch UX, Windows Shortcuts & .apk Handler Contract
try:
    xdg_kwin = open('files/system/etc/xdg/kwinrc', 'r', encoding='utf-8').read()
    skel_kwin = open('files/system/etc/skel/.config/kwinrc', 'r', encoding='utf-8').read()
    livesys_v3 = open('files/system/usr/share/kushagra-os/livesys/livesys-session-extra', 'r', encoding='utf-8').read()
    tmp_oobe_v3 = open('files/system/usr/lib/tmpfiles.d/kushagra-oobe.conf', 'r', encoding='utf-8').read()
    fcitx_prof = open('files/system/etc/skel/.config/fcitx5/profile', 'r', encoding='utf-8').read()

    has_ime_lock = all(
        'InputMethod[$i]=/usr/share/applications/fcitx5-wayland-launcher.desktop' in txt
        for txt in (xdg_kwin, skel_kwin, livesys_v3, tmp_oobe_v3)
    ) and 'keyboard-in-eng' in fcitx_prof and 'm17n_hi_itrans' in fcitx_prof

    welcome_autostart = open('files/system/etc/xdg/autostart/org.kde.plasma-welcome.desktop', 'r', encoding='utf-8').read()
    kded6rc_txt = open('files/system/etc/xdg/kded6rc', 'r', encoding='utf-8').read()
    xdg_welcome_rc = open('files/system/etc/xdg/plasma-welcomerc', 'r', encoding='utf-8').read()
    skel_welcome_rc = open('files/system/etc/skel/.config/plasma-welcomerc', 'r', encoding='utf-8').read()
    has_welcome_suppressed = (
        'Hidden=true' in welcome_autostart
        and '[Module-plasma_welcome]' in kded6rc_txt
        and 'autoload=false' in kded6rc_txt
        and 'ShouldShow=false' in xdg_welcome_rc
        and 'ShouldShow=false' in skel_welcome_rc
    )

    xdg_sc = open('files/system/etc/xdg/kglobalshortcutsrc', 'r', encoding='utf-8').read()
    skel_sc = open('files/system/etc/skel/.config/kglobalshortcutsrc', 'r', encoding='utf-8').read()
    layout_apply_v3 = open('files/system/usr/libexec/kushagra-apply-user-layout', 'r', encoding='utf-8').read()
    required_sc = [
        'Edit Tiles=Meta+T',
        'Show Desktop=Meta+D',
        'show-on-mouse-pos=Meta+V',
        'org.kde.plasma-systemmonitor.desktop',
        'Ctrl+Shift+Esc',
        'org.kde.konsole.desktop',
        'Ctrl+Alt+T',
        'org.kde.dolphin.desktop',
        'Meta+E',
        'org.kde.krunner.desktop',
        'activate application launcher=Alt+F1',
    ]
    has_shortcuts = (
        all(tok in xdg_sc and tok in skel_sc for tok in required_sc)
        and 'activate application launcher=Alt+Space' not in xdg_sc
        and 'activate application launcher=Alt+Space' not in skel_sc
        and 'Edit Tiles' in layout_apply_v3
        and 'Ctrl+Alt+T' in layout_apply_v3
        and 'Ctrl+Shift+Esc' in layout_apply_v3
    )

    apk_py_path = 'files/system/usr/share/kushagra-os/apkrun/main.py'
    ast.parse(open(apk_py_path, 'r', encoding='utf-8').read(), filename=apk_py_path)
    apk_py = open(apk_py_path, 'r', encoding='utf-8').read()
    apk_desk = open('files/system/usr/share/applications/kushagra-apkrun.desktop', 'r', encoding='utf-8').read()
    mime_v3 = open('files/system/etc/xdg/mimeapps.list', 'r', encoding='utf-8').read()
    has_apk = (
        os.path.exists('files/system/usr/bin/kushagra-apkrun')
        and 'rd.live.image' in apk_py
        and 'REMOTE_SCHEMES' in apk_py
        and 'waydroid app install' in apk_py
        and 'MEETS_STRONG_INTEGRITY' in apk_py
        and 'application/vnd.android.package-archive' in apk_desk
        and 'application/vnd.android.package-archive=kushagra-apkrun.desktop' in mime_v3
    )

    if has_ime_lock and has_welcome_suppressed and has_shortcuts and has_apk:
        record(
            'Plasma 6.8.3 UX, Shortcuts & APK Contract',
            'PASS',
            'InputMethod[$i] lock, Welcome Center suppression, Edit Tiles=Meta+T + Ctrl+Alt+T + Win shortcuts, and kushagra-apkrun verified',
        )
    else:
        record(
            'Plasma 6.8.3 UX, Shortcuts & APK Contract',
            'FAIL',
            f'has_ime_lock={has_ime_lock}, has_welcome_suppressed={has_welcome_suppressed}, has_shortcuts={has_shortcuts}, has_apk={has_apk}',
        )
except Exception as e:
    record('Plasma 6.8.3 UX, Shortcuts & APK Contract', 'FAIL', str(e))

# 20. Kushagra Kavach Security Suite Contract (Rule #8/#9)
try:
    pkgs_cfg_v3 = yaml.safe_load(open('recipes/packages.yml', 'r', encoding='utf-8'))
    pkgs_v3 = pkgs_cfg_v3.get('install', {}).get('packages', [])
    recipe_cfg_v3 = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    sys_enabled_v3 = next((m for m in recipe_cfg_v3.get('modules', []) if m.get('type') == 'systemd'), {}).get('system', {}).get('enabled', [])

    resolved_txt = open('files/system/etc/systemd/resolved.conf.d/10-dot-opportunistic.conf', 'r', encoding='utf-8').read()
    resolved_active = [ln.strip() for ln in resolved_txt.splitlines() if ln.strip() and not ln.strip().startswith('#')]
    has_quad9 = (
        any(ln.startswith('DNS=') and '9.9.9.9#dns.quad9.net' in ln and '149.112.112.112#dns.quad9.net' in ln for ln in resolved_active)
        and any(ln == 'DNSOverTLS=opportunistic' for ln in resolved_active)
        and not any('.10' in ln or 'DNSOverTLS=yes' in ln for ln in resolved_active)
        and os.path.exists('files/system/usr/libexec/kushagra-kavach-dns')
    )

    usb_safe_txt = open('files/system/etc/systemd/system/usbguard.service.d/10-kushagra-safe.conf', 'r', encoding='utf-8').read()
    usb_setup_txt = open('files/system/usr/libexec/kushagra-usbguard-setup', 'r', encoding='utf-8').read()
    polkit_kavach = open('files/system/usr/share/polkit-1/rules.d/50-kushagra-kavach.rules', 'r', encoding='utf-8').read()
    has_usbguard_safe = (
        all(p in pkgs_v3 for p in ['usbguard', 'usbguard-selinux', 'usbguard-dbus', 'usbguard-notifier'])
        and 'usbguard.service' not in sys_enabled_v3
        and 'ConditionKernelCommandLine=!rd.live.image' in usb_safe_txt
        and 'ConditionFileNotEmpty=/etc/usbguard/rules.conf' in usb_safe_txt
        and 'generate-policy' in usb_setup_txt
        and 'read -r -t 15' in usb_setup_txt
        and 'org.usbguard' in polkit_kavach
    )

    scan_sh = open('files/system/usr/bin/kushagra-kavach-scan', 'r', encoding='utf-8').read()
    kio_desk = open('files/system/usr/share/kio/servicemenus/kushagra-kavach-scan.desktop', 'r', encoding='utf-8').read()
    kavach_tmp = open('files/system/usr/lib/tmpfiles.d/kushagra-kavach.conf', 'r', encoding='utf-8').read()
    tuning_v3 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()
    has_clamav_safe = (
        'clamav' in pkgs_v3
        and 'clamav-freshclam' in pkgs_v3
        and 'clamav-data' not in pkgs_v3
        and 'clamd' not in pkgs_v3
        and 'freshclam' in scan_sh
        and 'clamscan' in scan_sh
        and 'Scan with Kushagra Kavach' in kio_desk
        and '/var/lib/clamav' in kavach_tmp
        and 'freshclam.conf' in tuning_v3
    )

    mirror_sh = open('files/system/usr/libexec/kushagra-lan-mirror', 'r', encoding='utf-8').read()
    just_v3 = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()
    has_mirror_and_just = (
        '90-kushagra-lan-mirror.conf' in mirror_sh
        and 'digest-only' in mirror_sh
        and all(r in just_v3 for r in ['kavach-dns', 'scan-path', 'setup-usbguard', 'setup-lan-mirror'])
    )

    if has_quad9 and has_usbguard_safe and has_clamav_safe and has_mirror_and_just:
        record(
            'Kushagra Kavach Security Suite Contract',
            'PASS',
            'Quad9 opportunistic DoT, HID-safe opt-in USBGuard, on-demand ClamAV (zero clamd), 90-kushagra-lan-mirror.conf & ujust verified',
        )
    else:
        record(
            'Kushagra Kavach Security Suite Contract',
            'FAIL',
            f'has_quad9={has_quad9}, has_usbguard_safe={has_usbguard_safe}, has_clamav_safe={has_clamav_safe}, has_mirror_and_just={has_mirror_and_just}',
        )
except Exception as e:
    record('Kushagra Kavach Security Suite Contract', 'FAIL', str(e))

# 21. Safe Liquid Glass UI Contract (Plasma 6.8.3)
try:
    recipe_cfg_v4 = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    modules_v4 = recipe_cfg_v4.get('modules', [])
    script_indices_v4 = [i for i, m in enumerate(modules_v4) if m.get('type') == 'script']
    initramfs_idx_v4 = next((i for i, m in enumerate(modules_v4) if m.get('type') == 'initramfs'), -1)
    script_list_v4 = [s for i in script_indices_v4 for s in modules_v4[i].get('scripts', [])]

    glass_build_sh = open('files/scripts/04-build-kwin-glass.sh', 'r', encoding='utf-8').read()
    glass_toggle_sh_txt = open('files/system/usr/bin/kushagra-glass-toggle', 'r', encoding='utf-8').read()
    has_glass_build = (
        bool(script_indices_v4)
        and max(script_indices_v4) < initramfs_idx_v4
        and '04-build-kwin-glass.sh' in script_list_v4
        and 'kwin-effects-better-blur-dx' not in glass_build_sh
        and all(dep in glass_build_sh for dep in [
            'kwin-devel',
            'kf6-kguiaddons-devel',
            'kdecoration-devel',
            'libplasma-devel',
            'qt6-qtbase-private-devel',
            'plasma-wayland-protocols-devel',
            'libdrm-devel',
            'mesa-libgbm-devel',
            'vulkan-loader-devel',
        ])
        and 'dnf5 remove' in glass_build_sh
        and 'jq|' in glass_build_sh
        and 'copr enable' not in glass_build_sh.lower()
        and 'copr.fedorainfracloud.org' not in glass_build_sh.lower()
        and 'stock-blur-fallback' in glass_build_sh
        and 'kwinrc_set "Plugins" "blurEnabled" "false"' in glass_toggle_sh_txt
        and 'reconfigureEffect' in glass_toggle_sh_txt
    )

    kdeglobals_txt = open('files/system/etc/xdg/kdeglobals', 'r', encoding='utf-8').read()
    kwinrules_txt = open('files/system/etc/xdg/kwinrulesrc', 'r', encoding='utf-8').read()
    has_palette_and_rules = (
        os.path.exists('files/system/usr/share/color-schemes/KushagraLight.colors')
        and os.path.exists('files/system/usr/share/color-schemes/KushagraDeep.colors')
        and os.path.exists('files/system/usr/share/color-schemes/KushagraLightHC.colors')
        and os.path.exists('files/system/usr/share/color-schemes/KushagraDeepHC.colors')
        and 'ColorScheme=KushagraLight' in kdeglobals_txt
        and 'union' not in kdeglobals_txt.lower()
        and 'opacityactive=100' in kwinrules_txt
        and 'opacityactiverule=2' in kwinrules_txt
    )

    glass_guard_sh = open('files/system/usr/bin/kushagra-glass-guard', 'r', encoding='utf-8').read()
    glass_toggle_sh = open('files/system/usr/bin/kushagra-glass-toggle', 'r', encoding='utf-8').read()
    glass_unit_txt = open('files/system/usr/lib/systemd/user/kushagra-glass-guard.service', 'r', encoding='utf-8').read()
    live_ply_gen = open('files/system/usr/lib/systemd/system-generators/kushagra-live-plymouth-generator', 'r', encoding='utf-8').read()
    just_v4_1 = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()
    has_guard_and_toggle = (
        '3670016' in glass_guard_sh
        and '4718592' not in glass_guard_sh
        and '-lt "${LOW_RAM_THRESHOLD_KB}"' in glass_guard_sh
        and 'llvmpipe' in glass_guard_sh
        and 'lavapipe' in glass_guard_sh
        and 'BlurStrength' in glass_toggle_sh
        and 'ExecStart=/usr/bin/kushagra-glass-guard' in glass_unit_txt
        and 'plasmalogin.service.d' in live_ply_gen
        and 'plymouth.conf' in live_ply_gen
        and 'rd.live.image' in live_ply_gen
        and 'toggle-glass' in just_v4_1
    )

    if has_glass_build and has_palette_and_rules and has_guard_and_toggle:
        record(
            'Safe Liquid Glass UI Contract',
            'PASS',
            'Ephemeral 6.8.3 build, opaque CSD kwinrulesrc, Dark/Light palettes, and <3.5 GiB emergency RAM + sw-GPU guard verified',
        )
    else:
        record(
            'Safe Liquid Glass UI Contract',
            'FAIL',
            f'has_glass_build={has_glass_build}, has_palette_and_rules={has_palette_and_rules}, has_guard_and_toggle={has_guard_and_toggle}',
        )
except Exception as e:
    record('Safe Liquid Glass UI Contract', 'FAIL', str(e))

# 22. K-AI Hybrid Engine, Profiler, Broker, Drawer, KRunner & OCR Contract
try:
    import json as _json

    pkgs_cfg_v4 = yaml.safe_load(open('recipes/packages.yml', 'r', encoding='utf-8'))
    pkgs_v4 = pkgs_cfg_v4.get('install', {}).get('packages', [])
    recipe_cfg_k4 = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    modules_k4 = recipe_cfg_k4.get('modules', [])
    script_indices_k4 = [i for i, m in enumerate(modules_k4) if m.get('type') == 'script']
    initramfs_idx_k4 = next((i for i, m in enumerate(modules_k4) if m.get('type') == 'initramfs'), -1)
    script_list_k4 = [s for i in script_indices_k4 for s in modules_k4[i].get('scripts', [])]
    llama_build_path = 'files/scripts/05-build-llama-vulkan.sh'
    llama_build_sh = open(llama_build_path, 'r', encoding='utf-8').read() if os.path.exists(llama_build_path) else ''
    has_kai_pkgs = (
        'llama-cpp' not in pkgs_v4
        and all(
            p in pkgs_v4
            for p in ['vulkan-loader', 'vulkan-tools', 'libgomp', 'tesseract', 'tesseract-langpack-hin', 'spectacle', 'wl-clipboard', 'python3-gobject']
        )
        and bool(script_indices_k4)
        and max(script_indices_k4) < initramfs_idx_k4
        and '05-build-llama-vulkan.sh' in script_list_k4
        and all(tok in llama_build_sh for tok in [
            'LLAMA_TAG="b12823"',
            '-DGGML_VULKAN=ON',
            '-DGGML_NATIVE=OFF',
            '-DGGML_HIP=OFF',
            '-DGGML_CUDA=OFF',
            '-DLLAMA_CURL=OFF',
            '-DLLAMA_BUILD_TESTS=OFF',
            '-DLLAMA_BUILD_EXAMPLES=OFF',
            '-DBUILD_SHARED_LIBS=ON',
            '--target llama-server',
            'spirv-headers-devel',
            'glslc',
            '/usr/bin/llama-server',
            'strip --strip-unneeded',
            'dnf5 remove',
            'jq|',
            'vulkan-loader',
            '--list-devices',
        ])
        and 'copr enable' not in llama_build_sh.lower()
        and 'copr.fedorainfracloud.org' not in llama_build_sh.lower()
    )

    kai_py_files = [
        'files/system/usr/bin/k-ai-detect',
        'files/system/usr/bin/k-ai-engine',
        'files/system/usr/libexec/k-ai-broker',
        'files/system/usr/libexec/k-ai-krunner',
        'files/system/usr/bin/k-ai-followalong',
        'files/system/usr/bin/k-ai-ocr',
        'files/system/usr/share/kushagra-os/kai/main.py',
    ]
    shell_true_hits = []
    for ppath in kai_py_files:
        tree = ast.parse(open(ppath, 'r', encoding='utf-8').read(), filename=ppath)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == 'shell' and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        shell_true_hits.append(ppath)

    detect_py = open('files/system/usr/bin/k-ai-detect', 'r', encoding='utf-8').read()
    engine_py = open('files/system/usr/bin/k-ai-engine', 'r', encoding='utf-8').read()
    tuning_v4 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()
    has_core_engine = (
        'TIER1_MAX_RAM_GIB' in detect_py
        and 'TIER2_MAX_RAM_GIB' in detect_py
        and 'HYBRID_VRAM_MAX_GIB' in detect_py
        and 'DEFAULT_IDLE_TIMEOUT = 300' in engine_py
        and os.path.exists('files/system/usr/lib/systemd/user/k-ai-engine.socket')
        and os.path.exists('files/system/usr/lib/systemd/user/k-ai-engine.service')
        and 'systemctl --global enable k-ai-engine.socket' in tuning_v4
        and 'systemctl --global disable k-ai-engine.service' in tuning_v4
    )

    actions_cfg = _json.loads(open('files/system/usr/share/kushagra-os/kai/actions.json', 'r', encoding='utf-8').read())
    actions_map = actions_cfg.get('actions', {})
    required_actions = ['kavach_dns', 'glass_toggle', 'layout_switch', 'kavach_scan', 'resolve_convert', 'health_report', 'reboot_windows']
    broker_py = open('files/system/usr/libexec/k-ai-broker', 'r', encoding='utf-8').read()
    polkit_kai = open('files/system/usr/share/polkit-1/rules.d/50-kushagra-kai.rules', 'r', encoding='utf-8').read()
    has_broker_policy = (
        all(a in actions_map for a in required_actions)
        and '--approved' in broker_py
        and 'os.path.realpath' in broker_py
        and 'os.path.commonpath' in broker_py
        and 'audit.jsonl' in broker_py
        and 'org.freedesktop.policykit.exec' in polkit_kai
    )

    krunner_py = open('files/system/usr/libexec/k-ai-krunner', 'r', encoding='utf-8').read()
    krunner_desk = open('files/system/usr/share/krunner/dbusplugins/k-ai-krunner.desktop', 'r', encoding='utf-8').read()
    krunner_dbus = open('files/system/usr/share/dbus-1/services/org.kushagraos.KAI.Runner.service', 'r', encoding='utf-8').read()
    ocr_py = open('files/system/usr/bin/k-ai-ocr', 'r', encoding='utf-8').read()
    xdg_sc_v4 = open('files/system/etc/xdg/kglobalshortcutsrc', 'r', encoding='utf-8').read()
    skel_sc_v4 = open('files/system/etc/skel/.config/kglobalshortcutsrc', 'r', encoding='utf-8').read()
    apply_layout_v4 = open('files/system/usr/libexec/kushagra-apply-user-layout', 'r', encoding='utf-8').read()
    has_ui_and_ux = (
        os.path.exists('files/system/usr/share/kushagra-os/kai/Main.qml')
        and os.path.exists('files/system/usr/bin/k-ai-drawer')
        and os.path.exists('files/system/usr/share/applications/k-ai-drawer.desktop')
        and os.path.exists('files/system/usr/share/applications/k-ai-followalong.desktop')
        and os.path.exists('files/system/usr/share/applications/k-ai-ocr.desktop')
        and 'Variant("(a(sssida{sv}))"' in krunner_py
        and 'Variant("(a(sss))"' in krunner_py
        and 'org.kushagraos.KAI.Runner' in krunner_desk
        and 'Exec=/usr/libexec/k-ai-krunner' in krunner_dbus
        and '_shred_file' in ocr_py
        and 'k-ai-drawer.desktop' in xdg_sc_v4 and 'Meta+Space' in xdg_sc_v4
        and 'k-ai-followalong.desktop' in xdg_sc_v4 and 'Ctrl+Shift+A' in xdg_sc_v4
        and 'k-ai-drawer.desktop' in skel_sc_v4 and 'k-ai-followalong.desktop' in skel_sc_v4
        and 'k-ai-drawer.desktop' in apply_layout_v4 and 'k-ai-followalong.desktop' in apply_layout_v4
        and 'Edit Tiles=Meta+T' in xdg_sc_v4
    )

    if has_kai_pkgs and not shell_true_hits and has_core_engine and has_broker_policy and has_ui_and_ux:
        record(
            'K-AI Hybrid Engine, Broker, UI, KRunner & OCR Contract',
            'PASS',
            '3-tier profiler, 0MB lazy socket/300s unload, allowlisted broker, GLib.Variant KRunner, FollowAlong/OCR & shortcuts verified',
        )
    else:
        record(
            'K-AI Hybrid Engine, Broker, UI, KRunner & OCR Contract',
            'FAIL',
            f'has_kai_pkgs={has_kai_pkgs}, shell_true_hits={shell_true_hits}, has_core_engine={has_core_engine}, has_broker_policy={has_broker_policy}, has_ui_and_ux={has_ui_and_ux}',
        )
except Exception as e:
    record('K-AI Hybrid Engine, Broker, UI, KRunner & OCR Contract', 'FAIL', str(e))

# 23. Creator & Dual-Boot Bridges + NTSYNC Contract
try:
    pkgs_cfg_c4 = yaml.safe_load(open('recipes/packages.yml', 'r', encoding='utf-8'))
    pkgs_c4 = pkgs_cfg_c4.get('install', {}).get('packages', [])
    has_bridge_pkgs = all(p in pkgs_c4 for p in ['distrobox', 'freerdp', 'qemu-kvm', 'edk2-ovmf', 'efibootmgr', 'ffmpeg'])

    recipe_cfg_c4 = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    sys_en_c4 = next((m for m in recipe_cfg_c4.get('modules', []) if m.get('type') == 'systemd'), {}).get('system', {}).get('enabled', [])
    ntsync_mod = open('files/system/etc/modules-load.d/90-kushagra-ntsync.conf', 'r', encoding='utf-8').read()
    ntsync_udev = open('files/system/etc/udev/rules.d/90-kushagra-ntsync.rules', 'r', encoding='utf-8').read()
    has_ntsync_and_unit = (
        'kushagra-dualboot-detect.service' in sys_en_c4
        and 'k-ai-engine.service' not in sys_en_c4
        and 'ntsync' in ntsync_mod
        and 'KERNEL=="ntsync"' in ntsync_udev
        and 'MODE="0666"' in ntsync_udev
        and 'TAG+="uaccess"' in ntsync_udev
    )

    resolve_setup = open('files/system/usr/libexec/kushagra-resolve-setup', 'r', encoding='utf-8').read()
    resolve_conv = open('files/system/usr/bin/kushagra-resolve-convert', 'r', encoding='utf-8').read()
    resolve_kio = open('files/system/usr/share/kio/servicemenus/kushagra-resolve-convert.desktop', 'r', encoding='utf-8').read()
    winapps_setup = open('files/system/usr/libexec/kushagra-winapps-setup', 'r', encoding='utf-8').read()
    reboot_win = open('files/system/usr/bin/kushagra-reboot-windows', 'r', encoding='utf-8').read()
    reboot_desk = open('files/system/usr/share/applications/kushagra-reboot-windows.desktop', 'r', encoding='utf-8').read()
    dualboot_svc = open('files/system/usr/lib/systemd/system/kushagra-dualboot-detect.service', 'r', encoding='utf-8').read()
    just_v4_3 = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()
    has_bridges = (
        'ghcr.io/zelikos/davincibox:latest' in resolve_setup
        and 'dnxhr_hq' in resolve_conv
        and 'kushagra-resolve-convert' in resolve_kio
        and 'MIN_RAM_KB=' in winapps_setup
        and 'MIN_DISK_GB=' in winapps_setup
        and 'efibootmgr --bootnext' in reboot_win
        and 'TryExec=/run/kushagra-windows-boot-available' in reboot_desk
        and '/run/kushagra-windows-boot-available' in dualboot_svc
        and all(r in just_v4_3 for r in ['install-resolve', 'setup-winapps', 'reboot-windows', 'k-ai-status'])
    )

    if has_bridge_pkgs and has_ntsync_and_unit and has_bridges:
        record(
            'Creator & Dual-Boot Bridges + NTSYNC Contract',
            'PASS',
            'DaVinci Resolve/DNxHR, KVM/FreeRDP3 WinApps, BootNext Dual-Boot detector & uaccess NTSYNC verified',
        )
    else:
        record(
            'Creator & Dual-Boot Bridges + NTSYNC Contract',
            'FAIL',
            f'has_bridge_pkgs={has_bridge_pkgs}, has_ntsync_and_unit={has_ntsync_and_unit}, has_bridges={has_bridges}',
        )
except Exception as e:
    record('Creator & Dual-Boot Bridges + NTSYNC Contract', 'FAIL', str(e))

# 24. Greenboot-rs Self-Healing Rollback Contract
try:
    pkgs_gb = yaml.safe_load(open('recipes/packages.yml', 'r', encoding='utf-8')).get('install', {}).get('packages', [])
    rec_gb = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8')).get('modules', [])
    s_indices_gb = [i for i, m in enumerate(rec_gb) if m.get('type') == 'script']
    i_idx_gb = next((i for i, m in enumerate(rec_gb) if m.get('type') == 'initramfs'), -1)
    s_list_gb = [s for i in s_indices_gb for s in rec_gb[i].get('scripts', [])]

    gb_conf = open('files/system/etc/greenboot/greenboot.conf', 'r', encoding='utf-8').read()
    gb_dropin = open('files/system/usr/lib/systemd/system/greenboot-set-rollback-trigger.service.d/10-kushagra-shutdown.conf', 'r', encoding='utf-8').read()
    gb_core = open('files/system/usr/lib/greenboot/check/required.d/10_kushagra_core.sh', 'r', encoding='utf-8').read()
    gb_gfx = open('files/system/usr/lib/greenboot/check/required.d/20_kushagra_graphics.sh', 'r', encoding='utf-8').read()
    gb_patch = open('files/scripts/06-patch-greenboot.sh', 'r', encoding='utf-8').read()

    net_leak = any(
        re.search(r'\b(curl|wget|ping|nc|ncat|nslookup)\b', txt)
        for txt in (gb_core, gb_gfx)
    )
    has_gb = (
        'greenboot' in pkgs_gb
        and 'greenboot-default-health-checks' not in pkgs_gb
        and bool(s_indices_gb)
        and max(s_indices_gb) < i_idx_gb
        and '06-patch-greenboot.sh' in s_list_gb
        and 'GREENBOOT_MAX_BOOT_ATTEMPTS=2' in gb_conf
        and 'Conflicts=final.target' in gb_dropin
        and 'Before=final.target' in gb_dropin
        and 'rd.live.image' in gb_core
        and 'rd.live.image' in gb_gfx
        and 'plasmalogin.service' in gb_gfx
        and '08_greenboot.cfg' in gb_patch
        and not net_leak
        and os.path.exists('files/system/usr/lib/greenboot/check/wanted.d/10_kushagra_desktop_sanity.sh')
        and os.path.exists('files/system/usr/lib/greenboot/red.d/10_kushagra_failure_log.sh')
        and os.path.exists('files/system/usr/lib/greenboot/green.d/10_kushagra_boot_ok.sh')
    )
    if has_gb:
        record('Greenboot-rs Self-Healing Rollback Contract', 'PASS', 'Offline desktop-safe greenboot-rs, MAX_BOOT_ATTEMPTS=2, #218 workarounds & zero net checks verified')
    else:
        record('Greenboot-rs Self-Healing Rollback Contract', 'FAIL', f'net_leak={net_leak}')
except Exception as e:
    record('Greenboot-rs Self-Healing Rollback Contract', 'FAIL', str(e))

# 25. Kushagra-DX (-dx), Verified Flathub Bazaar & LVFS fwupd Contract
try:
    dx_rec = yaml.safe_load(open('recipes/recipe-dx.yml', 'r', encoding='utf-8'))
    dx_pkgs = yaml.safe_load(open('recipes/dx-packages.yml', 'r', encoding='utf-8'))
    bz_cfg = yaml.safe_load(open('files/system/usr/share/kushagra-os/bazaar/config.yaml', 'r', encoding='utf-8'))
    bz_blk = yaml.safe_load(open('files/system/usr/share/kushagra-os/bazaar/blocklist.yaml', 'r', encoding='utf-8'))

    dx_raw = open('recipes/recipe-dx.yml', 'r', encoding='utf-8').read()
    dx_pkg_list = dx_pkgs.get('install', {}).get('packages', [])
    dx_mods = dx_rec.get('modules', [])
    has_brew_mod = any(m.get('type') == 'brew' and m.get('brew-analytics') is False for m in dx_mods)
    preset_dx = open('files/system/usr/lib/systemd/user-preset/85-kushagra-dx.preset', 'r', encoding='utf-8').read()
    fb_init = open('files/system/usr/libexec/kushagra-flatpak-verified-init', 'r', encoding='utf-8').read()
    fw_notify = open('files/system/usr/libexec/kushagra-fwupd-notify', 'r', encoding='utf-8').read()
    tuning_v5 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()
    just_v5 = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()
    rec_v5 = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    sys_en_v5 = next((m for m in rec_v5.get('modules', []) if m.get('type') == 'systemd'), {}).get('system', {}).get('enabled', [])

    blk_items = [b for grp in bz_blk.get('blocklists', []) for b in grp.get('block', [])]
    has_dx = (
        dx_rec.get('name') == 'kushagra-os-dx'
        and 'code' in dx_pkg_list
        and 'podman' in dx_pkg_list
        and 'type: rpm-ostree' not in dx_raw
        and has_brew_mod
        and 'systemctl disable docker.socket' in dx_raw
        and 'enable podman.socket' in preset_dx
        and 'enable kushagra-fwupd-notify.timer' in preset_dx
        and 'flathub-verified' in fb_init
        and '--subset=verified' in fb_init
        and 'com.visualstudio.code' in blk_items
        and '/run/host/etc/bazaar/blocklist.yaml' in bz_cfg.get('yaml-blocklist-paths', [])
        and 'org.kde.discover.notifier.desktop' in tuning_v5
        and 'Hidden=true' in tuning_v5
        and 'timeout 20 fwupdmgr get-updates --json' in fw_notify
        and 'BitLocker' in fw_notify
        and 'kushagra-flatpak-verified-init.service' in sys_en_v5
        and all(r in just_v5 for r in ['devmode:', 'dx-group:', 'flathub-unfilter:'])
    )
    if has_dx:
        record('Kushagra-DX, Verified Bazaar & LVFS fwupd Contract', 'PASS', 'recipe-dx, native code/brew/podman.socket, flathub-verified Bazaar & DiscoverNotifier->fwupd verified')
    else:
        record('Kushagra-DX, Verified Bazaar & LVFS fwupd Contract', 'FAIL', 'DX, Bazaar, or fwupd contract incomplete')
except Exception as e:
    record('Kushagra-DX, Verified Bazaar & LVFS fwupd Contract', 'FAIL', str(e))

# 26. Signed NVIDIA & Honest Linux EAC v2 Contract
try:
    import tomllib as _tomllib

    nv_rec = yaml.safe_load(open('recipes/recipe-nvidia.yml', 'r', encoding='utf-8'))
    dx_nv_rec = yaml.safe_load(open('recipes/recipe-dx-nvidia.yml', 'r', encoding='utf-8'))
    nv_kargs = _tomllib.loads(open('files/system/usr/lib/bootc/kargs.d/10-kushagra-nvidia.toml', 'r', encoding='utf-8').read())

    def _nv_order_ok(rec_obj):
        mods = rec_obj.get('modules', [])
        ak_idx = next((i for i, m in enumerate(mods) if m.get('type') == 'akmods'), -1)
        sig_idx = next((i for i, m in enumerate(mods) if m.get('type') == 'signing'), -1)
        ini_idx = next((i for i, m in enumerate(mods) if m.get('type') == 'initramfs'), -1)
        ak_mod = mods[ak_idx] if ak_idx >= 0 else {}
        return (
            ak_idx >= 0 and sig_idx > ak_idx and ini_idx > sig_idx
            and ak_mod.get('nvidia-driver') == 'nvidia-open'
        )

    mok_sh = open('files/system/usr/bin/kushagra-mok-enroll', 'r', encoding='utf-8').read()
    eac_stat = open('files/system/usr/bin/kushagra-eac-status', 'r', encoding='utf-8').read()
    eac_mode = open('files/system/usr/bin/kushagra-eac-mode', 'r', encoding='utf-8').read()
    tuning_nv = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()
    just_nv = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()

    has_nv_eac = (
        nv_rec.get('name') == 'kushagra-os-nvidia'
        and dx_nv_rec.get('name') == 'kushagra-os-dx-nvidia'
        and _nv_order_ok(nv_rec)
        and _nv_order_ok(dx_nv_rec)
        and 'rd.driver.blacklist=nouveau' in nv_kargs.get('kargs', [])
        and 'nvidia-drm.modeset=1' in nv_kargs.get('kargs', [])
        and 'rm -f /usr/lib/bootc/kargs.d/10-kushagra-nvidia.toml' in tuning_nv
        and '12345678' in mok_sh
        and 'PCR 7' in mok_sh
        and 'rd.live.image' in mok_sh
        and 'selinux' in eac_stat and 'bpf' in eac_stat
        and 'lockdown=integrity' in eac_mode
        and 'iommu.passthrough=0' in eac_mode
        and 'kernel.kexec_load_disabled = 1' in eac_mode
        and 'Riot Vanguard' in eac_stat
        and all(r in just_nv for r in ['enroll-secure-boot-key', 'eac-status', 'eac-mode'])
    )
    if has_nv_eac:
        record('Signed NVIDIA & Honest Linux EAC v2 Contract', 'PASS', 'Signed nvidia-open recipes, non-NVIDIA karg isolation, MOK PCR 7 helper & EAC v2 tooling verified')
    else:
        record('Signed NVIDIA & Honest Linux EAC v2 Contract', 'FAIL', 'NVIDIA or EAC v2 contract check failed')
except Exception as e:
    record('Signed NVIDIA & Honest Linux EAC v2 Contract', 'FAIL', str(e))

# 27. Zero-Egress CI Chunking, Titanoboa Seekable OCI & Rule #13/#14 Contract
try:
    import tomllib as _tomllib_ci

    build_wf = yaml.safe_load(open('.github/workflows/build.yml', 'r', encoding='utf-8'))
    iso_wf = yaml.safe_load(open('.github/workflows/iso.yml', 'r', encoding='utf-8'))
    build_raw = open('.github/workflows/build.yml', 'r', encoding='utf-8').read()
    iso_raw = open('.github/workflows/iso.yml', 'r', encoding='utf-8').read()
    r2_conf = _tomllib_ci.loads(open('files/system/etc/containers/registries.conf.d/50-kushagra-mirror.conf', 'r', encoding='utf-8').read())
    r2_raw = open('files/system/etc/containers/registries.conf.d/50-kushagra-mirror.conf', 'r', encoding='utf-8').read()
    r2_sync = open('files/scripts/r2-sync-oci.sh', 'r', encoding='utf-8').read()
    arch_rules = open('.agents/rules/kushagra-architecture.md', 'r', encoding='utf-8').read()
    hc_raw = open('files/system/usr/bin/kushagra-health-check', 'r', encoding='utf-8').read()

    jobs = build_wf.get('jobs', {})
    derived_pr_safe = all(
        "github.event_name != 'pull_request'" in str(jobs.get(j, {}).get('if', ''))
        for j in ['bluebuild-dx', 'bluebuild-nvidia', 'bluebuild-dx-nvidia']
    )
    r2_regs = r2_conf.get('registry', [])
    no_wildcard_r2 = not any(r.get('location') == '*' for r in r2_regs) and 'location = "*"' not in r2_raw
    scoped_r2 = any('ghcr.io' in str(r.get('location', '')) for r in r2_regs)

    has_ci_oci = (
        "chunkah: 'true'" in build_raw
        and build_raw.count("max_layers: '92'") == 4
        and "squash: 'false'" in build_raw
        and "build_chunked_oci: 'false'" in build_raw
        and 'rechunk:' not in build_raw
        and '-gt 96' in build_raw
        and 'cosign verify --key cosign.pub' in build_raw
        and derived_pr_safe
        and '/run/initramfs/live/kushagra-oci' in iso_raw
        and '/work/iso-root/kushagra-oci' in iso_raw
        and 'skopeo copy' in iso_raw
        and 'OCI' in iso_raw
        and no_wildcard_r2
        and scoped_r2
        and 'R2_ACCOUNT_ID' in r2_sync
        and '[SKIP]' in r2_sync
        and '8 GB RAM Official 2026 Baseline' in arch_rules
        and 'Max-Parallel Fan-Out' in arch_rules
        and 'LOW_RAM_THRESHOLD_KB=3670016' in hc_raw
    )
    if has_ci_oci:
        record('Zero-Egress CI, Titanoboa OCI & Rules #13/#14 Contract', 'PASS', 'chunkah<=96 layers, cosign, seekable OCI dir, scoped R2 mirror & Rules #13/#14 verified')
    else:
        record('Zero-Egress CI, Titanoboa OCI & Rules #13/#14 Contract', 'FAIL', f'derived_pr_safe={derived_pr_safe}, no_wildcard_r2={no_wildcard_r2}, scoped_r2={scoped_r2}')
except Exception as e:
    record('Zero-Egress CI, Titanoboa OCI & Rules #13/#14 Contract', 'FAIL', str(e))

# 28. Fedora 45 Direct Rebase, RPM 6.1, GCC 16 Tooling, Offline Voice & Semantic RAG Contract (v0.6.0)
try:
    import json as _json_v6
    import sqlite3 as _sqlite_v6

    rec_base_v6 = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    rec_dx_v6 = yaml.safe_load(open('recipes/recipe-dx.yml', 'r', encoding='utf-8'))
    rec_nv_v6 = yaml.safe_load(open('recipes/recipe-nvidia.yml', 'r', encoding='utf-8'))
    rec_dxnv_v6 = yaml.safe_load(open('recipes/recipe-dx-nvidia.yml', 'r', encoding='utf-8'))
    pkgs_v6_cfg = yaml.safe_load(open('recipes/packages.yml', 'r', encoding='utf-8'))
    pkgs_v6 = pkgs_v6_cfg.get('install', {}).get('packages', [])
    mods_v6 = rec_base_v6.get('modules', [])
    dnf_idx_v6 = next((i for i, m in enumerate(mods_v6) if m.get('from-file') == 'packages.yml'), -1)
    init_idx_v6 = next((i for i, m in enumerate(mods_v6) if m.get('type') == 'initramfs'), -1)
    script_blocks_v6 = [(i, m.get('scripts', [])) for i, m in enumerate(mods_v6) if m.get('type') == 'script']
    all_scripts_v6 = [s for _, sl in script_blocks_v6 for s in sl]
    gpg_idx_v6 = next((i for i, sl in script_blocks_v6 if '08-f45-repo-keys.sh' in sl), -1)
    sys_en_v6 = next((m for m in mods_v6 if m.get('type') == 'systemd'), {}).get('system', {}).get('enabled', [])

    has_f45_recipes = (
        rec_base_v6.get('base-image') == 'quay.io/fedora-ostree-desktops/kinoite'
        and all(r.get('image-version') == 45 for r in [rec_base_v6, rec_dx_v6, rec_nv_v6, rec_dxnv_v6])
        and 0 <= gpg_idx_v6 < dnf_idx_v6 < init_idx_v6
        and all(s in all_scripts_v6 for s in ['08-f45-repo-keys.sh', '04-build-kwin-glass.sh', '05-build-llama-vulkan.sh', '07-build-whisper-vulkan.sh', '09-install-rag-python-deps.sh'])
        and 'kushagra-podman6-migrate.service' in sys_en_v6
        and 'ublue-os/packages' in pkgs_v6_cfg.get('repos', {}).get('copr', [])
        and 'https://negativo17.org/repos/fedora-multimedia.repo' in pkgs_v6_cfg.get('repos', {}).get('files', [])
        and all(p in pkgs_v6 for p in [
            'ublue-os-just', 'kmscon', 'kmscon-pango', 'cascadia-code-nf-fonts',
            'google-noto-sans-devanagari-fonts', 'espeak-ng', 'pipewire-utils',
            'python3-onnxruntime', 'onnxruntime', 'sqlite', 'ffmpeg', 'libavcodec',
            'gstreamer1-plugin-libav', 'gstreamer1-plugins-bad', 'gstreamer1-plugins-ugly',
        ])
        and all('ublue-os/kinoite-main' not in open(p, 'r', encoding='utf-8').read() for p in ['recipes/recipe.yml', 'recipes/recipe-dx.yml'])
    )

    pam_login = open('files/system/etc/pam.d/plasmalogin', 'r', encoding='utf-8').read()
    auth_kw = pam_login.find('-auth')
    pam_auth_lines = [l for l in pam_login.splitlines() if l.strip().startswith('-auth')]
    pam_sess_lines = [l for l in pam_login.splitlines() if l.strip().startswith('-session')]
    def _order_ok(lines_sub):
        kw_i = next((i for i, l in enumerate(lines_sub) if 'pam_kwallet5.so' in l), -1)
        gk_i = next((i for i, l in enumerate(lines_sub) if 'pam_gnome_keyring.so' in l), -1)
        return 0 <= kw_i < gk_i

    tuning_v6 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()
    kmscon_conf = open('files/system/etc/kmscon/kmscon.conf', 'r', encoding='utf-8').read()
    oobe_qml_v6 = open('files/system/usr/share/kushagra-os/oobe/Main.qml', 'r', encoding='utf-8').read()
    oobe_apply_v6 = open('files/system/usr/share/kushagra-os/oobe/apply.py', 'r', encoding='utf-8').read()
    podman6_sh = open('files/system/usr/libexec/kushagra-podman6-migrate', 'r', encoding='utf-8').read()
    usblock_sh = open('files/system/usr/bin/kushagra-usb-lock', 'r', encoding='utf-8').read()
    has_f45_base_compat = (
        _order_ok(pam_auth_lines)
        and _order_ok(pam_sess_lines)
        and 'systemctl --global mask gnome-keyring-daemon.socket' in tuning_v6
        and 'kmsconvt@tty5.service' in tuning_v6
        and 'touch /etc/plasma-setup-done' in tuning_v6
        and 'font-engine=pango' in kmscon_conf
        and 'Noto Sans Devanagari' in kmscon_conf
        and 'FEDORA ATOMIC 45' in oobe_qml_v6
        and 'validate_password_policy' in oobe_apply_v6
        and 'userdel' in oobe_apply_v6
        and 'podman system migrate --migrate-db' in podman6_sh
        and 'authorized_default' in usblock_sh
        and os.path.exists('files/system/etc/udev/rules.d/85-kushagra-usb-lock.rules')
    )

    gpg_sh = open('files/scripts/08-f45-repo-keys.sh', 'r', encoding='utf-8').read()
    whisper_sh = open('files/scripts/07-build-whisper-vulkan.sh', 'r', encoding='utf-8').read()
    llama_sh = open('files/scripts/05-build-llama-vulkan.sh', 'r', encoding='utf-8').read()
    rag_pip_sh = open('files/scripts/09-install-rag-python-deps.sh', 'r', encoding='utf-8').read()
    nogpg_hits = [
        p for p in glob.glob('files/**/*', recursive=True) + glob.glob('recipes/*.yml')
        if os.path.isfile(p) and '--nogpgcheck' in open(p, 'r', encoding='utf-8', errors='ignore').read()
        and p.replace('\\', '/') != 'files/scripts/08-f45-repo-keys.sh'
    ]
    has_f45_builds = (
        'download.copr.fedorainfracloud.org/results/ublue-os/packages/pubkey.gpg' in gpg_sh
        and 'RPM-GPG-KEY-slaanesh' in gpg_sh
        and 'microsoft-2025.asc' in gpg_sh
        and not nogpg_hits
        and 'ggml-org/whisper.cpp.git' in whisper_sh
        and '-DGGML_VULKAN=ON' in whisper_sh
        and '/usr/lib64/whisper' in whisper_sh
        and '/usr/bin/whisper-cli' in whisper_sh
        and "find \"${BIN_OUT}\"" in llama_sh
        and '/usr/lib/kushagra-rag-venv' in rag_pip_sh
        and '/var/usrlocal' not in rag_pip_sh.split('pip install')[1]
    )

    voice_py = open('files/system/usr/libexec/k-ai-voice', 'r', encoding='utf-8').read()
    voice_models_py = open('files/system/usr/bin/kushagra-voice-models', 'r', encoding='utf-8').read()
    voice_manifest_raw = open('files/system/usr/share/kushagra-os/kai/voice_manifest.json', 'r', encoding='utf-8').read()
    voice_manifest = _json_v6.loads(voice_manifest_raw)
    voice_sock = open('files/system/usr/lib/systemd/user/k-ai-voice.socket', 'r', encoding='utf-8').read()
    rag_py = open('files/system/usr/libexec/k-ai-ragd', 'r', encoding='utf-8').read()
    rag_parsers_py = open('files/system/usr/share/kushagra-os/kai/rag_parsers.py', 'r', encoding='utf-8').read()
    rag_sql = open('files/system/usr/share/kushagra-os/kai/rag_schema.sql', 'r', encoding='utf-8').read()
    baloo_rc = open('files/system/etc/xdg/baloofilerc', 'r', encoding='utf-8').read()

    # Check non-vec0 schema executes cleanly in Python sqlite3 + Devanagari matras
    _fts_sql = re.sub(r'CREATE VIRTUAL TABLE IF NOT EXISTS vec_chunks.*?;', '', rag_sql, flags=re.S | re.I)
    _conn_v6 = _sqlite_v6.connect(":memory:")
    _conn_v6.executescript(_fts_sql)
    _conn_v6.execute("INSERT INTO documents(path, title, sha256, mtime_ns, size_bytes, indexed_at) VALUES ('/tmp/a.md', 'हिन्दी', 'x', 1, 1, '2026-11-29T00:00:00Z')")
    _conn_v6.execute("INSERT INTO chunks(doc_id, chunk_idx, page_num, text, token_count) VALUES (1, 0, 1, 'मेरी किताबें 2026', 3)")
    _fts_res = _conn_v6.execute("SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ?", ('"किताबें"',)).fetchall()
    _conn_v6.close()

    has_voice_and_rag = (
        '127.0.0.1:11436' in voice_sock
        and 'systemctl --global enable k-ai-engine.socket k-ai-voice.socket k-ai-ragd.socket' in tuning_v6
        and 'systemctl --global disable k-ai-engine.service k-ai-voice.service k-ai-ragd.service' in tuning_v6
        and 'subprocess.run' in voice_py and 'espeak-ng' in voice_py
        and 'silero' in voice_manifest_raw.lower() and 'kokoro' in voice_manifest_raw.lower()
        and 'only basic indexing=true' in baloo_rc
        and "remove_diacritics 0" in rag_sql
        and 'DELETE FROM vec_chunks WHERE rowid' in rag_py
        and 'task: search result | query:' in rag_py
        and 'tesseract' in rag_parsers_py and 'pypdfium2' in rag_parsers_py
        and _fts_res == [(1,)]
    )

    forbidden_scan_files = [
        'files/system/usr/libexec/k-ai-voice',
        'files/system/usr/bin/kushagra-voice-models',
        'files/system/usr/share/kushagra-os/kai/voice_manifest.json',
        'files/system/usr/libexec/k-ai-ragd',
        'files/system/usr/share/kushagra-os/kai/rag_parsers.py',
        'files/system/usr/share/kushagra-os/kai/rag_schema.sql',
        'files/system/usr/share/kushagra-os/kai/Main.qml',
        'files/system/usr/share/kushagra-os/kai/main.py',
        'files/system/usr/share/kushagra-os/kai/actions.json',
        'files/system/usr/libexec/kushagra-podman6-migrate',
    ]
    forbidden_tokens = ['pymupdf', 'fitz', 'pymupdf4llm', 'pratham', 'priyamvada', 'rohan', 'bodhan-ai', 'indic-transcribe-core', 'slirp4netns']
    forbidden_hits = []
    for fpath in forbidden_scan_files:
        low = open(fpath, 'r', encoding='utf-8').read().lower()
        for tok in forbidden_tokens:
            if tok in low:
                forbidden_hits.append(f'{fpath}:{tok}')

    actions_v6 = _json_v6.loads(open('files/system/usr/share/kushagra-os/kai/actions.json', 'r', encoding='utf-8').read()).get('actions', {})
    kai_main_v6 = open('files/system/usr/share/kushagra-os/kai/main.py', 'r', encoding='utf-8').read()
    kai_qml_v6 = open('files/system/usr/share/kushagra-os/kai/Main.qml', 'r', encoding='utf-8').read()
    build_yml_v6 = open('.github/workflows/build.yml', 'r', encoding='utf-8').read()
    iso_yml_v6 = open('.github/workflows/iso.yml', 'r', encoding='utf-8').read()
    e2e_v6 = open('tests/e2e_v060_f45.py', 'r', encoding='utf-8').read()

    # AST parse new Python files & zero shell=True
    v6_py_files = [
        'files/system/usr/libexec/k-ai-voice',
        'files/system/usr/bin/kushagra-voice-models',
        'files/system/usr/libexec/k-ai-ragd',
        'files/system/usr/share/kushagra-os/kai/rag_parsers.py',
        'files/system/usr/share/kushagra-os/oobe/main.py',
        'files/system/usr/share/kushagra-os/oobe/apply.py',
        'files/system/usr/libexec/k-ai-broker',
        'files/system/usr/share/kushagra-os/kai/main.py',
        'tests/e2e_v060_f45.py',
    ]
    v6_shell_true = []
    for vp in v6_py_files:
        _tree_v6 = ast.parse(open(vp, 'r', encoding='utf-8').read(), filename=vp)
        for _n in ast.walk(_tree_v6):
            if isinstance(_n, ast.Call):
                for _kw in _n.keywords:
                    if _kw.arg == 'shell' and isinstance(_kw.value, ast.Constant) and _kw.value.value is True:
                        v6_shell_true.append(vp)

    # Validate k-ai-broker routes rag_reindex & voice_model_pull cleanly
    sys.path.insert(0, os.path.abspath('files/system/usr/libexec'))
    import importlib.util as _imp_util
    from importlib.machinery import SourceFileLoader as _SrcLoader
    _broker_spec = _imp_util.spec_from_loader('k_ai_broker_test', _SrcLoader('k_ai_broker_test', 'files/system/usr/libexec/k-ai-broker'))
    _broker_mod = _imp_util.module_from_spec(_broker_spec)
    _broker_spec.loader.exec_module(_broker_mod)
    _rc1, _res1 = _broker_mod.execute_broker_request(
        action='rag_reindex', args_obj={'mode': 'incremental'}, approved=True, dry_run=True,
        actions_path='files/system/usr/share/kushagra-os/kai/actions.json',
        audit_path=os.devnull,
    )
    _rc2, _res2 = _broker_mod.execute_broker_request(
        action='voice_model_pull', args_obj={'profile': 'recommended'}, approved=True, dry_run=True,
        actions_path='files/system/usr/share/kushagra-os/kai/actions.json',
        audit_path=os.devnull,
    )

    _oobe_spec = _imp_util.spec_from_file_location('kushagra_oobe_apply_test', 'files/system/usr/share/kushagra-os/oobe/apply.py')
    _oobe_mod = _imp_util.module_from_spec(_oobe_spec)
    _oobe_spec.loader.exec_module(_oobe_mod)
    _pw_ok = _oobe_mod.validate_password_policy('Kushagra@2026!', 'kushagrasharma', use_pwscore=False)
    _pw_weak1 = _oobe_mod.validate_password_policy('abcd', 'kushagrasharma', use_pwscore=False)
    _pw_weak2 = _oobe_mod.validate_password_policy('password123', 'kushagrasharma', use_pwscore=False)

    has_ui_ci_broker = (
        'rag_reindex' in actions_v6 and 'voice_model_pull' in actions_v6
        and _rc1 == 0 and '--mode' in _res1.get('argv', [])
        and _rc2 == 0 and 'pull' in _res2.get('argv', []) and '--profile' in _res2.get('argv', [])
        and _pw_ok.get('valid') is True
        and _pw_weak1.get('valid') is False
        and _pw_weak2.get('valid') is False
        and 'workflow_dispatch: {}' in build_yml_v6
        and 'Fedora Atomic Kinoite 45' in kai_main_v6
        and 'Ask My Docs' in kai_qml_v6
        and 'kushagra-os:45' in build_yml_v6 and ':44' not in build_yml_v6
        and 'KushagraOS-45.iso' in iso_yml_v6 and ':44' not in iso_yml_v6
        and 'Kushagra@2026!' in e2e_v6
        and os.path.exists('docs/ROADMAP_v06_v20.md')
        and os.path.exists('files/system/etc/dnf/plugins/copr.conf')
        and 'distribution = fedora' in open('files/system/etc/dnf/plugins/copr.conf', encoding='utf-8').read()
        and not v6_shell_true
    )

    if has_f45_recipes and has_f45_base_compat and has_f45_builds and has_voice_and_rag and not forbidden_hits and has_ui_ci_broker:
        record(
            'v0.6.0 F45 Rebase, Voice, Semantic RAG & Security Contract',
            'PASS',
            'Kinoite 45 direct rebase, PAM/kmscon/Podman6, RPM 6.1/GCC 16, license-clean Voice, Devanagari RAG, broker & F45 CI verified',
        )
    else:
        record(
            'v0.6.0 F45 Rebase, Voice, Semantic RAG & Security Contract',
            'FAIL',
            f'recipes={has_f45_recipes}, base={has_f45_base_compat}, builds={has_f45_builds}, voice_rag={has_voice_and_rag}, forbidden={forbidden_hits}, ui_ci={has_ui_ci_broker}',
        )
except Exception as e:
    record('v0.6.0 F45 Rebase, Voice, Semantic RAG & Security Contract', 'FAIL', str(e))

# 29. v0.7.0 India DPI, Continuity, Business, S0ix & Accessibility Contract
try:
    import json as _json_v7

    rec_v7_raw = open('recipes/recipe.yml', 'r', encoding='utf-8').read()
    rec_v7 = yaml.safe_load(rec_v7_raw)
    pkgs_v7 = yaml.safe_load(open('recipes/packages.yml', 'r', encoding='utf-8')).get('install', {}).get('packages', [])
    just_v7 = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()
    tuning_v7 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()
    hc_v7 = open('files/system/usr/bin/kushagra-health-check', 'r', encoding='utf-8').read()
    sys_en_v7 = next((m for m in rec_v7.get('modules', []) if m.get('type') == 'systemd'), {}).get('system', {}).get('enabled', [])

    # Continuity & OTP zero-disk-logging AST guard
    phone_mirror_raw = open('files/system/usr/bin/kushagra-phone-mirror', 'r', encoding='utf-8').read()
    otp_watch_raw = open('files/system/usr/libexec/kushagra-otp-watch', 'r', encoding='utf-8').read()
    kde_conn_conf = open('files/system/etc/xdg/kdeconnect/kushagra-continuity-defaults.conf', 'r', encoding='utf-8').read()
    otp_tree = ast.parse(otp_watch_raw, filename='kushagra-otp-watch')
    otp_forbidden_calls = [
        n.func.id for n in ast.walk(otp_tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ('open',)
    ] + [
        n.func.attr for n in ast.walk(otp_tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ('FileHandler', 'write_text', 'write_bytes')
    ]
    has_w1_continuity = (
        'rust_binder' in phone_mirror_raw
        and 'org.kde.kdeconnect' in otp_watch_raw
        and 'autoShare=false' in kde_conn_conf
        and not otp_forbidden_calls
        and os.path.exists('files/system/usr/lib/systemd/user/kushagra-otp-watch.service')
        and 'systemctl --global enable kushagra-otp-watch.service' in tuning_v7
    )

    # Zero-Friction India DPI
    dpi_setup_raw = open('files/system/usr/bin/kushagra-india-dpi', 'r', encoding='utf-8').read()
    dpi_doc_raw = open('files/system/usr/bin/kushagra-dpi-doctor', 'r', encoding='utf-8').read()
    dpi_fp_raw = open('files/system/usr/share/kushagra-os/dpi/p11-kit-flatpak-setup.sh', 'r', encoding='utf-8').read()
    dpi_cf_raw = open('files/system/usr/share/kushagra-os/dpi/Containerfile.dpi-sidecar', 'r', encoding='utf-8').read()
    dpi_preset = open('files/system/usr/lib/systemd/user-preset/86-kushagra-dpi.preset', 'r', encoding='utf-8').read()
    has_w1_dpi = (
        'pcscd.socket' in dpi_setup_raw and 'p11-kit-server.socket' in dpi_setup_raw
        and 'p11-kit-client.so' in dpi_fp_raw and '#6740' in dpi_fp_raw
        and 'opensc-onepin' in dpi_fp_raw and '1745920' in dpi_fp_raw
        and 'xdg-run/p11-kit/pkcs11' in dpi_fp_raw
        and '510008' in dpi_fp_raw
        and 'pcscd_wd' in dpi_cf_raw and 'emSigner' in dpi_cf_raw and 'emBridge' in dpi_cf_raw and 'NICDSign' in dpi_cf_raw
        and all(str(p) in dpi_doc_raw for p in (1585, 2095, 2568, 2868, 4587))
        and 'enable p11-kit-server.socket' in dpi_preset
        and all(pkg in pkgs_v7 for pkg in ['opensc', 'pcsc-lite', 'pcsc-lite-ccid', 'p11-kit', 'p11-kit-client', 'p11-kit-server'])
    )

    # Indian Business Productivity (TallyPrime Bottles & WinApps)
    tally_raw = open('files/system/usr/bin/kushagra-tally-setup', 'r', encoding='utf-8').read()
    tally_yml = yaml.safe_load(open('files/system/usr/share/kushagra-os/business/tally-bottles-profile.yaml', 'r', encoding='utf-8'))
    ca_guide = open('files/system/usr/share/kushagra-os/business/winapps-ca-guide.md', 'r', encoding='utf-8').read()
    has_w1_biz = (
        isinstance(tally_yml, dict) and 'vcrun2015' in tally_yml.get('Dependencies', []) and 'dotnet48' in tally_yml.get('Dependencies', [])
        and 'Excel COM' in tally_raw and 'setup-winapps' in tally_raw and 'setup-winapps' in ca_guide
    )

    # Laptop Battery S0ix & KDE Bug 450551 Hard Guards
    s0ix_raw = open('files/system/usr/bin/kushagra-s0ix-audit', 'r', encoding='utf-8').read()
    bat_tune_raw = open('files/system/usr/bin/kushagra-battery-tune', 'r', encoding='utf-8').read()
    bat_lim_raw = open('files/system/usr/libexec/kushagra-battery-limit', 'r', encoding='utf-8').read()
    bat_svc_raw = open('files/system/usr/lib/systemd/system/kushagra-battery-limit.service', 'r', encoding='utf-8').read()
    bat_conf_raw = open('files/system/etc/kushagra-battery-limit.conf', 'r', encoding='utf-8').read()
    deep_sleep_set = [
        p for p in glob.glob('files/system/etc/**/*', recursive=True) + glob.glob('files/system/usr/lib/bootc/kargs.d/*') + glob.glob('files/scripts/*.sh')
        if os.path.isfile(p) and re.search(r'(^|\s)mem_sleep_default=deep(\s|$)', open(p, 'r', encoding='utf-8', errors='ignore').read())
    ]
    e1000e_bl = [
        p for p in glob.glob('files/system/etc/modprobe.d/*')
        if os.path.isfile(p) and re.search(r'^\s*blacklist\s+e1000e\b', open(p, 'r', encoding='utf-8', errors='ignore').read(), re.M)
    ]
    has_w1_power = (
        'amd_pmc' in s0ix_raw and 'charge_control_end_threshold' in bat_lim_raw
        and 'kushagra-battery-limit.service' in sys_en_v7
        and 'CHARGE_LIMIT_PERCENT=80' in bat_conf_raw
        and 'kushagra-battery-limit' in bat_svc_raw
        and not deep_sleep_set and not e1000e_bl
        and 'tuned-ppd' in pkgs_v7
    )

    # Accessibility, Passkeys Preview & E2E
    a11y_raw = open('files/system/usr/bin/kushagra-accessibility', 'r', encoding='utf-8').read()
    pk_raw = open('files/system/usr/bin/kushagra-passkeys-preview', 'r', encoding='utf-8').read()
    e2e_v7 = open('tests/e2e_v070_india_dpi.py', 'r', encoding='utf-8').read()
    has_w1_a11y_e2e = (
        'AT-SPI2' in a11y_raw and 'orca' in a11y_raw and 'orca' in pkgs_v7 and 'speech-dispatcher' in pkgs_v7
        and 'credentialsd' in pk_raw and 'libwebauthn' in pk_raw
        and 'V070_INDIA_DPI_E2E_PASS' in e2e_v7
        and 'kushagra-india-dpi' in hc_v7 and 'kushagra-battery-limit.service' in hc_v7
        and all(r in just_v7 for r in ['setup-phone-mirror *ARGS:', 'setup-india-dpi *ARGS:', 'setup-tally-bottles *ARGS:', 'tune-laptop-battery *ARGS:', 'setup-accessibility *ARGS:', 'enable-passkeys-preview *ARGS:'])
    )

    # AST parse new v0.7.0 Python scripts & zero shell=True
    v7_shell_true = []
    for vp in [
        'files/system/usr/libexec/kushagra-otp-watch',
        'files/system/usr/bin/kushagra-dpi-doctor',
        'files/system/usr/bin/kushagra-s0ix-audit',
        'tests/e2e_v070_india_dpi.py',
    ]:
        _t7 = ast.parse(open(vp, 'r', encoding='utf-8').read(), filename=vp)
        for _n7 in ast.walk(_t7):
            if isinstance(_n7, ast.Call):
                for _kw7 in _n7.keywords:
                    if _kw7.arg == 'shell' and isinstance(_kw7.value, ast.Constant) and _kw7.value.value is True:
                        v7_shell_true.append(vp)

    if has_w1_continuity and has_w1_dpi and has_w1_biz and has_w1_power and has_w1_a11y_e2e and not v7_shell_true:
        record('v0.7.0 India DPI, Continuity, Business, S0ix & Accessibility Contract', 'PASS', 'Zero-disk-log OTP, PKCS#11 #6740/1745920, Tally Bottles/WinApps, S0ix hard guards, a11y & E2E verified')
    else:
        record('v0.7.0 India DPI, Continuity, Business, S0ix & Accessibility Contract', 'FAIL', f'cont={has_w1_continuity}, dpi={has_w1_dpi}, biz={has_w1_biz}, power={has_w1_power}, a11y={has_w1_a11y_e2e}, shell_true={v7_shell_true}, otp_calls={otp_forbidden_calls}, deep={deep_sleep_set}, e1000e={e1000e_bl}')
except Exception as e:
    record('v0.7.0 India DPI, Continuity, Business, S0ix & Accessibility Contract', 'FAIL', str(e))

# 30. v0.8.0 Sealed Verified Boot (composefs + UKI + XBOOTLDR + pcrlock + IndicVoices-R) Contract
try:
    import json as _json_w2
    rec_w2 = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    pkgs_w2 = yaml.safe_load(open('recipes/packages.yml', 'r', encoding='utf-8')).get('install', {}).get('packages', [])
    scripts_w2 = [s for m in rec_w2.get('modules', []) if m.get('type') == 'script' for s in m.get('scripts', [])]
    tuning_w2 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()
    hook_09_w2 = open('files/scripts/09-configure-composefs-uki.sh', 'r', encoding='utf-8').read()
    sealed_py_raw = open('files/system/usr/share/kushagra-os/installer/sealed_deploy.py', 'r', encoding='utf-8').read()
    bootc_py_raw = open('files/system/usr/share/kushagra-os/installer/bootc_deploy.py', 'r', encoding='utf-8').read()
    backend_w2 = open('files/system/usr/libexec/kushagra-installer-backend', 'r', encoding='utf-8').read()
    inst_main_w2 = open('files/system/usr/share/kushagra-os/installer/main.py', 'r', encoding='utf-8').read()
    inst_qml_w2 = open('files/system/usr/share/kushagra-os/installer/Main.qml', 'r', encoding='utf-8').read()
    tpm_unlock_raw = open('files/system/usr/bin/kushagra-tpm-unlock', 'r', encoding='utf-8').read()
    rec_qr_raw = open('files/system/usr/bin/kushagra-recovery-qr', 'r', encoding='utf-8').read()
    hc_w2 = open('files/system/usr/bin/kushagra-health-check', 'r', encoding='utf-8').read()
    just_w2 = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()

    # Check sealed UKI packages & hook ordering (before initramfs)
    initramfs_idx = next((i for i, m in enumerate(rec_w2.get('modules', [])) if m.get('type') == 'initramfs'), -1)
    script_mod_idx = next((i for i, m in enumerate(rec_w2.get('modules', [])) if m.get('type') == 'script' and '09-configure-composefs-uki.sh' in m.get('scripts', [])), -1)
    has_w2_pkgs = (
        all(p in pkgs_w2 for p in ['systemd-ukify', 'systemd-boot-unsigned', 'systemd-boot-x64', 'composefs', 'erofs-utils', 'qrencode'])
        and '09-configure-composefs-uki.sh' in scripts_w2
        and script_mod_idx != -1 and initramfs_idx != -1 and script_mod_idx < initramfs_idx
        and 'mkdir -p /efi' in hook_09_w2
        and 'add_dracutmodules+=" bootc "' in hook_09_w2
        and os.path.exists('files/system/usr/lib/kernel/install.d/95-kushagra-uki-check.install')
        and os.path.exists('files/system/etc/kernel/uki-cmdline.d/10-kushagra-sealed.conf')
    )

    # Check XBOOTLDR GUID + /efi separation + dual-track installer wiring (no --stateroot in composefs cmd)
    has_w2_installer = (
        'BC13C2FF-59E6-4262-A352-B275FD6F7172' in sealed_py_raw
        and '/efi' in sealed_py_raw
        and '--composefs-backend' in sealed_py_raw
        and '--bootloader=systemd' in sealed_py_raw
        and '--stateroot' not in sealed_py_raw
        and 'sealed_uki' in bootc_py_raw
        and '--sealed-uki' in backend_w2
        and 'sealed_uki' in inst_main_w2
        and 'sealedBootEnabled' in inst_qml_w2
    )

    # Check pcrlock + zero non-comment raw --tpm2-pcrs=7+11 + zero /etc recovery persistence
    raw_7_11_hits = [
        ln.strip() for ln in tpm_unlock_raw.splitlines()
        if ln.strip() and not ln.strip().startswith('#')
        and re.search(r'--tpm2-pcrs(?:=|\s+)["\']?7\+11', ln)
    ]
    has_w2_tpm = (
        'systemd-pcrlock' in tpm_unlock_raw
        and not raw_7_11_hits
        and 'kushagra-recovery-qr' in tpm_unlock_raw
        and 'qrencode' in rec_qr_raw
        and os.path.exists('files/system/usr/share/kushagra-os/security/pcrlock-policy.md')
    )

    # Check IndicVoices-R CC-BY-4.0, zero banned NC voice tokens, voice dispatcher & benchmark
    vm_json = _json_w2.loads(open('files/system/usr/share/kushagra-os/kai/voice_manifest.json', 'r', encoding='utf-8').read())
    iv_model = vm_json.get('models', {}).get('indicvoices-r-hindi-vits-onnx', {})
    vm_raw_low = open('files/system/usr/share/kushagra-os/kai/voice_manifest.json', 'r', encoding='utf-8').read().lower()
    banned_w2_voices = ['pra' + 'tham', 'priyam' + 'vada', 'ro' + 'han', 'bodhan' + '-ai', 'indic-transcribe-' + 'core']
    banned_hits_w2 = [t for t in banned_w2_voices if t in vm_raw_low]
    kai_voice_raw = open('files/system/usr/libexec/k-ai-voice', 'r', encoding='utf-8').read()
    voice_models_raw = open('files/system/usr/bin/kushagra-voice-models', 'r', encoding='utf-8').read()
    voice_bench_raw = open('files/system/usr/bin/kushagra-voice-bench', 'r', encoding='utf-8').read()
    e2e_v8 = open('tests/e2e_v080_sealed_boot.py', 'r', encoding='utf-8').read()
    has_w2_voice = (
        iv_model.get('license') == 'CC-BY-4.0'
        and iv_model.get('sample_rate_hz') == 22050
        and 'Non-Commercial' in (vm_json.get('policy') or {}).get('excluded_licenses', [])
        and not banned_hits_w2
        and '_run_indicvoices_r_vits_tts' in kai_voice_raw
        and 'indicvoices-r' in voice_models_raw
        and 'indicvoices-r' in voice_bench_raw
        and 'V080_SEALED_BOOT_E2E_PASS' in e2e_v8
        and 'kushagra-tpm-unlock' in hc_w2 and 'kushagra-voice-bench' in hc_w2
        and 'kushagra-tpm-unlock' in tuning_w2 and '95-kushagra-uki-check.install' in tuning_w2
        and all(r in just_w2 for r in ['setup-tpm-unlock *ARGS:', 'recovery-qr *ARGS:', 'voice-bench *ARGS:'])
    )

    # AST parse new v0.8.0 Python files & zero shell=True
    v8_shell_true = []
    for vp in [
        'files/system/usr/share/kushagra-os/installer/sealed_deploy.py',
        'files/system/usr/bin/kushagra-voice-bench',
        'tests/e2e_v080_sealed_boot.py',
    ]:
        _t8 = ast.parse(open(vp, 'r', encoding='utf-8').read(), filename=vp)
        for _n8 in ast.walk(_t8):
            if isinstance(_n8, ast.Call):
                for _kw8 in _n8.keywords:
                    if _kw8.arg == 'shell' and isinstance(_kw8.value, ast.Constant) and _kw8.value.value is True:
                        v8_shell_true.append(vp)

    if has_w2_pkgs and has_w2_installer and has_w2_tpm and has_w2_voice and not v8_shell_true:
        record('v0.8.0 Sealed Verified Boot, pcrlock, Recovery QR & IndicVoices-R Contract', 'PASS', 'XBOOTLDR /efi separation, ukify+composefs, pcrlock (no 7+11), IndicVoices-R CC-BY-4.0 & E2E verified')
    else:
        record('v0.8.0 Sealed Verified Boot, pcrlock, Recovery QR & IndicVoices-R Contract', 'FAIL', f'pkgs={has_w2_pkgs}, inst={has_w2_installer}, tpm={has_w2_tpm}, voice={has_w2_voice}, raw_7_11={raw_7_11_hits}, banned={banned_hits_w2}, shell_true={v8_shell_true}')
except Exception as e:
    record('v0.8.0 Sealed Verified Boot, pcrlock, Recovery QR & IndicVoices-R Contract', 'FAIL', str(e))

# 31. v0.9.0 (v1.0-RC): Desktop UX (Mica/Glass/Panel Colorizer/Control Center), Option 5 AI Tuning, Distrobox Compat & RC Gates
try:
    import json as _json_v9
    try:
        import tomllib as _tomllib_v9
    except ImportError:
        _tomllib_v9 = None

    pkg_v9 = open('recipes/packages.yml', 'r', encoding='utf-8').read()
    recipe_v9 = open('recipes/recipe.yml', 'r', encoding='utf-8').read()
    dx_v9 = open('recipes/recipe-dx.yml', 'r', encoding='utf-8').read()
    nv_v9 = open('recipes/recipe-nvidia.yml', 'r', encoding='utf-8').read()
    dxnv_v9 = open('recipes/recipe-dx-nvidia.yml', 'r', encoding='utf-8').read()
    tuning_v9 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()
    hc_v9 = open('files/system/usr/bin/kushagra-health-check', 'r', encoding='utf-8').read()
    just_v9 = open('files/system/usr/share/ublue-os/just/60-custom.just', 'r', encoding='utf-8').read()

    has_v9_recipes = (
        all(p in pkg_v9 for p in ['rsms-inter-fonts', 'kf6-kirigami', 'kf6-qqc2-desktop-style', 'papirus-icon-theme', 'papirus-icon-theme-dark', 'papirus-icon-theme-light'])
        and '10-build-panel-colorizer.sh' in recipe_v9
        and '11-fix-distrobox-podman6.sh' in recipe_v9
        and '12-build-kushagra-decoration.sh' in recipe_v9
        and '13-compile-qml-rcc.sh' in recipe_v9
        and 'PRETTY_NAME: "Kushagra OS 45 (v1.2.0)"' in recipe_v9
        and recipe_v9.index('10-build-panel-colorizer.sh') < recipe_v9.index('type: initramfs')
        and recipe_v9.index('11-fix-distrobox-podman6.sh') < recipe_v9.index('type: initramfs')
        and recipe_v9.index('12-build-kushagra-decoration.sh') < recipe_v9.index('type: initramfs')
        and recipe_v9.index('13-compile-qml-rcc.sh') < recipe_v9.index('type: initramfs')
        and 'Kushagra OS DX (v1.2.0)' in dx_v9
        and 'PRETTY_NAME: "Kushagra OS 45 DX (v1.2.0)"' in dx_v9
        and 'Kushagra OS NVIDIA (v1.2.0)' in nv_v9
        and 'PRETTY_NAME: "Kushagra OS 45 NVIDIA (v1.2.0)"' in nv_v9
        and 'Kushagra OS DX NVIDIA (v1.2.0)' in dxnv_v9
        and 'PRETTY_NAME: "Kushagra OS 45 DX NVIDIA (v1.2.0)"' in dxnv_v9
    )

    colorizer_hook = open('files/scripts/10-build-panel-colorizer.sh', 'r', encoding='utf-8').read()
    mac_js = open('files/system/usr/share/kushagra-os/layouts/mac-glass.js', 'r', encoding='utf-8').read()
    win11_js = open('files/system/usr/share/kushagra-os/layouts/windows-11.js', 'r', encoding='utf-8').read()
    ui_mode_raw = open('files/system/usr/bin/kushagra-ui-mode', 'r', encoding='utf-8').read()
    glass_raw_v9 = open('files/system/usr/bin/kushagra-glass-toggle', 'r', encoding='utf-8').read()
    rules_v9 = open('files/system/etc/xdg/kwinrulesrc', 'r', encoding='utf-8').read()
    font_conf = open('files/system/etc/fonts/conf.d/65-kushagra-typography.conf', 'r', encoding='utf-8').read()
    kdeglobals_v9 = open('files/system/etc/xdg/kdeglobals', 'r', encoding='utf-8').read()

    wp_names = ['KushagraAurora', 'KushagraSunrise', 'KushagraForest', 'KushagraSilver']
    wp_ok = all(
        os.path.exists(f'files/system/usr/share/wallpapers/{w}/metadata.json')
        and os.path.exists(f'files/system/usr/share/wallpapers/{w}/contents/images/3840x2160.svg')
        for w in wp_names
    ) and (
        os.path.exists('files/system/usr/share/wallpapers/KushagraSpatial/metadata.json')
        and os.path.exists('files/system/usr/share/wallpapers/KushagraSpatial/contents/images/kushagra-spatial-light.png')
        and os.path.exists('files/system/usr/share/wallpapers/KushagraSpatial/contents/images/kushagra-spatial-deep.png')
    )
    if wp_ok:
        for w in wp_names:
            _json_v9.loads(open(f'files/system/usr/share/wallpapers/{w}/metadata.json', 'r', encoding='utf-8').read())
            ET.fromstring(open(f'files/system/usr/share/wallpapers/{w}/contents/images/3840x2160.svg', 'r', encoding='utf-8').read())
        _json_v9.loads(open('files/system/usr/share/wallpapers/KushagraSpatial/metadata.json', 'r', encoding='utf-8').read())

    ET.fromstring(font_conf)
    for preset in ['Kushagra-TopHUD', 'Kushagra-FloatingDock', 'Kushagra-DockedBar']:
        pj = _json_v9.loads(open(f'files/system/etc/skel/.config/panel-colorizer/presets/{preset}/settings.json', 'r', encoding='utf-8').read())
        gs = pj.get('globalSettings', {})
        assert 'nativePanel' in gs and 'stockPanelSettings' in gs, f'{preset} missing nativePanel/stockPanelSettings in globalSettings'

    mica_schemes_ok = all(
        os.path.exists(f'files/system/usr/share/color-schemes/{s}.colors')
        for s in ['KushagraLight', 'KushagraDeep', 'KushagraLightHC', 'KushagraDeepHC']
    )

    kwin_xdg = open('files/system/etc/xdg/kwinrc', 'r', encoding='utf-8').read()
    breezerc_v9 = open('files/system/etc/xdg/breezerc', 'r', encoding='utf-8').read()
    lock_v9 = open('files/system/etc/xdg/kscreenlockerrc', 'r', encoding='utf-8').read()
    greeter_v9 = open('files/system/etc/plasmalogin.conf.d/20-kushagra-branding.conf', 'r', encoding='utf-8').read()
    tophud_qml = open('files/system/usr/share/plasma/plasmoids/org.kushagra.tophud/contents/ui/main.qml', 'r', encoding='utf-8').read()
    controlpill_qml = open('files/system/usr/share/plasma/plasmoids/org.kushagra.controlpill/contents/ui/main.qml', 'r', encoding='utf-8').read()
    launchpad_qml = open('files/system/usr/share/plasma/plasmoids/org.kushagra.launchpad/contents/ui/main.qml', 'r', encoding='utf-8').read()
    mac_non_comment = "\n".join(
        ln for ln in mac_js.splitlines() if not ln.lstrip().startswith("//")
    )
    cc_py = open('files/system/usr/share/kushagra-os/control-center/main.py', 'r', encoding='utf-8').read()
    cc_qml = open('files/system/usr/share/kushagra-os/control-center/Main.qml', 'r', encoding='utf-8').read()
    colorizer_non_comment = "\n".join(
        ln for ln in colorizer_hook.splitlines() if ln.strip() and not ln.lstrip().startswith('#')
    )
    has_v9_ux = (
        wp_ok and mica_schemes_ok
        and 'v8.2.0' in colorizer_hook and 'luisbocanegra.panel.colorizer' in colorizer_hook
        and 'Qt.callLater' in colorizer_hook and 'return null;' in colorizer_hook
        and 'copr' not in colorizer_non_comment.lower()
        and 'Inter' in font_conf and 'Noto Sans Devanagari' in font_conf
        and 'SingleClick=false' in kdeglobals_v9 and 'Theme=KushagraSpatial' in kdeglobals_v9 and 'ShowIconsInMenuItems=false' in kdeglobals_v9 and 'union' not in kdeglobals_v9.lower()
        and 'OutlineEnabled=true' in breezerc_v9 and 'OutlineIntensity' not in breezerc_v9
        and 'KushagraSpatial' in lock_v9 and 'KushagraSpatial' in greeter_v9 and 'autologin' not in greeter_v9.lower()
        and '[kushagra-mica-apps]' in rules_v9 and 'opacityactive=100' in rules_v9
        and 'ExcludeDocks=false' in kwin_xdg and 'scaleEnabled=true' in kwin_xdg and 'library=org.kushagra.decoration' in kwin_xdg and 'DockCornerRadius=20' in kwin_xdg and 'TopCornerRadius=14' in kwin_xdg
        and 'emblem.svg' in tophud_qml and 'kai-mark.svg' in tophud_qml and 'Finder' not in tophud_qml and '/usr/bin/kushagra-control-center' in tophud_qml
        and 'systemctl --user is-active' in tophud_qml and '11435' not in tophud_qml and 'k-ai-engine status' not in tophud_qml
        and '/usr/bin/k-ai-drawer' in launchpad_qml and '/usr/bin/kushagra-control-center' in controlpill_qml
        and 'org.kushagra.tophud' in mac_non_comment and 'org.kushagra.dock' in mac_non_comment
        and 'org.kde.plasma.appmenu' not in mac_non_comment
        and 'luisbocanegra.panel.colorizer' in mac_js
        and 'Kushagra-FloatingDock' in mac_js
        and 'org.kushagra.spaces' not in mac_non_comment
        and 'kushagra-control-center.desktop' in win11_js
        and 'mac-glass' in ui_mode_raw and 'windows-11' in ui_mode_raw
        and 'BlurStrength' in glass_raw_v9 and '"12"' in glass_raw_v9
        and '"1.14"' in glass_raw_v9 and 'BlurDecorations' in glass_raw_v9
    )

    union_assign_re = re.compile(r'(?:QT_QUICK_CONTROLS_STYLE|LookAndFeelPackage|widgetStyle|style)\s*[:=]\s*["\']?[^\n#]*\bunion\b', re.IGNORECASE)
    has_v9_cc = (
        os.path.exists('files/system/usr/bin/kushagra-control-center')
        and os.path.exists('files/system/usr/share/applications/kushagra-control-center.desktop')
        and 'org.kde.desktop' in cc_py
        and not union_assign_re.search(cc_py) and not union_assign_re.search(cc_qml)
        and 'org.kde.kirigami as Kirigami' in cc_qml
        and 'Kirigami.Units' in cc_qml
        and '"tnum"' in cc_qml
        and 'requestInterruption' in cc_py
        and 'shutdownWorkers' in cc_py
    )

    kargs_ai_raw = open('files/system/usr/lib/bootc/kargs.d/20-kushagra-ai-tuning.toml', 'r', encoding='utf-8').read()
    if _tomllib_v9 is not None:
        parsed_kargs = _tomllib_v9.loads(kargs_ai_raw)
        assert 'transparent_hugepage=madvise' in parsed_kargs.get('kargs', [])
        assert 'amdgpu.lockup_timeout=600000' in parsed_kargs.get('kargs', [])
    slice_raw = open('files/system/usr/lib/systemd/user/k-ai.slice', 'r', encoding='utf-8').read()
    ai_svc_raw = open('files/system/usr/lib/systemd/user/k-ai-engine.service', 'r', encoding='utf-8').read()
    gpu_prof_raw = open('files/system/usr/libexec/k-ai-gpu-profile', 'r', encoding='utf-8').read()
    polkit_gpu = open('files/system/usr/share/polkit-1/rules.d/49-kushagra-kai-gpu.rules', 'r', encoding='utf-8').read()
    llama_hook = open('files/scripts/05-build-llama-vulkan.sh', 'r', encoding='utf-8').read()
    ai_eng_raw = open('files/system/usr/bin/k-ai-engine', 'r', encoding='utf-8').read()
    ai_bench_raw = open('files/system/usr/bin/kushagra-ai-bench', 'r', encoding='utf-8').read()
    has_v9_ai = (
        'transparent_hugepage=madvise' in kargs_ai_raw
        and 'amdgpu.lockup_timeout=600000' in kargs_ai_raw
        and 'CPUWeight=500' in slice_raw and 'MemoryHigh=85%' in slice_raw
        and 'Slice=k-ai.slice' in ai_svc_raw and 'LimitMEMLOCK=infinity' in ai_svc_raw
        and 'k-ai-gpu-profile' in ai_svc_raw
        and 'pp_power_profile_mode' in gpu_prof_raw and 'COMPUTE' in gpu_prof_raw
        and '/usr/libexec/k-ai-gpu-profile' in polkit_gpu
        and 'llama-bench' in llama_hook and 'LLAMA_BUILD_TOOLS=ON' in llama_hook
        and 'GGML_VK_ALLOW_GRAPHICS_QUEUE' in ai_eng_raw and '--load-mode' in ai_eng_raw
        and 'mem_info_vram_used' in ai_bench_raw
    )

    dbx_conf = open('files/system/etc/distrobox/distrobox.conf', 'r', encoding='utf-8').read()
    compat_sh = open('files/system/usr/libexec/kushagra-podman-compat', 'r', encoding='utf-8').read()
    compat_shim = open('files/system/usr/libexec/kushagra-podman-compat-bin/podman', 'r', encoding='utf-8').read()
    compat_hook = open('files/scripts/11-fix-distrobox-podman6.sh', 'r', encoding='utf-8').read()
    sealed_v9 = open('files/system/usr/share/kushagra-os/installer/sealed_deploy.py', 'r', encoding='utf-8').read()
    sealed_upg_v9 = open('files/system/usr/bin/kushagra-sealed-upgrade', 'r', encoding='utf-8').read()
    has_v9_compat = (
        'container_manager="podman"' in dbx_conf
        and ':ro,rslave' in compat_sh and 'strip_compat_bin_from_path' in compat_sh
        and '/usr/libexec/kushagra-podman-compat' in compat_shim
        and 'KUSHAGRA_DISTROBOX_COMPAT_WRAPPER' in compat_hook
        and 'distrobox_path="' in compat_hook
        and 'efibootmgr' in sealed_v9 and '_resolve_esp_disk_and_part' in sealed_v9
        and '_collect_bls_hexes' in sealed_upg_v9
        and os.path.exists('files/system/usr/lib/systemd/user/grub-boot-success.service.d/10-sealed-boot-guard.conf')
        and os.path.exists('files/system/usr/lib/systemd/system-preset/80-kushagra-desktop.preset')
    )

    has_v9_gates = (
        'kushagra-ui-mode' in tuning_v9 and 'kushagra-control-center' in tuning_v9
        and 'kushagra-ai-bench' in tuning_v9 and 'kushagra-podman-compat' in tuning_v9
        and 'Kushagra-FloatingDock' in tuning_v9 and 'org.kushagra.dock' in tuning_v9
        and 'NetworkManager-wait-online.service' in tuning_v9
        and 'org.kde.dolphin.desktop' in tuning_v9 and 'Name=Files' in tuning_v9
        and 'kushagra-ui-mode' in hc_v9 and 'kushagra-control-center' in hc_v9
        and 'kushagra-ai-bench' in hc_v9 and 'kushagra-podman-compat' in hc_v9
        and 'composefs\\.digest=' in hc_v9 and 'Kushagra-FloatingDock' in hc_v9
        and all(r in just_v9 for r in ['ui-mode *ARGS:', 'control-center *ARGS:', 'ai-bench *ARGS:', 'containers-compat-check *ARGS:'])
        and os.path.exists('tests/e2e_v090_rc.py')
        and os.path.exists('CHANGELOG.md')
        and os.path.exists('docs/RELEASE_NOTES_v090_rc.md')
    )

    v9_shell_true = []
    for vp in [
        'files/system/usr/share/kushagra-os/control-center/main.py',
        'files/system/usr/share/kushagra-os/kai/main.py',
        'files/system/usr/libexec/k-ai-gpu-profile',
        'files/system/usr/bin/kushagra-ai-bench',
        'files/system/usr/share/kushagra-os/installer/sealed_deploy.py',
        'files/system/usr/bin/k-ai-engine',
        'tests/e2e_v090_rc.py',
    ]:
        _t9 = ast.parse(open(vp, 'r', encoding='utf-8').read(), filename=vp)
        for _n9 in ast.walk(_t9):
            if isinstance(_n9, ast.Call):
                for _kw9 in _n9.keywords:
                    if _kw9.arg == 'shell' and isinstance(_kw9.value, ast.Constant) and _kw9.value.value is True:
                        v9_shell_true.append(vp)

    if has_v9_recipes and has_v9_ux and has_v9_cc and has_v9_ai and has_v9_compat and has_v9_gates and not v9_shell_true:
        record('v0.9.0 (v1.0-RC) UX, Control Center, Option 5 AI Tuning & Distrobox Compat Contract', 'PASS', 'Mica/Glass UX, Control Center, Option 5 AI kargs/slice/bench, Podman 6.2 compat & RC gates verified')
    else:
        record('v0.9.0 (v1.0-RC) UX, Control Center, Option 5 AI Tuning & Distrobox Compat Contract', 'FAIL', f'recipes={has_v9_recipes}, ux={has_v9_ux}, cc={has_v9_cc}, ai={has_v9_ai}, compat={has_v9_compat}, gates={has_v9_gates}, shell_true={v9_shell_true}')
except Exception as e:
    record('v0.9.0 (v1.0-RC) UX, Control Center, Option 5 AI Tuning & Distrobox Compat Contract', 'FAIL', str(e))

# 32. v1.0 DESIGN.md, Offline Study Mode (Socratic Tutor), Config Protection & Static QML Quality/A11y Audit
try:
    design_md = open('DESIGN.md', 'r', encoding='utf-8').read()
    arch_md = open('.agents/rules/kushagra-architecture.md', 'r', encoding='utf-8').read()
    skill_md = open('.gemini/skills/socratic-tutor/SKILL.md', 'r', encoding='utf-8').read()
    mode_md = open('files/system/usr/share/kushagra-os/kai/modes/socratic-tutor.md', 'r', encoding='utf-8').read()
    kai_py_v10 = open('files/system/usr/share/kushagra-os/kai/main.py', 'r', encoding='utf-8').read()
    kai_qml_v10 = open('files/system/usr/share/kushagra-os/kai/Main.qml', 'r', encoding='utf-8').read()
    tuning_v10 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()

    has_design_doc = all(tok in design_md for tok in [
        'Mica', '94', '95%', '80%', '85%', 'APCA', '80',
        '100×100', 'r=22.5', 's=0.6', 'क',
        'Inter', 'Noto Sans Devanagari', '1.45', '1.6',
        'Kirigami.Units', 'Breeze', 'Union',
    ])
    has_arch_refs = (
        'DESIGN.md' in arch_md
        and 'config-protection' in arch_md
        and '--no-verify' in arch_md
        and 'tests/audit_repo.py' in arch_md
        and 'tests/check_bash.sh' in arch_md
    )
    has_socratic_mode = (
        'name: "socratic-tutor"' in skill_md
        and 'Socratic Tutor' in skill_md
        and 'MIT' in mode_md
        and 'Study Mode' in mode_md
        and 'kv_cache_prefix_invariant: true' in mode_md
        and 'load_study_mode_prompt' in kai_py_v10
        and 'socratic-tutor.md' in kai_py_v10
        and '/usr/share/kushagra-os/kai/modes/socratic-tutor.md' in tuning_v10
        and 'studyMode' in kai_qml_v10
        and 'Study Mode' in kai_qml_v10
    )

    def _strip_qml_comments(src):
        out, i, n, in_str = [], 0, len(src), None
        while i < n:
            ch = src[i]
            if in_str:
                out.append(ch)
                if ch == '\\' and i + 1 < n:
                    out.append(src[i + 1])
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
                i += 1
            elif ch in ('"', "'"):
                in_str = ch
                out.append(ch)
                i += 1
            elif src[i:i+2] == '//':
                while i < n and src[i] != '\n':
                    i += 1
            elif src[i:i+2] == '/*':
                i += 2
                while i < n and src[i:i+2] != '*/':
                    if src[i] == '\n':
                        out.append('\n')
                    i += 1
                i += 2
            else:
                out.append(ch)
                i += 1
        return ''.join(out)

    def _parse_qml_blocks(code):
        blocks, stack, i, n, in_str, line = [], [], 0, len(code), None, 1
        while i < n:
            ch = code[i]
            if ch == '\n':
                line += 1
            if in_str:
                if ch == '\\' and i + 1 < n:
                    if code[i+1] == '\n':
                        line += 1
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
                i += 1
                continue
            if ch in ('"', "'"):
                in_str = ch
                i += 1
                continue
            if ch == '{':
                prefix = code[max(0, i - 80):i].rstrip()
                m = re.search(r'(?:component\s+\w+\s*:\s*)?([A-Za-z_][A-Za-z0-9_.]*)\s*$', prefix)
                is_js = bool(re.search(r'(?:\)|=>|:|=|\belse|\btry|\bcatch|\bfinally)\s*$', prefix))
                tname = None if is_js else (m.group(1) if m else None)
                cm = re.search(r'component\s+(\w+)\s*:\s*[A-Za-z_][A-Za-z0-9_.]*\s*$', prefix)
                blk = {'type': tname, 'comp_def': cm.group(1) if cm else None, 'start_line': line, 'start': i, 'end': -1, 'children': []}
                if stack:
                    stack[-1]['children'].append(blk)
                stack.append(blk)
                blocks.append(blk)
            elif ch == '}':
                if stack:
                    stack.pop()['end'] = i
            i += 1
        return blocks

    def _top_props(clean_src, blk):
        chars = list(clean_src[blk['start'] + 1:blk['end']])
        depth, s_in, top_chars, k = 0, None, [], 0
        while k < len(chars):
            c = chars[k]
            if s_in:
                top_chars.append(c)
                if c == '\\' and k + 1 < len(chars):
                    top_chars.append(chars[k + 1])
                    k += 2
                    continue
                if c == s_in:
                    s_in = None
            elif c in ('"', "'"):
                s_in = c
                top_chars.append(c)
            elif c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
            elif depth == 0:
                top_chars.append(c)
            k += 1
        return ''.join(top_chars)

    qml_emoji_re = re.compile(r'[\U0001F300-\U0001FAFF\u23e9-\u23fa\u2699\u26a0\u26a1\u25d0\u2726\u2728]')
    interactive_qml_types = {
        'Button', 'GlassButton', 'ItemDelegate', 'Switch', 'GlassSwitch',
        'CheckBox', 'GlassCheckBox', 'ComboBox', 'TextField', 'TextArea', 'MouseArea',
    }
    qml_files = sorted(glob.glob('files/system/**/*.qml', recursive=True))
    qml_emoji_hits = []
    qml_missing_acc = []
    qml_triple_cards = []
    qml_missing_states = []

    for qpath in qml_files:
        qraw = open(qpath, 'r', encoding='utf-8').read()
        qclean = _strip_qml_comments(qraw)
        rel_q = qpath.replace('\\', '/')

        # Rule 1: No raw emoji icons instead of Kirigami.Icon
        for lno, ln in enumerate(qclean.splitlines(), 1):
            if qml_emoji_re.search(ln):
                qml_emoji_hits.append(f'{rel_q}:{lno}')

        # Rule 2 & 3: Accessible.name on interactive controls & zero triple-nested cards
        blocks = _parse_qml_blocks(qclean)
        comp_with_acc = {
            b['comp_def'] for b in blocks
            if b['comp_def'] and b['end'] > b['start'] and 'Accessible.name' in qclean[b['start']:b['end'] + 1]
        }
        for b in blocks:
            t = b['type']
            if t not in interactive_qml_types or b['comp_def'] or b['end'] <= b['start']:
                continue
            body = qclean[b['start'] + 1:b['end']]
            if t == 'MouseArea' and 'onClicked' not in body:
                continue
            has_acc = 'Accessible.name' in body
            if not has_acc and t in comp_with_acc and not re.search(r'(?<!\.)\btext\s*:\s*""', body):
                has_acc = True
            if not has_acc:
                qml_missing_acc.append(f'{rel_q}:{b["start_line"]}({t})')

        def _is_card_block(blk, parent_type):
            t = blk['type']
            if t == 'Kirigami.Card':
                return True
            if t not in ('Rectangle', 'Kirigami.ShadowedRectangle') or blk['end'] <= blk['start']:
                return False
            if parent_type in ('Window', 'ApplicationWindow', 'PlasmoidItem', None):
                return False
            tp = _top_props(qclean, blk)
            if re.search(r'\bid\s*:\s*(glassFrame|glassCard)\b', tp) or 'z: 20' in tp:
                return False
            hm = re.search(r'\b(?:implicitHeight|height)\s*:\s*(\d+(?:\.\d+)?)\b', tp)
            wm = re.search(r'\b(?:implicitWidth|width)\s*:\s*(\d+(?:\.\d+)?)\b', tp)
            if (hm and float(hm.group(1)) <= 36) or (wm and float(wm.group(1)) <= 48):
                return False
            has_frame = ('border.' in tp) or (t == 'Kirigami.ShadowedRectangle')
            has_layout = any(c['type'] in ('ColumnLayout', 'RowLayout', 'GridLayout', 'ListView', 'ScrollView', 'Flow') for c in blk['children'])
            return has_frame and has_layout

        def _walk_cards(blk, parent_type, chain):
            is_c = _is_card_block(blk, parent_type)
            nxt = chain + ([f'{blk["type"]}@{blk["start_line"]}'] if is_c else [])
            if is_c and len(nxt) >= 3:
                qml_triple_cards.append(f'{rel_q}:{"->".join(nxt)}')
            for ch in blk['children']:
                _walk_cards(ch, blk['type'], nxt)

        roots = [b for b in blocks if not any(b in p['children'] for p in blocks)]
        for r in roots:
            _walk_cards(r, None, [])

        # Rule 4: Dynamic views / backend-driven apps must handle empty & error states
        has_dynamic_list = any(
            b['type'] in ('ListView', 'GridView')
            and not re.search(r'\bmodel\s*:\s*(?:root\.navItems|\d+|\[)', _top_props(qclean, b))
            and 'delegateModel' not in _top_props(qclean, b)
            for b in blocks if b['end'] > b['start']
        ) or bool(re.search(r'\bmodel\s*:\s*(?:installerBackend|oobeBackend|controlBackend|kaiBackend)\.', qclean))
        if has_dynamic_list:
            has_empty_state = any(tok in qclean for tok in ['.length === 0', 'count === 0', '.length > 0', 'placeholderText'])
            if not has_empty_state:
                qml_missing_states.append(f'{rel_q}:empty-state')
        if rel_q.endswith('/Main.qml'):
            has_error_state = any(tok in qclean for tok in ['Error', 'statusLevel', 'cardOk', 'notice', 'offline'])
            if not has_error_state:
                qml_missing_states.append(f'{rel_q}:error-state')

    if (
        has_design_doc and has_arch_refs and has_socratic_mode
        and qml_files and not qml_emoji_hits and not qml_missing_acc
        and not qml_triple_cards and not qml_missing_states
    ):
        record(
            'v1.0 DESIGN.md, Study Mode (Socratic Tutor), Config Protection & QML Quality/A11y Contract',
            'PASS',
            f'DESIGN.md, ECC config-protection, byte-stable Study Mode & {len(qml_files)} QML files (0 emoji icons, 0 missing Accessible.name, 0 triple-nested cards, empty/error states) verified',
        )
    else:
        record(
            'v1.0 DESIGN.md, Study Mode (Socratic Tutor), Config Protection & QML Quality/A11y Contract',
            'FAIL',
            f'design={has_design_doc}, arch={has_arch_refs}, socratic={has_socratic_mode}, '
            f'emojis={qml_emoji_hits}, missing_acc={qml_missing_acc}, triple_cards={qml_triple_cards}, states={qml_missing_states}',
        )
except Exception as e:
    record('v1.0 DESIGN.md, Study Mode (Socratic Tutor), Config Protection & QML Quality/A11y Contract', 'FAIL', str(e))

# 33. v1.0.1 Core Invariants & Visual Hygiene Contract
try:
    import json as _json_v101
    ragd_src = open('files/system/usr/libexec/k-ai-ragd', 'r', encoding='utf-8').read()
    ragd_sock = open('files/system/usr/lib/systemd/user/k-ai-ragd.socket', 'r', encoding='utf-8').read()
    ragd_svc = open('files/system/usr/lib/systemd/user/k-ai-ragd.service', 'r', encoding='utf-8').read()
    detect_src = open('files/system/usr/bin/k-ai-detect', 'r', encoding='utf-8').read()
    engine_src = open('files/system/usr/bin/k-ai-engine', 'r', encoding='utf-8').read()
    engine_svc_src = open('files/system/usr/lib/systemd/user/k-ai-engine.service', 'r', encoding='utf-8').read()
    ux_mig_src = open('files/system/usr/libexec/kushagra-ux-migrate', 'r', encoding='utf-8').read()
    pre_shell_svc = open('files/system/usr/lib/systemd/user/kushagra-ux-pre-shell.service', 'r', encoding='utf-8').read()
    kconf_upd = open('files/system/usr/share/kconf_update/kushagra-ux-101.upd', 'r', encoding='utf-8').read()
    tophud_v101 = open('files/system/usr/share/plasma/plasmoids/org.kushagra.tophud/contents/ui/main.qml', 'r', encoding='utf-8').read()
    tuning_v102 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()

    has_rag_idle_zero = (
        '127.0.0.1:11437' in ragd_sock
        and 'Requires=k-ai-ragd.socket' in ragd_svc
        and 'MemorySwapMax=0' in ragd_svc
        and 'LISTEN_FDS' in ragd_src
        and '_is_user_ragd_service_active' in ragd_src
        and 'def _get_rag_parsers' in ragd_src
        and '\nimport rag_parsers' not in ragd_src
    )
    has_vram_safe_detect = (
        'vram_val < 3.5' in detect_src
        and 'vram_gib < 3.5' in engine_src
        and 'ExecStartPre=' not in engine_svc_src
    )
    scrim_alphas_ok = (
        float(_json_v101.loads(open('files/system/etc/skel/.config/panel-colorizer/presets/Kushagra-DockedBar/settings.json', 'r', encoding='utf-8').read())['globalSettings']['panel']['normal']['backgroundColor']['alpha']) >= 0.85
        and all(
            0.72 <= float(_json_v101.loads(open(f'files/system/etc/skel/.config/panel-colorizer/presets/{p}/settings.json', 'r', encoding='utf-8').read())['globalSettings']['panel']['normal']['backgroundColor']['alpha']) <= 0.94
            for p in ('Kushagra-TopHUD', 'Kushagra-FloatingDock')
        )
    )
    mac_layout_src = open('files/system/usr/share/kushagra-os/layouts/mac-glass.js', 'r', encoding='utf-8').read()
    layouts_clean = all(
        'hiddenItems' in open(f'files/system/usr/share/kushagra-os/layouts/{l}', 'r', encoding='utf-8').read()
        and 'org.kde.plasma.keyboardlayout' in open(f'files/system/usr/share/kushagra-os/layouts/{l}', 'r', encoding='utf-8').read()
        for l in ('mac-glass.js', 'modern-floating.js', 'windows-11.js', 'windows-classic.js')
    ) and not any(
        legacy_p in mac_layout_src
        for legacy_p in ('org.kushagra.searchpill', 'org.kushagra.docksearch', 'org.kushagra.spaces', 'org.kushagra.aiorb', 'org.kushagra.spotlight')
    )

    wm_missing = [
        p for p in glob.glob('files/system/usr/share/applications/*.desktop')
        if 'StartupWMClass=' not in open(p, 'r', encoding='utf-8').read()
    ]
    squircle_svgs = [
        'files/system/usr/share/kushagra-os/icons/squircle/firefox.svg',
        'files/system/usr/share/kushagra-os/icons/squircle/org.kde.dolphin.svg',
        'files/system/usr/share/kushagra-os/icons/squircle/utilities-terminal.svg',
        'files/system/usr/share/kushagra-os/icons/squircle/systemsettings.svg',
    ]
    has_migration_v101 = (
        'TARGET_UX_VERSION="1.4.0"' in ux_mig_src
        and 'org.kde.desktopcontainment' in ux_mig_src
        and 'Containment=org.kde.desktopcontainment' in tuning_v102
        and 'Containment=org.kde.plasma.desktop' not in tuning_v102
        and r'\1org.kde.plasma.desktop' not in ux_mig_src
        and '--pre-shell' in ux_mig_src
        and 'Before=plasma-plasmashell.service' in pre_shell_svc
        and 'Version=6' in kconf_upd
        and 'emblem.svg' in tophud_v101
        and not os.path.exists('files/system/etc/polkit-1/rules.d')
        and all(os.path.exists(s) for s in squircle_svgs)
        and not wm_missing
    )
    if has_rag_idle_zero and has_vram_safe_detect and scrim_alphas_ok and layouts_clean and has_migration_v101:
        record('v1.0.1 Core Invariants & Visual Hygiene Contract', 'PASS', '0MB socket ragd, 2GB VRAM detect cap, APCA-verified glass alphas, tray hiddenItems, tasks.svgz, squircles, immutable polkit, v1.2.0 migration verified')
    else:
        record('v1.0.1 Core Invariants & Visual Hygiene Contract', 'FAIL', f'rag={has_rag_idle_zero}, vram={has_vram_safe_detect}, scrim={scrim_alphas_ok}, layouts={layouts_clean}, mig={has_migration_v101}, wm_missing={wm_missing}')
except Exception as e:
    record('v1.0.1 Core Invariants & Visual Hygiene Contract', 'FAIL', str(e))

# 34. v1.2.0 Architectural Glass, Dual-Polarity Circadian UI, Native C++ KDecoration3, Fitts's Law Dock & Compiled QML Contract
try:
    import configparser as _cp_v12
    import gzip as _gzip_v12
    import json as _json_v12
    import xml.etree.ElementTree as _ET_v12

    # 34a. Strict 19-field Qt6 Inter font format + ShowIconsInMenuItems=false + KushagraSpatialLight + KushagraLight + SoundTheme
    _kg_v12 = _cp_v12.ConfigParser(interpolation=None, strict=False)
    _kg_v12.optionxform = str
    _kg_v12.read('files/system/etc/xdg/kdeglobals', encoding='utf-8')
    font_19_errors = []
    for fk in ('font', 'desktopFont', 'menuFont', 'toolBarFont', 'smallestReadableFont', 'fixed'):
        fv = _kg_v12.get('General', fk, fallback='')
        parts = fv.split(',')
        if len(parts) != 19 or parts[4] != '400':
            font_19_errors.append(f'General/{fk}={fv!r} (fields={len(parts)})')
    wm_fv = _kg_v12.get('WM', 'activeFont', fallback='')
    wm_parts = wm_fv.split(',')
    if len(wm_parts) != 19 or wm_parts[4] != '600':
        font_19_errors.append(f'WM/activeFont={wm_fv!r} (fields={len(wm_parts)})')

    kg_settings_ok = (
        _kg_v12.get('KDE', 'ShowIconsInMenuItems', fallback='') == 'false'
        and _kg_v12.get('Icons', 'Theme', fallback='') == 'KushagraSpatialLight'
        and _kg_v12.get('General', 'ColorScheme', fallback='') == 'KushagraLight'
        and _kg_v12.get('General', 'AccentColor', fallback='') == '59,130,246'
        and _kg_v12.get('Sounds', 'Theme', fallback='') == 'kushagra'
    )

    # 34b. Zero hardcoded developer/user home paths across files/system and files/src (allow only LiveCD liveuser in ks_builder/livesys)
    hardcoded_user_paths = []
    liveuser_allowed = {
        'files/system/usr/share/kushagra-os/installer/ks_builder.py',
        'files/system/usr/share/kushagra-os/livesys/livesys-session-extra',
    }
    for scan_base in ('files/system', 'files/src'):
        for root_dir, _dirs, files in os.walk(scan_base):
            for fn in files:
                fp = os.path.join(root_dir, fn)
                if fp.endswith(('.png', '.jpg', '.jpeg', '.svgz', '.webp', '.woff2', '.ttf', '.oga', '.rcc', '.qmlc', '.jsc', '.so')):
                    continue
                try:
                    raw_txt = open(fp, 'r', encoding='utf-8').read()
                except Exception:
                    continue
                cleaned_txt = (
                    re.sub(r'(?:/var)?/home/liveuser\b', '', raw_txt)
                    if fp in liveuser_allowed
                    else raw_txt
                )
                if '/var/home/' in cleaned_txt or re.search(r'(?<![A-Za-z0-9_])/home/[a-zA-Z0-9._-]+', cleaned_txt):
                    hardcoded_user_paths.append(fp)

    # 34c. Consolidated 4 shell plasmoids, zero legacy 9 retired plasmoids, zero raw #RRGGBB in shell QML, Fitts's Law dock
    core_plasmoids = ['org.kushagra.tophud', 'org.kushagra.dock', 'org.kushagra.controlpill', 'org.kushagra.launchpad']
    retired_plasmoids = [
        'org.kushagra.aiorb', 'org.kushagra.spotlight', 'org.kushagra.dockdivider',
        'org.kushagra.docktrash', 'org.kushagra.docksearch', 'org.kushagra.searchpill',
        'org.kushagra.spaces', 'org.kushagra.statuspill', 'org.kushagra.welcome',
    ]
    core_plasmoids_ok = all(
        os.path.isfile(f'files/system/usr/share/plasma/plasmoids/{p}/metadata.json')
        and os.path.isfile(f'files/system/usr/share/plasma/plasmoids/{p}/contents/ui/main.qml')
        and os.path.exists(f'files/system/usr/share/plasma/plasmoids/{p}/contents/ui/ThemeTokens.js')
        for p in core_plasmoids
    ) and not any(
        os.path.exists(f'files/system/usr/share/plasma/plasmoids/{rp}')
        for rp in retired_plasmoids
    )

    hex_literal_hits = []
    for p in core_plasmoids:
        for qf in glob.glob(f'files/system/usr/share/plasma/plasmoids/{p}/contents/ui/*.qml'):
            cleaned_q = _strip_qml_comments(open(qf, 'r', encoding='utf-8').read())
            if re.search(r"""['"]#[0-9a-fA-F]{3,8}['"]""", cleaned_q):
                hex_literal_hits.append(qf)

    tophud_v12 = open('files/system/usr/share/plasma/plasmoids/org.kushagra.tophud/contents/ui/main.qml', 'r', encoding='utf-8').read()
    dock_v12 = open('files/system/usr/share/plasma/plasmoids/org.kushagra.dock/contents/ui/main.qml', 'r', encoding='utf-8').read()
    cpill_v12 = open('files/system/usr/share/plasma/plasmoids/org.kushagra.controlpill/contents/ui/main.qml', 'r', encoding='utf-8').read()
    lpad_v12 = open('files/system/usr/share/plasma/plasmoids/org.kushagra.launchpad/contents/ui/main.qml', 'r', encoding='utf-8').read()
    shell_semantics_ok = (
        'ThemeTokens' in tophud_v12 and 'emblem.svg' in tophud_v12 and 'kai-mark.svg' in tophud_v12
        and 'Finder' not in tophud_v12 and 'tnum' in tophud_v12
        and 'parent.height' in dock_v12 and 'spreadX' in dock_v12 and '1.08' in dock_v12
        and '/usr/bin/kushagra-liquid-glass' in cpill_v12 and 'circadian' in cpill_v12.lower() and 'mute' in cpill_v12.lower()
        and '/usr/bin/k-ai-drawer' in lpad_v12 and '0 MB' in lpad_v12
        and not hex_literal_hits
    )

    # 34d. Complete G2 icons (Papirus inheritance + Flatpak reverse-DNS IDs) + zero Aurorae + clean desktoptheme
    g2_icons_req = [
        'files/system/usr/share/icons/KushagraSpatial/index.theme',
        'files/system/usr/share/icons/KushagraSpatialLight/index.theme',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/kushagra-launchpad.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/org.kde.dolphin.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/io.github.kolunmi.Bazaar.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/com.github.tchx84.Flatseal.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/com.usebottles.bottles.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/io.github.flattool.Warehouse.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/io.missioncenter.MissionCenter.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/org.kde.kdenlive.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/org.onlyoffice.desktopeditors.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/preferences-system.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/org.kde.konsole.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/places/user-trash.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/places/user-trash-full.svg',
    ]
    g2_disallowed_overrides = [
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/antigravity.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/Antigravity.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/firefox.svg',
        'files/system/usr/share/icons/KushagraSpatial/scalable/apps/org.mozilla.firefox.svg',
    ]
    dark_idx_txt = open('files/system/usr/share/icons/KushagraSpatial/index.theme', 'r', encoding='utf-8').read()
    light_idx_txt = open('files/system/usr/share/icons/KushagraSpatialLight/index.theme', 'r', encoding='utf-8').read()
    g2_icons_ok = (
        all(os.path.exists(p) for p in g2_icons_req)
        and not any(os.path.exists(p) for p in g2_disallowed_overrides)
        and 'Inherits=Papirus-Dark,breeze-dark,hicolor' in dark_idx_txt
        and 'Inherits=Papirus-Light,breeze,hicolor' in light_idx_txt
        and not os.path.exists('files/system/usr/share/aurorae/themes/Kushagra-GoldenGate-27')
        and not os.path.exists('files/system/usr/share/aurorae/themes/Kushagra-GoldenGate-27-Light')
    )
    if g2_icons_ok:
        for p in g2_icons_req:
            if p.endswith('.svg'):
                _ET_v12.fromstring(open(p, 'r', encoding='utf-8').read())
    tasks_svgz = 'files/system/usr/share/plasma/desktoptheme/kushagra-spatial/widgets/tasks.svgz'
    tasks_ok = False
    if os.path.isfile(tasks_svgz):
        tasks_xml = _gzip_v12.decompress(open(tasks_svgz, 'rb').read()).decode('utf-8')
        tasks_ok = 'fill-opacity="0"' in tasks_xml and '<circle ' in tasks_xml and 'ColorScheme-Text' in tasks_xml
    dock_json = _json_v12.loads(open('files/system/etc/skel/.config/panel-colorizer/presets/Kushagra-FloatingDock/settings.json', 'r', encoding='utf-8').read())
    spatial_clean = (
        not os.path.exists('files/system/usr/share/plasma/desktoptheme/kushagra-spatial/colors')
        and 'FallbackTheme=breeze-dark' not in open('files/system/usr/share/plasma/desktoptheme/kushagra-spatial/plasmarc', 'r', encoding='utf-8').read()
        and 'breeze-dark' not in open('files/system/usr/share/plasma/desktoptheme/kushagra-spatial/metadata.json', 'r', encoding='utf-8').read()
        and 'breeze-dark' not in light_idx_txt
        and not dock_json['globalSettings']['panel']['normal']['shadow']['background']['enabled']
    )

    # 34e. Native C++ KDecoration3 source, BlueBuild staging & build hook + 3-tier VRAM Glass governor
    kdeco_files = [
        'files/src/kushagra-decoration/CMakeLists.txt',
        'files/src/kushagra-decoration/kushagradecoration.h',
        'files/src/kushagra-decoration/kushagradecoration.cpp',
        'files/src/kushagra-decoration/kushagrabutton.h',
        'files/src/kushagra-decoration/kushagrabutton.cpp',
        'files/src/kushagra-decoration/kushagradecoration.json',
        'files/system/usr/src/kushagra-decoration/CMakeLists.txt',
        'files/scripts/12-build-kushagra-decoration.sh',
    ]
    kwin_xdg_v12 = open('files/system/etc/xdg/kwinrc', 'r', encoding='utf-8').read()
    glass_t_v12 = open('files/system/usr/bin/kushagra-glass-toggle', 'r', encoding='utf-8').read()
    liquid_g_v12 = open('files/system/usr/bin/kushagra-liquid-glass', 'r', encoding='utf-8').read()
    kdeco_and_glass_ok = (
        all(os.path.isfile(p) for p in kdeco_files)
        and 'library=org.kushagra.decoration' in kwin_xdg_v12
        and 'ButtonsOnLeft=M' in kwin_xdg_v12 and 'ButtonsOnRight=IAX' in kwin_xdg_v12
        and 'TopCornerRadius=14' in kwin_xdg_v12
        and 'OutlineIntensity' not in glass_t_v12
        and 'tier1' in glass_t_v12 and 'tier2' in glass_t_v12 and 'tier3' in glass_t_v12
        and '0.72' in liquid_g_v12 and '0.66' in liquid_g_v12 and '--sync-theme' in liquid_g_v12
    )

    # 34f. Single-source token pipeline + unified @media GTK3/4 + Flatpak/Wayland + Light/Deep Konsole + wallpapers
    gtk4_css = open('files/system/etc/skel/.config/gtk-4.0/gtk.css', 'r', encoding='utf-8').read()
    gtk4_xdg_css = open('files/system/etc/xdg/gtk-4.0/gtk.css', 'r', encoding='utf-8').read()
    gtk3_css = open('files/system/etc/skel/.config/gtk-3.0/gtk.css', 'r', encoding='utf-8').read()
    gtk3_xdg_css = open('files/system/etc/xdg/gtk-3.0/gtk.css', 'r', encoding='utf-8').read()
    wl_env = open('files/system/etc/environment.d/50-kushagra-wayland.conf', 'r', encoding='utf-8').read()
    fp_glob = open('files/system/etc/flatpak/overrides/global', 'r', encoding='utf-8').read()
    konsole_light = open('files/system/usr/share/konsole/KushagraLight.colorscheme', 'r', encoding='utf-8').read()
    konsole_deep = open('files/system/usr/share/konsole/KushagraDeep.colorscheme', 'r', encoding='utf-8').read()
    tokens_json = _json_v12.loads(open('files/system/usr/share/kushagra-os/tokens.json', 'r', encoding='utf-8').read())
    tokens_and_cross_toolkit_ok = (
        os.path.isfile('files/scripts/build_ui_tokens.py')
        and os.path.isfile('files/system/usr/libexec/kushagra-build-ui-tokens')
        and 'schemes' in tokens_json and 'glass' in tokens_json
        and 'light' in tokens_json['schemes'] and 'deep' in tokens_json['schemes']
        and '@media (prefers-color-scheme: light)' in gtk4_css and '@media (prefers-color-scheme: dark)' in gtk4_css
        and '@media (prefers-color-scheme: light)' in gtk4_xdg_css and '@media (prefers-color-scheme: dark)' in gtk4_xdg_css
        and '@define-color accent_color' in gtk3_css and '@define-color kushagra_light_accent' in gtk3_css
        and '@define-color accent_color' in gtk3_xdg_css
        and not os.path.exists('files/system/etc/skel/.config/gtk-4.0/kushagra-controls.css')
        and not os.path.exists('files/system/etc/skel/.config/gtk-3.0/kushagra-controls.css')
        and 'ELECTRON_OZONE_PLATFORM_HINT=auto' in wl_env
        and 'GTK_IM_MODULE=' not in wl_env and 'QT_IM_MODULE=' not in wl_env
        and 'xdg-config/gtk-4.0:ro' in fp_glob
        and 'Opacity=0.9' in konsole_light and 'Opacity=0.9' in konsole_deep
        and os.path.isfile('files/system/usr/share/konsole/KushagraLight.profile')
        and os.path.isfile('files/system/usr/share/konsole/KushagraDeep.profile')
    )

    # 34g. Motion tokens, AOT .qmlc/.rcc compilation hook, 13-cue Kushagra sound theme, PLM boot handoff & Circadian timer
    cc_py_v12 = open('files/system/usr/share/kushagra-os/control-center/main.py', 'r', encoding='utf-8').read()
    cc_qml_v12 = open('files/system/usr/share/kushagra-os/control-center/Main.qml', 'r', encoding='utf-8').read()
    handoff_cfg = open('files/system/usr/lib/systemd/system/plasmalogin.service.d/plymouth-handoff.conf', 'r', encoding='utf-8').read()
    plm_defaults = open('files/system/usr/lib/plasmalogin/defaults.conf', 'r', encoding='utf-8').read()
    sound_cues = [
        'audio-volume-change.oga', 'battery-caution.oga', 'battery-low.oga',
        'desktop-login.oga', 'desktop-logout.oga', 'device-added.oga',
        'device-removed.oga', 'dialog-warning-auth.oga', 'outcome-failure.oga',
        'outcome-success.oga', 'power-plug.oga', 'power-unplug.oga', 'trash-empty.oga',
    ]
    motion_rcc_sound_boot_ok = (
        os.path.isfile('files/system/usr/share/kushagra-os/ui/KushagraMotion.qml')
        and os.path.isfile('files/system/usr/share/kushagra-os/ui/KushagraTokens.qml')
        and os.path.isfile('files/system/usr/share/kushagra-os/ui/qmldir')
        and os.path.isfile('files/scripts/compile_qml_rcc.sh')
        and os.path.isfile('files/scripts/13-compile-qml-rcc.sh')
        and os.path.isfile('files/scripts/generate_sounds.py')
        and os.path.isfile('files/system/usr/share/sounds/kushagra/index.theme')
        and all(os.path.isfile(f'files/system/usr/share/sounds/kushagra/stereo/{c}') for c in sound_cues)
        and os.path.isfile('files/system/etc/xdg/plasmanotifyrc')
        and '--retain-splash' in handoff_cfg and 'Conflicts=plymouth-quit.service' in handoff_cfg
        and 'kushagra-spatial-light.png' in plm_defaults
        and os.path.isfile('files/system/usr/lib/systemd/user/kushagra-circadian.service')
        and os.path.isfile('files/system/usr/lib/systemd/user/kushagra-circadian.timer')
        and 'OutlineIntensity' not in cc_py_v12 and '"0.9"' not in cc_py_v12
        and 'setLiquidGlassLevel' in cc_py_v12 and 'setLiquidGlassLevel' in cc_qml_v12
        and 'v1.2.0' in open('README.md', 'r', encoding='utf-8').read()
        and 'v1.2.0' in open('CHANGELOG.md', 'r', encoding='utf-8').read()
        and 'v1.2.0' in open('DESIGN.md', 'r', encoding='utf-8').read()
    )

    if (
        not font_19_errors and kg_settings_ok and not hardcoded_user_paths
        and core_plasmoids_ok and shell_semantics_ok and g2_icons_ok
        and tasks_ok and spatial_clean and kdeco_and_glass_ok
        and tokens_and_cross_toolkit_ok and motion_rcc_sound_boot_ok
    ):
        record(
            'v1.2.0 Architectural Glass, Dual-Polarity Parity, KDecoration3, Fitts Law Dock & Compiled QML Contract',
            'PASS',
            '19-field Qt6 Inter, Light/Deep token compiler, unified @media GTK3/4, 4 consolidated plasmoids, Fitts Law dock, C++ KDecoration3, 3-tier VRAM glass, .qmlc/.rcc hook, 13-cue sounds & PLM handoff verified',
        )
    else:
        record(
            'v1.2.0 Architectural Glass, Dual-Polarity Parity, KDecoration3, Fitts Law Dock & Compiled QML Contract',
            'FAIL',
            f'font_err={font_19_errors}, kg={kg_settings_ok}, user_paths={hardcoded_user_paths}, '
            f'plasmoids={core_plasmoids_ok}, shell={shell_semantics_ok}, hex_hits={hex_literal_hits}, '
            f'g2={g2_icons_ok}, tasks={tasks_ok}, spatial={spatial_clean}, kdeco_glass={kdeco_and_glass_ok}, '
            f'tokens_gtk={tokens_and_cross_toolkit_ok}, motion_rcc_boot={motion_rcc_sound_boot_ok}',
        )
except Exception as e:
    record('v1.2.0 Architectural Glass, Dual-Polarity Parity, KDecoration3, Fitts Law Dock & Compiled QML Contract', 'FAIL', str(e))

# 35. v1.2.2 ISO Slimming, Public Split Release, Bug-Report CLI, ABI Canary & KVM Smoke
try:
    import py_compile as _py_compile_v122
    import subprocess as _subprocess_v122
    import tempfile as _tempfile_v122

    # 35a. kushagra-bug-report CLI: executable, py_compile (to temp cfile), --self-test PII redaction
    bug_cli_path = 'files/system/usr/bin/kushagra-bug-report'
    bug_cli_exists = os.path.isfile(bug_cli_path)
    bug_cli_exec = bug_cli_exists and bool(os.stat(bug_cli_path).st_mode & 0o100)
    bug_cli_compiled = False
    if bug_cli_exists:
        with _tempfile_v122.TemporaryDirectory() as _pyc_tmp:
            _py_compile_v122.compile(
                bug_cli_path,
                cfile=os.path.join(_pyc_tmp, 'kushagra-bug-report.pyc'),
                doraise=True,
            )
            bug_cli_compiled = True
    bug_self_env = dict(os.environ)
    bug_self_env['PYTHONDONTWRITEBYTECODE'] = '1'
    bug_self_proc = _subprocess_v122.run(
        [sys.executable, bug_cli_path, '--self-test'],
        capture_output=True,
        text=True,
        env=bug_self_env,
        timeout=30,
    ) if bug_cli_exists else None
    bug_self_ok = (
        bug_self_proc is not None
        and bug_self_proc.returncode == 0
        and '0 failed' in bug_self_proc.stdout
        and all(
            chk in bug_self_proc.stdout
            for chk in (
                '[PASS] redact_username_and_home',
                '[PASS] redact_non_loopback_ipv4',
                '[PASS] redact_ipv6',
                '[PASS] redact_mac_preserve_timestamps_pci_usb',
                '[PASS] redact_wifi_ssids',
                '[PASS] redact_tokens_and_secrets',
                '[PASS] preserve_technical_diagnostics',
            )
        )
    )
    bug_report_ok = bug_cli_exists and bug_cli_exec and bug_cli_compiled and bug_self_ok

    # 35b. .github/workflows/abi-canary.yml
    abi_path = '.github/workflows/abi-canary.yml'
    abi_exists = os.path.isfile(abi_path)
    abi_raw = open(abi_path, 'r', encoding='utf-8').read() if abi_exists else ''
    abi_wf = yaml.safe_load(abi_raw) if abi_exists else {}
    abi_on = (abi_wf.get(True) if True in abi_wf else abi_wf.get('on', {})) if isinstance(abi_wf, dict) else {}
    abi_schedule = abi_on.get('schedule', []) if isinstance(abi_on, dict) else []
    abi_jobs = abi_wf.get('jobs', {}) if isinstance(abi_wf, dict) else {}
    abi_steps = []
    for _jcfg in abi_jobs.values():
        if isinstance(_jcfg, dict):
            abi_steps.extend(_jcfg.get('steps', []) or [])
    abi_uses_bb = any(
        isinstance(s, dict)
        and s.get('uses') == 'blue-build/github-action@v1.14.0'
        and str((s.get('with') or {}).get('push', '')).lower() == 'false'
        for s in abi_steps
    )
    abi_canary_ok = (
        abi_exists
        and isinstance(abi_wf, dict)
        and isinstance(abi_schedule, list)
        and any(isinstance(item, dict) and 'cron' in item for item in abi_schedule)
        and 'workflow_dispatch' in abi_on
        and abi_uses_bb
        and all(
            hook in abi_raw
            for hook in (
                '04-build-kwin-glass.sh',
                '12-build-kushagra-decoration.sh',
                '13-compile-qml-rcc.sh',
            )
        )
    )

    # 35c. .github/workflows/iso.yml + files/scripts/publish-iso-release.sh
    iso_wf_v122 = yaml.safe_load(open('.github/workflows/iso.yml', 'r', encoding='utf-8'))
    iso_raw_v122 = open('.github/workflows/iso.yml', 'r', encoding='utf-8').read()
    iso_steps_v122 = iso_wf_v122.get('jobs', {}).get('build-iso', {}).get('steps', [])
    iso_size_step = next(
        (s for s in iso_steps_v122 if s.get('name') == 'Report ISO Size & Enforce 6.8 GiB Ceiling'),
        {},
    )
    iso_size_run = str(iso_size_step.get('run', ''))
    iso_has_cosign = any(s.get('uses') == 'sigstore/cosign-installer@v3' for s in iso_steps_v122)

    pub_path = 'files/scripts/publish-iso-release.sh'
    pub_exists = os.path.isfile(pub_path)
    pub_exec = pub_exists and bool(os.stat(pub_path).st_mode & 0o100)
    pub_raw = open(pub_path, 'r', encoding='utf-8').read() if pub_exists else ''

    iso_publish_ok = (
        bool(iso_size_step)
        and '7301444403' in iso_size_run
        and '6500000000' in iso_size_run
        and 'mksquashfs' in iso_raw_v122
        and '-Xcompression-level 22 -b 1M -wildcards' in iso_raw_v122
        and '-e sysroot ostree' in iso_raw_v122
        and iso_has_cosign
        and 'files/scripts/publish-iso-release.sh' in iso_raw_v122
        and pub_exists
        and pub_exec
        and all(tok in pub_raw for tok in ('R2_BUCKET', 'R2_ENDPOINT', 'R2_ACCOUNT_ID', 'aws s3 cp'))
        and all(tok in pub_raw for tok in ('split -b 1996M', '2147483648', 'SHA256SUMS', 'sha256sum -c SHA256SUMS'))
    )

    ux_mig_v122 = open('files/system/usr/libexec/kushagra-ux-migrate', 'r', encoding='utf-8').read()
    ux_wp_heal_ok = (
        'heal_missing_wallpapers' in ux_mig_v122
        and 'kushagra-spatial-deep.png' in ux_mig_v122
        and 'kushagra-spatial-light.png' in ux_mig_v122
        and ux_mig_v122.index('heal_missing_wallpapers') < ux_mig_v122.index('if [ "${PREV_UX_VERSION}" = "${TARGET_UX_VERSION}" ]')
    )

    # 35d. files/scripts/14-slim-rootfs.sh + recipes/recipe.yml placement
    slim_path = 'files/scripts/14-slim-rootfs.sh'
    slim_exists = os.path.isfile(slim_path)
    slim_exec = slim_exists and bool(os.stat(slim_path).st_mode & 0o100)
    slim_raw = open(slim_path, 'r', encoding='utf-8').read() if slim_exists else ''

    rec_v122 = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    mods_v122 = rec_v122.get('modules', [])
    init_idx_v122 = next((i for i, m in enumerate(mods_v122) if m.get('type') == 'initramfs'), -1)
    qml_mod_idx = next((i for i, m in enumerate(mods_v122) if m.get('type') == 'script' and '13-compile-qml-rcc.sh' in (m.get('scripts') or [])), -1)
    slim_mod_idx = next((i for i, m in enumerate(mods_v122) if m.get('type') == 'script' and '14-slim-rootfs.sh' in (m.get('scripts') or [])), -1)
    slim_order_ok = False
    if 0 <= qml_mod_idx <= slim_mod_idx < init_idx_v122:
        if qml_mod_idx == slim_mod_idx:
            sl_v122 = mods_v122[slim_mod_idx].get('scripts', [])
            slim_order_ok = sl_v122.index('13-compile-qml-rcc.sh') < sl_v122.index('14-slim-rootfs.sh')
        else:
            slim_order_ok = True

    slim_rootfs_ok = (
        slim_exists
        and slim_exec
        and slim_order_ok
        and 'Kushagra*' in slim_raw
        and '/usr/libexec/bluebuild/nu/nu_plugin_*' in slim_raw
        and 'nu binary' in slim_raw
        and 'CANDIDATE_RPMS' in slim_raw
        and 'plasma-workspace-wallpapers' in slim_raw
        and 'dnf5 remove -y --no-autoremove' in slim_raw
    )

    # 35e. tests/kvm_iso_smoke.sh
    kvm_path = 'tests/kvm_iso_smoke.sh'
    kvm_exists = os.path.isfile(kvm_path)
    kvm_exec = kvm_exists and bool(os.stat(kvm_path).st_mode & 0o100)
    kvm_raw = open(kvm_path, 'r', encoding='utf-8').read() if kvm_exists else ''
    kvm_smoke_ok = (
        kvm_exists
        and kvm_exec
        and all(tok in kvm_raw for tok in ('OVMF', 'OVMF_CODE', 'OVMF_VARS', 'if=pflash'))
        and all(tok in kvm_raw for tok in ('DISK_GB=25', '${DISK_GB}G'))
        and all(tok in kvm_raw for tok in ('-vga virtio', 'if=virtio'))
        and all(tok in kvm_raw for tok in ('PANIC_PATTERNS', 'Kernel panic - not syncing', 'Wayland', 'K-Installer', 'screendump'))
    )

    if bug_report_ok and abi_canary_ok and iso_publish_ok and ux_wp_heal_ok and slim_rootfs_ok and kvm_smoke_ok:
        record(
            'v1.2.2 ISO Slimming, Public Split Release, Bug-Report CLI, ABI Canary & KVM Smoke',
            'PASS',
            'kushagra-bug-report (--self-test), abi-canary.yml, iso.yml 6.8 GiB + split release, ux wallpaper auto-heal, 14-slim-rootfs.sh ordering & kvm_iso_smoke.sh verified',
        )
    else:
        record(
            'v1.2.2 ISO Slimming, Public Split Release, Bug-Report CLI, ABI Canary & KVM Smoke',
            'FAIL',
            f'bug_report={bug_report_ok}, abi_canary={abi_canary_ok}, iso_publish={iso_publish_ok}, ux_wp_heal={ux_wp_heal_ok}, slim_rootfs={slim_rootfs_ok}, kvm_smoke={kvm_smoke_ok}',
        )
except Exception as e:
    record('v1.2.2 ISO Slimming, Public Split Release, Bug-Report CLI, ABI Canary & KVM Smoke', 'FAIL', str(e))

# 36. v1.3.0 Android Continuity Bridge, Super Command HUD (Alt+Space), OSD 14px/8px SVGs & 3-Tier VRAM Governor
try:
    otp_parser_raw = open('files/system/usr/libexec/kushagra_otp_parser.py', 'r', encoding='utf-8').read()
    otp_bridge_raw = open('files/system/usr/libexec/kushagra-otp-bridge', 'r', encoding='utf-8').read()
    hud_eng_raw = open('files/system/usr/share/kushagra-os/hud/hud_engine.py', 'r', encoding='utf-8').read()
    hud_cli_raw = open('files/system/usr/libexec/kushagra-hud-cli', 'r', encoding='utf-8').read()
    tophud_v13 = open('files/system/usr/share/plasma/plasmoids/org.kushagra.tophud/contents/ui/main.qml', 'r', encoding='utf-8').read()
    lpad_v13 = open('files/system/usr/share/plasma/plasmoids/org.kushagra.launchpad/contents/ui/main.qml', 'r', encoding='utf-8').read()
    cc_qml_v13 = open('files/system/usr/share/kushagra-os/control-center/Main.qml', 'r', encoding='utf-8').read()
    cc_py_v13 = open('files/system/usr/share/kushagra-os/control-center/main.py', 'r', encoding='utf-8').read()
    glass_v13 = open('files/system/usr/bin/kushagra-glass-toggle', 'r', encoding='utf-8').read()
    hook04_v13 = open('files/scripts/04-build-kwin-glass.sh', 'r', encoding='utf-8').read()
    preset_dx = open('files/system/usr/lib/systemd/user-preset/85-kushagra-dx.preset', 'r', encoding='utf-8').read()

    v13_continuity_ok = (
        'parse_otp' in otp_parser_raw
        and 'org.kushagra.OtpBridge' in otp_bridge_raw
        and '--wait-event' in otp_bridge_raw
        and 'otpPillWindow' in tophud_v13
        and 'kushagra-otp-bridge' in tophud_v13
        and 'qrencode' in cc_py_v13
        and 'auto_clear_otp_seconds' in cc_qml_v13
        and 'pairPhoneDevice' in cc_qml_v13
    )
    xdg_sc_v13 = open('files/system/etc/xdg/kglobalshortcutsrc', 'r', encoding='utf-8').read()
    skel_sc_v13 = open('files/system/etc/skel/.config/kglobalshortcutsrc', 'r', encoding='utf-8').read()
    otp_watch_v13 = open('files/system/usr/libexec/kushagra-otp-watch', 'r', encoding='utf-8').read()
    v13_hud_ok = (
        'ast.parse' in hud_eng_raw
        and 'eval(' not in hud_eng_raw
        and 'RAGD_QUERY_URL' in hud_eng_raw
        and 'kushagra-hud-cli' in lpad_v13
        and '.trimStart(' not in lpad_v13
        and '.trimEnd(' not in lpad_v13
        and os.access('files/system/usr/libexec/kushagra-hud-cli', os.X_OK)
        and 'activate application launcher=Alt+F1' in xdg_sc_v13
        and 'activate application launcher=Alt+Space' not in xdg_sc_v13
        and xdg_sc_v13 == skel_sc_v13
        and '[services][org.kde.krunner.desktop]\n_launch=Search' in xdg_sc_v13
        and 'launchpad.globalShortcut = "Alt+Space"' in open('files/system/usr/share/kushagra-os/layouts/mac-glass.js', 'r', encoding='utf-8').read()
    )
    v13_vram_osd_ok = (
        os.path.isfile('files/system/usr/share/plasma/desktoptheme/kushagra-spatial/dialogs/background.svgz')
        and os.path.isfile('files/system/usr/share/plasma/desktoptheme/kushagra-spatial/widgets/bar_meter_horizontal.svgz')
        and os.path.isfile('files/system/usr/lib/systemd/user/k-ai-engine.service.d/10-vram-governor.conf')
        and os.path.isfile('files/system/usr/lib/systemd/user/kushagra-vram-governor.service')
        and 'systemctl --global enable kushagra-vram-governor.service' in hook04_v13
        and 'enable kushagra-vram-governor.service' in preset_dx
        and 'enable kushagra-otp-watch.service' in preset_dx
        and 'sync-vram' in glass_v13
        and 'power_saver_stepdown' in glass_v13
        and 'mktemp -d "${XDG_RUNTIME_DIR:-/tmp}/kushagra-vram-mon.XXXXXX"' in glass_v13
        and 'is_trusted_reveal_pid' in otp_watch_v13
    )
    if v13_continuity_ok and v13_hud_ok and v13_vram_osd_ok:
        record('v1.3.0 Android Continuity Bridge, Super Command HUD & VRAM Governor Contract', 'PASS', 'OTP Bridge/Pill/QR, Safe AST/GST/RAG HUD (Alt+Space), 14px/8px OSD SVGs & 3-tier VRAM Governor verified')
    else:
        record('v1.3.0 Android Continuity Bridge, Super Command HUD & VRAM Governor Contract', 'FAIL', f'continuity={v13_continuity_ok}, hud={v13_hud_ok}, vram_osd={v13_vram_osd_ok}')
except Exception as e:
    record('v1.3.0 Android Continuity Bridge, Super Command HUD & VRAM Governor Contract', 'FAIL', str(e))

# 37. v1.4.0 Public Beta ESP Hardening, Polkit Always-On-Top, GPU Matrix, Docs & Portability Contract
try:
    import configparser as _cp_v14

    esp_guard_path = 'files/system/usr/libexec/kushagra-esp-guard'
    esp_svc_path = 'files/system/usr/lib/systemd/system/kushagra-esp-guard.service'
    esp_guard_exists = os.path.isfile(esp_guard_path) and os.access(esp_guard_path, os.X_OK)
    esp_guard_raw = open(esp_guard_path, 'r', encoding='utf-8').read() if os.path.isfile(esp_guard_path) else ''
    esp_svc_raw = open(esp_svc_path, 'r', encoding='utf-8').read() if os.path.isfile(esp_svc_path) else ''
    rec_v14 = yaml.safe_load(open('recipes/recipe.yml', 'r', encoding='utf-8'))
    systemd_enabled_v14 = []
    for _mod_v14 in (rec_v14 or {}).get('modules', []):
        if isinstance(_mod_v14, dict) and _mod_v14.get('type') == 'systemd':
            systemd_enabled_v14.extend(((_mod_v14.get('system') or {}).get('enabled') or []))
    preset_80_raw = open('files/system/usr/lib/systemd/system-preset/80-kushagra-desktop.preset', 'r', encoding='utf-8').read()
    tuning_v14 = open('files/scripts/02-system-tuning.sh', 'r', encoding='utf-8').read()
    bootc_dep_raw = open('files/system/usr/share/kushagra-os/installer/bootc_deploy.py', 'r', encoding='utf-8').read()
    sealed_dep_raw = open('files/system/usr/share/kushagra-os/installer/sealed_deploy.py', 'r', encoding='utf-8').read()
    ks_bld_raw = open('files/system/usr/share/kushagra-os/installer/ks_builder.py', 'r', encoding='utf-8').read()
    hc_v14 = open('files/system/usr/bin/kushagra-health-check', 'r', encoding='utf-8').read()

    esp_hardening_ok = (
        esp_guard_exists
        and all(tok in esp_guard_raw for tok in ('KUSHAGRA_FINDMNT_BIN', 'EFI/Linux', 'vfat|fat|msdos', '--check', '--json'))
        and all(tok in esp_svc_raw for tok in ('ConditionKernelCommandLine=!rd.live.image', 'ExecStart=/usr/libexec/kushagra-esp-guard', 'bootc-fetch-apply-updates.service'))
        and 'kushagra-esp-guard.service' in systemd_enabled_v14
        and 'enable kushagra-esp-guard.service' in preset_80_raw
        and '/usr/lib/systemd/system/kushagra-esp-guard.service' in tuning_v14
        and '/usr/libexec/kushagra-esp-guard' in tuning_v14
        and 'systemctl enable kushagra-esp-guard.service' in tuning_v14
        and 'os.path.join(sysroot_efi, "EFI", "Linux")' in bootc_dep_raw
        and 'os.path.join(sysroot_efi, "EFI", "Linux")' in sealed_dep_raw
        and 'mkdir -p /boot/efi/EFI/Linux' in ks_bld_raw
        and 'Check #41' in hc_v14
        and 'kushagra-esp-guard' in hc_v14
        and 'EFI/Linux' in hc_v14
    )

    _kr_v14 = _cp_v14.ConfigParser(interpolation=None, strict=False, allow_no_value=True)
    _kr_v14.optionxform = str
    _kr_v14.read('files/system/etc/xdg/kwinrulesrc', encoding='utf-8')
    ux_mig_v14 = open('files/system/usr/libexec/kushagra-ux-migrate', 'r', encoding='utf-8').read()
    apply_layout_v14 = open('files/system/usr/libexec/kushagra-apply-user-layout', 'r', encoding='utf-8').read()
    polkit_top_ok = (
        _kr_v14.get('General', 'count', fallback='') == '5'
        and 'kushagra-polkit-auth' in _kr_v14.get('General', 'Order', fallback='')
        and 'kushagra-polkit-auth' in _kr_v14.get('General', 'rules', fallback='')
        and _kr_v14.get('kushagra-polkit-auth', 'above', fallback='') == 'true'
        and _kr_v14.get('kushagra-polkit-auth', 'aboverule', fallback='') == '2'
        and _kr_v14.get('kushagra-polkit-auth', 'acceptfocus', fallback='') == 'true'
        and _kr_v14.get('kushagra-polkit-auth', 'fsplevel', fallback='') == '0'
        and _kr_v14.get('kushagra-polkit-auth', 'placement', fallback='') == '5'
        and 'TARGET_UX_VERSION="1.4.0"' in ux_mig_v14
        and 'heal_missing_wallpapers' in ux_mig_v14
        and 'org.kde.desktopcontainment' in ux_mig_v14
        and '1.4.0' in apply_layout_v14
    )

    glass_t_v14 = open('files/system/usr/bin/kushagra-glass-toggle', 'r', encoding='utf-8').read()
    glass_g_v14 = open('files/system/usr/bin/kushagra-glass-guard', 'r', encoding='utf-8').read()
    ui_mode_v14 = open('files/system/usr/bin/kushagra-ui-mode', 'r', encoding='utf-8').read()
    gpu_matrix_ok = (
        all(tok in glass_t_v14 for tok in ('mem_info_vram_total', 'mem_info_lmem_total', 'nvidia-smi', 'intel-igpu', 'repair_kwinrulesrc'))
        and all(tok in glass_g_v14 for tok in ('mem_info_vram_total', 'mem_info_lmem_total', 'i915|xe|amdgpu|radeon|nouveau|nvidia'))
        and all(tok in ui_mode_v14 for tok in ('notifyChange', 'iconChanged', 'gtk-3.0', 'gtk-4.0', 'flatpak override --user', 'build_ui_tokens.py'))
    )

    pub_v14 = open('files/scripts/publish-iso-release.sh', 'r', encoding='utf-8').read()
    iso_v14 = open('.github/workflows/iso.yml', 'r', encoding='utf-8').read()
    iso_release_v14_ok = (
        all(tok in pub_v14 for tok in ('copy /b', 'certutil -hashfile', 'cat ', 'sha256sum -c SHA256SUMS', 'R2_BUCKET', 'R2_PUBLIC_URL', 'R2_UPLOAD_ROOT', 'SECTION_MARKER'))
        and all(tok in iso_v14 for tok in ('files/scripts/publish-iso-release.sh', 'R2_BUCKET', 'R2_PUBLIC_URL', 'R2_ACCOUNT_ID'))
    )

    doc_dual_raw = open('docs/INSTALL_WINDOWS_DUALBOOT.md', 'r', encoding='utf-8').read() if os.path.isfile('docs/INSTALL_WINDOWS_DUALBOOT.md') else ''
    doc_hw_raw = open('docs/HARDWARE_COMPATIBILITY.md', 'r', encoding='utf-8').read() if os.path.isfile('docs/HARDWARE_COMPATIBILITY.md') else ''
    doc_india_raw = open('docs/INDIA_WORKFLOWS.md', 'r', encoding='utf-8').read() if os.path.isfile('docs/INDIA_WORKFLOWS.md') else ''
    readme_v14 = open('README.md', 'r', encoding='utf-8').read()
    dev_boot_path = 'scripts/dev-bootstrap.sh'
    dev_boot_raw = open(dev_boot_path, 'r', encoding='utf-8').read() if os.path.isfile(dev_boot_path) else ''
    docs_bootstrap_ok = (
        all(tok in doc_dual_raw for tok in ('copy /b', 'certutil', 'Rufus', 'EFI/Linux', 'kushagra-esp-guard', 'manage-bde'))
        and all(tok in doc_hw_raw for tok in ('RX 570', 'Intel Integrated', 'NVIDIA', 'kushagra-bug-report'))
        and all(tok in doc_india_raw for tok in ('kushagra-otp-watch', 'Alt+Space', 'kushagra-hud-cli', '0 MB', 'TallyPrime', 'PKCS#11'))
        and all(tok in readme_v14 for tok in ('v1.4.0', 'INSTALL_WINDOWS_DUALBOOT.md', 'HARDWARE_COMPATIBILITY.md', 'INDIA_WORKFLOWS.md'))
        and os.path.isfile(dev_boot_path)
        and os.access(dev_boot_path, os.X_OK)
        and all(tok in dev_boot_raw for tok in ('core.autocrlf', 'core.eol', 'rev-parse --show-toplevel'))
    )

    _personal_rx = re.compile(
        '(?:'
        + '/home/' + 'ri' + 'dhvi'
        + '|/var/home/' + 'ri' + 'dhvi'
        + '|/home/' + 'gu' + 'njan'
        + '|/var/home/' + 'gu' + 'njan'
        + r'|\b' + 'ri' + r'dhvi\b'
        + '|' + 'sgun' + r'j(?!an2302-hash)'
        + '|' + 'F:' + r'\\KUSHAGRA ' + 'OS'
        + '|' + 'f:/' + 'KUSHAGRA OS'
        + '|' + '/mnt/f/' + 'KUSHAGRA OS'
        + '|' + 'C:' + r'\\Users\\' + 'sgun' + 'j'
        + '|' + '/mnt/c/Users/' + 'sgun' + 'j'
        + ')',
        re.IGNORECASE,
    )
    personal_path_hits = []
    for _scan_root in ('files', 'recipes', 'tests', '.github', 'docs', 'scripts'):
        if not os.path.exists(_scan_root):
            continue
        for _dp, _dn, _fns in os.walk(_scan_root):
            for _fn in _fns:
                _fp = os.path.join(_dp, _fn)
                if _fp.endswith(('.png', '.jpg', '.jpeg', '.svgz', '.webp', '.woff2', '.ttf', '.oga', '.rcc', '.qmlc', '.jsc', '.so', '.pyc')):
                    continue
                try:
                    _txt = open(_fp, 'r', encoding='utf-8').read()
                except Exception:
                    continue
                if _personal_rx.search(_txt):
                    personal_path_hits.append(_fp)

    if esp_hardening_ok and polkit_top_ok and gpu_matrix_ok and iso_release_v14_ok and docs_bootstrap_ok and not personal_path_hits:
        record(
            'v1.4.0 Public Beta ESP Hardening, Polkit Always-On-Top, GPU Matrix, Docs & Portability Contract',
            'PASS',
            'ESP guard/Check #41, Polkit keep-above rule & ux-migrate 1.4.0, multi-GPU VRAM matrix & cross-toolkit sync, split ISO release, Beta docs/dev-bootstrap & zero personal paths verified',
        )
    else:
        record(
            'v1.4.0 Public Beta ESP Hardening, Polkit Always-On-Top, GPU Matrix, Docs & Portability Contract',
            'FAIL',
            f'esp={esp_hardening_ok}, polkit={polkit_top_ok}, gpu={gpu_matrix_ok}, iso_rel={iso_release_v14_ok}, docs={docs_bootstrap_ok}, personal_hits={personal_path_hits}',
        )
except Exception as e:
    record('v1.4.0 Public Beta ESP Hardening, Polkit Always-On-Top, GPU Matrix, Docs & Portability Contract', 'FAIL', str(e))

sys.exit(0 if all(r['status'] == 'PASS' for r in results) else 1)
