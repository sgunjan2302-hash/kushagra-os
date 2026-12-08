// Kushagra OS v1.2.0 - Windows Classic Layout (Synced with Windows 11 Familiar Mode)
// Plasma 6.8 Wayland Desktop Script
// Full-width docked bottom taskbar (Kushagra-DockedBar), centered Spatial Launchpad + tasks, system tray, controlpill, and single-line clock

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
var dockedPreset = presetDir ? (presetDir + "Kushagra-DockedBar") : "";

var panel = new Panel();
panel.location = "bottom";
panel.height = 54;
panel.lengthMode = "fill";
panel.alignment = "center";
panel.floating = false;
panel.hiding = "none";

var colorizer = panel.addWidget("luisbocanegra.panel.colorizer");
colorizer.currentConfigGroup = ["General"];
colorizer.writeConfig("isEnabled", true);
colorizer.writeConfig("hideWidget", true);
colorizer.writeConfig("enableDBusService", true);
colorizer.writeConfig("lastPreset", "");
colorizer.writeConfig("configurationOverrides", JSON.stringify({ overrides: {}, associations: [] }));
colorizer.writeConfig(
    "presetAutoloading",
    JSON.stringify({
        enabled: Boolean(dockedPreset),
        filterByScreen: true,
        filterByActive: false,
        trackLastActive: false,
        fullscreenWindow: dockedPreset,
        maximized: dockedPreset,
        touchingWindow: dockedPreset,
        activeWindow: dockedPreset,
        visibleWindows: dockedPreset,
        floating: dockedPreset,
        normal: dockedPreset
    })
);

panel.addWidget("org.kde.plasma.panelspacer");

var launchpad = panel.addWidget("org.kushagra.launchpad");
launchpad.globalShortcut = "Alt+Space";
panel.addWidget("org.kde.plasma.marginsseparator");

var tasks = panel.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
var launchers = resolveLaunchers([
    ["org.mozilla.firefox.desktop", "firefox.desktop"],
    ["org.kde.dolphin.desktop"],
    ["org.kde.konsole.desktop"],
    ["systemsettings.desktop", "kdesystemsettings.desktop"],
    ["io.github.kolunmi.Bazaar.desktop", "org.kde.discover.desktop"],
    ["k-ai-drawer.desktop"],
    ["kushagra-control-center.desktop"]
]);
tasks.writeConfig("launchers", launchers.join(","));
tasks.writeConfig("indicateActiveTasks", true);

panel.addWidget("org.kde.plasma.panelspacer");

var pager = panel.addWidget("org.kde.plasma.pager");
pager.currentConfigGroup = ["General"];
pager.writeConfig("displayedText", "Number");

var tray = panel.addWidget("org.kde.plasma.systemtray");
tray.currentConfigGroup = ["General"];
tray.writeConfig("showAllItems", false);
tray.writeConfig("shownItems", "org.kde.plasma.networkmanagement,org.kde.plasma.volume,org.kde.plasma.battery");
tray.writeConfig("hiddenItems", "org.kde.plasma.keyboardlayout,org.kde.plasma.manage-inputmethod,org.kde.plasma.notifications,org.kde.plasma.bluetooth,org.kde.plasma.brightness,org.kde.plasma.clipboard,org.kde.kscreen,org.kde.plasma.mediacontroller,org.kde.plasma.devicenotifier,org.kde.kdeconnect,org.kde.plasma.printmanager,Fcitx,Xwayland Video Bridge");

panel.addWidget("org.kushagra.controlpill");

var clock = panel.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("showDate", true);
clock.writeConfig("dateDisplayFormat", 1);
clock.writeConfig("dateFormat", "custom");
clock.writeConfig("customDateFormat", "ddd, MMM d ·");
clock.writeConfig("showSeconds", 0);
clock.writeConfig("autoFontAndSize", false);
clock.writeConfig("fontFamily", "Inter");
clock.writeConfig("fontSize", 10);
clock.writeConfig("fontStyleName", "Regular");
clock.writeConfig("fontWeight", 400);

var desktopList = desktopsForActivity(currentActivity());
for (var dIdx = 0; dIdx < desktopList.length; dIdx++) {
    var d = desktopList[dIdx];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", "file:///usr/share/wallpapers/KushagraSpatial/contents/images/kushagra-spatial-light.png");
}
