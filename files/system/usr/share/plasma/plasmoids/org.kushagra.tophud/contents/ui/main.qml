import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager
import org.kde.plasma.plasma5support as P5Support
import "ThemeTokens.js" as Tokens

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: true
    Layout.fillHeight: true
    Layout.minimumWidth: Math.ceil(leftGroup.implicitWidth + clockBtn.implicitWidth + rightGroup.implicitWidth + 32)
    Layout.preferredWidth: Layout.minimumWidth

    property string activeAppLabel: ""
    property bool aiModelActive: false
    property bool fcitxActive: false
    property int cmdSeq: 0
    property real rootGlobalX: 0
    property int calYear: new Date().getFullYear()
    property int calMonth: new Date().getMonth()

    SystemPalette {
        id: sysPal
        colorGroup: SystemPalette.Active
    }

    readonly property bool lightSurface: (sysPal.window.hslLightness >= 0.5)
    readonly property var pal: Tokens.palette(lightSurface)
    readonly property color fgColor: pal.ink

    onLightSurfaceChanged: {
        activeAppText.color = Qt.binding(function() { return root.fgColor; });
        Qt.callLater(function() {
            activeAppText.color = Qt.binding(function() { return root.fgColor; });
        });
    }

    readonly property rect scrGeo: (Plasmoid.containment && Plasmoid.containment.screenGeometry && Plasmoid.containment.screenGeometry.width > 0)
        ? Plasmoid.containment.screenGeometry
        : Qt.rect(0, 0, Screen.width, Screen.height)

    readonly property real idealClockX: (root.scrGeo.x + root.scrGeo.width * 0.5) - root.rootGlobalX - (clockBtn.width * 0.5)
    readonly property real minClockX: leftGroup.x + leftGroup.width + 10
    readonly property real maxClockX: Math.max(minClockX, rightGroup.x - clockBtn.width - 10)

    function updateRootGlobalX() {
        const pt = root.mapToGlobal(Qt.point(0, 0));
        if (!isNaN(pt.x)) {
            root.rootGlobalX = pt.x;
        }
    }

    onXChanged: Qt.callLater(root.updateRootGlobalX)
    onWidthChanged: Qt.callLater(root.updateRootGlobalX)
    Component.onCompleted: {
        Qt.callLater(root.updateRootGlobalX);
        root.refreshActiveApp();
    }

    function activeTaskIndex() {
        const idx = tasksModel.activeTask;
        if (idx && idx.valid && tasksModel.data(idx, TaskManager.AbstractTasksModel.IsActive)) {
            return idx;
        }
        return null;
    }

    function refreshActiveApp() {
        const idx = root.activeTaskIndex();
        if (idx) {
            const raw = tasksModel.data(idx, TaskManager.AbstractTasksModel.AppName) || tasksModel.data(idx, Qt.DisplayRole) || "";
            const trimmed = String(raw || "").trim();
            if (trimmed.length > 0) {
                root.activeAppLabel = trimmed;
                return;
            }
        }
        root.activeAppLabel = "";
    }

    function runDetached(cmd) {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
    }

    function probeTelemetry() {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource(
            "sh -c 'ai=$(systemctl --user is-active --quiet k-ai-engine.service 2>/dev/null && echo active || echo idle); im=$(/usr/bin/fcitx5-remote 2>/dev/null || echo 1); printf \"%s|%s\" \"$ai\" \"$im\"' # probe=" + root.cmdSeq
        );
    }

    function toggleInputMethod() {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource(
            "sh -c '(/usr/bin/fcitx5-remote -t >/dev/null 2>&1 || /usr/bin/dbus-send --session --type=method_call --dest=org.fcitx.Fcitx5 /controller org.fcitx.Fcitx.Controller1.Toggle >/dev/null 2>&1 || true); /usr/bin/fcitx5-remote 2>/dev/null || echo 1' # imtog=" + root.cmdSeq
        );
    }

    function buildCalendarDays(year, month) {
        const first = new Date(year, month, 1);
        const startPad = first.getDay();
        const daysInMonth = new Date(year, month + 1, 0).getDate();
        const now = new Date();
        const isCurrentMonth = (now.getFullYear() === year && now.getMonth() === month);
        const cells = [];
        for (let i = 0; i < startPad; i++) {
            cells.push({ label: "", isToday: false, valid: false });
        }
        for (let d = 1; d <= daysInMonth; d++) {
            cells.push({
                label: String(d),
                isToday: isCurrentMonth && (now.getDate() === d),
                valid: true
            });
        }
        return cells;
    }

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            const out = String(data["stdout"] || "").trim();
            if (source.indexOf("# probe=") !== -1) {
                const parts = out.split("|");
                if (parts.length >= 2) {
                    root.aiModelActive = (parts[0].trim() === "active");
                    root.fcitxActive = (parts[1].trim() === "2");
                }
            } else if (source.indexOf("# imtog=") !== -1) {
                root.fcitxActive = (out === "2");
            }
            disconnectSource(source);
        }
    }

    P5Support.DataSource {
        id: timeSource
        engine: "time"
        connectedSources: ["Local"]
        interval: 60000
        intervalAlignment: P5Support.Types.AlignToMinute
    }

    Timer {
        interval: 20000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.probeTelemetry()
    }

    TaskManager.ActivityInfo {
        id: activityInfo
    }

    TaskManager.VirtualDesktopInfo {
        id: virtualDesktopInfo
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

    // Secondary context menu on right-click of System (क) button
    PlasmaCore.AppletPopup {
        id: sysMenu
        popupDirection: Qt.BottomEdge
        floating: true
        removeBorderStrategy: PlasmaCore.AppletPopup.AtScreenEdges | PlasmaCore.AppletPopup.AtPanelEdges
        hideOnWindowDeactivate: true
        visualParent: brandArea
        backgroundHints: PlasmaCore.AppletPopup.StandardBackground
        visible: false

        mainItem: Item {
            implicitWidth: 224
            implicitHeight: sysCol.implicitHeight + 12
            focus: true
            Keys.onEscapePressed: sysMenu.visible = false

            ColumnLayout {
                id: sysCol
                anchors.fill: parent
                anchors.margins: 6
                spacing: 2

                Repeater {
                    model: [
                        { sep: false, label: "Open Launchpad",      cmd: "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.activateLauncherMenu" },
                        { sep: true,  label: "",                    cmd: "" },
                        { sep: false, label: "About This System",   cmd: "/usr/bin/kinfocenter" },
                        { sep: false, label: "Control Center...",   cmd: "/usr/bin/kushagra-control-center" },
                        { sep: false, label: "System Settings...",  cmd: "/usr/bin/systemsettings" },
                        { sep: true,  label: "",                    cmd: "" },
                        { sep: false, label: "Lock Screen",         cmd: "/usr/bin/loginctl lock-session" },
                        { sep: false, label: "Sleep",               cmd: "/usr/bin/systemctl suspend" },
                        { sep: false, label: "Restart...",          cmd: "/usr/bin/qdbus-qt6 org.kde.Shutdown /Shutdown logoutAndReboot" },
                        { sep: false, label: "Shut Down...",        cmd: "/usr/bin/qdbus-qt6 org.kde.Shutdown /Shutdown logoutAndShutdown" }
                    ]
                    delegate: Item {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: modelData.sep ? 7 : 26

                        Rectangle {
                            visible: modelData.sep
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            height: 1
                            color: root.pal.sep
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
                                sysMenu.visible = false;
                                if (modelData.cmd) root.runDetached(modelData.cmd);
                            }

                            Rectangle {
                                anchors.fill: parent
                                radius: 6
                                color: mi.containsMouse ? root.pal.accent : root.pal.transparent
                            }

                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left
                                anchors.leftMargin: 10
                                text: modelData.label
                                color: mi.containsMouse ? root.pal.onAccent : root.pal.ink
                                font.family: "Inter"
                                font.pixelSize: 13
                                font.weight: Font.Normal
                            }
                        }
                    }
                }
            }
        }
    }

    // Lightweight inline month calendar popup when clicking centered clock
    PlasmaCore.AppletPopup {
        id: calPopup
        popupDirection: Qt.BottomEdge
        floating: true
        removeBorderStrategy: PlasmaCore.AppletPopup.AtScreenEdges | PlasmaCore.AppletPopup.AtPanelEdges
        hideOnWindowDeactivate: true
        visualParent: clockBtn
        backgroundHints: PlasmaCore.AppletPopup.StandardBackground
        visible: false
        onVisibleChanged: {
            if (visible) {
                const now = new Date();
                root.calYear = now.getFullYear();
                root.calMonth = now.getMonth();
            }
        }

        mainItem: Item {
            implicitWidth: 248
            implicitHeight: calCol.implicitHeight + 20
            focus: true
            Keys.onEscapePressed: calPopup.visible = false

            ColumnLayout {
                id: calCol
                anchors.fill: parent
                anchors.margins: 10
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true

                    MouseArea {
                        id: prevMoBtn
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 26
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "Previous Month"
                        onClicked: {
                            if (root.calMonth === 0) {
                                root.calMonth = 11;
                                root.calYear -= 1;
                            } else {
                                root.calMonth -= 1;
                            }
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: prevMoBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                        }

                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 12
                            height: 12
                            source: "go-previous"
                            isMask: true
                            color: root.pal.ink
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: Qt.formatDate(new Date(root.calYear, root.calMonth, 1), "MMMM yyyy")
                        color: root.pal.ink
                        font.family: "Inter"
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        font.features: ({ "tnum": 1 })
                    }

                    MouseArea {
                        id: nextMoBtn
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 26
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "Next Month"
                        onClicked: {
                            if (root.calMonth === 11) {
                                root.calMonth = 0;
                                root.calYear += 1;
                            } else {
                                root.calMonth += 1;
                            }
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: nextMoBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                        }

                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 12
                            height: 12
                            source: "go-next"
                            isMask: true
                            color: root.pal.ink
                        }
                    }
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: 7
                    rowSpacing: 3
                    columnSpacing: 2

                    Repeater {
                        model: ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"]
                        delegate: Text {
                            required property string modelData
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: modelData
                            color: root.pal.inkMuted
                            font.family: "Inter"
                            font.pixelSize: 10
                            font.weight: Font.Medium
                        }
                    }

                    Repeater {
                        model: root.buildCalendarDays(root.calYear, root.calMonth)
                        delegate: Item {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredHeight: 24

                            Rectangle {
                                anchors.centerIn: parent
                                width: 24
                                height: 24
                                radius: 12
                                visible: modelData.isToday
                                color: root.pal.accent
                            }

                            Text {
                                anchors.centerIn: parent
                                text: modelData.label
                                color: modelData.isToday ? root.pal.onAccent : root.pal.ink
                                font.family: "Inter"
                                font.pixelSize: 11
                                font.weight: modelData.isToday ? Font.DemiBold : Font.Normal
                                font.features: ({ "tnum": 1 })
                            }
                        }
                    }
                }
            }
        }
    }

    // LEFT GROUP: क System Button + Spatial Workspace Pills + Active Focused App Name
    RowLayout {
        id: leftGroup
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.leftMargin: 4
        spacing: 6
        onWidthChanged: Qt.callLater(root.updateRootGlobalX)

        MouseArea {
            id: brandArea
            Layout.preferredWidth: 26
            Layout.preferredHeight: 24
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "Kushagra System Launcher"
            onClicked: function (mouse) {
                calPopup.visible = false;
                if (mouse.button === Qt.RightButton) {
                    sysMenu.visible = !sysMenu.visible;
                } else {
                    sysMenu.visible = false;
                    root.runDetached(
                        "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.activateLauncherMenu"
                    );
                }
            }

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "Kushagra Launchpad"
                subText: "Click to toggle Launchpad · Right-click for System Menu"
            }

            Rectangle {
                anchors.fill: parent
                radius: 6
                color: (brandArea.containsMouse || sysMenu.visible) ? root.pal.pillHover : root.pal.transparent
            }

            Kirigami.Icon {
                anchors.centerIn: parent
                width: 16
                height: 16
                source: Qt.resolvedUrl("emblem.svg")
                isMask: true
                color: root.fgColor
            }
        }

        // Spatial Workspaces (1 · 2 · 3 + quick add)
        RowLayout {
            id: spacesRow
            spacing: 3

            Repeater {
                model: Math.min(8, Math.max(1, virtualDesktopInfo.numberOfDesktops))
                delegate: MouseArea {
                    id: wsBtn
                    required property int index
                    readonly property bool isCurrent: index < virtualDesktopInfo.desktopIds.length
                        && virtualDesktopInfo.desktopIds[index] === virtualDesktopInfo.currentDesktop

                    Layout.preferredWidth: 22
                    Layout.preferredHeight: 22
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: "Switch to Workspace " + (index + 1)
                    onClicked: root.runDetached(
                        "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.KWin /KWin org.kde.KWin.setCurrentDesktop int32:" + (index + 1)
                    )

                    PlasmaCore.ToolTipArea {
                        anchors.fill: parent
                        z: -1
                        mainText: "Workspace " + (index + 1)
                        subText: "Switch virtual desktop"
                    }

                    Rectangle {
                        anchors.fill: parent
                        radius: 6
                        color: wsBtn.isCurrent
                            ? root.pal.pillActiveBg
                            : (wsBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg)
                        border.width: wsBtn.isCurrent ? 1 : 0
                        border.color: wsBtn.isCurrent ? root.pal.pillActiveBorder : root.pal.transparent
                    }

                    Text {
                        anchors.centerIn: parent
                        text: String(index + 1)
                        color: wsBtn.isCurrent ? root.pal.accent : root.fgColor
                        opacity: wsBtn.isCurrent ? 1.0 : 0.78
                        font.family: "Inter"
                        font.pixelSize: 11
                        font.weight: wsBtn.isCurrent ? Font.DemiBold : Font.Medium
                        font.features: ({ "tnum": 1 })
                    }
                }
            }

            MouseArea {
                id: addSpaceBtn
                visible: virtualDesktopInfo.numberOfDesktops < 8
                Layout.preferredWidth: 22
                Layout.preferredHeight: 22
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                Accessible.role: Accessible.Button
                Accessible.name: "Add virtual desktop workspace"
                onClicked: root.runDetached(
                    "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.KWin /VirtualDesktopManager org.kde.KWin.VirtualDesktopManager.createDesktop uint32:" + virtualDesktopInfo.numberOfDesktops + " string:\"Workspace " + (virtualDesktopInfo.numberOfDesktops + 1) + "\""
                )

                PlasmaCore.ToolTipArea {
                    anchors.fill: parent
                    z: -1
                    mainText: "Add Workspace"
                    subText: "Create a new virtual desktop"
                }

                Rectangle {
                    anchors.fill: parent
                    radius: 6
                    color: addSpaceBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                }

                Text {
                    anchors.centerIn: parent
                    text: "+"
                    color: root.fgColor
                    opacity: 0.80
                    font.family: "Inter"
                    font.pixelSize: 12
                    font.weight: Font.Medium
                }
            }
        }

        // Subtle divider between workspaces and active window title
        Rectangle {
            visible: root.activeAppLabel.length > 0
            Layout.preferredWidth: 1
            Layout.preferredHeight: 14
            Layout.leftMargin: 2
            Layout.rightMargin: 2
            color: root.pal.sep
        }

        // Focused Active App Title (SemiBold 600, elided text only)
        Text {
            id: activeAppText
            visible: root.activeAppLabel.length > 0
            Layout.maximumWidth: 172
            text: root.activeAppLabel
            color: root.fgColor
            font.family: "Inter"
            font.pixelSize: 13
            font.weight: Font.DemiBold
            elide: Text.ElideRight
            onVisibleChanged: {
                if (visible) {
                    color = Qt.binding(function() { return root.fgColor; });
                }
            }
            onTextChanged: {
                if (visible) {
                    color = Qt.binding(function() { return root.fgColor; });
                }
            }

            Binding {
                target: activeAppText
                property: "color"
                value: root.fgColor
                when: activeAppText.visible
                restoreMode: Binding.RestoreNone
            }
        }
    }

    // CENTER: Screen-centered tabular-nums Date & Time (Regular 400)
    MouseArea {
        id: clockBtn
        x: Math.round(Math.max(root.minClockX, Math.min(root.maxClockX, root.idealClockX)))
        anchors.verticalCenter: parent.verticalCenter
        width: Math.ceil(clockLabel.implicitWidth) + 14
        height: 24
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Accessible.role: Accessible.Button
        Accessible.name: "Date and Time: " + clockLabel.text
        onClicked: {
            sysMenu.visible = false;
            calPopup.visible = !calPopup.visible;
        }

        Rectangle {
            anchors.fill: parent
            radius: 6
            color: (clockBtn.containsMouse || calPopup.visible) ? root.pal.pillHover : root.pal.transparent
        }

        Text {
            id: clockLabel
            anchors.centerIn: parent
            text: {
                const dt = (timeSource.data && timeSource.data["Local"] && timeSource.data["Local"]["DateTime"])
                    ? timeSource.data["Local"]["DateTime"]
                    : new Date();
                return Qt.formatDateTime(dt, "ddd d MMM  h:mm AP");
            }
            color: root.fgColor
            font.family: "Inter"
            font.pointSize: 10
            font.weight: Font.Normal
            font.features: ({ "tnum": 1 })
        }
    }

    // RIGHT GROUP: AI साथी Telemetry Pill + Bilingual अ / A Switcher before System Tray & Control Pill
    RowLayout {
        id: rightGroup
        anchors.verticalCenter: parent.verticalCenter
        anchors.right: parent.right
        anchors.rightMargin: 6
        spacing: 6
        onWidthChanged: Qt.callLater(root.updateRootGlobalX)

        MouseArea {
            id: aiPill
            Layout.preferredHeight: 24
            Layout.minimumWidth: Math.ceil(aiInner.implicitWidth) + 16
            Layout.preferredWidth: Math.ceil(aiInner.implicitWidth) + 16
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "AI साथी (" + (root.aiModelActive ? "Active" : "0 MB idle") + ")"
            onClicked: root.runDetached("/usr/bin/k-ai-drawer")

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "AI साथी"
                subText: root.aiModelActive
                    ? "Local engine active · Click to open (Meta+Space)"
                    : "0 MB idle · Click to open (Meta+Space)"
            }

            Rectangle {
                anchors.fill: parent
                radius: 7
                color: aiPill.containsMouse ? root.pal.pillHover : root.pal.pillBg
                border.width: 1
                border.color: root.pal.pillBorder
            }

            RowLayout {
                id: aiInner
                anchors.centerIn: parent
                spacing: 5

                Kirigami.Icon {
                    Layout.preferredWidth: 14
                    Layout.preferredHeight: 14
                    source: Qt.resolvedUrl("kai-mark.svg")
                    isMask: false
                }

                Text {
                    text: "AI साथी"
                    color: root.fgColor
                    font.family: "Inter"
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                }

                Rectangle {
                    Layout.alignment: Qt.AlignVCenter
                    width: 6
                    height: 6
                    radius: 3
                    color: root.aiModelActive ? root.pal.emerald : root.pal.inkMuted
                }

                Text {
                    text: root.aiModelActive ? "Active" : "0 MB"
                    color: root.aiModelActive ? root.pal.emerald : root.pal.inkMuted
                    font.family: "Inter"
                    font.pixelSize: 10
                    font.weight: Font.Medium
                    font.features: ({ "tnum": 1 })
                }
            }
        }

        MouseArea {
            id: langPill
            Layout.preferredHeight: 24
            Layout.minimumWidth: Math.ceil(langText.implicitWidth) + 16
            Layout.preferredWidth: Math.ceil(langText.implicitWidth) + 16
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: root.fcitxActive ? "Input Language: Devanagari Hindi active" : "Input Language: English / Hindi toggle"
            onClicked: root.toggleInputMethod()

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "Input Method (Fcitx5)"
                subText: root.fcitxActive ? "Devanagari (हिन्दी) active · Click to switch" : "English active · Click to switch to हिन्दी"
            }

            Rectangle {
                anchors.fill: parent
                radius: 7
                color: root.fcitxActive
                    ? root.pal.pillActiveBg
                    : (langPill.containsMouse ? root.pal.pillHover : root.pal.pillBg)
                border.width: 1
                border.color: root.fcitxActive ? root.pal.pillActiveBorder : root.pal.pillBorder
            }

            Text {
                id: langText
                anchors.centerIn: parent
                text: root.fcitxActive ? "अ · HI" : "अ / A"
                color: root.fcitxActive ? root.pal.accent : root.fgColor
                font.family: "Inter"
                font.pixelSize: 11
                font.weight: Font.Medium
            }
        }
    }
}
