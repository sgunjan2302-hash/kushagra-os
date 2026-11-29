#!/usr/bin/env bash
set -euo pipefail

# Kushagra OS - Opt-In AMDGPU Adaptive Backlight Management (ABM) Hook
# Adjusts /sys/class/drm/card*-eDP-*/amdgpu/panel_power_savings:
#   0 = AC / balanced (full color accuracy, ABM off)
#   2 = Battery / power-saving (balanced ABM level without harsh washout)
# Safely exits 0 when AMDGPU eDP panel_power_savings sysfs is absent (VMs/Intel/desktops).

export PATH="/usr/sbin:/usr/bin:/sbin:/bin:${PATH}"

DRM_DIR="${KUSHAGRA_DRM_DIR:-/sys/class/drm}"
POWER_SUPPLY_DIR="${KUSHAGRA_POWER_SUPPLY_DIR:-/sys/class/power_supply}"

ACTION="auto"
ACTION_SET=0
DRY_RUN=0

usage() {
    cat <<'EOF'
Usage: amd-abm-hook.sh [auto|on|off|status] [OPTIONS]

Commands:
  auto     Set panel_power_savings=0 on AC or 2 on battery (default).
  on       Set panel_power_savings=2 (balanced battery ABM power savings).
  off      Set panel_power_savings=0 (ABM disabled / AC balanced color fidelity).
  status   Show current AMDGPU eDP panel_power_savings sysfs status.

Options:
  --dry-run, -n  Preview target writes without modifying sysfs.
  -h, --help     Show this help message.
EOF
}

find_abm_nodes() {
    local -a found=()
    local node
    if [ -d "$DRM_DIR" ]; then
        shopt -s nullglob
        for node in "${DRM_DIR}"/card*-eDP-*/amdgpu/panel_power_savings; do
            if [ -e "$node" ]; then
                found+=("$node")
            fi
        done
        shopt -u nullglob
    fi
    if [ "${#found[@]}" -gt 0 ]; then
        printf '%s\n' "${found[@]}"
    fi
}

detect_power_source() {
    local mains_online=0
    local mains_offline=0
    local bat_discharging=0
    local ps_dir ps_type online_val bat_status

    if [ ! -d "$POWER_SUPPLY_DIR" ]; then
        printf 'ac'
        return 0
    fi

    shopt -s nullglob
    for ps_dir in "${POWER_SUPPLY_DIR}"/*; do
        [ -d "$ps_dir" ] || continue
        ps_type=""
        if [ -r "${ps_dir}/type" ]; then
            ps_type="$(tr -d '[:space:]' < "${ps_dir}/type" 2>/dev/null | tr '[:upper:]' '[:lower:]' || true)"
        fi
        if [ "$ps_type" = "mains" ] && [ -r "${ps_dir}/online" ]; then
            online_val="$(tr -d '[:space:]' < "${ps_dir}/online" 2>/dev/null || true)"
            if [ "$online_val" = "1" ]; then
                mains_online=1
            elif [ "$online_val" = "0" ]; then
                mains_offline=1
            fi
        elif [ "$ps_type" = "battery" ] && [ -r "${ps_dir}/status" ]; then
            bat_status="$(tr -d '[:space:]' < "${ps_dir}/status" 2>/dev/null | tr '[:upper:]' '[:lower:]' || true)"
            if [ "$bat_status" = "discharging" ]; then
                bat_discharging=1
            fi
        fi
    done
    shopt -u nullglob

    if [ "$bat_discharging" -eq 1 ]; then
        printf 'battery'
    elif [ "$mains_online" -eq 1 ]; then
        printf 'ac'
    elif [ "$mains_offline" -eq 1 ]; then
        printf 'battery'
    else
        printf 'ac'
    fi
}

while [ $# -gt 0 ]; do
    case "$1" in
        auto|on|enable|battery|off|disable|ac|balanced|status)
            if [ "$ACTION_SET" -eq 1 ]; then
                echo "[FAIL] Multiple commands specified ('${ACTION}' and '$1')." >&2
                exit 1
            fi
            ACTION="$1"
            ACTION_SET=1
            shift
            ;;
        --dry-run|-n)
            DRY_RUN=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "[FAIL] Unknown argument: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

ABM_NODES=()
while IFS= read -r line; do
    [ -n "$line" ] && ABM_NODES+=("$line")
done < <(find_abm_nodes)

if [ "${#ABM_NODES[@]}" -eq 0 ]; then
    echo "[INFO] No AMDGPU eDP panel_power_savings sysfs node present; exiting cleanly."
    exit 0
fi

if [ "$ACTION" = "status" ]; then
    for node in "${ABM_NODES[@]}"; do
        cur="unreadable"
        if [ -r "$node" ]; then
            cur="$(tr -d '[:space:]' < "$node" 2>/dev/null || echo "unreadable")"
        fi
        echo "[INFO] ${node}: panel_power_savings=${cur}"
    done
    exit 0
fi

TARGET_LEVEL="0"
POWER_SRC="$(detect_power_source)"
case "$ACTION" in
    auto)
        if [ "$POWER_SRC" = "battery" ]; then
            TARGET_LEVEL="2"
        else
            TARGET_LEVEL="0"
        fi
        ;;
    on|enable|battery)
        TARGET_LEVEL="2"
        ;;
    off|disable|ac|balanced)
        TARGET_LEVEL="0"
        ;;
esac

write_err=0
for node in "${ABM_NODES[@]}"; do
    cur=""
    if [ -r "$node" ]; then
        cur="$(tr -d '[:space:]' < "$node" 2>/dev/null || true)"
    fi

    if [ "$cur" = "$TARGET_LEVEL" ]; then
        echo "[PASS] ${node} already set to panel_power_savings=${TARGET_LEVEL} (mode=${ACTION}, source=${POWER_SRC})."
        continue
    fi

    if [ "$DRY_RUN" -eq 1 ]; then
        echo "[DRY-RUN] Would write panel_power_savings=${TARGET_LEVEL} to ${node} (current: ${cur:-unknown}, mode=${ACTION}, source=${POWER_SRC})."
        continue
    fi

    if [ ! -w "$node" ]; then
        echo "[FAIL] Cannot write ${node} (root privileges required or read-only sysfs node)." >&2
        write_err=1
        continue
    fi

    if printf '%s\n' "$TARGET_LEVEL" > "$node" 2>/dev/null; then
        after="$TARGET_LEVEL"
        if [ -r "$node" ]; then
            after="$(tr -d '[:space:]' < "$node" 2>/dev/null || echo "$TARGET_LEVEL")"
        fi
        echo "[PASS] Set ${node} to panel_power_savings=${after} (mode=${ACTION}, source=${POWER_SRC})."
    else
        echo "[WARN] AMDGPU driver rejected panel_power_savings=${TARGET_LEVEL} on ${node}." >&2
        write_err=1
    fi
done

if [ "$write_err" -ne 0 ]; then
    exit 1
fi

exit 0
