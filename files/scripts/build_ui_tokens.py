#!/usr/bin/env python3
"""
Kushagra OS v1.2.0 Design Token Compiler & Runtime Parity Tool.

Reads the canonical token specification (`tokens.json`) and compiles:
  - KDE Plasma color schemes (`KushagraLight`, `KushagraDeep`, `*HC`)
  - Panel Colorizer v8.2.0 presets (`Kushagra-TopHUD`, `Kushagra-FloatingDock`, `Kushagra-DockedBar`)
  - Konsole colorschemes & profiles (`KushagraLight`, `KushagraDeep`)
  - Unified GTK4 (`@media prefers-color-scheme`) and GTK3 (`@define-color`) CSS & `settings.ini`
  - Flatpak global overrides & Wayland Ozone environment config
  - System KDE XDG defaults (`kdeglobals`, `konsolerc`, `breezerc`, `kscreenlockerrc`)
  - QML singleton (`KushagraTokens.qml`) & JS helper (`tokens.js`)

Usage:
  build_ui_tokens.py --compile-repo [--check]
  build_ui_tokens.py --check
  build_ui_tokens.py --apply <light|deep> [--glass-level 0..100] [--high-contrast] [--json]
"""

from __future__ import annotations

import argparse
import configparser
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SYSTEM_TOKENS = Path("/usr/share/kushagra-os/tokens.json")
REPO_TOKENS = REPO_ROOT / "files/system/usr/share/kushagra-os/tokens.json"

LEGACY_COLOR_SCHEMES = (
    "KushagraGoldenGateDark.colors",
    "KushagraGoldenGateLight.colors",
    "KushagraGlassDark.colors",
    "KushagraGlassLight.colors",
    "KushagraMicaDark.colors",
    "KushagraMicaDarkHC.colors",
    "KushagraMicaLight.colors",
    "KushagraMicaLightHC.colors",
)
CANONICAL_COLOR_SCHEMES = (
    "KushagraLight.colors",
    "KushagraDeep.colors",
    "KushagraLightHC.colors",
    "KushagraDeepHC.colors",
)

LEGACY_PRESET_DIRS = (
    "Kushagra-GG27-Top",
    "Kushagra-GG27-Top-Frosted",
    "Kushagra-GG27-Dock",
    "Kushagra-TopHud",
    "Kushagra-Spaces",
)
CANONICAL_PRESET_DIRS = (
    "Kushagra-TopHUD",
    "Kushagra-FloatingDock",
    "Kushagra-DockedBar",
)

LEGACY_KONSOLE_FILES = (
    "KushagraGG27.colorscheme",
    "KushagraGG27.profile",
    "KushagraGG27Light.colorscheme",
    "KushagraGG27Light.profile",
)
CANONICAL_KONSOLE_FILES = (
    "KushagraLight.colorscheme",
    "KushagraLight.profile",
    "KushagraDeep.colorscheme",
    "KushagraDeep.profile",
)


def resolve_tokens_path(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).resolve()
    if REPO_TOKENS.is_file():
        return REPO_TOKENS
    if DEFAULT_SYSTEM_TOKENS.is_file():
        return DEFAULT_SYSTEM_TOKENS
    raise FileNotFoundError("Could not locate kushagra-os tokens.json")


def load_tokens(tokens_path: Path) -> dict[str, Any]:
    return json.loads(tokens_path.read_text(encoding="utf-8"))


def hex_to_rgb_tuple(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def hex_to_rgb_csv(hex_color: str) -> str:
    r, g, b = hex_to_rgb_tuple(hex_color)
    return f"{r},{g},{b}"


def hex_to_rgba_css(hex_color: str, alpha: float) -> str:
    r, g, b = hex_to_rgb_tuple(hex_color)
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def blend_over_rgb(
    fg_hex: str, alpha: float, bg_hex: str
) -> tuple[float, float, float]:
    fr, fg, fb = hex_to_rgb_tuple(fg_hex)
    br, bg, bb = hex_to_rgb_tuple(bg_hex)
    return (
        fr * alpha + br * (1.0 - alpha),
        fg * alpha + bg * (1.0 - alpha),
        fb * alpha + bb * (1.0 - alpha),
    )


def relative_luminance_wcag(rgb: tuple[float, float, float]) -> float:
    linear = []
    for channel in rgb:
        s = channel / 255.0
        linear.append(s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def wcag_contrast_ratio(
    fg_rgb: tuple[float, float, float], bg_rgb: tuple[float, float, float]
) -> float:
    l1 = relative_luminance_wcag(fg_rgb)
    l2 = relative_luminance_wcag(bg_rgb)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def apca_contrast_lc(
    txt_rgb: tuple[float, float, float], bg_rgb: tuple[float, float, float]
) -> float:
    def y_apca(rgb: tuple[float, float, float]) -> float:
        r, g, b = (c / 255.0 for c in rgb)
        y = 0.2126729 * (r**2.4) + 0.7151522 * (g**2.4) + 0.0721750 * (b**2.4)
        return y + (0.022 - y) ** 1.414 if y < 0.022 else y

    yt = y_apca(txt_rgb)
    yb = y_apca(bg_rgb)
    if abs(yb - yt) < 0.0005:
        return 0.0
    if yb > yt:
        sapc = (yb**0.56 - yt**0.57) * 1.14
        return 0.0 if sapc < 0.1 else (sapc - 0.027) * 100.0
    sapc = (yb**0.65 - yt**0.62) * 1.14
    return 0.0 if sapc > -0.1 else (sapc + 0.027) * 100.0


def clamp_glass_level(raw_level: int | float) -> int:
    return max(0, min(100, int(round(raw_level))))


def compute_glass_metrics(
    tokens: dict[str, Any], polarity: str, glass_level: int
) -> dict[str, float | int]:
    level = clamp_glass_level(glass_level)
    glass_cfg = tokens["glass"]
    pol_key = "light" if polarity == "light" else "deep"
    pol_cfg = glass_cfg[pol_key]

    floor_alpha = float(pol_cfg["floorAlpha"])
    default_alpha = float(pol_cfg["defaultAlpha"])
    max_alpha = float(pol_cfg["maxAlpha"])

    if level <= 50:
        t = level / 50.0
        alpha = floor_alpha + t * (default_alpha - floor_alpha)
    else:
        t = (level - 50) / 50.0
        alpha = default_alpha + t * (max_alpha - default_alpha)

    clamped_alpha = max(floor_alpha, min(0.98, round(alpha, 3)))
    blur_cfg = glass_cfg["blurStrength"]
    blur_val = int(
        round(
            blur_cfg["min"]
            + (level / 100.0) * (blur_cfg["max"] - blur_cfg["min"])
        )
    )
    return {
        "level": level,
        "chrome_alpha": clamped_alpha,
        "floor_alpha": floor_alpha,
        "mica_alpha": float(pol_cfg["micaAlpha"]),
        "blur_strength": blur_val,
        "konsole_opacity": float(glass_cfg["konsoleOpacity"]),
    }


def render_kde_color_scheme(scheme: dict[str, Any]) -> str:
    pal = scheme["palette"]
    is_hc = bool(scheme.get("highContrast", False))
    is_light = scheme["polarity"] == "light"

    def rgb(key: str) -> str:
        return hex_to_rgb_csv(pal[key])

    def color_set_block(
        section: str,
        bg_normal: str,
        bg_alt: str,
        fg_normal: str,
        fg_inactive: str,
        fg_active: str | None = None,
        dec_focus: str | None = None,
        dec_hover: str | None = None,
        fg_link: str | None = None,
        fg_neg: str | None = None,
        fg_neu: str | None = None,
        fg_pos: str | None = None,
        fg_vis: str | None = None,
    ) -> list[str]:
        return [
            f"[{section}]",
            f"BackgroundAlternate={rgb(bg_alt)}",
            f"BackgroundNormal={rgb(bg_normal)}",
            f"DecorationFocus={rgb(dec_focus or 'accent')}",
            f"DecorationHover={rgb(dec_hover or 'accentHover')}",
            f"ForegroundActive={rgb(fg_active or 'accent')}",
            f"ForegroundInactive={rgb(fg_inactive)}",
            f"ForegroundLink={rgb(fg_link or 'link')}",
            f"ForegroundNegative={rgb(fg_neg or 'negative')}",
            f"ForegroundNeutral={rgb(fg_neu or 'warning')}",
            f"ForegroundNormal={rgb(fg_normal)}",
            f"ForegroundPositive={rgb(fg_pos or 'positive')}",
            f"ForegroundVisited={rgb(fg_vis or 'visited')}",
            "",
        ]

    inactive_color = "100,104,112" if is_light else "120,124,132"
    lines: list[str] = [
        "[ColorEffects:Disabled]",
        f"Color={rgb('disabledColor')}",
        "ColorAmount=0",
        "ColorEffect=0",
        f"ContrastAmount={0.75 if is_hc else 0.65}",
        "ContrastEffect=1",
        f"IntensityAmount={0.15 if is_hc else 0.1}",
        "IntensityEffect=2",
        "",
        "[ColorEffects:Inactive]",
        "ChangeSelectionColor=true",
        f"Color={inactive_color}",
        f"ColorAmount={0.02 if is_hc else 0.04}",
        "ColorEffect=2",
        f"ContrastAmount={0.05 if is_hc else 0.08}",
        "ContrastEffect=2",
        "Enable=true",
        "IntensityAmount=0",
        "IntensityEffect=0",
        "",
    ]

    lines.extend(
        color_set_block(
            "Colors:Button",
            "buttonBg",
            "buttonAlt",
            "windowText",
            "windowTextInactive",
        )
    )
    lines.extend(
        color_set_block(
            "Colors:Complementary",
            "complementaryBg",
            "complementaryAlt",
            "complementaryText",
            "complementaryInactiveText",
            fg_active="accent",
            fg_link="accentSoft" if is_light else "link",
            fg_neg="negativeBright" if is_light else "negative",
            fg_neu="bronzeSoft" if is_light else "warning",
            fg_pos="positiveBright" if is_light else "positive",
        )
    )
    lines.extend(
        color_set_block(
            "Colors:Header",
            "headerBg",
            "headerAlt",
            "windowText",
            "windowTextInactive",
        )
    )
    lines.extend(
        color_set_block(
            "Colors:Header][Inactive",
            "headerInactiveBg",
            "headerInactiveAlt",
            "headerInactiveText",
            "headerInactiveMuted",
        )
    )

    sel_fg = "accentSelectionText"
    lines.extend(
        [
            "[Colors:Selection]",
            f"BackgroundAlternate={rgb('accentSelectionAlt')}",
            f"BackgroundNormal={rgb('accentSelection')}",
            f"DecorationFocus={rgb('accent')}",
            f"DecorationHover={rgb('accentHover')}",
            f"ForegroundActive={rgb(sel_fg)}",
            f"ForegroundInactive={rgb(sel_fg)}",
            f"ForegroundLink={rgb(sel_fg)}",
            f"ForegroundNegative={rgb(sel_fg)}",
            f"ForegroundNeutral={rgb(sel_fg)}",
            f"ForegroundNormal={rgb(sel_fg)}",
            f"ForegroundPositive={rgb(sel_fg)}",
            f"ForegroundVisited={rgb(sel_fg)}",
            "",
        ]
    )

    lines.extend(
        color_set_block(
            "Colors:Tooltip",
            "tooltipBg",
            "tooltipAlt",
            "windowText",
            "windowTextInactive",
        )
    )
    lines.extend(
        color_set_block(
            "Colors:View",
            "viewBg",
            "viewAlt",
            "windowText",
            "windowTextInactive",
        )
    )
    lines.extend(
        color_set_block(
            "Colors:Window",
            "windowBg",
            "windowAlt",
            "windowText",
            "windowTextInactive",
        )
    )

    lines.extend(
        [
            "[General]",
            f"ColorScheme={scheme['id']}",
            f"Name={scheme['name']}",
            "shadeSortColumn=true",
            "",
            "[KDE]",
            f"contrast={scheme['kdeContrast']}",
            "",
            "[WM]",
            f"activeBackground={rgb('wmActiveBg')}",
            f"activeBlend={rgb('wmActiveBlend')}",
            f"activeForeground={rgb('wmActiveFg')}",
            f"inactiveBackground={rgb('wmInactiveBg')}",
            f"inactiveBlend={rgb('wmInactiveBlend')}",
            f"inactiveForeground={rgb('wmInactiveFg')}",
            "",
        ]
    )
    return "\n".join(lines)


def _panel_colorizer_color_block(
    *,
    enabled: bool,
    custom: str,
    alpha: float,
    system_color: str,
    system_color_set: str,
    source_type: int = 0,
    include_gradient: bool = False,
) -> dict[str, Any]:
    block: dict[str, Any] = {
        "enabled": enabled,
        "lightnessValue": 0.5,
        "saturationValue": 0.5,
        "alpha": round(alpha, 3),
        "systemColor": system_color,
        "systemColorSet": system_color_set,
        "custom": custom,
        "list": [
            "#3B82F6",
            "#5B9CF6",
            "#D97706",
            "#E89B4C",
            "#22C55E",
            "#38BDF8",
            "#A78BFA",
        ],
        "followColor": 0,
        "saturationEnabled": False,
        "lightnessEnabled": False,
        "animation": {
            "enabled": False,
            "interval": 3000,
            "smoothing": 800,
        },
        "sourceType": source_type,
    }
    if include_gradient:
        block["gradient"] = {
            "stops": [
                {"color": "#3B82F6", "position": 0},
                {"color": "#D97706", "position": 1},
            ],
            "orientation": 0,
        }
        block["image"] = {"source": "", "fillMode": 2}
    return block


def _panel_colorizer_widget_style(
    *,
    enabled: bool,
    spacing: int,
    radius: int,
    fg_hex: str,
    accent_hex: str,
    fg_shadow_enabled: bool,
    shadow_hex: str,
    opacity: float = 1.0,
    fg_enabled: bool = True,
) -> dict[str, Any]:
    return {
        "enabled": enabled,
        "blurBehind": False,
        "spacing": spacing,
        "backgroundColor": _panel_colorizer_color_block(
            enabled=False,
            custom=fg_hex,
            alpha=0.14,
            system_color="backgroundColor",
            system_color_set="View",
            source_type=0,
            include_gradient=True,
        ),
        "foregroundColor": _panel_colorizer_color_block(
            enabled=fg_enabled,
            custom=fg_hex,
            alpha=1.0,
            system_color="textColor",
            system_color_set="View",
            source_type=0,
        ),
        "radius": {
            "enabled": True,
            "corner": {
                "topLeft": radius,
                "topRight": radius,
                "bottomRight": radius,
                "bottomLeft": radius,
            },
        },
        "margin": {
            "enabled": True,
            "side": {"right": 0, "left": 0, "top": 2, "bottom": 2},
        },
        "border": {
            "enabled": False,
            "customSides": False,
            "custom": {
                "widths": {"left": 0, "bottom": 2, "right": 0, "top": 0},
                "margin": {
                    "enabled": False,
                    "side": {"right": 0, "left": 0, "top": 0, "bottom": 0},
                },
                "radius": {
                    "enabled": False,
                    "corner": {
                        "topLeft": 5,
                        "topRight": 5,
                        "bottomRight": 5,
                        "bottomLeft": 5,
                    },
                },
            },
            "width": 0,
            "color": _panel_colorizer_color_block(
                enabled=True,
                custom=accent_hex,
                alpha=1.0,
                system_color="highlightColor",
                system_color_set="View",
                source_type=1,
            ),
        },
        "shadow": {
            "background": {
                "enabled": False,
                "color": _panel_colorizer_color_block(
                    enabled=True,
                    custom=shadow_hex,
                    alpha=0.35,
                    system_color="backgroundColor",
                    system_color_set="View",
                    source_type=0,
                ),
                "size": 5,
                "xOffset": 0,
                "yOffset": 0,
            },
            "foreground": {
                "enabled": fg_shadow_enabled,
                "color": _panel_colorizer_color_block(
                    enabled=True,
                    custom=shadow_hex,
                    alpha=0.40,
                    system_color="backgroundColor",
                    system_color_set="View",
                    source_type=0,
                ),
                "size": 4,
                "xOffset": 0,
                "yOffset": 1,
            },
        },
        "borderSecondary": {
            "enabled": False,
            "customSides": False,
            "custom": {
                "widths": {"left": 0, "bottom": 2, "right": 0, "top": 0},
                "margin": {
                    "enabled": False,
                    "side": {"right": 0, "left": 0, "top": 0, "bottom": 0},
                },
                "radius": {
                    "enabled": False,
                    "corner": {
                        "topLeft": 5,
                        "topRight": 5,
                        "bottomRight": 5,
                        "bottomLeft": 5,
                    },
                },
            },
            "width": 0,
            "color": _panel_colorizer_color_block(
                enabled=True,
                custom=accent_hex,
                alpha=1.0,
                system_color="highlightColor",
                system_color_set="View",
                source_type=1,
            ),
        },
        "opacity": opacity,
    }


def render_panel_colorizer_preset(
    tokens: dict[str, Any],
    preset_name: str,
    scheme_key: str = "light",
    glass_level: int = 50,
) -> str:
    scheme = tokens["schemes"][scheme_key]
    surfaces = scheme["surfaces"]
    palette = scheme["palette"]
    preset_spec = tokens["presets"][preset_name]
    metrics = compute_glass_metrics(tokens, scheme["polarity"], glass_level)

    is_docked_bar = preset_spec["role"] == "docked-bar"
    is_top_hud = preset_spec["role"] == "top-hud"
    is_dock = preset_spec["role"] == "floating-dock"

    if is_docked_bar:
        bg_hex = surfaces["micaWindowBg"]
        bg_alpha = (
            float(surfaces["micaWindowOpacity"])
            if scheme.get("highContrast")
            else float(metrics["mica_alpha"])
        )
        fg_hex = surfaces["micaText"]
        shadow_alpha = float(surfaces["shadowOpacity"])
    else:
        bg_hex = surfaces["chromeGlassBg"]
        bg_alpha = (
            float(surfaces["chromeGlassOpacity"])
            if scheme.get("highContrast")
            else float(metrics["chrome_alpha"])
        )
        fg_hex = (
            surfaces["chromeFloorText"]
            if metrics["level"] <= 15
            else surfaces["chromeText"]
        )
        shadow_alpha = float(
            surfaces["topHudShadowOpacity"]
            if is_top_hud
            else surfaces["dockShadowOpacity"]
        )

    radius = int(preset_spec["radius"])
    border_sides = preset_spec["borderSides"]
    bevel_sides = preset_spec["bevelSides"]
    border_custom_sides = (not all(v == 1 for v in border_sides.values())) or (
        radius > 0 and any(v > 0 for v in bevel_sides.values())
    )

    fg_shadow_enabled = bool(surfaces["foregroundShadowEnabled"]) and is_top_hud

    overrides: dict[str, Any] = {}
    associations: list[dict[str, Any]] = []
    if is_top_hud:
        normal_arrow = _panel_colorizer_widget_style(
            enabled=True,
            spacing=2,
            radius=preset_spec["widgetRadius"],
            fg_hex=fg_hex,
            accent_hex=palette["accent"],
            fg_shadow_enabled=fg_shadow_enabled,
            shadow_hex=surfaces["shadowColor"],
            opacity=0.52,
        )
        hovered_arrow = _panel_colorizer_widget_style(
            enabled=True,
            spacing=2,
            radius=preset_spec["widgetRadius"],
            fg_hex=fg_hex,
            accent_hex=palette["accent"],
            fg_shadow_enabled=fg_shadow_enabled,
            shadow_hex=surfaces["shadowColor"],
            opacity=1.0,
        )
        overrides["SubtleTrayArrow"] = {
            "enabled": True,
            "disabledFallback": True,
            "normal": normal_arrow,
            "hovered": hovered_arrow,
        }
        associations.append(
            {
                "id": -1,
                "name": "org.kde.plasma.systemtray.expand",
                "presets": ["SubtleTrayArrow"],
            }
        )

    margin_spec = preset_spec.get("margin")
    if isinstance(margin_spec, dict):
        margin_side = margin_spec.get("side", {})
        margin_cfg = {
            "enabled": bool(margin_spec.get("enabled", False)),
            "side": {
                "left": int(margin_side.get("left", 0)),
                "right": int(margin_side.get("right", 0)),
                "top": int(margin_side.get("top", 0)),
                "bottom": int(margin_side.get("bottom", 0)),
            },
        }
    else:
        margin_cfg = {
            "enabled": False,
            "side": {"left": 0, "right": 0, "top": 0, "bottom": 0},
        }

    payload: dict[str, Any] = {
        "globalSettings": {
            "panel": {
                "normal": {
                    "enabled": True,
                    "blurBehind": bool(preset_spec["blurBehind"]),
                    "flattenOnDeFloat": bool(
                        preset_spec.get("flattenOnDeFloat", not is_dock)
                    ),
                    "backgroundClipping": bool(preset_spec["backgroundClipping"]),
                    "backgroundColor": _panel_colorizer_color_block(
                        enabled=True,
                        custom=bg_hex,
                        alpha=bg_alpha,
                        system_color="backgroundColor",
                        system_color_set="Window" if is_docked_bar else "View",
                        source_type=0,
                        include_gradient=True,
                    ),
                    "foregroundColor": _panel_colorizer_color_block(
                        enabled=True,
                        custom=fg_hex,
                        alpha=1.0,
                        system_color="textColor",
                        system_color_set="Window" if is_docked_bar else "View",
                        source_type=0,
                    ),
                    "radius": {
                        "enabled": radius > 0,
                        "corner": {
                            "topLeft": radius,
                            "topRight": radius,
                            "bottomRight": radius,
                            "bottomLeft": radius,
                        },
                    },
                    "margin": margin_cfg,
                    "padding": {
                        "enabled": True,
                        "side": dict(preset_spec["padding"]),
                    },
                    "border": {
                        "enabled": True,
                        "customSides": border_custom_sides,
                        "custom": {
                            "widths": dict(border_sides),
                            "margin": {
                                "enabled": False,
                                "side": {
                                    "right": 0,
                                    "left": 0,
                                    "top": 0,
                                    "bottom": 0,
                                },
                            },
                            "radius": {
                                "enabled": radius > 0,
                                "corner": {
                                    "topLeft": radius,
                                    "topRight": radius,
                                    "bottomRight": radius,
                                    "bottomLeft": radius,
                                },
                            },
                        },
                        "width": 1,
                        "color": _panel_colorizer_color_block(
                            enabled=True,
                            custom=surfaces["outerHairlineColor"],
                            alpha=float(surfaces["outerHairlineOpacity"]),
                            system_color="textColor",
                            system_color_set="Window",
                            source_type=0,
                        ),
                    },
                    "borderSecondary": {
                        "enabled": True,
                        "customSides": True,
                        "custom": {
                            "widths": dict(bevel_sides),
                            "margin": {
                                "enabled": False,
                                "side": {
                                    "right": 0,
                                    "left": 0,
                                    "top": 0,
                                    "bottom": 0,
                                },
                            },
                            "radius": {
                                "enabled": radius > 0,
                                "corner": {
                                    "topLeft": radius,
                                    "topRight": radius,
                                    "bottomRight": radius,
                                    "bottomLeft": radius,
                                },
                            },
                        },
                        "width": 1,
                        "color": _panel_colorizer_color_block(
                            enabled=True,
                            custom=surfaces["specularBevelColor"],
                            alpha=float(surfaces["specularBevelOpacity"]),
                            system_color="backgroundColor",
                            system_color_set="View",
                            source_type=0,
                        ),
                    },
                    "shadow": {
                        "background": {
                            "enabled": False if is_dock else False,
                            "color": _panel_colorizer_color_block(
                                enabled=True,
                                custom=surfaces["shadowColor"],
                                alpha=shadow_alpha,
                                system_color="backgroundColor",
                                system_color_set="View",
                                source_type=0,
                            ),
                            "size": 24 if is_dock else 16,
                            "xOffset": 0,
                            "yOffset": 6 if is_dock else 4,
                        },
                        "foreground": {
                            "enabled": fg_shadow_enabled,
                            "color": _panel_colorizer_color_block(
                                enabled=True,
                                custom=surfaces["shadowColor"],
                                alpha=0.40,
                                system_color="backgroundColor",
                                system_color_set="Window",
                                source_type=0,
                            ),
                            "size": 5,
                            "xOffset": 0,
                            "yOffset": 1,
                        },
                    },
                }
            },
            "widgets": {
                "normal": _panel_colorizer_widget_style(
                    enabled=is_top_hud,
                    spacing=int(preset_spec["widgetSpacing"]),
                    radius=int(preset_spec["widgetRadius"]),
                    fg_hex=fg_hex,
                    accent_hex=palette["accent"],
                    fg_shadow_enabled=fg_shadow_enabled,
                    shadow_hex=surfaces["shadowColor"],
                    fg_enabled=False,
                )
            },
            "trayWidgets": {
                "normal": {
                    "enabled": is_top_hud,
                    "foregroundColor": _panel_colorizer_color_block(
                        enabled=True,
                        custom=fg_hex,
                        alpha=0.96,
                        system_color="textColor",
                        system_color_set="View",
                        source_type=0,
                    ),
                    "blurBehind": False,
                    "backgroundColor": _panel_colorizer_color_block(
                        enabled=False,
                        custom=bg_hex,
                        alpha=0.14,
                        system_color="backgroundColor",
                        system_color_set="View",
                        source_type=0,
                        include_gradient=True,
                    ),
                    "radius": {
                        "enabled": False,
                        "corner": {
                            "topLeft": 6,
                            "topRight": 6,
                            "bottomRight": 6,
                            "bottomLeft": 6,
                        },
                    },
                    "margin": {
                        "enabled": False,
                        "side": {"right": 0, "left": 0, "top": 0, "bottom": 0},
                    },
                    "border": {
                        "enabled": False,
                        "customSides": False,
                        "custom": {
                            "widths": {"left": 0, "bottom": 2, "right": 0, "top": 0},
                            "margin": {
                                "enabled": False,
                                "side": {
                                    "right": 0,
                                    "left": 0,
                                    "top": 0,
                                    "bottom": 0,
                                },
                            },
                            "radius": {
                                "enabled": False,
                                "corner": {
                                    "topLeft": 5,
                                    "topRight": 5,
                                    "bottomRight": 5,
                                    "bottomLeft": 5,
                                },
                            },
                        },
                        "width": 0,
                        "color": _panel_colorizer_color_block(
                            enabled=True,
                            custom=palette["accent"],
                            alpha=1.0,
                            system_color="highlightColor",
                            system_color_set="View",
                            source_type=1,
                        ),
                    },
                    "shadow": {
                        "background": {
                            "enabled": False,
                            "color": _panel_colorizer_color_block(
                                enabled=True,
                                custom=surfaces["shadowColor"],
                                alpha=0.35,
                                system_color="backgroundColor",
                                system_color_set="View",
                                source_type=0,
                            ),
                            "size": 5,
                            "xOffset": 0,
                            "yOffset": 0,
                        },
                        "foreground": {
                            "enabled": False,
                            "color": _panel_colorizer_color_block(
                                enabled=True,
                                custom=surfaces["shadowColor"],
                                alpha=0.35,
                                system_color="backgroundColor",
                                system_color_set="View",
                                source_type=0,
                            ),
                            "size": 5,
                            "xOffset": 0,
                            "yOffset": 0,
                        },
                    },
                    "borderSecondary": {
                        "enabled": False,
                        "customSides": False,
                        "custom": {
                            "widths": {"left": 0, "bottom": 2, "right": 0, "top": 0},
                            "margin": {
                                "enabled": False,
                                "side": {
                                    "right": 0,
                                    "left": 0,
                                    "top": 0,
                                    "bottom": 0,
                                },
                            },
                            "radius": {
                                "enabled": False,
                                "corner": {
                                    "topLeft": 5,
                                    "topRight": 5,
                                    "bottomRight": 5,
                                    "bottomLeft": 5,
                                },
                            },
                        },
                        "width": 0,
                        "color": _panel_colorizer_color_block(
                            enabled=True,
                            custom=palette["accent"],
                            alpha=1.0,
                            system_color="highlightColor",
                            system_color_set="View",
                            source_type=1,
                        ),
                    },
                }
            },
            "stockPanelSettings": {
                "screen": {"enabled": False, "value": 0},
                "position": {
                    "enabled": is_top_hud,
                    "value": preset_spec["position"],
                },
                "alignment": {"enabled": True, "value": "center"},
                "lengthMode": {
                    "enabled": True,
                    "value": preset_spec["lengthMode"],
                },
                "visibility": {
                    "enabled": True,
                    "value": preset_spec["visibility"],
                },
                "opacity": {
                    "enabled": False,
                    "value": "opaque" if is_docked_bar else "translucent",
                },
                "floating": {
                    "enabled": True,
                    "value": bool(preset_spec["floating"]),
                },
                "thickness": {
                    "enabled": True,
                    "value": int(preset_spec["thickness"]),
                },
                "visible": {"enabled": False, "value": True},
                "width": 2,
            },
            "configurationOverrides": {
                "overrides": overrides,
                "associations": associations,
            },
            "nativePanel": {
                "background": {
                    "enabled": False,
                    "opacity": 0.0,
                    "shadow": False,
                },
                "floatingDialogs": bool(preset_spec["floatingDialogs"]),
                "floatingDialogsAllowOverride": bool(
                    preset_spec["floatingDialogs"]
                ),
                "fillAreaOnDeFloat": bool(preset_spec["fillAreaOnDeFloat"]),
                "hideWhenNoWidgetsAreVisible": False,
                "screenEdgeMargin": int(preset_spec["screenEdgeMargin"]),
            },
        }
    }
    return json.dumps(payload, indent=4) + "\n"


def render_konsole_colorscheme(
    tokens: dict[str, Any], scheme_key: str, opacity: float | None = None
) -> str:
    scheme = tokens["schemes"][scheme_key]
    k = scheme["konsole"]
    glass_cfg = tokens["glass"]
    op = (
        float(opacity)
        if opacity is not None
        else float(glass_cfg["konsoleOpacity"])
    )
    blur = "true" if glass_cfg.get("konsoleBlur", True) else "false"
    desc = (
        "Kushagra Architectural Glass Light"
        if scheme_key == "light"
        else "Kushagra Architectural Glass Deep"
    )

    sections = [
        ("Background", k["background"]),
        ("BackgroundFaint", k["backgroundFaint"]),
        ("BackgroundIntense", k["backgroundIntense"]),
        ("Color0", k["color0"]),
        ("Color0Faint", k["color0Faint"]),
        ("Color0Intense", k["color0Intense"]),
        ("Color1", k["color1"]),
        ("Color1Faint", k["color1Faint"]),
        ("Color1Intense", k["color1Intense"]),
        ("Color2", k["color2"]),
        ("Color2Faint", k["color2Faint"]),
        ("Color2Intense", k["color2Intense"]),
        ("Color3", k["color3"]),
        ("Color3Faint", k["color3Faint"]),
        ("Color3Intense", k["color3Intense"]),
        ("Color4", k["color4"]),
        ("Color4Faint", k["color4Faint"]),
        ("Color4Intense", k["color4Intense"]),
        ("Color5", k["color5"]),
        ("Color5Faint", k["color5Faint"]),
        ("Color5Intense", k["color5Intense"]),
        ("Color6", k["color6"]),
        ("Color6Faint", k["color6Faint"]),
        ("Color6Intense", k["color6Intense"]),
        ("Color7", k["color7"]),
        ("Color7Faint", k["color7Faint"]),
        ("Color7Intense", k["color7Intense"]),
        ("Foreground", k["foreground"]),
        ("ForegroundFaint", k["foregroundFaint"]),
        ("ForegroundIntense", k["foregroundIntense"]),
    ]

    lines: list[str] = []
    for sec, hex_val in sections:
        lines.extend([f"[{sec}]", f"Color={hex_to_rgb_csv(hex_val)}", ""])

    lines.extend(
        [
            "[General]",
            "Anchor=0.5,0.5",
            f"Blur={blur}",
            "ColorRandomization=false",
            f"Description={desc}",
            "FillStyle=Tile",
            f"Opacity={op:.2f}",
            "Wallpaper=",
            "WallpaperFlipType=NoFlip",
            "WallpaperOpacity=1",
            "",
        ]
    )
    return "\n".join(lines)


def render_konsole_profile(tokens: dict[str, Any], scheme_key: str) -> str:
    scheme = tokens["schemes"][scheme_key]
    typo = tokens["typography"][scheme_key]
    profile_name = scheme["id"]
    return "\n".join(
        [
            "[Appearance]",
            f"ColorScheme={scheme['konsoleColorScheme']}",
            f"Font={typo['konsoleFont']}",
            "LineSpacing=2",
            "",
            "[General]",
            "Command=/bin/bash",
            f"Name={profile_name}",
            "Parent=FALLBACK/",
            "TerminalCenter=false",
            "TerminalMargin=12",
            "",
            "[Scrolling]",
            "HistoryMode=2",
            "ScrollBarPosition=2",
            "",
        ]
    )


def render_gtk4_css(tokens: dict[str, Any]) -> str:
    light = tokens["schemes"]["light"]
    deep = tokens["schemes"]["deep"]
    lp, ls = light["palette"], light["surfaces"]
    dp, ds = deep["palette"], deep["surfaces"]

    light_border = hex_to_rgba_css(
        ls["outerHairlineColor"], ls["outerHairlineOpacity"]
    )
    deep_border = hex_to_rgba_css(
        ds["outerHairlineColor"], ds["outerHairlineOpacity"]
    )
    light_bevel = hex_to_rgba_css(
        ls["specularBevelColor"], ls["specularBevelOpacity"]
    )
    deep_bevel = hex_to_rgba_css(
        ds["specularBevelColor"], ds["specularBevelOpacity"]
    )

    return f"""/* Kushagra OS v1.2.0 — Unified Dual-Polarity GTK4 / libadwaita CSS */
/* Automatically switches with XDG Desktop Portal color-scheme without reload. */

@media (prefers-color-scheme: light) {{
    @define-color accent_bg_color {lp['accent']};
    @define-color accent_color {lp['link']};
    @define-color accent_fg_color {lp['accentSelectionText']};
    @define-color window_bg_color {lp['windowBg']};
    @define-color window_fg_color {lp['windowText']};
    @define-color view_bg_color {lp['viewBg']};
    @define-color view_fg_color {lp['windowText']};
    @define-color headerbar_bg_color {lp['headerBg']};
    @define-color headerbar_fg_color {lp['windowText']};
    @define-color card_bg_color {lp['viewBg']};
    @define-color card_fg_color {lp['windowText']};
    @define-color popover_bg_color {lp['tooltipBg']};
    @define-color popover_fg_color {lp['windowText']};
    @define-color dialog_bg_color {lp['windowBg']};
    @define-color dialog_fg_color {lp['windowText']};
    @define-color sidebar_bg_color {lp['windowAlt']};
    @define-color sidebar_fg_color {lp['windowText']};
    @define-color warning_color {lp['bronzeText']};
    @define-color error_color {lp['negative']};
    @define-color success_color {lp['positive']};

    :root {{
        --accent-bg-color: {lp['accent']};
        --accent-color: {lp['link']};
        --accent-fg-color: {lp['accentSelectionText']};
        --window-bg-color: {lp['windowBg']};
        --window-fg-color: {lp['windowText']};
        --view-bg-color: {lp['viewBg']};
        --view-fg-color: {lp['windowText']};
        --headerbar-bg-color: {lp['headerBg']};
        --headerbar-fg-color: {lp['windowText']};
        --headerbar-border-color: {light_border};
        --card-bg-color: {lp['viewBg']};
        --card-fg-color: {lp['windowText']};
        --popover-bg-color: {lp['tooltipBg']};
        --popover-fg-color: {lp['windowText']};
        --dialog-bg-color: {lp['windowBg']};
        --dialog-fg-color: {lp['windowText']};
        --sidebar-bg-color: {lp['windowAlt']};
        --sidebar-fg-color: {lp['windowText']};
        --warning-bg-color: {lp['bronze']};
        --error-bg-color: {lp['negative']};
        --success-bg-color: {lp['positive']};
    }}

    popover > contents,
    menu,
    dialog > contents {{
        border: 1px solid {light_border};
        box-shadow: inset 0 1px 0 {light_bevel};
    }}

    headerbar windowcontrols > button:backdrop:hover,
    .titlebar windowcontrols > button:backdrop:hover,
    headerbar button.titlebutton:backdrop:hover,
    .titlebar button.titlebutton:backdrop:hover {{
        color: {lp['windowText']};
    }}
}}

@media (prefers-color-scheme: dark) {{
    @define-color accent_bg_color {dp['accent']};
    @define-color accent_color {dp['link']};
    @define-color accent_fg_color {dp['accentSelectionText']};
    @define-color window_bg_color {dp['windowBg']};
    @define-color window_fg_color {dp['windowText']};
    @define-color view_bg_color {dp['viewBg']};
    @define-color view_fg_color {dp['windowText']};
    @define-color headerbar_bg_color {dp['headerBg']};
    @define-color headerbar_fg_color {dp['windowText']};
    @define-color card_bg_color {dp['windowAlt']};
    @define-color card_fg_color {dp['windowText']};
    @define-color popover_bg_color {dp['tooltipBg']};
    @define-color popover_fg_color {dp['windowText']};
    @define-color dialog_bg_color {dp['windowBg']};
    @define-color dialog_fg_color {dp['windowText']};
    @define-color sidebar_bg_color {dp['headerBg']};
    @define-color sidebar_fg_color {dp['windowText']};
    @define-color warning_color {dp['bronze']};
    @define-color error_color {dp['negative']};
    @define-color success_color {dp['positive']};

    :root {{
        --accent-bg-color: {dp['accent']};
        --accent-color: {dp['link']};
        --accent-fg-color: {dp['accentSelectionText']};
        --window-bg-color: {dp['windowBg']};
        --window-fg-color: {dp['windowText']};
        --view-bg-color: {dp['viewBg']};
        --view-fg-color: {dp['windowText']};
        --headerbar-bg-color: {dp['headerBg']};
        --headerbar-fg-color: {dp['windowText']};
        --headerbar-border-color: {deep_border};
        --card-bg-color: {dp['windowAlt']};
        --card-fg-color: {dp['windowText']};
        --popover-bg-color: {dp['tooltipBg']};
        --popover-fg-color: {dp['windowText']};
        --dialog-bg-color: {dp['windowBg']};
        --dialog-fg-color: {dp['windowText']};
        --sidebar-bg-color: {dp['headerBg']};
        --sidebar-fg-color: {dp['windowText']};
        --warning-bg-color: {dp['bronze']};
        --error-bg-color: {dp['negative']};
        --success-bg-color: {dp['positive']};
    }}

    popover > contents,
    menu,
    dialog > contents {{
        border: 1px solid {deep_border};
        box-shadow: inset 0 1px 0 {deep_bevel};
    }}

    headerbar windowcontrols > button:backdrop:hover,
    .titlebar windowcontrols > button:backdrop:hover,
    headerbar button.titlebutton:backdrop:hover,
    .titlebar button.titlebutton:backdrop:hover {{
        color: {dp['windowText']};
    }}
}}

/* Unified G2 Squircle Window Controls & Geometric Surfaces */
popover > contents,
menu {{
    border-radius: 12px;
}}

headerbar windowcontrols > button,
.titlebar windowcontrols > button,
headerbar button.titlebutton,
.titlebar button.titlebutton {{
    min-width: 14px;
    min-height: 14px;
    padding: 0;
    margin: 0 4px;
    border-radius: 4.5px;
    border: 1px solid color-mix(in srgb, currentColor 14%, transparent);
    background-image: none;
    box-shadow: none;
    transition: background-color 120ms ease, opacity 120ms ease;
}}

headerbar windowcontrols > button.close,
.titlebar windowcontrols > button.close,
headerbar button.titlebutton.close,
.titlebar button.titlebutton.close {{
    background-color: #FF5F57;
    color: rgba(69, 5, 5, 0.78);
}}
headerbar windowcontrols > button.close:hover,
.titlebar windowcontrols > button.close:hover,
headerbar button.titlebutton.close:hover,
.titlebar button.titlebutton.close:hover {{
    background-color: #FF5F57;
    color: rgba(69, 5, 5, 0.96);
}}
headerbar windowcontrols > button.close:active,
.titlebar windowcontrols > button.close:active,
headerbar button.titlebutton.close:active,
.titlebar button.titlebutton.close:active {{
    background-color: #E0443E;
    color: #3B0000;
}}

headerbar windowcontrols > button.minimize,
.titlebar windowcontrols > button.minimize,
headerbar button.titlebutton.minimize,
.titlebar button.titlebutton.minimize {{
    background-color: #FF9F0A;
    color: rgba(74, 40, 0, 0.78);
}}
headerbar windowcontrols > button.minimize:hover,
.titlebar windowcontrols > button.minimize:hover,
headerbar button.titlebutton.minimize:hover,
.titlebar button.titlebutton.minimize:hover {{
    background-color: #FF9F0A;
    color: rgba(74, 40, 0, 0.96);
}}
headerbar windowcontrols > button.minimize:active,
.titlebar windowcontrols > button.minimize:active,
headerbar button.titlebutton.minimize:active,
.titlebar button.titlebutton.minimize:active {{
    background-color: #D98200;
    color: #3A1F00;
}}

headerbar windowcontrols > button.maximize,
.titlebar windowcontrols > button.maximize,
headerbar button.titlebutton.maximize,
.titlebar button.titlebutton.maximize {{
    background-color: #28C840;
    color: rgba(5, 59, 14, 0.78);
}}
headerbar windowcontrols > button.maximize:hover,
.titlebar windowcontrols > button.maximize:hover,
headerbar button.titlebutton.maximize:hover,
.titlebar button.titlebutton.maximize:hover {{
    background-color: #28C840;
    color: rgba(5, 59, 14, 0.96);
}}
headerbar windowcontrols > button.maximize:active,
.titlebar windowcontrols > button.maximize:active,
headerbar button.titlebutton.maximize:active,
.titlebar button.titlebutton.maximize:active {{
    background-color: #1FA834;
    color: #032B09;
}}

headerbar windowcontrols > button:backdrop,
.titlebar windowcontrols > button:backdrop,
headerbar button.titlebutton:backdrop,
.titlebar button.titlebutton:backdrop {{
    background-color: color-mix(in srgb, currentColor 14%, transparent);
    color: transparent;
}}

headerbar windowcontrols > button image,
.titlebar windowcontrols > button image,
headerbar button.titlebutton image,
.titlebar button.titlebutton image {{
    -gtk-icon-size: 10px;
    opacity: 0.74;
}}
headerbar windowcontrols > button:hover image,
.titlebar windowcontrols > button:hover image,
headerbar button.titlebutton:hover image,
.titlebar button.titlebutton:hover image {{
    opacity: 1.0;
}}
headerbar windowcontrols > button:backdrop image,
.titlebar windowcontrols > button:backdrop image,
headerbar button.titlebutton:backdrop image,
.titlebar button.titlebutton:backdrop image {{
    opacity: 0.0;
}}
headerbar windowcontrols > button:backdrop:hover image,
.titlebar windowcontrols > button:backdrop:hover image,
headerbar button.titlebutton:backdrop:hover image,
.titlebar button.titlebutton:backdrop:hover image {{
    opacity: 0.92;
}}
"""


def render_gtk3_css(tokens: dict[str, Any], scheme_key: str = "light") -> str:
    light = tokens["schemes"]["light"]
    deep = tokens["schemes"]["deep"]
    active = tokens["schemes"][scheme_key]
    ap = active["palette"]
    asurf = active["surfaces"]
    lp = light["palette"]
    dp = deep["palette"]

    hairline = hex_to_rgba_css(
        asurf["outerHairlineColor"], asurf["outerHairlineOpacity"]
    )
    bevel = hex_to_rgba_css(
        asurf["specularBevelColor"], asurf["specularBevelOpacity"]
    )
    backdrop_hover_fg = ap["windowText"]

    return f"""/* Kushagra OS v1.2.0 — Unified GTK3 Polarity & G2 Squircle Controls ({active['id']}) */
@define-color kushagra_light_accent {lp['accent']};
@define-color kushagra_deep_accent {dp['accent']};
@define-color kushagra_light_bronze {lp['bronze']};
@define-color kushagra_deep_bronze {dp['bronze']};

@define-color accent_color {ap['accent']};
@define-color accent_bg_color {ap['accent']};
@define-color accent_fg_color {ap['accentSelectionText']};
@define-color theme_selected_bg_color {ap['accentSelection']};
@define-color theme_selected_fg_color {ap['accentSelectionText']};
@define-color theme_bg_color {ap['windowBg']};
@define-color theme_fg_color {ap['windowText']};
@define-color theme_base_color {ap['viewBg']};
@define-color theme_text_color {ap['windowText']};
@define-color theme_unfocused_bg_color {ap['headerInactiveBg']};
@define-color theme_unfocused_fg_color {ap['windowTextInactive']};
@define-color headerbar_bg_color {ap['headerBg']};
@define-color headerbar_fg_color {ap['windowText']};
@define-color borders {hairline};
@define-color warning_color {ap['bronzeText']};
@define-color error_color {ap['negative']};
@define-color success_color {ap['positive']};

popover.background,
menu,
.csd decoration {{
    border-color: {hairline};
    border-radius: 12px;
    box-shadow: inset 0 1px 0 {bevel};
}}

headerbar button.titlebutton,
.titlebar button.titlebutton {{
    min-width: 14px;
    min-height: 14px;
    padding: 0;
    margin: 0 4px;
    border-radius: 4.5px;
    border: 1px solid alpha(currentColor, 0.14);
    background-image: none;
    box-shadow: none;
    transition: background-color 120ms ease, opacity 120ms ease;
}}

headerbar button.titlebutton.close,
.titlebar button.titlebutton.close {{
    background-color: #FF5F57;
    color: rgba(69, 5, 5, 0.78);
}}
headerbar button.titlebutton.close:hover,
.titlebar button.titlebutton.close:hover {{
    background-color: #FF5F57;
    color: rgba(69, 5, 5, 0.96);
}}
headerbar button.titlebutton.close:active,
.titlebar button.titlebutton.close:active {{
    background-color: #E0443E;
    color: #3B0000;
}}

headerbar button.titlebutton.minimize,
.titlebar button.titlebutton.minimize {{
    background-color: #FF9F0A;
    color: rgba(74, 40, 0, 0.78);
}}
headerbar button.titlebutton.minimize:hover,
.titlebar button.titlebutton.minimize:hover {{
    background-color: #FF9F0A;
    color: rgba(74, 40, 0, 0.96);
}}
headerbar button.titlebutton.minimize:active,
.titlebar button.titlebutton.minimize:active {{
    background-color: #D98200;
    color: #3A1F00;
}}

headerbar button.titlebutton.maximize,
.titlebar button.titlebutton.maximize {{
    background-color: #28C840;
    color: rgba(5, 59, 14, 0.78);
}}
headerbar button.titlebutton.maximize:hover,
.titlebar button.titlebutton.maximize:hover {{
    background-color: #28C840;
    color: rgba(5, 59, 14, 0.96);
}}
headerbar button.titlebutton.maximize:active,
.titlebar button.titlebutton.maximize:active {{
    background-color: #1FA834;
    color: #032B09;
}}

headerbar button.titlebutton:backdrop,
.titlebar button.titlebutton:backdrop {{
    background-color: alpha(currentColor, 0.14);
    color: transparent;
}}
headerbar button.titlebutton:backdrop:hover,
.titlebar button.titlebutton:backdrop:hover {{
    color: {backdrop_hover_fg};
}}

headerbar button.titlebutton image,
.titlebar button.titlebutton image {{
    opacity: 0.74;
}}
headerbar button.titlebutton:hover image,
.titlebar button.titlebutton:hover image {{
    opacity: 1.0;
}}
headerbar button.titlebutton:backdrop image,
.titlebar button.titlebutton:backdrop image {{
    opacity: 0.0;
}}
headerbar button.titlebutton:backdrop:hover image,
.titlebar button.titlebutton:backdrop:hover image {{
    opacity: 0.92;
}}
"""


def render_gtk_settings_ini(
    tokens: dict[str, Any], gtk_major: int, scheme_key: str = "light"
) -> str:
    scheme = tokens["schemes"][scheme_key]
    pol_key = "light" if scheme["polarity"] == "light" else "deep"
    typo = tokens["typography"][pol_key]
    prefer_dark = "true" if scheme["gtkPreferDark"] else "false"

    lines = [
        "[Settings]",
        f"gtk-application-prefer-dark-theme={prefer_dark}",
    ]
    if gtk_major == 3:
        lines.append("gtk-button-images=true")
    lines.extend(
        [
            "gtk-cursor-blink=true",
            "gtk-cursor-blink-time=1000",
            "gtk-cursor-theme-name=breeze_cursors",
            "gtk-cursor-theme-size=24",
            "gtk-decoration-layout=menu:minimize,maximize,close",
            "gtk-enable-animations=true",
            f"gtk-font-name={typo['gtkFont']}",
            f"gtk-icon-theme-name={scheme['iconTheme']}",
            "gtk-sound-theme-name=kushagra",
        ]
    )
    if gtk_major == 3:
        lines.extend(
            [
                "gtk-menu-images=false",
                "gtk-modules=colorreload-gtk-module:appmenu-gtk-module",
            ]
        )
    lines.append("gtk-primary-button-warps-slider=true")
    if gtk_major == 3:
        lines.append("gtk-toolbar-style=3")
    lines.append("")
    return "\n".join(lines)


def render_flatpak_global_override() -> str:
    return "\n".join(
        [
            "[Context]",
            "filesystems=xdg-config/gtk-4.0:ro;xdg-data/themes:ro;",
            "",
            "[Environment]",
            "QT_QPA_PLATFORMTHEME=kde",
            "",
        ]
    )


def render_wayland_env_conf() -> str:
    return "\n".join(
        [
            "# Kushagra OS - Wayland Electron/Chromium Ozone auto-detection",
            "# Input method routing is managed by KWin Wayland Virtual Keyboard protocol.",
            "ELECTRON_OZONE_PLATFORM_HINT=auto",
            "",
        ]
    )


def render_kdeglobals(tokens: dict[str, Any], scheme_key: str = "light") -> str:
    scheme = tokens["schemes"][scheme_key]
    pol_key = "light" if scheme["polarity"] == "light" else "deep"
    typo = tokens["typography"][pol_key]
    pal = scheme["palette"]

    base_lines = [
        "[General]",
        f"AccentColor={hex_to_rgb_csv(pal['accent'])}",
        f"ColorScheme={scheme['id']}",
        "accentColorFromWallpaper=false",
        f"desktopFont={typo['desktopFont']}",
        f"fixed={typo['fixed']}",
        f"font={typo['font']}",
        f"menuFont={typo['menuFont']}",
        f"smallestReadableFont={typo['smallestReadableFont']}",
        f"toolBarFont={typo['toolBarFont']}",
        "",
        "[Icons]",
        f"Theme={scheme['iconTheme']}",
        "",
        "[KDE]",
        f"LookAndFeelPackage={scheme['lookAndFeelPackage']}",
        "ShowIconsInMenuItems=false",
        "SingleClick=false",
        f"contrast={scheme['kdeContrast']}",
        "frameContrast=0.2",
        f"widgetStyle={scheme['widgetStyle']}",
        "",
        "[KFileDialog Settings]",
        "Allow Expansion=false",
        "Automatically select filename extension=true",
        "Breadcrumb Navigation=true",
        "Show Full Path=false",
        "Show Inline Previews=true",
        "Show Preview=false",
        "Show Speedbar=true",
        "Show hidden files=false",
        "Sort by=Name",
        "Sort directories first=true",
        "Sort hidden files last=false",
        "Sort reversed=false",
        "Speedbar Width=142",
        "View Style=DetailTree",
        "",
        "[Mouse]",
        "cursorTheme=breeze_cursors",
        "",
        "[Sounds]",
        "Theme=kushagra",
        "",
        "[WM]",
        f"activeBackground={hex_to_rgb_csv(pal['wmActiveBg'])}",
        f"activeBlend={hex_to_rgb_csv(pal['wmActiveBlend'])}",
        f"activeFont={typo['wmActiveFont']}",
        f"activeForeground={hex_to_rgb_csv(pal['wmActiveFg'])}",
        f"inactiveBackground={hex_to_rgb_csv(pal['wmInactiveBg'])}",
        f"inactiveBlend={hex_to_rgb_csv(pal['wmInactiveBlend'])}",
        f"inactiveForeground={hex_to_rgb_csv(pal['wmInactiveFg'])}",
        "",
    ]

    scheme_cp = configparser.ConfigParser(interpolation=None, strict=False)
    scheme_cp.optionxform = str
    scheme_cp.read_string(render_kde_color_scheme(scheme))
    for sec in scheme_cp.sections():
        if sec.startswith(("Colors:", "ColorEffects:")):
            base_lines.append(f"[{sec}]")
            for k, v in scheme_cp.items(sec):
                base_lines.append(f"{k}={v}")
            base_lines.append("")
    return "\n".join(base_lines)


def render_konsolerc(tokens: dict[str, Any], scheme_key: str = "light") -> str:
    scheme = tokens["schemes"][scheme_key]
    return "\n".join(
        [
            "[Desktop Entry]",
            f"DefaultProfile={scheme['konsoleProfile']}",
            "",
            "[General]",
            "ConfigVersion=1",
            "",
            "[KonsoleWindow]",
            "ShowMenuBarByDefault=false",
            "ShowWindowTitleOnTitleBar=true",
            "",
            "[MainWindow]",
            "MenuBar=Disabled",
            "",
            "[MainWindow][Toolbar mainToolBar]",
            "Hidden=true",
            "ToolButtonStyle=IconOnly",
            "",
            "[MainWindow][Toolbar sessionToolbar]",
            "Hidden=true",
            "ToolButtonStyle=IconOnly",
            "",
            "[TabBar]",
            "TabBarVisibility=ShowTabBarWhenNeeded",
            "",
            "[UiSettings]",
            "ColorScheme=",
            "",
        ]
    )


def render_breezerc(tokens: dict[str, Any]) -> str:
    elev = tokens["elevation"]
    return "\n".join(
        [
            "[Common]",
            "OutlineCloseButton=false",
            "OutlineEnabled=true",
            "RoundedCorners=true",
            "ShadowColor=0,0,0",
            f"ShadowSize={elev['windowShadowSize']}",
            f"ShadowStrength={elev['windowShadowStrength']}",
            "",
            "[Style]",
            "AnimationsDuration=150",
            "AnimationsEnabled=true",
            "DrawWidgetRects=false",
            "MenuOpacity=88",
            "ScrollBarAddLineButtons=0",
            "ScrollBarSubLineButtons=0",
            "SidePanelDrawFrame=false",
            "TabBarDrawCenteredTabs=true",
            "",
            "[Windeco]",
            "BorderSize=BorderNone",
            "ButtonSize=ButtonSmall",
            "DrawBackgroundGradient=false",
            "DrawBorderOnMaximizedWindows=false",
            "TitleAlignment=AlignCenterFullWidth",
            "",
        ]
    )


def render_kscreenlockerrc(tokens: dict[str, Any], scheme_key: str = "light") -> str:
    wallpaper_path = tokens["schemes"][scheme_key]["wallpaperPath"]
    return "\n".join(
        [
            "[Greeter]",
            "WallpaperPlugin=org.kde.image",
            "",
            "[Greeter][Wallpaper][org.kde.image][General]",
            f"Image={wallpaper_path}",
            "",
        ]
    )


def render_qml_tokens(tokens: dict[str, Any]) -> str:
    grid = tokens["grid"]
    radii = tokens["radii"]
    elev = tokens["elevation"]
    glass = tokens["glass"]
    typo_l = tokens["typography"]["light"]
    typo_d = tokens["typography"]["deep"]
    light = tokens["schemes"]["light"]
    deep = tokens["schemes"]["deep"]
    light_hc = tokens["schemes"]["lightHC"]
    deep_hc = tokens["schemes"]["deepHC"]
    lp, ls = light["palette"], light["surfaces"]
    dp, ds = deep["palette"], deep["surfaces"]
    lhp, lhs = light_hc["palette"], light_hc["surfaces"]
    dhp, dhs = deep_hc["palette"], deep_hc["surfaces"]

    return f"""// Generated from /usr/share/kushagra-os/tokens.json via build_ui_tokens.py — DO NOT EDIT MANUALLY
pragma Singleton
import QtQuick

QtObject {{
    id: root

    readonly property string version: "{tokens['meta']['version']}"
    readonly property string codename: "{tokens['meta']['codename']}"
    readonly property string defaultPolarity: "{tokens['meta']['defaultPolarity']}"

    // 4px Spatial Grid Tokens
    readonly property int gridBase: {grid['base']}
    readonly property int space1: {grid['space1']}
    readonly property int space2: {grid['space2']}
    readonly property int space3: {grid['space3']}
    readonly property int space4: {grid['space4']}
    readonly property int space5: {grid['space5']}
    readonly property int space6: {grid['space6']}
    readonly property int space8: {grid['space8']}
    readonly property int space10: {grid['space10']}
    readonly property int space12: {grid['space12']}

    // Corner Radii & G2 Squircle Tokens
    readonly property int radiusNone: {radii['none']}
    readonly property int radiusXs: {radii['xs']}
    readonly property int radiusSm: {radii['sm']}
    readonly property int radiusMd: {radii['md']}
    readonly property int radiusLg: {radii['lg']}
    readonly property int radiusXl: {radii['xl']}
    readonly property int radiusCard: {radii['card']}
    readonly property int radiusPill: {radii['pill']}
    readonly property int radiusWindow: {radii['windowCorner']}
    readonly property int radiusDock: {radii['dockCorner']}
    readonly property int radiusMenu: {radii['menuCorner']}
    readonly property real radiusTitlebutton: {radii['titlebutton']}
    readonly property real squircleRatio: {radii['squircleRatio']}
    readonly property real squircleSmoothing: {radii['squircleSmoothing']}

    // Elevation & Shadows
    readonly property int cardShadowSize: {elev['cardShadowSize']}
    readonly property int cardShadowYOffset: {elev['cardShadowYOffset']}
    readonly property int dockShadowSize: {elev['dockShadowSize']}
    readonly property int dockShadowYOffset: {elev['dockShadowYOffset']}
    readonly property int topHudShadowSize: {elev['topHudShadowSize']}
    readonly property int topHudShadowYOffset: {elev['topHudShadowYOffset']}

    // Typography Tokens
    readonly property real lineHeightBody: {tokens['typography']['lineHeightBody']}
    readonly property real lineHeightDevanagari: {tokens['typography']['lineHeightDevanagari']}
    readonly property string lightFontString: "{typo_l['font']}"
    readonly property string deepFontString: "{typo_d['font']}"
    readonly property string lightFixedFontString: "{typo_l['fixed']}"
    readonly property string deepFixedFontString: "{typo_d['fixed']}"
    readonly property string wmActiveFontString: "{typo_l['wmActiveFont']}"
    readonly property int lightUiWeight: {typo_l['uiWeight']}
    readonly property int deepUiWeight: {typo_d['uiWeight']}

    // Liquid Glass Defaults & Clarity Floors
    readonly property int glassDefaultLevel: {glass['defaultLevel']}
    readonly property int blurStrengthDefault: {glass['blurStrength']['default']}
    readonly property real konsoleOpacity: {glass['konsoleOpacity']}

    // Light Mode Tokens (Daytime Default)
    readonly property color lightAccent: "{lp['accent']}"
    readonly property color lightAccentHover: "{lp['accentHover']}"
    readonly property color lightAccentPressed: "{lp['accentPressed']}"
    readonly property color lightAccentSoft: "{lp['accentSoft']}"
    readonly property color lightBronze: "{lp['bronze']}"
    readonly property color lightBronzeText: "{lp['bronzeText']}"
    readonly property color lightPositive: "{lp['positive']}"
    readonly property color lightPositiveBright: "{lp['positiveBright']}"
    readonly property color lightWarning: "{lp['warning']}"
    readonly property color lightWarningBright: "{lp['warningBright']}"
    readonly property color lightNegative: "{lp['negative']}"
    readonly property color lightNegativeBright: "{lp['negativeBright']}"
    readonly property color lightLink: "{lp['link']}"
    readonly property color lightVisited: "{lp['visited']}"

    readonly property color lightMicaWindowBg: "{ls['micaWindowBg']}"
    readonly property real lightMicaWindowOpacity: {ls['micaWindowOpacity']}
    readonly property color lightMicaText: "{ls['micaText']}"
    readonly property color lightSecondaryText: "{lp['windowTextInactive']}"
    readonly property color lightViewBg: "{lp['viewBg']}"
    readonly property color lightHeaderBg: "{lp['headerBg']}"
    readonly property color lightButtonBg: "{lp['buttonBg']}"

    readonly property color lightChromeGlassBg: "{ls['chromeGlassBg']}"
    readonly property real lightChromeGlassOpacity: {ls['chromeGlassOpacity']}
    readonly property color lightChromeText: "{ls['chromeText']}"
    readonly property color lightChromeFloorBg: "{ls['chromeFloorBg']}"
    readonly property real lightChromeFloorOpacity: {ls['chromeFloorOpacity']}
    readonly property color lightChromeFloorText: "{ls['chromeFloorText']}"
    readonly property color lightSpecularBevelColor: "{ls['specularBevelColor']}"
    readonly property real lightSpecularBevelOpacity: {ls['specularBevelOpacity']}
    readonly property color lightOuterHairlineColor: "{ls['outerHairlineColor']}"
    readonly property real lightOuterHairlineOpacity: {ls['outerHairlineOpacity']}
    readonly property color lightShadowColor: "{ls['shadowColor']}"
    readonly property real lightShadowOpacity: {ls['shadowOpacity']}

    // Deep Mode Tokens (Evening Parity)
    readonly property color deepAccent: "{dp['accent']}"
    readonly property color deepAccentHover: "{dp['accentHover']}"
    readonly property color deepAccentPressed: "{dp['accentPressed']}"
    readonly property color deepAccentSoft: "{dp['accentSoft']}"
    readonly property color deepBronze: "{dp['bronze']}"
    readonly property color deepBronzeText: "{dp['bronzeText']}"
    readonly property color deepPositive: "{dp['positive']}"
    readonly property color deepPositiveBright: "{dp['positiveBright']}"
    readonly property color deepWarning: "{dp['warning']}"
    readonly property color deepWarningBright: "{dp['warningBright']}"
    readonly property color deepNegative: "{dp['negative']}"
    readonly property color deepNegativeBright: "{dp['negativeBright']}"
    readonly property color deepLink: "{dp['link']}"
    readonly property color deepVisited: "{dp['visited']}"

    readonly property color deepMicaWindowBg: "{ds['micaWindowBg']}"
    readonly property real deepMicaWindowOpacity: {ds['micaWindowOpacity']}
    readonly property color deepMicaText: "{ds['micaText']}"
    readonly property color deepSecondaryText: "{dp['windowTextInactive']}"
    readonly property color deepViewBg: "{dp['viewBg']}"
    readonly property color deepHeaderBg: "{dp['headerBg']}"
    readonly property color deepButtonBg: "{dp['buttonBg']}"

    readonly property color deepChromeGlassBg: "{ds['chromeGlassBg']}"
    readonly property real deepChromeGlassOpacity: {ds['chromeGlassOpacity']}
    readonly property color deepChromeText: "{ds['chromeText']}"
    readonly property color deepChromeFloorBg: "{ds['chromeFloorBg']}"
    readonly property real deepChromeFloorOpacity: {ds['chromeFloorOpacity']}
    readonly property color deepChromeFloorText: "{ds['chromeFloorText']}"
    readonly property color deepFresnelRimColor: "{ds['specularBevelColor']}"
    readonly property real deepFresnelRimOpacity: {ds['specularBevelOpacity']}
    readonly property color deepOuterHairlineColor: "{ds['outerHairlineColor']}"
    readonly property real deepOuterHairlineOpacity: {ds['outerHairlineOpacity']}
    readonly property color deepShadowColor: "{ds['shadowColor']}"
    readonly property real deepShadowOpacity: {ds['shadowOpacity']}

    // High Contrast Overlays
    readonly property color lightHcAccent: "{lhp['accent']}"
    readonly property color lightHcMicaBg: "{lhs['micaWindowBg']}"
    readonly property color lightHcText: "{lhs['micaText']}"
    readonly property color deepHcAccent: "{dhp['accent']}"
    readonly property color deepHcMicaBg: "{dhs['micaWindowBg']}"
    readonly property color deepHcText: "{dhs['micaText']}"

    // Helper Functions
    function clampGlassOpacity(isDeep, requestedAlpha) {{
        var floorAlpha = isDeep ? deepChromeFloorOpacity : lightChromeFloorOpacity;
        return Math.max(floorAlpha, Math.min(0.98, requestedAlpha));
    }}

    function chromeOpacityForLevel(isDeep, glassLevel) {{
        var lvl = Math.max(0, Math.min(100, glassLevel));
        var floorAlpha = isDeep ? deepChromeFloorOpacity : lightChromeFloorOpacity;
        var defAlpha = isDeep ? deepChromeGlassOpacity : lightChromeGlassOpacity;
        var maxAlpha = 0.94;
        var alpha = lvl <= 50
            ? floorAlpha + (lvl / 50.0) * (defAlpha - floorAlpha)
            : defAlpha + ((lvl - 50) / 50.0) * (maxAlpha - defAlpha);
        return clampGlassOpacity(isDeep, alpha);
    }}

    function surfaceMica(isDeep) {{
        var base = isDeep ? deepMicaWindowBg : lightMicaWindowBg;
        var op = isDeep ? deepMicaWindowOpacity : lightMicaWindowOpacity;
        return Qt.rgba(base.r, base.g, base.b, op);
    }}

    function surfaceChrome(isDeep, glassLevel) {{
        var lvl = (glassLevel === undefined) ? glassDefaultLevel : glassLevel;
        var base = isDeep ? (lvl <= 15 ? deepChromeFloorBg : deepChromeGlassBg)
                          : (lvl <= 15 ? lightChromeFloorBg : lightChromeGlassBg);
        return Qt.rgba(base.r, base.g, base.b, chromeOpacityForLevel(isDeep, lvl));
    }}

    function chromeForeground(isDeep, glassLevel) {{
        var lvl = (glassLevel === undefined) ? glassDefaultLevel : glassLevel;
        if (isDeep) {{
            return lvl <= 15 ? deepChromeFloorText : deepChromeText;
        }}
        return lvl <= 15 ? lightChromeFloorText : lightChromeText;
    }}

    function topRimColor(isDeep) {{
        var base = isDeep ? deepFresnelRimColor : lightSpecularBevelColor;
        var op = isDeep ? deepFresnelRimOpacity : lightSpecularBevelOpacity;
        return Qt.rgba(base.r, base.g, base.b, op);
    }}

    function hairlineColor(isDeep) {{
        var base = isDeep ? deepOuterHairlineColor : lightOuterHairlineColor;
        var op = isDeep ? deepOuterHairlineOpacity : lightOuterHairlineOpacity;
        return Qt.rgba(base.r, base.g, base.b, op);
    }}

    function accentColor(isDeep) {{
        return isDeep ? deepAccent : lightAccent;
    }}

    function bronzeColor(isDeep) {{
        return isDeep ? deepBronze : lightBronze;
    }}
}}
"""


def render_js_tokens(tokens: dict[str, Any]) -> str:
    compact = {
        "version": tokens["meta"]["version"],
        "codename": tokens["meta"]["codename"],
        "grid": tokens["grid"],
        "radii": tokens["radii"],
        "elevation": tokens["elevation"],
        "typography": tokens["typography"],
        "glass": tokens["glass"],
        "light": {
            "id": tokens["schemes"]["light"]["id"],
            "palette": tokens["schemes"]["light"]["palette"],
            "surfaces": tokens["schemes"]["light"]["surfaces"],
        },
        "deep": {
            "id": tokens["schemes"]["deep"]["id"],
            "palette": tokens["schemes"]["deep"]["palette"],
            "surfaces": tokens["schemes"]["deep"]["surfaces"],
        },
        "lightHC": {
            "id": tokens["schemes"]["lightHC"]["id"],
            "palette": tokens["schemes"]["lightHC"]["palette"],
            "surfaces": tokens["schemes"]["lightHC"]["surfaces"],
        },
        "deepHC": {
            "id": tokens["schemes"]["deepHC"]["id"],
            "palette": tokens["schemes"]["deepHC"]["palette"],
            "surfaces": tokens["schemes"]["deepHC"]["surfaces"],
        },
    }
    serialized = json.dumps(compact, indent=2)
    return (
        "// Generated from /usr/share/kushagra-os/tokens.json via build_ui_tokens.py — DO NOT EDIT MANUALLY\n"
        ".pragma library\n\n"
        f"var TOKENS = {serialized};\n\n"
        "var GRID = TOKENS.grid;\n"
        "var RADII = TOKENS.radii;\n"
        "var ELEVATION = TOKENS.elevation;\n"
        "var TYPOGRAPHY = TOKENS.typography;\n"
        "var GLASS = TOKENS.glass;\n"
        "var LIGHT = TOKENS.light;\n"
        "var DEEP = TOKENS.deep;\n"
        "var LIGHT_HC = TOKENS.lightHC;\n"
        "var DEEP_HC = TOKENS.deepHC;\n\n"
        "function clampGlassAlpha(mode, requestedAlpha) {\n"
        "    var isDeep = (mode === 'deep' || mode === 'dark');\n"
        "    var floorAlpha = isDeep ? GLASS.deep.floorAlpha : GLASS.light.floorAlpha;\n"
        "    return Math.max(floorAlpha, Math.min(0.98, requestedAlpha));\n"
        "}\n\n"
        "function computeChromeAlpha(mode, glassLevel) {\n"
        "    var isDeep = (mode === 'deep' || mode === 'dark');\n"
        "    var lvl = Math.max(0, Math.min(100, Number(glassLevel === undefined ? GLASS.defaultLevel : glassLevel)));\n"
        "    var cfg = isDeep ? GLASS.deep : GLASS.light;\n"
        "    var raw = lvl <= 50\n"
        "        ? cfg.floorAlpha + (lvl / 50.0) * (cfg.defaultAlpha - cfg.floorAlpha)\n"
        "        : cfg.defaultAlpha + ((lvl - 50) / 50.0) * (cfg.maxAlpha - cfg.defaultAlpha);\n"
        "    return clampGlassAlpha(mode, Math.round(raw * 1000) / 1000);\n"
        "}\n\n"
        "function getScheme(mode, highContrast) {\n"
        "    var isDeep = (mode === 'deep' || mode === 'dark');\n"
        "    if (highContrast) {\n"
        "        return isDeep ? DEEP_HC : LIGHT_HC;\n"
        "    }\n"
        "    return isDeep ? DEEP : LIGHT;\n"
        "}\n"
    )


def write_text_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(content)
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def compile_repo(tokens: dict[str, Any]) -> list[Path]:
    written: list[Path] = []

    # 1. Color schemes (clean legacy, write 4 canonical)
    cs_dir = REPO_ROOT / "files/system/usr/share/color-schemes"
    cs_dir.mkdir(parents=True, exist_ok=True)
    for legacy in LEGACY_COLOR_SCHEMES:
        p = cs_dir / legacy
        if p.exists():
            p.unlink()
    for key in ("light", "deep", "lightHC", "deepHC"):
        scheme = tokens["schemes"][key]
        out = cs_dir / f"{scheme['id']}.colors"
        write_text_file(out, render_kde_color_scheme(scheme))
        written.append(out)

    # 2. Panel Colorizer presets (clean legacy, write 3 canonical)
    presets_dir = (
        REPO_ROOT / "files/system/etc/skel/.config/panel-colorizer/presets"
    )
    presets_dir.mkdir(parents=True, exist_ok=True)
    for legacy in LEGACY_PRESET_DIRS:
        ldir = presets_dir / legacy
        if ldir.exists():
            shutil.rmtree(ldir)
    for preset_name in CANONICAL_PRESET_DIRS:
        out = presets_dir / preset_name / "settings.json"
        write_text_file(
            out,
            render_panel_colorizer_preset(
                tokens, preset_name, scheme_key="light", glass_level=50
            ),
        )
        written.append(out)

    # 3. Konsole colorschemes & profiles (clean legacy, write 4 canonical)
    konsole_dir = REPO_ROOT / "files/system/usr/share/konsole"
    konsole_dir.mkdir(parents=True, exist_ok=True)
    for legacy in LEGACY_KONSOLE_FILES:
        p = konsole_dir / legacy
        if p.exists():
            p.unlink()
    for scheme_key in ("light", "deep"):
        scheme = tokens["schemes"][scheme_key]
        cs_out = konsole_dir / f"{scheme['konsoleColorScheme']}.colorscheme"
        prof_out = konsole_dir / scheme["konsoleProfile"]
        write_text_file(cs_out, render_konsole_colorscheme(tokens, scheme_key))
        write_text_file(prof_out, render_konsole_profile(tokens, scheme_key))
        written.extend([cs_out, prof_out])

    # 4. Unified GTK4 & GTK3 CSS + settings.ini under both skel and xdg
    gtk4_css = render_gtk4_css(tokens)
    gtk4_ini = render_gtk_settings_ini(tokens, 4, scheme_key="light")
    gtk3_css = render_gtk3_css(tokens, scheme_key="light")
    gtk3_ini = render_gtk_settings_ini(tokens, 3, scheme_key="light")

    for base in (
        REPO_ROOT / "files/system/etc/skel/.config",
        REPO_ROOT / "files/system/etc/xdg",
    ):
        for gtk_ver, css_txt, ini_txt in (
            ("gtk-4.0", gtk4_css, gtk4_ini),
            ("gtk-3.0", gtk3_css, gtk3_ini),
        ):
            gdir = base / gtk_ver
            gdir.mkdir(parents=True, exist_ok=True)
            legacy_frag = gdir / "kushagra-controls.css"
            if legacy_frag.exists():
                legacy_frag.unlink()
            css_path = gdir / "gtk.css"
            ini_path = gdir / "settings.ini"
            write_text_file(css_path, css_txt)
            write_text_file(ini_path, ini_txt)
            written.extend([css_path, ini_path])

    # 5. Flatpak & Wayland environment
    fp_path = REPO_ROOT / "files/system/etc/flatpak/overrides/global"
    write_text_file(fp_path, render_flatpak_global_override())
    written.append(fp_path)

    env_path = (
        REPO_ROOT / "files/system/etc/environment.d/50-kushagra-wayland.conf"
    )
    write_text_file(env_path, render_wayland_env_conf())
    written.append(env_path)

    # 6. System XDG KDE defaults (Daytime Light Default)
    xdg_dir = REPO_ROOT / "files/system/etc/xdg"
    kdeglobals_path = xdg_dir / "kdeglobals"
    konsolerc_path = xdg_dir / "konsolerc"
    breezerc_path = xdg_dir / "breezerc"
    kscreenlockerrc_path = xdg_dir / "kscreenlockerrc"
    write_text_file(kdeglobals_path, render_kdeglobals(tokens, "light"))
    write_text_file(konsolerc_path, render_konsolerc(tokens, "light"))
    write_text_file(breezerc_path, render_breezerc(tokens))
    write_text_file(
        kscreenlockerrc_path, render_kscreenlockerrc(tokens, "light")
    )
    written.extend(
        [kdeglobals_path, konsolerc_path, breezerc_path, kscreenlockerrc_path]
    )

    # 7. QML & JS token exports (strictly KushagraTokens.qml and tokens.js)
    ui_dir = REPO_ROOT / "files/system/usr/share/kushagra-os/ui"
    qml_path = ui_dir / "KushagraTokens.qml"
    js_path = ui_dir / "tokens.js"
    write_text_file(qml_path, render_qml_tokens(tokens))
    write_text_file(js_path, render_js_tokens(tokens))
    written.extend([qml_path, js_path])

    return written


def ini_update_group_values(
    file_path: Path, updates: dict[str, dict[str, str]]
) -> None:
    cp = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True)
    cp.optionxform = str
    if file_path.is_file():
        cp.read_string(file_path.read_text(encoding="utf-8", errors="replace"))
    for group, pairs in updates.items():
        if not cp.has_section(group):
            cp.add_section(group)
        for key, val in pairs.items():
            cp.set(group, key, val)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{file_path.name}.", dir=str(file_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fp:
            cp.write(fp, space_around_delimiters=False)
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, file_path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def apply_user_tokens(
    tokens: dict[str, Any],
    mode: str,
    glass_level: int = 50,
    high_contrast: bool = False,
    config_dir: Path | None = None,
    data_dir: Path | None = None,
    json_output: bool = False,
) -> dict[str, Any]:
    norm_mode = "deep" if mode in ("deep", "dark") else "light"
    scheme_key = (
        f"{norm_mode}HC" if high_contrast else norm_mode
    )
    scheme = tokens["schemes"][scheme_key]
    pol_key = "light" if scheme["polarity"] == "light" else "deep"
    typo = tokens["typography"][pol_key]
    pal = scheme["palette"]
    metrics = compute_glass_metrics(tokens, scheme["polarity"], glass_level)

    home = Path.home()
    cfg_dir = config_dir or Path(
        os.environ.get("XDG_CONFIG_HOME") or (home / ".config")
    )
    dat_dir = data_dir or Path(
        os.environ.get("XDG_DATA_HOME") or (home / ".local" / "share")
    )

    # 1. Update Panel Colorizer user presets cleanly
    user_presets = cfg_dir / "panel-colorizer" / "presets"
    user_presets.mkdir(parents=True, exist_ok=True)
    for legacy in LEGACY_PRESET_DIRS:
        ldir = user_presets / legacy
        if ldir.exists():
            shutil.rmtree(ldir)
    for preset_name in CANONICAL_PRESET_DIRS:
        out = user_presets / preset_name / "settings.json"
        write_text_file(
            out,
            render_panel_colorizer_preset(
                tokens,
                preset_name,
                scheme_key=scheme_key,
                glass_level=int(metrics["level"]),
            ),
        )

    # 2. Update user color schemes + kdeglobals ([Colors:*], [ColorEffects:*], [WM], 19-field Qt6 fonts)
    user_cs = dat_dir / "color-schemes"
    user_cs.mkdir(parents=True, exist_ok=True)
    for cs_key in ("light", "deep", "lightHC", "deepHC"):
        cs_spec = tokens["schemes"][cs_key]
        write_text_file(user_cs / f"{cs_spec['id']}.colors", render_kde_color_scheme(cs_spec))

    kdeglobals_updates: dict[str, dict[str, str]] = {
        "General": {
            "AccentColor": hex_to_rgb_csv(pal["accent"]),
            "ColorScheme": scheme["id"],
            "accentColorFromWallpaper": "false",
            "desktopFont": typo["desktopFont"],
            "fixed": typo["fixed"],
            "font": typo["font"],
            "menuFont": typo["menuFont"],
            "smallestReadableFont": typo["smallestReadableFont"],
            "toolBarFont": typo["toolBarFont"],
        },
        "Icons": {
            "Theme": scheme["iconTheme"],
        },
        "KDE": {
            "LookAndFeelPackage": scheme["lookAndFeelPackage"],
            "ShowIconsInMenuItems": "false",
            "SingleClick": "false",
            "contrast": str(scheme["kdeContrast"]),
            "widgetStyle": scheme["widgetStyle"],
        },
        "Sounds": {
            "Theme": "kushagra",
        },
        "WM": {
            "activeBackground": hex_to_rgb_csv(pal["wmActiveBg"]),
            "activeBlend": hex_to_rgb_csv(pal["wmActiveBlend"]),
            "activeFont": typo["wmActiveFont"],
            "activeForeground": hex_to_rgb_csv(pal["wmActiveFg"]),
            "inactiveBackground": hex_to_rgb_csv(pal["wmInactiveBg"]),
            "inactiveBlend": hex_to_rgb_csv(pal["wmInactiveBlend"]),
            "inactiveForeground": hex_to_rgb_csv(pal["wmInactiveFg"]),
        },
    }
    scheme_cp = configparser.ConfigParser(interpolation=None, strict=False)
    scheme_cp.optionxform = str
    scheme_cp.read_string(render_kde_color_scheme(scheme))
    for sec in scheme_cp.sections():
        if sec.startswith(("Colors:", "ColorEffects:")):
            kdeglobals_updates[sec] = dict(scheme_cp.items(sec))
    ini_update_group_values(cfg_dir / "kdeglobals", kdeglobals_updates)

    # 3. Update user Konsole files & konsolerc
    user_konsole = dat_dir / "konsole"
    user_konsole.mkdir(parents=True, exist_ok=True)
    for target_key in ("light", "deep"):
        ts = tokens["schemes"][target_key]
        write_text_file(
            user_konsole / f"{ts['konsoleColorScheme']}.colorscheme",
            render_konsole_colorscheme(
                tokens, target_key, opacity=float(metrics["konsole_opacity"])
            ),
        )
        write_text_file(
            user_konsole / ts["konsoleProfile"],
            render_konsole_profile(tokens, target_key),
        )
    ini_update_group_values(
        cfg_dir / "konsolerc",
        {"Desktop Entry": {"DefaultProfile": scheme["konsoleProfile"]}},
    )

    # 4. Update user GTK4 (unified dual-polarity CSS + settings.ini) and GTK3 (active polarity CSS + settings.ini)
    gtk4_dir = cfg_dir / "gtk-4.0"
    gtk4_dir.mkdir(parents=True, exist_ok=True)
    (gtk4_dir / "kushagra-controls.css").unlink(missing_ok=True)
    write_text_file(gtk4_dir / "gtk.css", render_gtk4_css(tokens))
    write_text_file(
        gtk4_dir / "settings.ini",
        render_gtk_settings_ini(tokens, 4, scheme_key=scheme_key),
    )

    gtk3_dir = cfg_dir / "gtk-3.0"
    gtk3_dir.mkdir(parents=True, exist_ok=True)
    (gtk3_dir / "kushagra-controls.css").unlink(missing_ok=True)
    write_text_file(
        gtk3_dir / "gtk.css", render_gtk3_css(tokens, scheme_key=scheme_key)
    )
    write_text_file(
        gtk3_dir / "settings.ini",
        render_gtk_settings_ini(tokens, 3, scheme_key=scheme_key),
    )

    # 5. Live D-Bus / KWin / portal sync if graphical session is active (never fails headless)
    has_session = bool(
        os.environ.get("DBUS_SESSION_BUS_ADDRESS")
        or os.environ.get("WAYLAND_DISPLAY")
    )
    if has_session and config_dir is None:
        if shutil.which("plasma-apply-colorscheme"):
            subprocess.run(
                ["plasma-apply-colorscheme", scheme["id"]],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=3,
            )
        if shutil.which("gsettings"):
            subprocess.run(
                [
                    "gsettings",
                    "set",
                    "org.gnome.desktop.interface",
                    "color-scheme",
                    scheme["gtkColorScheme"],
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=2,
            )
        if shutil.which("kwriteconfig6"):
            subprocess.run(
                [
                    "kwriteconfig6",
                    "--file",
                    str(cfg_dir / "kwinrc"),
                    "--group",
                    "Effect-blurplus",
                    "--key",
                    "BlurStrength",
                    str(metrics["blur_strength"]),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=2,
            )
            subprocess.run(
                [
                    "kwriteconfig6",
                    "--file",
                    str(cfg_dir / "kwinrc"),
                    "--group",
                    "Effect-blurplus",
                    "--key",
                    "DockBlurStrength",
                    str(metrics["blur_strength"]),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=2,
            )

    summary = {
        "mode": norm_mode,
        "scheme": scheme["id"],
        "high_contrast": high_contrast,
        "glass_level": metrics["level"],
        "chrome_alpha": metrics["chrome_alpha"],
        "floor_alpha": metrics["floor_alpha"],
        "mica_alpha": metrics["mica_alpha"],
        "blur_strength": metrics["blur_strength"],
        "konsole_profile": scheme["konsoleProfile"],
        "font": typo["font"],
        "konsole_font": typo["konsoleFont"],
        "config_dir": str(cfg_dir),
        "data_dir": str(dat_dir),
    }
    if json_output:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"APPLIED mode={norm_mode} scheme={scheme['id']} "
            f"glass_level={metrics['level']} chrome_alpha={metrics['chrome_alpha']:.2f} "
            f"(floor={metrics['floor_alpha']:.2f}) font={typo['font']}"
        )
    return summary


def validate_gtk_css(css_path: Path, gtk_ver: str) -> list[str]:
    script = """
import sys
import gi
gi.require_version("Gtk", sys.argv[2])
from gi.repository import Gtk

errors = []
prov = Gtk.CssProvider()
prov.connect("parsing-error", lambda _p, sec, err: errors.append(err.message))
with open(sys.argv[1], "rb") as fp:
    data = fp.read()
try:
    prov.load_from_data(data)
except Exception as exc:
    errors.append(str(exc))
if errors:
    print("; ".join(errors))
    sys.exit(1)
"""
    proc = subprocess.run(
        [sys.executable, "-c", script, str(css_path), gtk_ver],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = proc.stdout.strip() or proc.stderr.strip() or "unknown CSS error"
        return [f"{css_path} (GTK {gtk_ver}): {detail}"]
    return []


def check_tokens_and_repo(tokens: dict[str, Any]) -> list[str]:
    errors: list[str] = []

    # 1. Contrast & APCA checks
    for key in ("light", "deep"):
        scheme = tokens["schemes"][key]
        surf = scheme["surfaces"]
        bench = scheme["contrastBenchmarks"]
        ref_bg = bench["backdropReference"]

        mica_bg = blend_over_rgb(
            surf["micaWindowBg"], surf["micaWindowOpacity"], ref_bg
        )
        mica_txt = hex_to_rgb_tuple(surf["micaText"])
        mica_cr = wcag_contrast_ratio(mica_txt, mica_bg)
        mica_lc = abs(apca_contrast_lc(mica_txt, mica_bg))
        if mica_cr < bench["micaMinCR"]:
            errors.append(
                f"{key} mica CR {mica_cr:.2f} < {bench['micaMinCR']}"
            )
        if mica_lc < bench["micaMinLc"]:
            errors.append(
                f"{key} mica |Lc| {mica_lc:.1f} < {bench['micaMinLc']}"
            )

        chrome_bg = blend_over_rgb(
            surf["chromeGlassBg"], surf["chromeGlassOpacity"], ref_bg
        )
        chrome_txt = hex_to_rgb_tuple(surf["chromeText"])
        chrome_cr = wcag_contrast_ratio(chrome_txt, chrome_bg)
        chrome_lc = abs(apca_contrast_lc(chrome_txt, chrome_bg))
        if chrome_cr < bench["chromeDefaultMinCR"]:
            errors.append(
                f"{key} chrome CR {chrome_cr:.2f} < {bench['chromeDefaultMinCR']}"
            )
        if chrome_lc < bench["chromeDefaultMinLc"]:
            errors.append(
                f"{key} chrome |Lc| {chrome_lc:.1f} < {bench['chromeDefaultMinLc']}"
            )

        floor_bg = blend_over_rgb(
            surf["chromeFloorBg"], surf["chromeFloorOpacity"], ref_bg
        )
        floor_txt = hex_to_rgb_tuple(surf["chromeFloorText"])
        floor_cr = wcag_contrast_ratio(floor_txt, floor_bg)
        floor_lc = abs(apca_contrast_lc(floor_txt, floor_bg))
        if floor_cr < bench["chromeFloorMinCR"]:
            errors.append(
                f"{key} floor CR {floor_cr:.2f} < {bench['chromeFloorMinCR']}"
            )
        if floor_lc < bench["chromeFloorMinLc"]:
            errors.append(
                f"{key} floor |Lc| {floor_lc:.1f} < {bench['chromeFloorMinLc']}"
            )

    # 2. Verify clamped glass floors at level 0
    l0 = compute_glass_metrics(tokens, "light", 0)
    d0 = compute_glass_metrics(tokens, "deep", 0)
    if l0["chrome_alpha"] < 0.72:
        errors.append(f"Light floor alpha violated: {l0['chrome_alpha']}")
    if d0["chrome_alpha"] < 0.66:
        errors.append(f"Deep floor alpha violated: {d0['chrome_alpha']}")

    # 3. Verify repo files structure & invariants
    cs_dir = REPO_ROOT / "files/system/usr/share/color-schemes"
    cs_files = sorted(p.name for p in cs_dir.glob("*.colors"))
    if cs_files != sorted(CANONICAL_COLOR_SCHEMES):
        errors.append(
            f"Unexpected color schemes in {cs_dir}: {cs_files} (expected {sorted(CANONICAL_COLOR_SCHEMES)})"
        )

    presets_dir = (
        REPO_ROOT / "files/system/etc/skel/.config/panel-colorizer/presets"
    )
    preset_dirs = sorted(p.name for p in presets_dir.iterdir() if p.is_dir())
    if preset_dirs != sorted(CANONICAL_PRESET_DIRS):
        errors.append(
            f"Unexpected preset dirs in {presets_dir}: {preset_dirs} (expected {sorted(CANONICAL_PRESET_DIRS)})"
        )
    for pname in CANONICAL_PRESET_DIRS:
        pfile = presets_dir / pname / "settings.json"
        if not pfile.is_file():
            errors.append(f"Missing preset file: {pfile}")
            continue
        pdata = json.loads(pfile.read_text(encoding="utf-8"))
        gs = pdata.get("globalSettings", {})
        if "nativePanel" not in gs or "stockPanelSettings" not in gs:
            errors.append(
                f"Preset {pname} missing nativePanel or stockPanelSettings inside globalSettings"
            )
        if gs.get("widgets", {}).get("normal", {}).get("foregroundColor", {}).get("enabled") is not False:
            errors.append(f"Preset {pname} widgets.normal.foregroundColor.enabled must be false")
        if pname == "Kushagra-FloatingDock":
            panel_norm = gs.get("panel", {}).get("normal", {})
            if panel_norm.get("flattenOnDeFloat") is not False:
                errors.append("Kushagra-FloatingDock must have flattenOnDeFloat=false")
            if panel_norm.get("border", {}).get("customSides") is not True:
                errors.append("Kushagra-FloatingDock border.customSides must be true")
            if panel_norm.get("margin") != {
                "enabled": True,
                "side": {"left": 0, "right": 0, "top": 2, "bottom": 8},
            }:
                errors.append(
                    f"Kushagra-FloatingDock unexpected margin: {panel_norm.get('margin')}"
                )
            if gs.get("nativePanel", {}).get("screenEdgeMargin") != 0:
                errors.append("Kushagra-FloatingDock must have screenEdgeMargin=0")

    konsole_dir = REPO_ROOT / "files/system/usr/share/konsole"
    k_files = sorted(p.name for p in konsole_dir.iterdir() if p.is_file())
    if k_files != sorted(CANONICAL_KONSOLE_FILES):
        errors.append(
            f"Unexpected konsole files in {konsole_dir}: {k_files}"
        )

    deep_prof = (konsole_dir / "KushagraDeep.profile").read_text(encoding="utf-8")
    if "Cascadia Code,10.5,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0" not in deep_prof:
        errors.append("KushagraDeep.profile missing 19-field Medium 500 font")

    light_prof = (konsole_dir / "KushagraLight.profile").read_text(encoding="utf-8")
    if "Cascadia Code,10.5,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0" not in light_prof:
        errors.append("KushagraLight.profile missing 19-field Regular 400 font")

    for cs_name in ("KushagraLight.colorscheme", "KushagraDeep.colorscheme"):
        cs_txt = (konsole_dir / cs_name).read_text(encoding="utf-8")
        if "Opacity=0.90" not in cs_txt or "Blur=true" not in cs_txt:
            errors.append(f"{cs_name} missing Opacity=0.90 or Blur=true")

    # 4. Validate GTK3 & GTK4 CSS and no leftover kushagra-controls.css
    for base in (
        REPO_ROOT / "files/system/etc/skel/.config",
        REPO_ROOT / "files/system/etc/xdg",
    ):
        for ver, gi_ver in (("gtk-3.0", "3.0"), ("gtk-4.0", "4.0")):
            gdir = base / ver
            if (gdir / "kushagra-controls.css").exists():
                errors.append(
                    f"Legacy fragment must be removed: {gdir / 'kushagra-controls.css'}"
                )
            css_file = gdir / "gtk.css"
            ini_file = gdir / "settings.ini"
            if not css_file.is_file() or not ini_file.is_file():
                errors.append(f"Missing GTK file under {gdir}")
                continue
            errors.extend(validate_gtk_css(css_file, gi_ver))
            css_txt = css_file.read_text(encoding="utf-8")
            if ver == "gtk-3.0" and "-gtk-icon-size" in css_txt:
                errors.append(f"Invalid GTK3 property -gtk-icon-size in {css_file}")
            if ver == "gtk-4.0" and (
                "@media (prefers-color-scheme: dark)" not in css_txt
                or "@media (prefers-color-scheme: light)" not in css_txt
            ):
                errors.append(f"Missing dual @media polarity blocks in {css_file}")

    # 5. Check environment, flatpak, kdeglobals, konsolerc, breezerc, kscreenlockerrc, ui/
    env_file = REPO_ROOT / "files/system/etc/environment.d/50-kushagra-wayland.conf"
    env_txt = env_file.read_text(encoding="utf-8") if env_file.is_file() else ""
    if "ELECTRON_OZONE_PLATFORM_HINT=auto" not in env_txt:
        errors.append("50-kushagra-wayland.conf missing ELECTRON_OZONE_PLATFORM_HINT=auto")
    if "GTK_IM_MODULE" in env_txt or "QT_IM_MODULE" in env_txt:
        errors.append("50-kushagra-wayland.conf must not set GTK_IM_MODULE or QT_IM_MODULE")

    kdeglobals_txt = (REPO_ROOT / "files/system/etc/xdg/kdeglobals").read_text(
        encoding="utf-8"
    )
    for expected in (
        "ColorScheme=KushagraLight",
        "Theme=KushagraSpatialLight",
        "LookAndFeelPackage=org.kde.breeze.desktop",
        "widgetStyle=Breeze",
        "ShowIconsInMenuItems=false",
        "SingleClick=false",
        "AccentColor=59,130,246",
        "font=Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0",
        "activeFont=Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1,,0,0",
        "fixed=Cascadia Code,10.5,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0",
    ):
        if expected not in kdeglobals_txt:
            errors.append(f"kdeglobals missing {expected!r}")

    breezerc_txt = (REPO_ROOT / "files/system/etc/xdg/breezerc").read_text(
        encoding="utf-8"
    )
    if "OutlineEnabled=true" not in breezerc_txt or "RoundedCorners=true" not in breezerc_txt:
        errors.append("breezerc missing OutlineEnabled=true or RoundedCorners=true")

    konsolerc_txt = (REPO_ROOT / "files/system/etc/xdg/konsolerc").read_text(
        encoding="utf-8"
    )
    if "DefaultProfile=KushagraLight.profile" not in konsolerc_txt:
        errors.append("konsolerc missing DefaultProfile=KushagraLight.profile")

    lock_txt = (REPO_ROOT / "files/system/etc/xdg/kscreenlockerrc").read_text(
        encoding="utf-8"
    )
    if "/usr/share/wallpapers/KushagraSpatial/contents/images/kushagra-spatial-light.png" not in lock_txt:
        errors.append("kscreenlockerrc missing KushagraSpatial light wallpaper path")

    # 6. Banned pattern scan across all compiled owned files
    owned_paths: list[Path] = [
        REPO_TOKENS,
        Path(__file__).resolve(),
        REPO_ROOT / "files/system/etc/flatpak/overrides/global",
        env_file,
        REPO_ROOT / "files/system/etc/xdg/kdeglobals",
        REPO_ROOT / "files/system/etc/xdg/konsolerc",
        REPO_ROOT / "files/system/etc/xdg/breezerc",
        REPO_ROOT / "files/system/etc/xdg/kscreenlockerrc",
        REPO_ROOT / "files/system/usr/share/kushagra-os/ui/KushagraTokens.qml",
        REPO_ROOT / "files/system/usr/share/kushagra-os/ui/tokens.js",
    ]
    owned_paths.extend(cs_dir.glob("*.colors"))
    owned_paths.extend(presets_dir.glob("*/settings.json"))
    owned_paths.extend(konsole_dir.glob("*"))
    owned_paths.extend((REPO_ROOT / "files/system/etc/skel/.config/gtk-3.0").glob("*"))
    owned_paths.extend((REPO_ROOT / "files/system/etc/skel/.config/gtk-4.0").glob("*"))
    owned_paths.extend((REPO_ROOT / "files/system/etc/xdg/gtk-3.0").glob("*"))
    owned_paths.extend((REPO_ROOT / "files/system/etc/xdg/gtk-4.0").glob("*"))

    banned_home_re = re.compile(r"/(var/)?home/[A-Za-z0-9_.-]+")
    for p in owned_paths:
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        if banned_home_re.search(txt):
            errors.append(f"Hardcoded /home path in {p}")
        if p.name == "build_ui_tokens.py":
            continue
        low = txt.lower()
        if "outlineintensity" in low:
            errors.append(f"Banned OutlineIntensity in {p}")
        if "breeze union" in low or "breeze (union)" in low:
            errors.append(f"Banned Breeze Union in {p}")
        if "0a84ff" in low or "10,132,255" in low:
            errors.append(f"Legacy #0A84FF accent in {p}")
        if "kushagragoldengate" in low or "kushagragg27" in low:
            errors.append(f"Legacy GoldenGate/GG27 identifier in {p}")

    # 7. Verify 19-field Qt6 fonts in generated kdeglobals and konsole profiles
    qfont_re = re.compile(r"^(?:font|desktopFont|menuFont|toolBarFont|smallestReadableFont|fixed|activeFont|Font)=(.+)$", re.MULTILINE)
    for fpath in (
        REPO_ROOT / "files/system/etc/xdg/kdeglobals",
        konsole_dir / "KushagraLight.profile",
        konsole_dir / "KushagraDeep.profile",
    ):
        for match in qfont_re.finditer(fpath.read_text(encoding="utf-8")):
            fields = match.group(1).split(",")
            if len(fields) != 19:
                errors.append(
                    f"Non-19-field QFont in {fpath}: {match.group(0)} ({len(fields)} fields)"
                )

    # 8. Verify QML singleton & JS helper compile cleanly in Qt6 QQmlComponent
    qml_file = REPO_ROOT / "files/system/usr/share/kushagra-os/ui/KushagraTokens.qml"
    js_file = REPO_ROOT / "files/system/usr/share/kushagra-os/ui/tokens.js"
    qml_probe = """
import os, sys
if not os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY"):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine, QQmlComponent, QJSEngine

app = QGuiApplication(["qmlcheck"])
engine = QQmlApplicationEngine()
for p in ("/usr/lib64/qt6/qml", "/usr/lib/qt6/qml"):
    if os.path.isdir(p):
        engine.addImportPath(p)
comp = QQmlComponent(engine, QUrl.fromLocalFile(sys.argv[1]))
if comp.isError():
    print("; ".join(e.toString() for e in comp.errors()))
    os._exit(1)
js_src = open(sys.argv[2], "r", encoding="utf-8").read().replace(".pragma library", "")
js_eng = QJSEngine()
res = js_eng.evaluate(js_src + "\\n;[computeChromeAlpha('light', 0), computeChromeAlpha('deep', 0)];")
if res.isError():
    print(res.toString())
    os._exit(1)
del comp, engine, js_eng
os._exit(0)
"""
    qml_proc = subprocess.run(
        [sys.executable, "-c", qml_probe, str(qml_file), str(js_file)],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if qml_proc.returncode != 0 and "No module named 'PyQt6'" not in qml_proc.stderr:
        errors.append(
            f"QML/JS token check failed: {qml_proc.stdout.strip() or qml_proc.stderr.strip()}"
        )

    # 9. Verify KushagraSpatial wallpapers & legacy KushagraGoldenGate removal
    wp_dir = REPO_ROOT / "files/system/usr/share/wallpapers"
    if (wp_dir / "KushagraGoldenGate").exists():
        errors.append("Legacy KushagraGoldenGate wallpaper directory must be removed")
    spatial_dir = wp_dir / "KushagraSpatial"
    for wp_req in (
        spatial_dir / "metadata.json",
        spatial_dir / "contents/images/kushagra-spatial-light.png",
        spatial_dir / "contents/images/kushagra-spatial-deep.png",
    ):
        if not wp_req.is_file():
            errors.append(f"Missing KushagraSpatial wallpaper artifact: {wp_req}")

    return errors


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Kushagra OS v1.2.0 Design Token Compiler"
    )
    parser.add_argument(
        "--tokens",
        help="Path to tokens.json (defaults to repo tokens.json or /usr/share/kushagra-os/tokens.json)",
    )
    parser.add_argument(
        "--compile-repo",
        action="store_true",
        help="Compile all generated system and skel files inside the repository",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Run contrast/APCA, syntax, and repository invariant checks",
    )
    parser.add_argument(
        "--apply",
        choices=("light", "deep"),
        help="Apply runtime Light or Deep tokens into user XDG config/data directories",
    )
    parser.add_argument(
        "--glass-level",
        type=int,
        default=50,
        help="Liquid Glass opacity slider 0..100 (clamped to 72%% Light / 66%% Deep floor)",
    )
    parser.add_argument(
        "--high-contrast",
        action="store_true",
        help="Use High Contrast overlay when applying user tokens",
    )
    parser.add_argument(
        "--config-dir",
        type=Path,
        help="Override XDG_CONFIG_HOME target for --apply",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Override XDG_DATA_HOME target for --apply",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit JSON status output for --apply",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not (args.compile_repo or args.check or args.apply):
        print(
            "Specify --compile-repo, --check, or --apply <light|deep>.",
            file=sys.stderr,
        )
        return 2

    tokens_path = resolve_tokens_path(args.tokens)
    tokens = load_tokens(tokens_path)

    if args.compile_repo:
        written = compile_repo(tokens)
        print(f"Compiled {len(written)} artifact(s) from {tokens_path}")

    if args.apply:
        apply_user_tokens(
            tokens,
            mode=args.apply,
            glass_level=args.glass_level,
            high_contrast=args.high_contrast,
            config_dir=args.config_dir,
            data_dir=args.data_dir,
            json_output=args.json,
        )

    if args.check:
        errors = check_tokens_and_repo(tokens)
        if errors:
            for err in errors:
                print(f"CHECK FAIL: {err}", file=sys.stderr)
            return 1
        print("CHECK PASS: All contrast/APCA, GTK3/4 CSS, font, preset, and invariant checks succeeded.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
