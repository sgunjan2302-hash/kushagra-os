// Kushagra OS - Windows Classic Layout (Alias for Windows 11 Familiar Mode)
// Plasma 6.8 Wayland Desktop Script

var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    allPanels[i].remove();
}

var panel = new Panel();
panel.location = "bottom";
panel.height = 50;
panel.lengthMode = "fill";
panel.alignment = "center";
panel.floating = false;
panel.hiding = "none";

panel.addWidget("org.kde.plasma.panelspacer");

var launcher = panel.addWidget("org.kde.plasma.kickerdash");
launcher.currentConfigGroup = ["General"];
launcher.writeConfig("icon", "kushagra-logo");

panel.addWidget("org.kushagra.searchpill");
panel.addWidget("org.kde.plasma.marginsseparator");

var tasks = panel.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [
    "applications:org.mozilla.firefox.desktop",
    "applications:org.kde.dolphin.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:systemsettings.desktop",
    "applications:io.github.kolunmi.Bazaar.desktop",
    "applications:k-ai-drawer.desktop",
    "applications:kushagra-control-center.desktop"
].join(","));

panel.addWidget("org.kde.plasma.panelspacer");
panel.addWidget("org.kde.plasma.pager");
panel.addWidget("org.kde.plasma.systemtray");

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
