// Kushagra OS - Windows 11 Familiar Layout (Desktop Mode)
// Plasma 6.8 Wayland Desktop Script
// Full-width docked bottom taskbar, centered launcher/search/tasks, system tray, and single-line clock

var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    allPanels[i].remove();
}

var presetDir = "";
if (typeof userDataPath === "function") {
    presetDir = userDataPath(".config/panel-colorizer/presets/");
}
var dockedPreset = presetDir ? (presetDir + "Kushagra-DockedBar") : "";

var panel = new Panel();
panel.location = "bottom";
panel.height = 50;
panel.lengthMode = "fill";
panel.alignment = "center";
panel.floating = false;
panel.hiding = "none";

var colorizer = panel.addWidget("luisbocanegra.panel.colorizer");
colorizer.currentConfigGroup = ["General"];
colorizer.writeConfig("isEnabled", true);
colorizer.writeConfig("hideWidget", true);
colorizer.writeConfig("lastPreset", "");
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
var launchers = [
    "applications:org.mozilla.firefox.desktop",
    "applications:org.kde.dolphin.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:systemsettings.desktop",
    "applications:io.github.kolunmi.Bazaar.desktop",
    "applications:k-ai-drawer.desktop",
    "applications:kushagra-control-center.desktop"
];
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
clock.writeConfig("fontWeight", 600);
