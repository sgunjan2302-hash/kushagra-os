// Generated from /usr/share/kushagra-os/tokens.json via build_ui_tokens.py — DO NOT EDIT MANUALLY
.pragma library

var TOKENS = {
  "version": "1.2.0",
  "codename": "Architectural Glass",
  "grid": {
    "base": 4,
    "space1": 4,
    "space2": 8,
    "space3": 12,
    "space4": 16,
    "space5": 20,
    "space6": 24,
    "space8": 32,
    "space10": 40,
    "space12": 48
  },
  "radii": {
    "none": 0,
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 20,
    "card": 23,
    "pill": 999,
    "windowCorner": 13,
    "dockCorner": 20,
    "menuCorner": 12,
    "titlebutton": 4.5,
    "squircleRatio": 0.225,
    "squircleSmoothing": 0.6
  },
  "elevation": {
    "cardShadowSize": 28,
    "cardShadowYOffset": 10,
    "dockShadowSize": 24,
    "dockShadowYOffset": 6,
    "topHudShadowSize": 16,
    "topHudShadowYOffset": 4,
    "windowShadowSize": "ShadowVeryLarge",
    "windowShadowStrength": 185
  },
  "typography": {
    "lineHeightBody": 1.5,
    "lineHeightDevanagari": 1.55,
    "tabularFeatures": {
      "tnum": 1
    },
    "light": {
      "font": "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "desktopFont": "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "menuFont": "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "toolBarFont": "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "smallestReadableFont": "Inter,8,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "fixed": "Cascadia Code,10.5,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "wmActiveFont": "Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "konsoleFont": "Cascadia Code,10.5,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "gtkFont": "Inter 10",
      "uiWeight": 400,
      "minBodyPt": 10
    },
    "deep": {
      "font": "Inter,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "desktopFont": "Inter,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "menuFont": "Inter,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "toolBarFont": "Inter,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "smallestReadableFont": "Inter,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "fixed": "Cascadia Code,10.5,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "wmActiveFont": "Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "konsoleFont": "Cascadia Code,10.5,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0",
      "gtkFont": "Inter Medium 10",
      "uiWeight": 500,
      "minBodyPt": 10
    }
  },
  "glass": {
    "minLevel": 0,
    "defaultLevel": 50,
    "maxLevel": 100,
    "blurStrength": {
      "min": 10,
      "default": 12,
      "max": 14
    },
    "konsoleOpacity": 0.9,
    "konsoleBlur": true,
    "light": {
      "floorAlpha": 0.72,
      "defaultAlpha": 0.84,
      "maxAlpha": 0.94,
      "micaAlpha": 0.95
    },
    "deep": {
      "floorAlpha": 0.66,
      "defaultAlpha": 0.8,
      "maxAlpha": 0.94,
      "micaAlpha": 0.94
    }
  },
  "light": {
    "id": "KushagraLight",
    "palette": {
      "accent": "#3B82F6",
      "accentHover": "#2563EB",
      "accentPressed": "#1D4ED8",
      "accentSoft": "#60A5FA",
      "accentSelection": "#2563EB",
      "accentSelectionAlt": "#3B82F6",
      "accentSelectionText": "#FFFFFF",
      "bronze": "#D97706",
      "bronzeText": "#B45309",
      "bronzeSoft": "#F59E0B",
      "positive": "#15803D",
      "positiveBright": "#28C840",
      "warning": "#B45309",
      "warningBright": "#FF9F0A",
      "negative": "#B91C1C",
      "negativeBright": "#FF5F57",
      "link": "#1D4ED8",
      "visited": "#6D28D9",
      "windowBg": "#F7F9FC",
      "windowAlt": "#EEF2F8",
      "windowText": "#0F172A",
      "windowTextInactive": "#475569",
      "viewBg": "#FFFFFF",
      "viewAlt": "#F4F7FC",
      "headerBg": "#F1F4FA",
      "headerAlt": "#E8EDF6",
      "headerInactiveBg": "#F5F7FB",
      "headerInactiveAlt": "#EEF2F8",
      "headerInactiveText": "#475569",
      "headerInactiveMuted": "#64748B",
      "buttonBg": "#F8FAFD",
      "buttonAlt": "#EAEFF7",
      "tooltipBg": "#FFFFFF",
      "tooltipAlt": "#F4F7FC",
      "complementaryBg": "#0E1117",
      "complementaryAlt": "#161B24",
      "complementaryText": "#F2F5FA",
      "complementaryInactiveText": "#9AA5B8",
      "wmActiveBg": "#F1F4FA",
      "wmActiveBlend": "#0F172A",
      "wmActiveFg": "#0F172A",
      "wmInactiveBg": "#F5F7FB",
      "wmInactiveBlend": "#475569",
      "wmInactiveFg": "#475569",
      "disabledColor": "#94A3B8",
      "inactiveColor": "#CBD5E1"
    },
    "surfaces": {
      "micaWindowBg": "#F7F9FC",
      "micaWindowOpacity": 0.95,
      "micaText": "#0F172A",
      "chromeGlassBg": "#F6F8FC",
      "chromeGlassOpacity": 0.84,
      "chromeText": "#0B1120",
      "chromeFloorBg": "#F8FAFE",
      "chromeFloorOpacity": 0.72,
      "chromeFloorText": "#0B1120",
      "specularBevelColor": "#FFFFFF",
      "specularBevelOpacity": 0.88,
      "outerHairlineColor": "#0B1120",
      "outerHairlineOpacity": 0.12,
      "shadowColor": "#0B1120",
      "shadowOpacity": 0.14,
      "dockShadowOpacity": 0.16,
      "topHudShadowOpacity": 0.1,
      "foregroundShadowEnabled": false
    }
  },
  "deep": {
    "id": "KushagraDeep",
    "palette": {
      "accent": "#5B9CF6",
      "accentHover": "#7BB2FA",
      "accentPressed": "#3B82F6",
      "accentSoft": "#93C5FD",
      "accentSelection": "#5B9CF6",
      "accentSelectionAlt": "#3B82F6",
      "accentSelectionText": "#0B1120",
      "bronze": "#E89B4C",
      "bronzeText": "#E89B4C",
      "bronzeSoft": "#F5B971",
      "positive": "#4ADE80",
      "positiveBright": "#28C840",
      "warning": "#FBBF24",
      "warningBright": "#FEBC2E",
      "negative": "#F87171",
      "negativeBright": "#FF5F57",
      "link": "#7BB2FA",
      "visited": "#C4B5FD",
      "windowBg": "#0E1117",
      "windowAlt": "#161B24",
      "windowText": "#F2F5FA",
      "windowTextInactive": "#9AA5B8",
      "viewBg": "#0B0E14",
      "viewAlt": "#131822",
      "headerBg": "#12161F",
      "headerAlt": "#191F2B",
      "headerInactiveBg": "#0E1117",
      "headerInactiveAlt": "#141923",
      "headerInactiveText": "#B8C2D4",
      "headerInactiveMuted": "#7C879B",
      "buttonBg": "#191F2B",
      "buttonAlt": "#222A3A",
      "tooltipBg": "#141923",
      "tooltipAlt": "#1B2230",
      "complementaryBg": "#0B0E14",
      "complementaryAlt": "#131822",
      "complementaryText": "#F2F5FA",
      "complementaryInactiveText": "#9AA5B8",
      "wmActiveBg": "#12161F",
      "wmActiveBlend": "#F2F5FA",
      "wmActiveFg": "#F2F5FA",
      "wmInactiveBg": "#0E1117",
      "wmInactiveBlend": "#9AA5B8",
      "wmInactiveFg": "#9AA5B8",
      "disabledColor": "#475569",
      "inactiveColor": "#1E2430"
    },
    "surfaces": {
      "micaWindowBg": "#0E1117",
      "micaWindowOpacity": 0.94,
      "micaText": "#F2F5FA",
      "chromeGlassBg": "#0D111A",
      "chromeGlassOpacity": 0.8,
      "chromeText": "#F6F9FD",
      "chromeFloorBg": "#0C1019",
      "chromeFloorOpacity": 0.66,
      "chromeFloorText": "#F8FAFF",
      "specularBevelColor": "#FFFFFF",
      "specularBevelOpacity": 0.2,
      "outerHairlineColor": "#FFFFFF",
      "outerHairlineOpacity": 0.14,
      "shadowColor": "#04070D",
      "shadowOpacity": 0.48,
      "dockShadowOpacity": 0.52,
      "topHudShadowOpacity": 0.36,
      "foregroundShadowEnabled": true
    }
  },
  "lightHC": {
    "id": "KushagraLightHC",
    "palette": {
      "accent": "#1D4ED8",
      "accentHover": "#1E40AF",
      "accentPressed": "#1E3A8A",
      "accentSoft": "#2563EB",
      "accentSelection": "#1E40AF",
      "accentSelectionAlt": "#1D4ED8",
      "accentSelectionText": "#FFFFFF",
      "bronze": "#9A3412",
      "bronzeText": "#7C2D12",
      "bronzeSoft": "#B45309",
      "positive": "#14532D",
      "positiveBright": "#166534",
      "warning": "#78350F",
      "warningBright": "#92400E",
      "negative": "#991B1B",
      "negativeBright": "#B91C1C",
      "link": "#1E40AF",
      "visited": "#5B21B6",
      "windowBg": "#F4F6FA",
      "windowAlt": "#E2E8F0",
      "windowText": "#090D16",
      "windowTextInactive": "#334155",
      "viewBg": "#FFFFFF",
      "viewAlt": "#F1F5F9",
      "headerBg": "#E6EBF3",
      "headerAlt": "#D7E0EC",
      "headerInactiveBg": "#EEF2F8",
      "headerInactiveAlt": "#E2E8F0",
      "headerInactiveText": "#1E293B",
      "headerInactiveMuted": "#475569",
      "buttonBg": "#FFFFFF",
      "buttonAlt": "#E2E8F0",
      "tooltipBg": "#FFFFFF",
      "tooltipAlt": "#F1F5F9",
      "complementaryBg": "#090D16",
      "complementaryAlt": "#111622",
      "complementaryText": "#FFFFFF",
      "complementaryInactiveText": "#CBD5E1",
      "wmActiveBg": "#E6EBF3",
      "wmActiveBlend": "#1D4ED8",
      "wmActiveFg": "#090D16",
      "wmInactiveBg": "#EEF2F8",
      "wmInactiveBlend": "#64748B",
      "wmInactiveFg": "#334155",
      "disabledColor": "#64748B",
      "inactiveColor": "#94A3B8"
    },
    "surfaces": {
      "micaWindowBg": "#F4F6FA",
      "micaWindowOpacity": 1.0,
      "micaText": "#090D16",
      "chromeGlassBg": "#FFFFFF",
      "chromeGlassOpacity": 0.96,
      "chromeText": "#090D16",
      "chromeFloorBg": "#FFFFFF",
      "chromeFloorOpacity": 0.92,
      "chromeFloorText": "#090D16",
      "specularBevelColor": "#FFFFFF",
      "specularBevelOpacity": 1.0,
      "outerHairlineColor": "#090D16",
      "outerHairlineOpacity": 0.36,
      "shadowColor": "#090D16",
      "shadowOpacity": 0.2,
      "dockShadowOpacity": 0.22,
      "topHudShadowOpacity": 0.16,
      "foregroundShadowEnabled": false
    }
  },
  "deepHC": {
    "id": "KushagraDeepHC",
    "palette": {
      "accent": "#7BB2FA",
      "accentHover": "#93C5FD",
      "accentPressed": "#5B9CF6",
      "accentSoft": "#BFDBFE",
      "accentSelection": "#7BB2FA",
      "accentSelectionAlt": "#5B9CF6",
      "accentSelectionText": "#07090E",
      "bronze": "#F5B971",
      "bronzeText": "#F5B971",
      "bronzeSoft": "#FCD34D",
      "positive": "#4ADE80",
      "positiveBright": "#86EFAC",
      "warning": "#FCD34D",
      "warningBright": "#FDE68A",
      "negative": "#FCA5A5",
      "negativeBright": "#FECACA",
      "link": "#93C5FD",
      "visited": "#DDD6FE",
      "windowBg": "#0D1017",
      "windowAlt": "#141A26",
      "windowText": "#FFFFFF",
      "windowTextInactive": "#CBD5E1",
      "viewBg": "#07090E",
      "viewAlt": "#111620",
      "headerBg": "#111620",
      "headerAlt": "#181E2B",
      "headerInactiveBg": "#0D1017",
      "headerInactiveAlt": "#141A26",
      "headerInactiveText": "#E2E8F0",
      "headerInactiveMuted": "#94A3B8",
      "buttonBg": "#181E2B",
      "buttonAlt": "#222A3D",
      "tooltipBg": "#0A0D14",
      "tooltipAlt": "#141A26",
      "complementaryBg": "#07090E",
      "complementaryAlt": "#111620",
      "complementaryText": "#FFFFFF",
      "complementaryInactiveText": "#CBD5E1",
      "wmActiveBg": "#111620",
      "wmActiveBlend": "#7BB2FA",
      "wmActiveFg": "#FFFFFF",
      "wmInactiveBg": "#0D1017",
      "wmInactiveBlend": "#64748B",
      "wmInactiveFg": "#CBD5E1",
      "disabledColor": "#64748B",
      "inactiveColor": "#334155"
    },
    "surfaces": {
      "micaWindowBg": "#0D1017",
      "micaWindowOpacity": 1.0,
      "micaText": "#FFFFFF",
      "chromeGlassBg": "#0A0D14",
      "chromeGlassOpacity": 0.96,
      "chromeText": "#FFFFFF",
      "chromeFloorBg": "#0A0D14",
      "chromeFloorOpacity": 0.92,
      "chromeFloorText": "#FFFFFF",
      "specularBevelColor": "#FFFFFF",
      "specularBevelOpacity": 0.42,
      "outerHairlineColor": "#FFFFFF",
      "outerHairlineOpacity": 0.36,
      "shadowColor": "#000000",
      "shadowOpacity": 0.65,
      "dockShadowOpacity": 0.65,
      "topHudShadowOpacity": 0.48,
      "foregroundShadowEnabled": false
    }
  }
};

var GRID = TOKENS.grid;
var RADII = TOKENS.radii;
var ELEVATION = TOKENS.elevation;
var TYPOGRAPHY = TOKENS.typography;
var GLASS = TOKENS.glass;
var LIGHT = TOKENS.light;
var DEEP = TOKENS.deep;
var LIGHT_HC = TOKENS.lightHC;
var DEEP_HC = TOKENS.deepHC;

function clampGlassAlpha(mode, requestedAlpha) {
    var isDeep = (mode === 'deep' || mode === 'dark');
    var floorAlpha = isDeep ? GLASS.deep.floorAlpha : GLASS.light.floorAlpha;
    return Math.max(floorAlpha, Math.min(0.98, requestedAlpha));
}

function computeChromeAlpha(mode, glassLevel) {
    var isDeep = (mode === 'deep' || mode === 'dark');
    var lvl = Math.max(0, Math.min(100, Number(glassLevel === undefined ? GLASS.defaultLevel : glassLevel)));
    var cfg = isDeep ? GLASS.deep : GLASS.light;
    var raw = lvl <= 50
        ? cfg.floorAlpha + (lvl / 50.0) * (cfg.defaultAlpha - cfg.floorAlpha)
        : cfg.defaultAlpha + ((lvl - 50) / 50.0) * (cfg.maxAlpha - cfg.defaultAlpha);
    return clampGlassAlpha(mode, Math.round(raw * 1000) / 1000);
}

function getScheme(mode, highContrast) {
    var isDeep = (mode === 'deep' || mode === 'dark');
    if (highContrast) {
        return isDeep ? DEEP_HC : LIGHT_HC;
    }
    return isDeep ? DEEP : LIGHT;
}
