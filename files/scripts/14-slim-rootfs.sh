#!/usr/bin/env bash
set -euo pipefail

echo "==> [Hook 14] Slimming container rootfs for LiveCD ISO footprint..."

# 1a. Remove akonadi-server{,-mysql} before dnf5 remove: Fedora 45 containers lack
#     /var/lib/alternatives entries so update-alternatives --remove in %postun exits 2.
if command -v rpm >/dev/null 2>&1; then
    for pkg in akonadi-server-mysql akonadi-server; do
        if rpm -q "${pkg}" >/dev/null 2>&1; then
            rpm -e --noscripts --nodeps "${pkg}"
        fi
    done
    rm -f -- /etc/alternatives/akonadiserverrc /etc/xdg/akonadi/akonadiserverrc
fi

# 1b. Remove remaining bloat RPMs present in the upstream Fedora Kinoite base image without
#     cascading into Plasma/KWin/Anaconda/Wayland/Kushagra runtime dependencies.
CANDIDATE_RPMS=(
    plasma-workspace-wallpapers
    mariadb
    mariadb-server
    mariadb-backup
    mariadb-errmsg
    mariadb-common
    mariadb-cracklib-password-check
    mariadb-gssapi-server
    python3-botocore
    python3-boto3
    python3-s3transfer
    firefox-langpacks
    cpp
    gdb
    gdb-headless
    hplip
    git-core-doc
    gutenprint
    gutenprint-cups
    google-noto-serif-fonts
    google-noto-serif-cjk-vf-fonts
    default-fonts-cjk-serif
    google-noto-sans-mono-cjk-vf-fonts
    default-fonts-cjk-mono
    ibus
    ibus-panel
    python3-ibus
    ibus-hangul
    ibus-libpinyin
    ibus-anthy
    ibus-anthy-python
    ibus-m17n
    ibus-typing-booster
    ibus-setup
    libpinyin
    libpinyin-data
    anthy-unicode
    kasumi-unicode
    cldr-emoji-annotation
    cldr-emoji-annotation-dtd
    cascadia-mono-nf-fonts
    cascadia-code-pl-fonts
    cascadia-mono-pl-fonts
    cascadia-code-fonts
    cascadia-mono-fonts
)

if command -v rpm >/dev/null 2>&1 && command -v dnf5 >/dev/null 2>&1; then
    PRESENT_RPMS=()
    for pkg in "${CANDIDATE_RPMS[@]}"; do
        if rpm -q "${pkg}" >/dev/null 2>&1; then
            PRESENT_RPMS+=("${pkg}")
        fi
    done

    if [ "${#PRESENT_RPMS[@]}" -gt 0 ]; then
        echo "Removing ${#PRESENT_RPMS[@]} bloat RPMs: ${PRESENT_RPMS[*]}"
        dnf5 remove -y --no-autoremove "${PRESENT_RPMS[@]}"
    else
        echo "No candidate bloat RPMs installed; skipping dnf5 remove."
    fi
fi

# 2. Remove fluid-soundfont-lite-patches payload safely (RPM DB untouched so
#    wildmidi-libs -> gstreamer1-plugins-bad stays intact).
rm -rf -- /usr/share/soundfonts/fluid-soundfont-lite-patches

# 3. Trim stock wallpapers while keeping all Kushagra* themes and Default/Fedora links.
if [ -d /usr/share/wallpapers ]; then
    KEEP_WALLPAPERS=("Default" "Fedora")
    for link in /usr/share/wallpapers/Default /usr/share/wallpapers/Fedora; do
        if [ -L "${link}" ]; then
            target="$(readlink -f "${link}" 2>/dev/null || true)"
            if [ -n "${target}" ] && [ "${target#/usr/share/wallpapers/}" != "${target}" ]; then
                KEEP_WALLPAPERS+=("${target#/usr/share/wallpapers/}")
            fi
        fi
    done

    for entry in /usr/share/wallpapers/*; do
        [ -e "${entry}" ] || [ -L "${entry}" ] || continue
        base="$(basename "${entry}")"
        case "${base}" in
            Kushagra*) continue ;;
        esac
        keep_entry=0
        for keep in "${KEEP_WALLPAPERS[@]}"; do
            if [ "${base}" = "${keep}" ]; then
                keep_entry=1
                break
            fi
        done
        if [ "${keep_entry}" -eq 0 ]; then
            rm -rf -- "${entry}"
        fi
    done
fi

# 4. Replace 227 MiB glibc-all-langpacks (445 MiB raw locale-archive + .real)
#    with lightweight glibc-langpack-en + glibc-langpack-hi (~7 MiB total) so
#    anaconda-core's (glibc-langpack-en or glibc-all-langpacks) dep stays satisfied
#    and dead 223 MiB locale-archive pages are genuinely eliminated.
if command -v rpm >/dev/null 2>&1 && command -v dnf5 >/dev/null 2>&1 && rpm -q glibc-all-langpacks >/dev/null 2>&1; then
    if ! dnf5 install -y --setopt=install_weak_deps=False glibc-langpack-en glibc-langpack-hi; then
        echo "Direct langpack install hit base glibc skew; retrying via dnf5 swap..."
        dnf5 swap -y --setopt=install_weak_deps=False glibc-all-langpacks glibc-langpack-en || true
        dnf5 install -y --setopt=install_weak_deps=False glibc-langpack-hi || true
    fi
    if rpm -q glibc-langpack-en >/dev/null 2>&1 && rpm -q glibc-langpack-hi >/dev/null 2>&1; then
        if rpm -q glibc-all-langpacks >/dev/null 2>&1; then
            dnf5 remove -y --no-autoremove glibc-all-langpacks
        fi
        if ! rpm -q glibc-all-langpacks >/dev/null 2>&1; then
            rm -f -- /usr/lib/locale/locale-archive /usr/lib/locale/locale-archive.real
        fi
    else
        echo "[WARN] glibc-langpack-en/hi unavailable; retaining glibc-all-langpacks."
    fi
fi

# 5. Trim /usr/share/locale keeping only en*, hi*, C, C.*, and locale.alias.
if [ -d /usr/share/locale ]; then
    for entry in /usr/share/locale/*; do
        [ -e "${entry}" ] || [ -L "${entry}" ] || continue
        base="$(basename "${entry}")"
        case "${base}" in
            en*|hi*|C|C.*|locale.alias) continue ;;
            *) rm -rf -- "${entry}" ;;
        esac
    done
fi

# 6. Remove heavy documentation, non-English/Hindi help, localized manpages, and non-en/hi Qt6 translations.
for doc_dir in /usr/share/doc /usr/share/gtk-doc /usr/share/info; do
    if [ -d "${doc_dir}" ]; then
        find "${doc_dir}" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +
    fi
done

if [ -d /usr/share/help ]; then
    for entry in /usr/share/help/*; do
        [ -e "${entry}" ] || [ -L "${entry}" ] || continue
        base="$(basename "${entry}")"
        case "${base}" in
            C|en*|hi*) continue ;;
            *) rm -rf -- "${entry}" ;;
        esac
    done
fi

if [ -d /usr/share/man ]; then
    for entry in /usr/share/man/*; do
        [ -e "${entry}" ] || [ -L "${entry}" ] || continue
        base="$(basename "${entry}")"
        case "${base}" in
            man[0-9]*|mann|en|en_*|en.*|whatis|cat[0-9]*) continue ;;
            [a-z][a-z]*) rm -rf -- "${entry}" ;;
        esac
    done
fi

if [ -d /usr/share/qt6/translations ]; then
    for entry in /usr/share/qt6/translations/*; do
        [ -e "${entry}" ] || [ -L "${entry}" ] || continue
        base="$(basename "${entry}")"
        case "${base}" in
            catalogs.json|qtwebengine_locales|*_en.qm|*_en_*.qm|*_hi.qm|*_hi_*.qm) continue ;;
            *) rm -rf -- "${entry}" ;;
        esac
    done
    if [ -d /usr/share/qt6/translations/qtwebengine_locales ]; then
        for pak in /usr/share/qt6/translations/qtwebengine_locales/*; do
            [ -e "${pak}" ] || [ -L "${pak}" ] || continue
            base="$(basename "${pak}")"
            case "${base}" in
                en*.pak|hi*.pak) continue ;;
                *) rm -rf -- "${pak}" ;;
            esac
        done
    fi
fi

# 7. Keep BlueBuild's nu binary required by default-flatpaks setup, drop unused nu_plugin_* binaries.
rm -rf -- /usr/libexec/bluebuild/nu/nu_plugin_*

# 8. Remove IBus dictionaries, ELF build-ids, Python test suites, and stale non-core /usr/share __pycache__.
rm -rf -- /usr/share/ibus/dicts /usr/lib/.build-id
rm -rf -- /usr/lib*/python3*/test /usr/lib*/python3*/idlelib/idle_test /usr/lib*/python3*/tkinter/test

if [ -d /usr/share ]; then
    find /usr/share -type d -name '__pycache__' \
        ! -path '*/site-packages/*' \
        ! -path '*/kushagra-os/*' \
        -exec rm -rf -- {} +
fi

# 9. Clean package/tool caches, temp files, and truncate non-empty /var/log files for bootc container lint.
for cache_dir in \
    /var/cache/dnf \
    /var/cache/libdnf5 \
    /var/cache/rpm-ostree \
    /var/cache/swcatalog \
    /var/cache/fwupd \
    /var/cache/man; do
    if [ -d "${cache_dir}" ]; then
        find "${cache_dir}" -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +
    fi
done

clean_tmp_dir() {
    local dir="$1"
    [ -d "${dir}" ] || return 0
    local entry base
    for entry in "${dir}"/* "${dir}"/.[!.]* "${dir}"/..?*; do
        [ -e "${entry}" ] || [ -L "${entry}" ] || continue
        base="$(basename "${entry}")"
        case "${dir}/${base}" in
            /tmp/scripts|/tmp/files|/tmp/modules|/tmp/config) continue ;;
        esac
        if command -v mountpoint >/dev/null 2>&1 && mountpoint -q "${entry}"; then
            continue
        fi
        rm -rf -- "${entry}" 2>/dev/null || true
    done
}

clean_tmp_dir /tmp
clean_tmp_dir /var/tmp
rm -rf -- /root/.cache

if [ -d /var/log ]; then
    find /var/log -type f -size +0c -exec truncate -s 0 -- {} + 2>/dev/null || true
fi

if command -v dnf5 >/dev/null 2>&1; then
    dnf5 clean all || true
fi

echo "==> [Hook 14] Rootfs slimming complete."
