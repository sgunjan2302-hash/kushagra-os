// Kushagra OS v1.3.0 ("Architectural Glass") Shared Shell Theme Tokens
// Single shared source for Plasma shell plasmoids, OSDs & notification surfaces (Light & Deep polarity + APCA clarity floors)
.pragma library

var VERSION = "1.3.0";

var RADII = {
    xs: 4,
    sm: 8,
    md: 12,
    lg: 16,
    xl: 20,
    card: 22,
    pill: 999,
    osdOuter: 14,
    osdInner: 8,
    dialogOuter: 14,
    dialogInner: 8,
    dialogMargin: 6
};

var TYPOGRAPHY = {
    tabularFeatures: { tnum: 1 }
};

var GLASS = {
    lightFloorPct: 72,
    deepFloorPct: 66,
    maxPct: 94
};

var LIGHT = {
    surface: "#F6F8FC",
    ink: "#0B1120",
    inkSecondary: "#334155",
    inkMuted: "#475569",
    accent: "#3B82F6",
    accentHover: "#2563EB",
    accentSoft: "#60A5FA",
    saffron: "#D97706",
    saffronSoft: "#F59E0B",
    emerald: "#15803D",
    emeraldBright: "#28C840",
    danger: "#EF4444",
    dangerInk: "#FFFFFF",
    onAccent: "#FFFFFF",
    popupBg: "#F5F6F8FC",
    popupBorder: "#240B1120",
    cardBg: "#120B1120",
    cardHover: "#210B1120",
    cardBorder: "#1F0B1120",
    pillBg: "#120B1120",
    pillHover: "#220B1120",
    pillActiveBg: "#2E3B82F6",
    pillActiveBorder: "#663B82F6",
    pillBorder: "#240B1120",
    tooltipBg: "#F2F6F8FC",
    tooltipBorder: "#260B1120",
    backdrop: "#70DCE6F5",
    sep: "#200B1120",
    dotActive: "#3B82F6",
    dotRunning: "#B80B1120",
    fieldBg: "#120B1120",
    fieldBorder: "#240B1120",
    transparent: "#00000000"
};

var DEEP = {
    surface: "#0D111A",
    ink: "#F6F9FD",
    inkSecondary: "#CBD5E1",
    inkMuted: "#9AA5B8",
    accent: "#5B9CF6",
    accentHover: "#7BB2FA",
    accentSoft: "#93C5FD",
    saffron: "#E89B4C",
    saffronSoft: "#F5B971",
    emerald: "#4ADE80",
    emeraldBright: "#28C840",
    danger: "#FF5F57",
    dangerInk: "#3B0000",
    onAccent: "#FFFFFF",
    popupBg: "#F20D111A",
    popupBorder: "#2EFFFFFF",
    cardBg: "#14F6F9FD",
    cardHover: "#24F6F9FD",
    cardBorder: "#21FFFFFF",
    pillBg: "#16F6F9FD",
    pillHover: "#26F6F9FD",
    pillActiveBg: "#3D5B9CF6",
    pillActiveBorder: "#885B9CF6",
    pillBorder: "#26FFFFFF",
    tooltipBg: "#ED0D111A",
    tooltipBorder: "#33FFFFFF",
    backdrop: "#85050811",
    sep: "#24F6F9FD",
    dotActive: "#5B9CF6",
    dotRunning: "#D9F6F9FD",
    fieldBg: "#17FFFFFF",
    fieldBorder: "#29FFFFFF",
    transparent: "#00000000"
};

function palette(isLight) {
    return isLight ? LIGHT : DEEP;
}

function apcaOpacityPercent(isLight, glassLevel) {
    var floor = isLight ? GLASS.lightFloorPct : GLASS.deepFloorPct;
    var clamped = Math.max(0, Math.min(100, Number(glassLevel) || 0));
    return Math.round(floor + (clamped / 100.0) * (GLASS.maxPct - floor));
}

var MOTION = {
    snappyMicroSpring: 14.0,
    snappyMicroDamping: 0.55,
    snappyMicroMs: 165,
    tactileMorphSpring: 9.0,
    tactileMorphDamping: 0.65,
    tactileMorphMs: 226,
    spatialOverviewSpring: 9.5,
    spatialOverviewDamping: 0.78,
    spatialOverviewMs: 255,
    criticallyDampedSpring: 19.5,
    criticallyDampedDamping: 1.0,
    criticallyDampedMs: 178,
    pixelEpsilon: 0.25
};
