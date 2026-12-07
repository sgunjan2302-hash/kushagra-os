import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: Math.ceil(hudRow.implicitWidth) + 4
    Layout.preferredWidth: Math.ceil(hudRow.implicitWidth) + 4
    Layout.maximumWidth: 520

    property string activeAppLabel: ""
    property string openMenuKey: ""
    property var activeMenuItems: []
    property int cmdSeq: 0

    readonly property color fgColor: Kirigami.Theme.textColor
    readonly property bool lightSurface: fgColor.r <= 0.5
    readonly property color hoverSurface: lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.12) : Qt.rgba(1, 1, 1, 0.14)
    readonly property color popupSurface: lightSurface ? Qt.rgba(0.96, 0.97, 0.99, 0.95) : Qt.rgba(0.10, 0.12, 0.16, 0.94)
    readonly property color popupBorder: lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.16) : Qt.rgba(1, 1, 1, 0.18)
    readonly property color sepSurface: lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.12) : Qt.rgba(1, 1, 1, 0.12)
    readonly property color itemTextColor: lightSurface ? "#0F172A" : "#F5F7FA"

    function mapMacName(raw) {
        const s = String(raw || "").trim();
        if (!s) return "";
        const low = s.toLowerCase();
        if (low === "dolphin" || low === "files") return "Finder";
        return s;
    }

    function refreshActiveApp() {
        const idx = tasksModel.activeTask;
        if (idx && idx.valid && tasksModel.data(idx, TaskManager.AbstractTasksModel.IsActive)) {
            const appName = tasksModel.data(idx, TaskManager.AbstractTasksModel.AppName) || tasksModel.data(idx, Qt.DisplayRole) || "";
            const mapped = root.mapMacName(appName);
            if (mapped.length > 0) {
                root.activeAppLabel = mapped;
                return;
            }
        }
        root.activeAppLabel = "";
    }

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source);
        }
    }

    function runDetached(cmd) {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
    }

    TaskManager.ActivityInfo {
        id: activityInfo
    }

    TaskManager.TasksModel {
        id: tasksModel
        sortMode: TaskManager.TasksModel.SortLastActivated
        groupMode: TaskManager.TasksModel.GroupDisabled
        activity: activityInfo.currentActivity
        filterByActivity: true
        filterMinimized: true
        onActiveTaskChanged: root.refreshActiveApp()
        onDataChanged: root.refreshActiveApp()
        onCountChanged: root.refreshActiveApp()
        Component.onCompleted: {
            if (tasksModel.hasOwnProperty("filterByCurrentVirtualDesktop")) {
                tasksModel.filterByCurrentVirtualDesktop = true;
            }
            root.refreshActiveApp();
        }
    }

    // Text-only System Menu popup anchored under top-left emblem (ShowIconsInMenuItems=false)
    QQC2.Popup {
        id: sysMenu
        x: 0
        y: root.height + 2
        width: 224
        padding: 6
        closePolicy: QQC2.Popup.CloseOnEscape | QQC2.Popup.CloseOnPressOutsideParent
        background: Rectangle {
            radius: 12
            color: root.popupSurface
            border.width: 1
            border.color: root.popupBorder
        }
        contentItem: ColumnLayout {
            spacing: 2
            Repeater {
                model: [
                    { sep: false, label: "About This Mac",       cmd: "/usr/bin/kinfocenter" },
                    { sep: true,  label: "",                     cmd: "" },
                    { sep: false, label: "System Settings...",   cmd: "/usr/bin/systemsettings" },
                    { sep: false, label: "Bazaar...",            cmd: "/usr/bin/flatpak run io.github.kolunmi.Bazaar" },
                    { sep: false, label: "Kushagra Control...",  cmd: "/usr/bin/kushagra-control-center" },
                    { sep: true,  label: "",                     cmd: "" },
                    { sep: false, label: "Mission Control",      cmd: "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut string:Overview" },
                    { sep: false, label: "Force Quit...",        cmd: "/usr/bin/plasma-systemmonitor" },
                    { sep: true,  label: "",                     cmd: "" },
                    { sep: false, label: "Sleep",                cmd: "/usr/bin/systemctl suspend" },
                    { sep: false, label: "Restart...",           cmd: "/usr/bin/qdbus-qt6 org.kde.Shutdown /Shutdown logoutAndReboot" },
                    { sep: false, label: "Shut Down...",         cmd: "/usr/bin/qdbus-qt6 org.kde.Shutdown /Shutdown logoutAndShutdown" },
                    { sep: true,  label: "",                     cmd: "" },
                    { sep: false, label: "Lock Screen",          cmd: "/usr/bin/loginctl lock-session" },
                    { sep: false, label: "Log Out...",           cmd: "/usr/bin/qdbus-qt6 org.kde.Shutdown /Shutdown logout" }
                ]
                delegate: Item {
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredHeight: modelData.sep ? 7 : 25

                    Rectangle {
                        visible: modelData.sep
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.leftMargin: 8
                        anchors.rightMargin: 8
                        height: 1
                        color: root.sepSurface
                    }

                    MouseArea {
                        id: mi
                        visible: !modelData.sep
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.MenuItem
                        Accessible.name: modelData.label
                        onClicked: {
                            sysMenu.close();
                            if (modelData.cmd) root.runDetached(modelData.cmd);
                        }
                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: mi.containsMouse ? "#0A84FF" : "transparent"
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: modelData.label
                            color: mi.containsMouse ? "#FFFFFF" : root.itemTextColor
                            font.family: "Inter"
                            font.pixelSize: 13
                            font.weight: Font.Normal
                        }
                    }
                }
            }
        }
    }

    // Interactive Text-Only Finder Dropdown Menu (macOS 27 Golden Gate style)
    QQC2.Popup {
        id: finderPopup
        x: 30
        y: root.height + 2
        width: 214
        padding: 6
        closePolicy: QQC2.Popup.CloseOnEscape | QQC2.Popup.CloseOnPressOutsideParent
        onClosed: root.openMenuKey = ""
        background: Rectangle {
            radius: 12
            color: root.popupSurface
            border.width: 1
            border.color: root.popupBorder
        }
        contentItem: ColumnLayout {
            spacing: 2
            Repeater {
                model: root.activeMenuItems
                delegate: Item {
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredHeight: modelData.sep ? 7 : 25

                    Rectangle {
                        visible: modelData.sep
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.leftMargin: 8
                        anchors.rightMargin: 8
                        height: 1
                        color: root.sepSurface
                    }

                    MouseArea {
                        id: fmi
                        visible: !modelData.sep
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.MenuItem
                        Accessible.name: modelData.label
                        onClicked: {
                            finderPopup.close();
                            if (modelData.cmd) root.runDetached(modelData.cmd);
                        }
                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: fmi.containsMouse ? "#0A84FF" : "transparent"
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: modelData.label
                            color: fmi.containsMouse ? "#FFFFFF" : root.itemTextColor
                            font.family: "Inter"
                            font.pixelSize: 13
                            font.weight: Font.Normal
                        }
                    }
                }
            }
        }
    }

    RowLayout {
        id: hudRow
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        spacing: 4

        MouseArea {
            id: brandArea
            Layout.preferredWidth: 26
            Layout.preferredHeight: 22
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "System Menu"
            onClicked: {
                finderPopup.close();
                if (sysMenu.visible) sysMenu.close(); else sysMenu.open();
            }

            Rectangle {
                anchors.fill: parent
                radius: 5
                color: (brandArea.containsMouse || sysMenu.visible)
                    ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.14) : Qt.rgba(1, 1, 1, 0.16))
                    : "transparent"
            }

            Kirigami.Icon {
                anchors.centerIn: parent
                width: 15
                height: 15
                source: Qt.resolvedUrl("emblem.svg")
                isMask: true
                color: root.fgColor
            }
        }

        // Bold Active App Name (Inter SemiBold 13px, maxWidth 170, clean elide)
        MouseArea {
            id: appArea
            Layout.preferredHeight: 22
            Layout.preferredWidth: Math.min(170, Math.ceil(appText.implicitWidth) + 10)
            Layout.maximumWidth: 170
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: root.activeAppLabel.length > 0 ? root.activeAppLabel : "Finder"
            onClicked: {
                if (root.activeAppLabel.length === 0) {
                    root.runDetached("/usr/bin/dolphin --new-window ~");
                } else {
                    root.runDetached("/usr/bin/dbus-send --session --type=method_call --dest=org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut string:Overview");
                }
            }

            Rectangle {
                anchors.fill: parent
                radius: 5
                color: appArea.containsMouse ? root.hoverSurface : "transparent"
            }

            Text {
                id: appText
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left
                anchors.leftMargin: 5
                anchors.right: parent.right
                anchors.rightMargin: 5
                text: root.activeAppLabel.length > 0 ? root.activeAppLabel : "Finder"
                color: root.fgColor
                font.family: "Inter"
                font.pixelSize: 13
                font.weight: Font.DemiBold
                elide: Text.ElideRight
            }
        }

        // Native Finder Menus shown on clean desktop; hidden whenever an active app takes Global Menu
        RowLayout {
            id: finderMenus
            visible: root.activeAppLabel.length === 0
            spacing: 2

            Repeater {
                model: [
                    {
                        label: "File",
                        items: [
                            { sep: false, label: "New Finder Window", cmd: "/usr/bin/dolphin --new-window ~" },
                            { sep: false, label: "New Terminal",      cmd: "/usr/bin/konsole --separate" },
                            { sep: true,  label: "",                  cmd: "" },
                            { sep: false, label: "Open Trash",        cmd: "/usr/bin/kioclient exec trash:/" }
                        ]
                    },
                    {
                        label: "Edit",
                        items: [
                            { sep: false, label: "Clipboard History", cmd: "/usr/bin/qdbus-qt6 org.kde.klipper /klipper showKlipperPopupMenu" },
                            { sep: false, label: "Emoji & Symbols",   cmd: "/usr/bin/plasma-emojier" }
                        ]
                    },
                    {
                        label: "View",
                        items: [
                            { sep: false, label: "Desktop Icons",     cmd: "/usr/bin/dolphin ~/Desktop" },
                            { sep: false, label: "Show Wallpapers...", cmd: "/usr/bin/kushagra-control-center" }
                        ]
                    },
                    {
                        label: "Go",
                        items: [
                            { sep: false, label: "Home",              cmd: "/usr/bin/dolphin ~" },
                            { sep: false, label: "Desktop",           cmd: "/usr/bin/dolphin ~/Desktop" },
                            { sep: false, label: "Documents",         cmd: "/usr/bin/dolphin ~/Documents" },
                            { sep: false, label: "Downloads",         cmd: "/usr/bin/dolphin ~/Downloads" },
                            { sep: true,  label: "",                  cmd: "" },
                            { sep: false, label: "Applications",      cmd: "/usr/bin/kioclient exec applications:/" }
                        ]
                    },
                    {
                        label: "Window",
                        items: [
                            { sep: false, label: "Mission Control",   cmd: "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut string:Overview" },
                            { sep: false, label: "Grid View",         cmd: "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut string:'Grid View'" },
                            { sep: false, label: "Peek at Desktop",   cmd: "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut string:'Show Desktop'" }
                        ]
                    },
                    {
                        label: "Help",
                        items: [
                            { sep: false, label: "System Information", cmd: "/usr/bin/kinfocenter" },
                            { sep: false, label: "Kushagra Health",    cmd: "/usr/bin/kushagra-control-center" }
                        ]
                    }
                ]
                delegate: MouseArea {
                    id: fbtn
                    required property var modelData
                    Layout.preferredHeight: 22
                    Layout.preferredWidth: Math.ceil(fTxt.implicitWidth) + 12
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.MenuItem
                    Accessible.name: modelData.label
                    onClicked: {
                        sysMenu.close();
                        if (finderPopup.visible && root.openMenuKey === modelData.label) {
                            finderPopup.close();
                        } else {
                            root.openMenuKey = modelData.label;
                            root.activeMenuItems = modelData.items;
                            const pos = fbtn.mapToItem(root, 0, 0);
                            finderPopup.x = Math.max(0, Math.round(pos.x));
                            finderPopup.open();
                        }
                    }

                    Rectangle {
                        anchors.fill: parent
                        radius: 5
                        color: (fbtn.containsMouse || (finderPopup.visible && root.openMenuKey === modelData.label)) ? root.hoverSurface : "transparent"
                    }

                    Text {
                        id: fTxt
                        anchors.centerIn: parent
                        text: modelData.label
                        color: root.fgColor
                        opacity: 0.94
                        font.family: "Inter"
                        font.pixelSize: 13
                        font.weight: Font.Normal
                    }
                }
            }
        }
    }
}
