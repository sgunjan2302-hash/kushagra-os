// Kushagra OS - Windows 11 Familiar Layout (Desktop Mode)
// Plasma 6.8 Wayland Desktop Script
// Full-width docked bottom taskbar, centered launcher/search/tasks, system tray, and single-line clock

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
        normal: dockedPreset
    })
);

panel.addWidget("org.kde.plasma.panelspacer");

var kickoff = panel.addWidget("org.kde.plasma.kickerdash");
kickoff.currentConfigGroup = ["General"];
kickoff.writeConfig("icon", "kushagra-logo");
kickoff.writeConfig("useExtraRunners", true);

panel.addWidget("org.kushagra.searchpill");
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
panel.addWidget("org.kushagra.statuspill");

var pager = panel.addWidget("org.kde.plasma.pager");
pager.currentConfigGroup = ["General"];
pager.writeConfig("displayedText", "Number");

var tray = panel.addWidget("org.kde.plasma.systemtray");
tray.currentConfigGroup = ["General"];
tray.writeConfig("showAllItems", false);
tray.writeConfig("hiddenItems", "org.kde.plasma.keyboardlayout,org.kde.plasma.manage-inputmethod,Fcitx,Xwayland Video Bridge");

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
    d.writeConfig("Image", "file:///usr/share/wallpapers/KushagraGoldenGate/contents/images/3840x2160.png");
    d.currentConfigGroup = ["General"];
    d.writeConfig("textColor", "white");
}
