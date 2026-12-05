#!/usr/bin/env python3
"""Privileged system-apply helper for Kushagra OS OOBE (runs via pkexec)."""

import json
import os
import pwd
import re
import shutil
import subprocess
import sys

OOBE_FLAG = "/var/lib/kushagra-oobe-pending"
OOBE_DONE = "/etc/kushagra-oobe-done"
OOBE_AUTOLOGIN_CONF = "/etc/plasmalogin.conf.d/00-kushagra-oobe.conf"
USER_AUTOLOGIN_CONF = "/etc/plasmalogin.conf.d/10-user-autologin.conf"
DEFAULT_TIMEZONE = "Asia/Kolkata"
TIMEZONE_RE = re.compile(r"^[A-Za-z_+-]+/[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)?$")
USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
RESERVED_USERS = {"root", "liveuser", "kushagra-oobe", "plasma-setup", "nobody"}

MIN_PASSWORD_LEN = 8
COMMON_WEAK_CORES = {
    "password",
    "passw0rd",
    "qwerty",
    "qwertyui",
    "qwertyuiop",
    "asdfgh",
    "asdfghjk",
    "zxcvbn",
    "zxcvbnm",
    "admin",
    "administrator",
    "welcome",
    "letmein",
    "iloveyou",
    "changeme",
    "default",
    "secret",
    "test",
    "root",
    "guest",
    "system",
    "fedora",
    "linux",
    "ubuntu",
    "sunshine",
    "princess",
    "dragon",
    "monkey",
    "football",
    "baseball",
    "superman",
    "batman",
    "trustno1",
    "master",
    "abcd",
    "abcde",
    "abcdef",
    "abcdefg",
    "abcdefgh",
}
COMMON_WEAK_EXACT = {
    "12345678",
    "123456789",
    "1234567890",
    "00000000",
    "11111111",
    "87654321",
    "987654321",
    "abcd1234",
    "abc12345",
    "pass1234",
    "p@ssw0rd",
    "p@ssword",
    "admin123",
    "root1234",
    "india123",
    "bharat123",
    "namaste123",
}
SIMPLE_SEQUENCES = (
    "01234567890123456789",
    "98765432109876543210",
    "abcdefghijklmnopqrstuvwxyz",
    "zyxwvutsrqponmlkjihgfedcba",
    "qwertyuiopasdfghjklzxcvbnm",
)


def _find_pwscore_bin() -> str | None:
    """Locate pwscore binary cleanly without assuming PATH always includes /usr/bin."""
    found = shutil.which("pwscore")
    if found:
        return found
    if os.path.exists("/usr/bin/pwscore") and os.access("/usr/bin/pwscore", os.X_OK):
        return "/usr/bin/pwscore"
    return None


def _translate_pwquality_reason(reason: str) -> str:
    """Provide a concise Hindi Devanagari explanation for common libpwquality/PAM errors."""
    low = reason.lower()
    if "dictionary" in low or "simplistic" in low or "systematic" in low:
        return "यह पासवर्ड शब्दकोश या बहुत सरल पैटर्न पर आधारित है; कृपया अधिक अनूठा पासवर्ड चुनें।"
    if "palindrome" in low:
        return "पासवर्ड आगे और पीछे से एक जैसा (पैलिंड्रोम) नहीं हो सकता।"
    if "user name" in low or "username" in low:
        return "पासवर्ड में आपका यूज़रनेम शामिल नहीं होना चाहिए।"
    if "shorter than" in low or "too short" in low:
        return "पासवर्ड न्यूनतम 8 अक्षरों से छोटा है।"
    if "same characters" in low or "consecutive" in low or "monotonic" in low or "sequence" in low:
        return "पासवर्ड में लगातार दोहराए गए या सरल क्रमिक अक्षर नहीं होने चाहिए।"
    if "character class" in low or "digits" in low or "uppercase" in low or "lowercase" in low:
        return "पासवर्ड में बड़े/छोटे अक्षर, अंक या प्रतीक मिलाकर कम से कम 2 श्रेणियाँ उपयोग करें।"
    return f"सिस्टम पासवर्ड नीति (PAM) ने इस पासवर्ड को अस्वीकार किया: {reason}"


def _run_pwscore(password: str, username: str) -> tuple[bool, int | None, str]:
    """Run libpwquality pwscore if installed; return (passed, score, error_reason)."""
    pwscore_bin = _find_pwscore_bin()
    if not pwscore_bin:
        return True, None, ""

    cmd = [pwscore_bin]
    uname = username.strip()
    if uname:
        cmd.append(uname)

    env = dict(os.environ)
    env["LC_ALL"] = "C"
    try:
        res = subprocess.run(
            cmd,
            input=f"{password}\n",
            text=True,
            capture_output=True,
            timeout=2,
            env=env,
        )
    except (OSError, subprocess.SubprocessError):
        return True, None, ""

    if res.returncode == 0:
        out_lines = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip()]
        if out_lines:
            try:
                parsed = int(out_lines[-1])
                return True, max(0, min(100, parsed)), ""
            except ValueError:
                return True, None, ""
        return True, None, ""

    raw_err = (res.stderr or res.stdout or "").strip()
    # Exit code 3 or missing cracklib dictionary indicates IO/config unavailability rather than weak password.
    if (
        res.returncode == 3
        or "error reading configuration" in raw_err.lower()
        or "error loading dictionary" in raw_err.lower()
    ):
        return True, None, ""

    cleaned = " ".join(
        ln.strip()
        for ln in raw_err.splitlines()
        if ln.strip() and not ln.strip().lower().startswith("password quality check failed")
    ).strip()
    return False, 0, cleaned or "Password does not meet system quality requirements."


def validate_password_policy(password: str, username: str = "", use_pwscore: bool = True) -> dict:
    """Validate password against Fedora 45 FESCo #3589 PAM/pwquality expectations."""
    uname = username.strip().lower()
    pw_lower = password.lower()

    has_forbidden_colon = ":" in password
    has_control_chars = any(ord(ch) < 32 or ord(ch) == 127 for ch in password)
    no_forbidden = not has_forbidden_colon and not has_control_chars

    min_length = len(password) >= MIN_PASSWORD_LEN
    has_lower = any(ch.islower() for ch in password)
    has_upper = any(ch.isupper() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    has_symbol = any(not ch.isalnum() for ch in password)
    class_count = sum((has_lower, has_upper, has_digit, has_symbol))
    mixed_classes = class_count >= 2

    not_username = True
    if uname and password:
        if pw_lower == uname or (len(uname) >= 3 and (uname in pw_lower or uname[::-1] in pw_lower)):
            not_username = False

    alpha_core = re.sub(r"[^a-z]+", "", pw_lower)
    alnum_core = re.sub(r"[^a-z0-9]+", "", pw_lower)
    is_simple_seq = len(alnum_core) >= 6 and any(alnum_core in seq for seq in SIMPLE_SEQUENCES)
    is_low_diversity = len(password) >= MIN_PASSWORD_LEN and len(set(password)) < 4
    is_weak_core_variant = alpha_core in COMMON_WEAK_CORES and (class_count <= 2 or len(password) < 12)
    not_dictionary = (
        pw_lower not in COMMON_WEAK_EXACT
        and pw_lower not in COMMON_WEAK_CORES
        and alnum_core not in COMMON_WEAK_EXACT
        and alnum_core not in COMMON_WEAK_CORES
        and not is_weak_core_variant
        and not is_simple_seq
        and not is_low_diversity
    )

    checks = {
        "minLength": min_length,
        "mixedClasses": mixed_classes,
        "noForbiddenChars": no_forbidden,
        "notUsername": not_username,
        "notDictionary": not_dictionary,
    }

    if not password:
        return {
            "valid": False,
            "score": 0,
            "level": "empty",
            "label": "Empty",
            "labelHi": "खाली",
            "error": "Password cannot be empty.",
            "errorHi": "पासवर्ड खाली नहीं हो सकता।",
            "checks": checks,
        }

    # Heuristic base score (0..100) for live visual feedback
    heuristic = 0
    if len(password) >= 8:
        heuristic += 25
    elif len(password) >= 4:
        heuristic += 10
    if len(password) >= 12:
        heuristic += 15
    if len(password) >= 16:
        heuristic += 10
    heuristic += {0: 0, 1: 10, 2: 25, 3: 35, 4: 45}[class_count]
    if len(set(password)) >= 8:
        heuristic += 5
    heuristic = max(0, min(100, heuristic))

    if has_forbidden_colon:
        return {
            "valid": False,
            "score": 0,
            "level": "weak",
            "label": "Invalid",
            "labelHi": "अमान्य",
            "error": "Password cannot contain ':' (colon).",
            "errorHi": "पासवर्ड में ':' (कोलन) का उपयोग नहीं किया जा सकता।",
            "checks": checks,
        }
    if has_control_chars:
        return {
            "valid": False,
            "score": 0,
            "level": "weak",
            "label": "Invalid",
            "labelHi": "अमान्य",
            "error": "Password cannot contain newlines or control characters.",
            "errorHi": "पासवर्ड में नई लाइन या कंट्रोल अक्षर अनुमत नहीं हैं।",
            "checks": checks,
        }
    if not min_length:
        return {
            "valid": False,
            "score": min(heuristic, 25),
            "level": "weak",
            "label": "Too Short",
            "labelHi": "बहुत छोटा",
            "error": "Password must be at least 8 characters.",
            "errorHi": "पासवर्ड कम से कम 8 अक्षरों का होना चाहिए।",
            "checks": checks,
        }
    if not mixed_classes:
        return {
            "valid": False,
            "score": min(heuristic, 30),
            "level": "weak",
            "label": "Weak",
            "labelHi": "कमज़ोर",
            "error": "Use at least 2 character types (uppercase, lowercase, numbers, or symbols).",
            "errorHi": "कम से कम 2 प्रकार के अक्षर उपयोग करें (बड़े/छोटे अक्षर, अंक या प्रतीक)।",
            "checks": checks,
        }
    if not not_username:
        return {
            "valid": False,
            "score": min(heuristic, 25),
            "level": "weak",
            "label": "Weak",
            "labelHi": "कमज़ोर",
            "error": "Password cannot contain your username.",
            "errorHi": "पासवर्ड में आपका यूज़रनेम शामिल नहीं होना चाहिए।",
            "checks": checks,
        }
    if not not_dictionary:
        return {
            "valid": False,
            "score": min(heuristic, 25),
            "level": "weak",
            "label": "Weak",
            "labelHi": "कमज़ोर",
            "error": "Password is too common or predictable. Choose a stronger password.",
            "errorHi": "यह पासवर्ड बहुत सामान्य या अनुमान लगाने योग्य है। कृपया मज़बूत पासवर्ड चुनें।",
            "checks": checks,
        }

    pw_score_val = None
    if use_pwscore:
        ok_pw, pw_score_val, pw_reason = _run_pwscore(password, username)
        if not ok_pw:
            checks["notDictionary"] = False
            return {
                "valid": False,
                "score": min(heuristic, 25),
                "level": "weak",
                "label": "Weak",
                "labelHi": "कमज़ोर",
                "error": pw_reason,
                "errorHi": _translate_pwquality_reason(pw_reason),
                "checks": checks,
            }

    final_score = pw_score_val if pw_score_val is not None else heuristic
    final_score = max(35, min(100, final_score))

    if final_score >= 65 or (len(password) >= 12 and class_count >= 3):
        level, label, label_hi = "strong", "Strong", "मज़बूत"
    elif final_score >= 45:
        level, label, label_hi = "good", "Good", "अच्छा"
    else:
        level, label, label_hi = "fair", "Fair", "ठीक"

    return {
        "valid": True,
        "score": final_score,
        "level": level,
        "label": label,
        "labelHi": label_hi,
        "error": "",
        "errorHi": "",
        "checks": checks,
    }


def format_pam_error(raw_output: str) -> str:
    """Convert raw chpasswd/PAM stderr into a concise human-readable message for OOBE."""
    lines = [ln.strip() for ln in (raw_output or "").splitlines() if ln.strip()]
    bad_pw_reasons = []
    other_lines = []

    for ln in lines:
        if "bad password:" in ln.lower():
            idx = ln.lower().find("bad password:")
            reason = ln[idx + len("bad password:"):].strip()
            if reason:
                bad_pw_reasons.append(reason)
        elif not ln.lower().startswith("chpasswd: password for"):
            other_lines.append(ln)

    if bad_pw_reasons:
        return f"Password rejected by system policy (PAM): {' '.join(bad_pw_reasons)}"

    joined = " ".join(other_lines) if other_lines else (raw_output or "").strip()
    if "authentication token manipulation error" in joined.lower():
        return (
            "Password rejected by system security policy (PAM). "
            "Use at least 8 characters with mixed character types and avoid dictionary words or your username."
        )
    if joined:
        cleaned = re.sub(r"^chpasswd:\s*(?:\([^)]+\)\s*)?", "", joined, flags=re.IGNORECASE)
        return f"Failed to set password (PAM): {cleaned}"
    return "Password rejected by system security policy (PAM)."


def rollback_user(username: str) -> None:
    """Roll back partially created account and home directory cleanly."""
    userdel_bin = "/usr/sbin/userdel" if os.path.exists("/usr/sbin/userdel") else shutil.which("userdel")
    if userdel_bin:
        subprocess.run([userdel_bin, "-r", username], capture_output=True, text=True, check=False)


def run_checked(cmd, input_text=None):
    """Run subprocess without shell interpolation and raise descriptive error on failure."""
    res = subprocess.run(cmd, input=input_text, text=True, capture_output=True)
    if res.returncode != 0:
        detail = (res.stderr or res.stdout or f"exit {res.returncode}").strip()
        raise RuntimeError(f"Command {' '.join(cmd)} failed: {detail}")
    return res


def configure_timezone(
    timezone: str = DEFAULT_TIMEZONE,
    *,
    etc_localtime: str = "/etc/localtime",
    zoneinfo_dir: str = "/usr/share/zoneinfo",
    run_system_tools: bool = True,
) -> str:
    """Apply system timezone cleanly (default IST Asia/Kolkata) and enable NTP."""
    raw_tz = (timezone or "").strip() or DEFAULT_TIMEZONE
    if ".." in raw_tz or not TIMEZONE_RE.match(raw_tz):
        raw_tz = DEFAULT_TIMEZONE

    zone_target = os.path.join(zoneinfo_dir, *raw_tz.split("/"))
    if not os.path.isfile(zone_target):
        raw_tz = DEFAULT_TIMEZONE
        zone_target = os.path.join(zoneinfo_dir, *raw_tz.split("/"))
    if not os.path.isfile(zone_target):
        return ""

    if run_system_tools and etc_localtime == "/etc/localtime" and shutil.which("timedatectl"):
        subprocess.run(["timedatectl", "set-timezone", raw_tz], check=False, capture_output=True, text=True)
        subprocess.run(["timedatectl", "set-ntp", "true"], check=False, capture_output=True, text=True)

    parent_dir = os.path.dirname(etc_localtime)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    try:
        cur_real = os.path.realpath(etc_localtime) if os.path.lexists(etc_localtime) else ""
        if cur_real != os.path.realpath(zone_target):
            tmp_link = f"{etc_localtime}.tmp.{os.getpid()}"
            if os.path.lexists(tmp_link):
                os.unlink(tmp_link)
            os.symlink(zone_target, tmp_link)
            os.replace(tmp_link, etc_localtime)
    except OSError:
        pass
    return raw_tz


def configure_locale(
    home_dir: str,
    language: str,
    *,
    etc_locale_conf: str = "/etc/locale.conf",
    run_system_tools: bool = True,
) -> str:
    """Apply consistent LANG and LC_TIME (en_IN/hi_IN) to system and Plasma Formats."""
    target_locale = "hi_IN.UTF-8" if language == "hi_IN" else "en_IN.UTF-8"

    if run_system_tools and shutil.which("localectl"):
        subprocess.run(
            ["localectl", "set-locale", f"LANG={target_locale}", f"LC_TIME={target_locale}"],
            check=False,
        )

    if etc_locale_conf:
        etc_parent = os.path.dirname(etc_locale_conf)
        if etc_parent:
            os.makedirs(etc_parent, exist_ok=True)
        with open(etc_locale_conf, "w", encoding="utf-8") as fp:
            fp.write(f"LANG={target_locale}\nLC_TIME={target_locale}\n")

    cfg_dir = os.path.join(home_dir, ".config")
    os.makedirs(cfg_dir, exist_ok=True)
    with open(os.path.join(cfg_dir, "plasma-localerc"), "w", encoding="utf-8") as fp:
        fp.write(f"[Formats]\nLANG={target_locale}\nLC_TIME={target_locale}\n")

    return target_locale


def configure_fcitx5(home_dir: str, language: str) -> None:
    """Provision Fcitx5 Wayland input method profile with Hindi m17n support."""
    fcitx_dir = os.path.join(home_dir, ".config", "fcitx5")
    os.makedirs(fcitx_dir, exist_ok=True)

    # Set verified m17n Hindi layouts alongside Indian English keyboard
    if language == "hi_IN":
        items = ["keyboard-in-eng", "m17n_hi_itrans", "m17n_hi_inscript2"]
    else:
        items = ["keyboard-in-eng", "m17n_hi_itrans"]

    lines = [
        "[Groups/0]",
        "Name=Default",
        "Default Layout=in-eng",
        f"DefaultIM={items[0]}",
        "",
    ]
    for idx, im_name in enumerate(items):
        lines.extend([
            f"[Groups/0/Items/{idx}]",
            f"Name={im_name}",
            "Layout=",
            "",
        ])
    lines.extend(["[GroupOrder]", "0=Default", ""])

    with open(os.path.join(fcitx_dir, "profile"), "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines))


def stage_workspace_hook(home_dir: str, workspace_style: str) -> None:
    """Install one-shot autostart script to apply the chosen KDE Plasma 6 layout."""
    raw_style = (workspace_style or "mac-glass").strip().lower()
    if raw_style in ("classic", "familiar", "windows", "windows-11"):
        style = "windows-11"
    else:
        style = "mac-glass"
    autostart_dir = os.path.join(home_dir, ".config", "autostart")
    os.makedirs(autostart_dir, exist_ok=True)
    desktop_path = os.path.join(autostart_dir, "kushagra-firstboot-layout.desktop")
    content = "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        "Name=Kushagra OS Apply Initial Layout",
        f"Exec=/usr/libexec/kushagra-apply-user-layout {style}",
        "NoDisplay=true",
        "X-KDE-autostart-phase=2",
        "",
    ])
    with open(desktop_path, "w", encoding="utf-8") as fp:
        fp.write(content)


def configure_plasmalogin(username: str, autologin: bool) -> None:
    """Remove OOBE autologin and configure normal user autologin or password login."""
    conf_dir = "/etc/plasmalogin.conf.d"
    os.makedirs(conf_dir, exist_ok=True)
    os.chmod(conf_dir, 0o755)
    if os.path.exists(OOBE_AUTOLOGIN_CONF):
        os.remove(OOBE_AUTOLOGIN_CONF)

    if autologin:
        with open(USER_AUTOLOGIN_CONF, "w", encoding="utf-8") as fp:
            fp.write(f"[Autologin]\nUser={username}\nSession=plasma.desktop\nRelogin=false\n")
        os.chmod(USER_AUTOLOGIN_CONF, 0o644)
    elif os.path.exists(USER_AUTOLOGIN_CONF):
        os.remove(USER_AUTOLOGIN_CONF)

    if shutil.which("restorecon"):
        subprocess.run(["restorecon", "-RF", conf_dir], check=False)


def main() -> int:
    if os.geteuid() != 0:
        print("Error: kushagra-oobe-apply must run as root via pkexec.", file=sys.stderr)
        return 1

    if not os.path.exists(OOBE_FLAG):
        print("Error: OOBE setup is no longer pending.", file=sys.stderr)
        return 1

    try:
        payload = json.load(sys.stdin)
    except Exception as exc:
        print(f"Error parsing setup payload: {exc}", file=sys.stderr)
        return 1

    raw_fullname = str(payload.get("fullname", "")).replace(":", " ")
    fullname = " ".join(raw_fullname.split()).strip() or "Kushagra User"
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))
    autologin = bool(payload.get("autologin", False))
    workspace_style = str(payload.get("workspaceStyle", "mac-glass")).strip()
    language = str(payload.get("language", "en_IN")).strip()
    timezone = str(payload.get("timezone", DEFAULT_TIMEZONE)).strip() or DEFAULT_TIMEZONE

    if not USERNAME_RE.match(username) or username in RESERVED_USERS:
        print(f"Invalid or reserved username: {username}", file=sys.stderr)
        return 1

    # Validate password policy BEFORE creating the account (FESCo #3589)
    pw_check = validate_password_policy(password, username, use_pwscore=True)
    if not pw_check.get("valid", False):
        err_msg = pw_check.get("errorHi") if language == "hi_IN" else pw_check.get("error")
        print(err_msg or pw_check.get("error") or "Invalid password.", file=sys.stderr)
        return 1

    # Reject if user already exists to prevent accidental takeover
    try:
        pwd.getpwnam(username)
        print(f"User '{username}' already exists.", file=sys.stderr)
        return 1
    except KeyError:
        pass

    user_created = False
    handoff_scheduled = False
    try:
        # 1. Create admin account in wheel group and set password via PAM-enabled chpasswd
        run_checked(["/usr/sbin/useradd", "-m", "-G", "wheel", "-c", fullname, "-s", "/bin/bash", username])
        user_created = True

        pw_res = subprocess.run(
            ["/usr/sbin/chpasswd"],
            input=f"{username}:{password}\n",
            text=True,
            capture_output=True,
        )
        if pw_res.returncode != 0:
            raw_pam_err = (pw_res.stderr or pw_res.stdout or f"exit {pw_res.returncode}").strip()
            rollback_user(username)
            user_created = False
            print(format_pam_error(raw_pam_err), file=sys.stderr)
            return 1

        user_info = pwd.getpwnam(username)
        home_dir = user_info.pw_dir

        # Clean up any LiveCD desktop installer link inherited from /etc/skel
        liveinst_shortcut = os.path.join(home_dir, "Desktop", "liveinst.desktop")
        if os.path.exists(liveinst_shortcut):
            os.remove(liveinst_shortcut)

        # 2. Apply locale, IST timezone (Asia/Kolkata default) & Fcitx5 Indic configuration
        configure_locale(home_dir, language)
        configure_timezone(timezone)
        configure_fcitx5(home_dir, language)

        # 3. Stage selected Plasma 6 workspace layout (Familiar vs Studio)
        stage_workspace_hook(home_dir, workspace_style)

        # 4. Fix ownership and SELinux labels on the newly populated home directory
        run_checked(["/usr/bin/chown", "-R", f"{username}:{username}", home_dir])
        if shutil.which("restorecon"):
            subprocess.run(["restorecon", "-RF", home_dir], check=False)

        # 5. Verify systemd-run, configure plasmalogin, and schedule DRM/VT-safe handoff
        # BEFORE marking OOBE_DONE / removing OOBE_FLAG so errors remain recoverable
        systemd_run_bin = shutil.which("systemd-run")
        if not systemd_run_bin:
            raise RuntimeError("systemd-run not found; cannot schedule OOBE session handoff.")

        configure_plasmalogin(username, autologin)

        handoff_script = (
            "systemctl stop plasmalogin.service 2>/dev/null || true; "
            "loginctl terminate-user kushagra-oobe 2>/dev/null || true; "
            "for _ in $(seq 1 50); do "
            "loginctl list-sessions --no-legend 2>/dev/null | grep -qE 'kushagra-oobe|plasmalogin' || break; "
            "sleep 0.2; "
            "done; "
            "udevadm settle --timeout=5 2>/dev/null || true; "
            "systemctl start plasmalogin.service"
        )
        handoff_res = subprocess.run(
            [
                systemd_run_bin,
                "--on-active=1",
                "--unit=kushagra-oobe-handoff",
                "/bin/bash",
                "-c",
                handoff_script,
            ],
            text=True,
            capture_output=True,
        )
        if handoff_res.returncode != 0:
            detail = (handoff_res.stderr or handoff_res.stdout or f"exit {handoff_res.returncode}").strip()
            raise RuntimeError(f"Failed to schedule OOBE handoff via systemd-run: {detail}")
        handoff_scheduled = True

        # 6. Mark OOBE complete permanently and disable OOBE service
        with open("/etc/plasma-setup-done", "w", encoding="utf-8") as fp:
            fp.write("done\n")
        os.chmod("/etc/plasma-setup-done", 0o644)
        with open(OOBE_DONE, "w", encoding="utf-8") as fp:
            fp.write("done\n")
        os.chmod(OOBE_DONE, 0o644)
        if os.path.exists(OOBE_FLAG):
            os.remove(OOBE_FLAG)
        subprocess.run(["systemctl", "disable", "kushagra-oobe.service"], check=False)

        return 0
    except Exception as exc:
        if user_created and not handoff_scheduled:
            rollback_user(username)
        print(f"Setup failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
