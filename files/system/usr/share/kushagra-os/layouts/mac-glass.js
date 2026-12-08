// Kushagra OS v1.2.0 - Architectural Glass Floating Layout (Default Desktop Mode)
// Plasma 6.8 Wayland Desktop Script
// 2-panel architecture using the 4 consolidated Kushagra plasmoids:
//   1. Top HUD Bar (32px, full-width, Kushagra-TopHUD: tophud + systemtray + controlpill)
//   2. Bottom Dock (68px, fit-content, floating=false, dodgewindows, Kushagra-FloatingDock: launchpad + dock)

var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    allPanels[i].remove();
}

function resolvePresetDir() {
    var dir = "";
    var injected = "__KUSHAGRA_PRESETS_DIR__";
    if (injected.indexOf("__KUSHAGRA_") !== 0 && injected.length > 0) {
        dir = injected;
    } else if (typeof userDataPath === "function") {
        dir = userDataPath("config", "panel-colorizer/presets/");
    }
    if (dir && dir.charAt(dir.length - 1) !== "/") {
        dir += "/";
    }
    return dir;
}

function resolveLaunchers(groups) {
    var out = [];
    var hasChecker = (typeof applicationExists === "function");
    for (var g = 0; g < groups.length; g++) {
        var candidates = groups[g];
        for (var c = 0; c < candidates.length; c++) {
            if (!hasChecker || applicationExists(candidates[c])) {
                out.push("applications:" + candidates[c]);
                break;
            }
        }
    }
    return out;
}

var presetDir = resolvePresetDir();
var topPreset = presetDir ? (presetDir + "Kushagra-TopHUD") : "";
var dockPreset = presetDir ? (presetDir + "Kushagra-FloatingDock") : "";

// 1. Top Spatial HUD Bar (32px, full-width, Kushagra-TopHUD)
var topPanel = new Panel();
topPanel.location = "top";
topPanel.height = 32;
topPanel.lengthMode = "fill";
topPanel.alignment = "center";
topPanel.floating = false;
topPanel.hiding = "none";

topPanel.addWidget("org.kushagra.tophud");

var tray = topPanel.addWidget("org.kde.plasma.systemtray");
tray.currentConfigGroup = ["General"];
tray.writeConfig("showAllItems", false);
tray.writeConfig("iconSpacing", 3);
tray.writeConfig("scaleIconsToFit", false);
tray.writeConfig(
    "extraItems",
    "org.kde.plasma.networkmanagement,org.kde.plasma.volume,org.kde.plasma.battery,org.kde.plasma.notifications,org.kde.plasma.bluetooth,org.kde.plasma.brightness,org.kde.plasma.clipboard"
);
tray.writeConfig(
    "shownItems",
    "org.kde.plasma.networkmanagement,org.kde.plasma.volume,org.kde.plasma.battery"
);
tray.writeConfig(
    "hiddenItems",
    "org.kde.plasma.keyboardlayout,org.kde.plasma.manage-inputmethod,org.kde.plasma.notifications,org.kde.plasma.bluetooth,org.kde.plasma.brightness,org.kde.plasma.clipboard,org.kde.kscreen,org.kde.plasma.mediacontroller,org.kde.plasma.devicenotifier,org.kde.kdeconnect,org.kde.plasma.printmanager,Fcitx,Xwayland Video Bridge"
);

topPanel.addWidget("org.kushagra.controlpill");

var topColorizer = topPanel.addWidget("luisbocanegra.panel.colorizer");
topColorizer.currentConfigGroup = ["General"];
topColorizer.writeConfig("isEnabled", true);
topColorizer.writeConfig("hideWidget", true);
topColorizer.writeConfig("enableDBusService", true);
topColorizer.writeConfig("blacklistSpacers", true);
topColorizer.writeConfig("lastPreset", "");
topColorizer.writeConfig("configurationOverrides", JSON.stringify({ overrides: {}, associations: [] }));
topColorizer.writeConfig(
    "presetAutoloading",
    JSON.stringify({
        enabled: Boolean(topPreset),
        filterByScreen: true,
        filterByActive: false,
        trackLastActive: false,
        normal: topPreset,
        floating: topPreset,
        activeWindow: topPreset,
        visibleWindows: topPreset,
        fullscreenWindow: topPreset,
        maximized: topPreset,
        touchingWindow: topPreset
    })
);

// 2. Bottom Floating Liquid Glass Dock (68px, fit-content, floating=false, dodgewindows, iconSize=46)
var dock = new Panel();
dock.location = "bottom";
dock.height = 68;
dock.lengthMode = "fit";
dock.alignment = "center";
dock.floating = false;
dock.hiding = "dodgewindows";

var launchpad = dock.addWidget("org.kushagra.launchpad");
launchpad.globalShortcut = "Alt+Space";

var tasks = dock.addWidget("org.kushagra.dock");
tasks.currentConfigGroup = ["General"];
var launchers = resolveLaunchers([
    ["org.kde.dolphin.desktop"],
    ["systemsettings.desktop", "kdesystemsettings.desktop"],
    ["io.github.kolunmi.Bazaar.desktop", "org.kde.discover.desktop"],
    ["org.kde.konsole.desktop"],
    ["org.mozilla.firefox.desktop", "firefox.desktop"],
    ["antigravity.desktop"]
]);
tasks.writeConfig("launchers", launchers.join(","));
tasks.writeConfig("iconSize", 46);

var dockColorizer = dock.addWidget("luisbocanegra.panel.colorizer");
dockColorizer.currentConfigGroup = ["General"];
dockColorizer.writeConfig("isEnabled", true);
dockColorizer.writeConfig("hideWidget", true);
dockColorizer.writeConfig("enableDBusService", true);
dockColorizer.writeConfig("blacklistSpacers", true);
dockColorizer.writeConfig("lastPreset", "");
dockColorizer.writeConfig("configurationOverrides", JSON.stringify({ overrides: {}, associations: [] }));
dockColorizer.writeConfig(
    "presetAutoloading",
    JSON.stringify({
        enabled: Boolean(dockPreset),
        filterByScreen: true,
        filterByActive: false,
        trackLastActive: false,
        fullscreenWindow: dockPreset,
        maximized: dockPreset,
        touchingWindow: dockPreset,
        activeWindow: dockPreset,
        visibleWindows: dockPreset,
        floating: dockPreset,
        normal: dockPreset
    })
);

// 3. Configure Desktop Containment & Architectural Glass Wallpaper
var desktopList = desktopsForActivity(currentActivity());
for (var dIdx = 0; dIdx < desktopList.length; dIdx++) {
    var d = desktopList[dIdx];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", "file:///usr/share/wallpapers/KushagraSpatial/contents/images/kushagra-spatial-light.png");
    d.currentConfigGroup = ["General"];
    d.writeConfig("arrangement", 1);
    d.writeConfig("alignment", 0);
    d.writeConfig("iconSize", 2);
    d.writeConfig("labelWidth", 1);
}
