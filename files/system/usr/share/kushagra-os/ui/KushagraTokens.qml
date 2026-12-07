// Generated from /usr/share/kushagra-os/tokens.json via build_ui_tokens.py — DO NOT EDIT MANUALLY
pragma Singleton
import QtQuick

QtObject {
    id: root

    readonly property string version: "1.2.0"
    readonly property string codename: "Architectural Glass"
    readonly property string defaultPolarity: "light"

    // 4px Spatial Grid Tokens
    readonly property int gridBase: 4
    readonly property int space1: 4
    readonly property int space2: 8
    readonly property int space3: 12
    readonly property int space4: 16
    readonly property int space5: 20
    readonly property int space6: 24
    readonly property int space8: 32
    readonly property int space10: 40
    readonly property int space12: 48

    // Corner Radii & G2 Squircle Tokens
    readonly property int radiusNone: 0
    readonly property int radiusXs: 4
    readonly property int radiusSm: 8
    readonly property int radiusMd: 12
    readonly property int radiusLg: 16
    readonly property int radiusXl: 20
    readonly property int radiusCard: 23
    readonly property int radiusPill: 999
    readonly property int radiusWindow: 13
    readonly property int radiusDock: 20
    readonly property int radiusMenu: 12
    readonly property real radiusTitlebutton: 4.5
    readonly property real squircleRatio: 0.225
    readonly property real squircleSmoothing: 0.6

    // Elevation & Shadows
    readonly property int cardShadowSize: 28
    readonly property int cardShadowYOffset: 10
    readonly property int dockShadowSize: 24
    readonly property int dockShadowYOffset: 6
    readonly property int topHudShadowSize: 16
    readonly property int topHudShadowYOffset: 4

    // Typography Tokens
    readonly property real lineHeightBody: 1.5
    readonly property real lineHeightDevanagari: 1.55
    readonly property string lightFontString: "Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0"
    readonly property string deepFontString: "Inter,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0"
    readonly property string lightFixedFontString: "Cascadia Code,10.5,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0"
    readonly property string deepFixedFontString: "Cascadia Code,10.5,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0"
    readonly property string wmActiveFontString: "Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1,,0,0"
    readonly property int lightUiWeight: 400
    readonly property int deepUiWeight: 500

    // Liquid Glass Defaults & Clarity Floors
    readonly property int glassDefaultLevel: 50
    readonly property int blurStrengthDefault: 12
    readonly property real konsoleOpacity: 0.9

    // Light Mode Tokens (Daytime Default)
    readonly property color lightAccent: "#3B82F6"
    readonly property color lightAccentHover: "#2563EB"
    readonly property color lightAccentPressed: "#1D4ED8"
    readonly property color lightAccentSoft: "#60A5FA"
    readonly property color lightBronze: "#D97706"
    readonly property color lightBronzeText: "#B45309"
    readonly property color lightPositive: "#15803D"
    readonly property color lightPositiveBright: "#28C840"
    readonly property color lightWarning: "#B45309"
    readonly property color lightWarningBright: "#FF9F0A"
    readonly property color lightNegative: "#B91C1C"
    readonly property color lightNegativeBright: "#FF5F57"
    readonly property color lightLink: "#1D4ED8"
    readonly property color lightVisited: "#6D28D9"

    readonly property color lightMicaWindowBg: "#F7F9FC"
    readonly property real lightMicaWindowOpacity: 0.95
    readonly property color lightMicaText: "#0F172A"
    readonly property color lightSecondaryText: "#475569"
    readonly property color lightViewBg: "#FFFFFF"
    readonly property color lightHeaderBg: "#F1F4FA"
    readonly property color lightButtonBg: "#F8FAFD"

    readonly property color lightChromeGlassBg: "#F6F8FC"
    readonly property real lightChromeGlassOpacity: 0.84
    readonly property color lightChromeText: "#0B1120"
    readonly property color lightChromeFloorBg: "#F8FAFE"
    readonly property real lightChromeFloorOpacity: 0.72
    readonly property color lightChromeFloorText: "#0B1120"
    readonly property color lightSpecularBevelColor: "#FFFFFF"
    readonly property real lightSpecularBevelOpacity: 0.88
    readonly property color lightOuterHairlineColor: "#0B1120"
    readonly property real lightOuterHairlineOpacity: 0.12
    readonly property color lightShadowColor: "#0B1120"
    readonly property real lightShadowOpacity: 0.14

    // Deep Mode Tokens (Evening Parity)
    readonly property color deepAccent: "#5B9CF6"
    readonly property color deepAccentHover: "#7BB2FA"
    readonly property color deepAccentPressed: "#3B82F6"
    readonly property color deepAccentSoft: "#93C5FD"
    readonly property color deepBronze: "#E89B4C"
    readonly property color deepBronzeText: "#E89B4C"
    readonly property color deepPositive: "#4ADE80"
    readonly property color deepPositiveBright: "#28C840"
    readonly property color deepWarning: "#FBBF24"
    readonly property color deepWarningBright: "#FEBC2E"
    readonly property color deepNegative: "#F87171"
    readonly property color deepNegativeBright: "#FF5F57"
    readonly property color deepLink: "#7BB2FA"
    readonly property color deepVisited: "#C4B5FD"

    readonly property color deepMicaWindowBg: "#0E1117"
    readonly property real deepMicaWindowOpacity: 0.94
    readonly property color deepMicaText: "#F2F5FA"
    readonly property color deepSecondaryText: "#9AA5B8"
    readonly property color deepViewBg: "#0B0E14"
    readonly property color deepHeaderBg: "#12161F"
    readonly property color deepButtonBg: "#191F2B"

    readonly property color deepChromeGlassBg: "#0D111A"
    readonly property real deepChromeGlassOpacity: 0.8
    readonly property color deepChromeText: "#F6F9FD"
    readonly property color deepChromeFloorBg: "#0C1019"
    readonly property real deepChromeFloorOpacity: 0.66
    readonly property color deepChromeFloorText: "#F8FAFF"
    readonly property color deepFresnelRimColor: "#FFFFFF"
    readonly property real deepFresnelRimOpacity: 0.2
    readonly property color deepOuterHairlineColor: "#FFFFFF"
    readonly property real deepOuterHairlineOpacity: 0.14
    readonly property color deepShadowColor: "#04070D"
    readonly property real deepShadowOpacity: 0.48

    // High Contrast Overlays
    readonly property color lightHcAccent: "#1D4ED8"
    readonly property color lightHcMicaBg: "#F4F6FA"
    readonly property color lightHcText: "#090D16"
    readonly property color deepHcAccent: "#7BB2FA"
    readonly property color deepHcMicaBg: "#0D1017"
    readonly property color deepHcText: "#FFFFFF"

    // Helper Functions
    function clampGlassOpacity(isDeep, requestedAlpha) {
        var floorAlpha = isDeep ? deepChromeFloorOpacity : lightChromeFloorOpacity;
        return Math.max(floorAlpha, Math.min(0.98, requestedAlpha));
    }

    function chromeOpacityForLevel(isDeep, glassLevel) {
        var lvl = Math.max(0, Math.min(100, glassLevel));
        var floorAlpha = isDeep ? deepChromeFloorOpacity : lightChromeFloorOpacity;
        var defAlpha = isDeep ? deepChromeGlassOpacity : lightChromeGlassOpacity;
        var maxAlpha = 0.94;
        var alpha = lvl <= 50
            ? floorAlpha + (lvl / 50.0) * (defAlpha - floorAlpha)
            : defAlpha + ((lvl - 50) / 50.0) * (maxAlpha - defAlpha);
        return clampGlassOpacity(isDeep, alpha);
    }

    function surfaceMica(isDeep) {
        var base = isDeep ? deepMicaWindowBg : lightMicaWindowBg;
        var op = isDeep ? deepMicaWindowOpacity : lightMicaWindowOpacity;
        return Qt.rgba(base.r, base.g, base.b, op);
    }

    function surfaceChrome(isDeep, glassLevel) {
        var lvl = (glassLevel === undefined) ? glassDefaultLevel : glassLevel;
        var base = isDeep ? (lvl <= 15 ? deepChromeFloorBg : deepChromeGlassBg)
                          : (lvl <= 15 ? lightChromeFloorBg : lightChromeGlassBg);
        return Qt.rgba(base.r, base.g, base.b, chromeOpacityForLevel(isDeep, lvl));
    }

    function chromeForeground(isDeep, glassLevel) {
        var lvl = (glassLevel === undefined) ? glassDefaultLevel : glassLevel;
        if (isDeep) {
            return lvl <= 15 ? deepChromeFloorText : deepChromeText;
        }
        return lvl <= 15 ? lightChromeFloorText : lightChromeText;
    }

    function topRimColor(isDeep) {
        var base = isDeep ? deepFresnelRimColor : lightSpecularBevelColor;
        var op = isDeep ? deepFresnelRimOpacity : lightSpecularBevelOpacity;
        return Qt.rgba(base.r, base.g, base.b, op);
    }

    function hairlineColor(isDeep) {
        var base = isDeep ? deepOuterHairlineColor : lightOuterHairlineColor;
        var op = isDeep ? deepOuterHairlineOpacity : lightOuterHairlineOpacity;
        return Qt.rgba(base.r, base.g, base.b, op);
    }

    function accentColor(isDeep) {
        return isDeep ? deepAccent : lightAccent;
    }

    function bronzeColor(isDeep) {
        return isDeep ? deepBronze : lightBronze;
    }
}
