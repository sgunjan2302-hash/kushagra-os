import QtQuick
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

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: Math.max(60, Math.ceil(trackWrap.width) + 4)
    Layout.preferredWidth: Math.max(60, Math.ceil(trackWrap.width) + 4)
    Layout.maximumWidth: Math.max(60, Math.ceil(trackWrap.width) + 4)

    SystemPalette {
        id: sysPal
        colorGroup: SystemPalette.Active
    }

    readonly property bool lightSurface: (sysPal.window.hslLightness >= 0.5)
    readonly property var pal: Tokens.palette(lightSurface)
    readonly property color fgColor: pal.ink

    // Fitts's Law 46-48px hit targets with ~8px spacing -> 54-56px pitch and 0px bottom dead gap
    readonly property int baseIconSize: Math.max(46, Math.min(48, Plasmoid.configuration.iconSize || 46))
    readonly property int slotPitch: baseIconSize + 8
    readonly property int trackPad: 8
    readonly property int dividerSlotWidth: 13

    property int ctxRow: -1
    property string ctxTitle: ""
    property bool ctxHasLauncher: false
    property bool ctxIsWindow: false
    property bool ctxIsMinimized: false
    property string ctxLauncherUrl: ""
    property var groupWindows: []

    property string utilMenuKind: ""
    property int trashCount: 0
    property int cmdSeq: 0

    property bool pointerActive: false
    property string hoveredKind: "none"   // "task" | "downloads" | "trash" | "none"
    property int hoveredTileIdx: -1
    property string pressedKind: "none"
    property int pressedTileIdx: -1

    readonly property var hoveredTaskItem: (hoveredKind === "task" && hoveredTileIdx >= 0 && hoveredTileIdx < tileRepeater.count)
        ? tileRepeater.itemAt(hoveredTileIdx)
        : null

    readonly property real tasksWidth: (tasksModel.count || 0) * root.slotPitch
    readonly property real dividerStartX: root.trackPad + root.tasksWidth
    readonly property real downloadsStartX: root.dividerStartX + root.dividerSlotWidth
    readonly property real trashStartX: root.downloadsStartX + root.slotPitch
    readonly property real totalTrackWidth: root.trashStartX + root.slotPitch + root.trackPad

    function runDetached(cmd) {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
    }

    function probeTrashCount() {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource(
            "sh -c 'td=\"${XDG_DATA_HOME:-$HOME/.local/share}/Trash/files\"; if [ -d \"$td\" ]; then find \"$td\" -mindepth 1 -maxdepth 1 -printf x 2>/dev/null | wc -c; else echo 0; fi' # trashcount=" + root.cmdSeq
        );
    }

    function openDownloads() {
        downloadsClickBounce.restart();
        root.runDetached("sh -c 'd=$(/usr/bin/xdg-user-dir DOWNLOAD 2>/dev/null); [ -d \"$d\" ] || d=\"${HOME}/Downloads\"; exec /usr/bin/xdg-open \"$d\"'");
    }

    function openTrash() {
        trashClickBounce.restart();
        root.runDetached("/usr/bin/xdg-open trash:/");
    }

    function emptyTrash() {
        root.runDetached("sh -c '/usr/bin/ktrash6 --empty >/dev/null 2>&1 || true'");
        root.trashCount = 0;
        trashRefreshDelayTimer.restart();
    }

    function hitTestAt(mx) {
        const n = tasksModel.count || 0;
        if (mx >= root.trackPad && mx < root.dividerStartX && n > 0) {
            const idx = Math.floor((mx - root.trackPad) / root.slotPitch);
            if (idx >= 0 && idx < n) {
                return { kind: "task", index: idx };
            }
        }
        if (mx >= root.downloadsStartX && mx < root.trashStartX) {
            return { kind: "downloads", index: -1 };
        }
        if (mx >= root.trashStartX && mx < (root.trashStartX + root.slotPitch)) {
            return { kind: "trash", index: -1 };
        }
        return { kind: "none", index: -1 };
    }

    function clearPointerHover() {
        root.pointerActive = false;
        root.pressedKind = "none";
        root.pressedTileIdx = -1;
        root.hoveredKind = "none";
        root.hoveredTileIdx = -1;
    }

    function handleTileClick(i, mouseButton) {
        const item = tileRepeater.itemAt(i);
        if (!item) return;
        const idx = tasksModel.makeModelIndex(i);
        utilPopup.visible = false;
        if (mouseButton === Qt.RightButton) {
            groupPopup.visible = false;
            root.ctxRow = i;
            root.ctxTitle = item.appTitle;
            root.ctxHasLauncher = item.hasLauncher;
            root.ctxIsWindow = item.isRunning;
            root.ctxIsMinimized = item.isMin;
            root.ctxLauncherUrl = item.launcherUrl;
            ctxPopup.visualParent = item.slotItem;
            ctxPopup.visible = true;
            return;
        }

        if (item.childCnt > 1) {
            ctxPopup.visible = false;
            const list = [];
            for (let c = 0; c < item.childCnt; c++) {
                const cIdx = tasksModel.makeModelIndex(i, c);
                const t = String(tasksModel.data(cIdx, Qt.DisplayRole) || item.appTitle);
                list.push({ parentRow: i, childRow: c, title: t });
            }
            root.groupWindows = list;
            groupPopup.visualParent = item.slotItem;
            groupPopup.visible = true;
        } else if (item.isRunning) {
            if (item.isActive) {
                tasksModel.requestToggleMinimized(idx);
            } else {
                tasksModel.requestActivate(idx);
            }
        } else {
            item.triggerClickBounce();
            tasksModel.requestActivate(idx);
        }
    }

    function handleUtilityClick(kind, mouseButton) {
        ctxPopup.visible = false;
        groupPopup.visible = false;
        if (mouseButton === Qt.RightButton) {
            root.utilMenuKind = kind;
            utilPopup.visualParent = (kind === "downloads") ? downloadsSlot : trashSlot;
            utilPopup.visible = true;
            return;
        }
        utilPopup.visible = false;
        if (kind === "downloads") {
            root.openDownloads();
        } else if (kind === "trash") {
            root.openTrash();
        }
    }

    function normalizedLaunchers() {
        const raw = Plasmoid.configuration.launchers;
        if (Array.isArray(raw)) {
            return raw.filter(function(s) { return String(s || "").trim().length > 0; });
        }
        return String(raw || "").split(",").map(function(s) { return s.trim(); }).filter(Boolean);
    }

    function saveLaunchersFromModel() {
        const list = tasksModel.launcherList;
        if (Array.isArray(list)) {
            Plasmoid.configuration.launchers = list;
            Plasmoid.configuration.writeConfig();
        }
    }

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            if (source.indexOf("# trashcount=") !== -1) {
                const parsed = parseInt(String(data["stdout"] || "0").trim(), 10);
                if (!isNaN(parsed)) {
                    root.trashCount = Math.max(0, parsed);
                }
            }
            disconnectSource(source);
        }
    }

    Timer {
        id: trashPollTimer
        interval: 8000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.probeTrashCount()
    }

    Timer {
        id: trashRefreshDelayTimer
        interval: 600
        repeat: false
        onTriggered: root.probeTrashCount()
    }

    TaskManager.ActivityInfo {
        id: activityInfo
    }

    TaskManager.TasksModel {
        id: tasksModel
        sortMode: TaskManager.TasksModel.SortManual
        groupMode: TaskManager.TasksModel.GroupApplications
        separateLaunchers: false
        launchInPlace: true
        hideActivatedLaunchers: true
        activity: activityInfo.currentActivity
        filterByActivity: true
        filterByVirtualDesktop: false
        onLauncherListChanged: root.saveLaunchersFromModel()
        Component.onCompleted: {
            const init = root.normalizedLaunchers();
            if (init.length > 0) {
                tasksModel.launcherList = init;
            }
        }
    }

    // Right-click Dock Task Context Menu
    PlasmaCore.AppletPopup {
        id: ctxPopup
        popupDirection: Qt.TopEdge
        floating: true
        removeBorderStrategy: PlasmaCore.AppletPopup.AtScreenEdges | PlasmaCore.AppletPopup.AtPanelEdges
        hideOnWindowDeactivate: true
        backgroundHints: PlasmaCore.AppletPopup.StandardBackground
        visible: false

        mainItem: Item {
            implicitWidth: 204
            implicitHeight: ctxCol.implicitHeight + 14
            focus: true
            Keys.onEscapePressed: ctxPopup.visible = false

            ColumnLayout {
                id: ctxCol
                anchors.fill: parent
                anchors.margins: 7
                spacing: 3

                Text {
                    Layout.fillWidth: true
                    Layout.leftMargin: 8
                    Layout.rightMargin: 8
                    Layout.topMargin: 2
                    Layout.bottomMargin: 2
                    text: root.ctxTitle || "Application"
                    color: root.pal.inkMuted
                    font.family: "Inter"
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: root.pal.sep }

                Repeater {
                    model: {
                        const items = [];
                        items.push({ act: "new", label: root.ctxIsWindow ? "New Window" : "Open" });
                        if (root.ctxIsWindow) {
                            items.push({ act: "min", label: root.ctxIsMinimized ? "Restore" : "Minimize" });
                        }
                        items.push({
                            act: "pin",
                            label: root.ctxHasLauncher ? "Remove from Dock" : "Keep in Dock"
                        });
                        if (root.ctxIsWindow) {
                            items.push({ act: "close", label: "Quit" });
                        }
                        return items;
                    }
                    delegate: MouseArea {
                        id: cBtn
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 26
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.MenuItem
                        Accessible.name: modelData.label
                        onClicked: {
                            ctxPopup.visible = false;
                            const idx = tasksModel.makeModelIndex(root.ctxRow);
                            if (modelData.act === "new") {
                                if (root.ctxIsWindow) tasksModel.requestNewInstance(idx);
                                else tasksModel.requestActivate(idx);
                            } else if (modelData.act === "min") {
                                tasksModel.requestToggleMinimized(idx);
                            } else if (modelData.act === "pin") {
                                if (root.ctxLauncherUrl) {
                                    if (root.ctxHasLauncher) tasksModel.requestRemoveLauncher(root.ctxLauncherUrl);
                                    else tasksModel.requestAddLauncher(root.ctxLauncherUrl);
                                    Qt.callLater(root.saveLaunchersFromModel);
                                }
                            } else if (modelData.act === "close") {
                                tasksModel.requestClose(idx);
                            }
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: cBtn.containsMouse ? root.pal.accent : root.pal.transparent
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: modelData.label
                            color: cBtn.containsMouse ? root.pal.onAccent : root.pal.ink
                            font.family: "Inter"
                            font.pixelSize: 12
                            font.weight: Font.Normal
                        }
                    }
                }
            }
        }
    }

    // Multi-window group picker popup
    PlasmaCore.AppletPopup {
        id: groupPopup
        popupDirection: Qt.TopEdge
        floating: true
        removeBorderStrategy: PlasmaCore.AppletPopup.AtScreenEdges | PlasmaCore.AppletPopup.AtPanelEdges
        hideOnWindowDeactivate: true
        backgroundHints: PlasmaCore.AppletPopup.StandardBackground
        visible: false

        mainItem: Item {
            implicitWidth: 256
            implicitHeight: grpCol.implicitHeight + 14
            focus: true
            Keys.onEscapePressed: groupPopup.visible = false

            ColumnLayout {
                id: grpCol
                anchors.fill: parent
                anchors.margins: 7
                spacing: 3

                Repeater {
                    model: root.groupWindows
                    delegate: MouseArea {
                        id: gBtn
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 28
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.MenuItem
                        Accessible.name: modelData.title
                        onClicked: {
                            groupPopup.visible = false;
                            const cIdx = tasksModel.makeModelIndex(modelData.parentRow, modelData.childRow);
                            tasksModel.requestActivate(cIdx);
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: gBtn.containsMouse ? root.pal.accent : root.pal.transparent
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            anchors.right: parent.right
                            anchors.rightMargin: 10
                            text: modelData.title
                            color: gBtn.containsMouse ? root.pal.onAccent : root.pal.ink
                            font.family: "Inter"
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                    }
                }
            }
        }
    }

    // Utility Context Menu (Downloads & Trash)
    PlasmaCore.AppletPopup {
        id: utilPopup
        popupDirection: Qt.TopEdge
        floating: true
        removeBorderStrategy: PlasmaCore.AppletPopup.AtScreenEdges | PlasmaCore.AppletPopup.AtPanelEdges
        hideOnWindowDeactivate: true
        backgroundHints: PlasmaCore.AppletPopup.StandardBackground
        visible: false

        mainItem: Item {
            implicitWidth: 196
            implicitHeight: utilCol.implicitHeight + 14
            focus: true
            Keys.onEscapePressed: utilPopup.visible = false

            ColumnLayout {
                id: utilCol
                anchors.fill: parent
                anchors.margins: 7
                spacing: 3

                Text {
                    Layout.fillWidth: true
                    Layout.leftMargin: 8
                    Layout.rightMargin: 8
                    Layout.topMargin: 2
                    Layout.bottomMargin: 2
                    text: root.utilMenuKind === "downloads"
                        ? "Downloads"
                        : ("Trash" + (root.trashCount > 0 ? " (" + root.trashCount + ")" : " (Empty)"))
                    color: root.pal.inkMuted
                    font.family: "Inter"
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: root.pal.sep }

                Repeater {
                    model: {
                        if (root.utilMenuKind === "downloads") {
                            return [
                                { act: "open_dl", label: "Open Downloads", enabled: true }
                            ];
                        }
                        return [
                            { act: "open_trash", label: "Open Trash", enabled: true },
                            { act: "empty_trash", label: "Empty Trash", enabled: root.trashCount > 0 }
                        ];
                    }
                    delegate: MouseArea {
                        id: uBtn
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 26
                        enabled: modelData.enabled
                        hoverEnabled: true
                        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                        Accessible.role: Accessible.MenuItem
                        Accessible.name: modelData.label
                        onClicked: {
                            utilPopup.visible = false;
                            if (modelData.act === "open_dl") {
                                root.openDownloads();
                            } else if (modelData.act === "open_trash") {
                                root.openTrash();
                            } else if (modelData.act === "empty_trash") {
                                root.emptyTrash();
                            }
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 6
                            color: (uBtn.enabled && uBtn.containsMouse) ? root.pal.accent : root.pal.transparent
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: modelData.label
                            color: !uBtn.enabled
                                ? root.pal.inkMuted
                                : (uBtn.containsMouse ? root.pal.onAccent : root.pal.ink)
                            opacity: uBtn.enabled ? 1.0 : 0.55
                            font.family: "Inter"
                            font.pixelSize: 12
                        }
                    }
                }
            }
        }
    }

    // Floating Hover Tooltip Pill
    PlasmaCore.Dialog {
        id: dockHoverLabel
        type: PlasmaCore.Dialog.Tooltip
        outputOnly: true
        location: PlasmaCore.Types.BottomEdge
        visualParent: trackWrap
        backgroundHints: PlasmaCore.Dialog.NoBackground
        visible: root.hoveredKind !== "none" && !ctxPopup.visible && !groupPopup.visible && !utilPopup.visible

        readonly property int padH: 90
        readonly property string labelStr: {
            if (root.hoveredKind === "task" && root.hoveredTaskItem) {
                return root.hoveredTaskItem.appTitle;
            }
            if (root.hoveredKind === "downloads") {
                return "Downloads";
            }
            if (root.hoveredKind === "trash") {
                return root.trashCount > 0 ? ("Trash (" + root.trashCount + ")") : "Trash";
            }
            return "";
        }
        readonly property real targetPillCenterX: {
            if (root.hoveredKind === "task" && root.hoveredTaskItem) {
                return padH + root.hoveredTaskItem.restCenterX;
            }
            if (root.hoveredKind === "downloads") {
                return padH + root.downloadsStartX + root.slotPitch * 0.5;
            }
            if (root.hoveredKind === "trash") {
                return padH + root.trashStartX + root.slotPitch * 0.5;
            }
            return padH + trackWrap.width * 0.5;
        }

        mainItem: Item {
            id: labelCanvas
            implicitWidth: trackWrap.width + dockHoverLabel.padH * 2
            implicitHeight: 40

            Item {
                id: labelFollower
                property bool glideReady: false
                width: pillBox.width
                height: 36
                y: 2
                x: Math.max(4, Math.min(labelCanvas.implicitWidth - width - 4, Math.round(dockHoverLabel.targetPillCenterX - width * 0.5)))

                Behavior on x {
                    enabled: labelFollower.glideReady && dockHoverLabel.visible
                    SmoothedAnimation { velocity: 2400; duration: 75 }
                }

                Connections {
                    target: dockHoverLabel
                    function onVisibleChanged() {
                        if (dockHoverLabel.visible) {
                            labelFollower.glideReady = false;
                            Qt.callLater(function() {
                                if (dockHoverLabel.visible) labelFollower.glideReady = true;
                            });
                        } else {
                            labelFollower.glideReady = false;
                        }
                    }
                }

                Rectangle {
                    id: pillBox
                    width: Math.max(44, Math.ceil(pillLbl.implicitWidth) + 22)
                    height: 27
                    radius: Tokens.RADII.sm
                    color: root.pal.tooltipBg
                    border.width: 1
                    border.color: root.pal.tooltipBorder

                    Text {
                        id: pillLbl
                        anchors.centerIn: parent
                        text: dockHoverLabel.labelStr
                        color: root.pal.ink
                        font.family: "Inter"
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                }

                Rectangle {
                    width: 8
                    height: 8
                    rotation: 45
                    anchors.horizontalCenter: pillBox.horizontalCenter
                    anchors.verticalCenter: pillBox.bottom
                    color: pillBox.color
                    border.width: 1
                    border.color: pillBox.border.color
                    z: -1
                }

                Rectangle {
                    width: 12
                    height: 5
                    anchors.horizontalCenter: pillBox.horizontalCenter
                    anchors.bottom: pillBox.bottom
                    anchors.bottomMargin: 1
                    color: pillBox.color
                }
            }
        }
    }

    Item {
        id: trackWrap
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.max(root.slotPitch, root.totalTrackWidth)

        // Full-edge Fitts's Law MouseArea flush to y = parent.height (0px bottom dead gap)
        MouseArea {
            id: trackMouse
            anchors.fill: parent
            z: 5
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            hoverEnabled: true
            cursorShape: root.hoveredKind !== "none" ? Qt.PointingHandCursor : Qt.ArrowCursor
            Accessible.role: Accessible.ToolBar
            Accessible.name: {
                if (root.hoveredKind === "task" && root.hoveredTaskItem) {
                    return root.hoveredTaskItem.appTitle + (root.hoveredTaskItem.isRunning ? " (running)" : "");
                }
                if (root.hoveredKind === "downloads") return "Downloads folder";
                if (root.hoveredKind === "trash") return "Trash" + (root.trashCount > 0 ? " (" + root.trashCount + " items)" : " (empty)");
                return "Application Dock";
            }

            onEntered: {
                const hit = root.hitTestAt(trackMouse.mouseX);
                root.hoveredKind = hit.kind;
                root.hoveredTileIdx = hit.index;
                root.pointerActive = true;
            }
            onPositionChanged: function(mouse) {
                const hit = root.hitTestAt(mouse.x);
                root.hoveredKind = hit.kind;
                root.hoveredTileIdx = hit.index;
                root.pointerActive = true;
            }
            onExited: root.clearPointerHover()
            onCanceled: root.clearPointerHover()
            onPressed: function(mouse) {
                const hit = root.hitTestAt(mouse.x);
                root.pressedKind = hit.kind;
                root.pressedTileIdx = hit.index;
            }
            onReleased: {
                root.pressedKind = "none";
                root.pressedTileIdx = -1;
            }
            onClicked: function(mouse) {
                const hit = root.hitTestAt(mouse.x);
                if (hit.kind === "task") {
                    root.handleTileClick(hit.index, mouse.button);
                } else if (hit.kind === "downloads" || hit.kind === "trash") {
                    root.handleUtilityClick(hit.kind, mouse.button);
                }
            }
        }

        // Running & Pinned Application Tiles (spreadX = 0, hover scale <= 1.08x vertical lift only)
        Row {
            id: dockRow
            x: root.trackPad
            y: 0
            height: parent.height
            spacing: 0

            Repeater {
                id: tileRepeater
                model: tasksModel

                delegate: Item {
                    id: tile
                    required property int index
                    required property var model

                    readonly property real restCenterX: root.trackPad + tile.index * root.slotPitch + root.slotPitch * 0.5
                    readonly property real spreadX: 0.0
                    readonly property bool isHovered: root.pointerActive && root.hoveredKind === "task" && root.hoveredTileIdx === tile.index
                    property real hoverFactor: isHovered ? 1.0 : 0.0
                    Behavior on hoverFactor { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

                    readonly property real hoverScale: 1.0 + hoverFactor * 0.08
                    readonly property real liftOffset: -3.0 * hoverFactor

                    readonly property bool isRunning: Boolean(model.IsWindow) || Number(model.ChildCount || 0) > 0
                    readonly property bool isActive: Boolean(model.IsActive)
                    readonly property bool isMin: Boolean(model.IsMinimized)
                    readonly property bool hasLauncher: Boolean(model.HasLauncher)
                    readonly property string launcherUrl: String(model.LauncherUrlWithoutIcon || model.LauncherUrl || "")
                    readonly property int childCnt: Number(model.ChildCount || 0)
                    readonly property string appTitle: String(model.AppName || model.display || "App")
                    readonly property Item slotItem: iconSlot

                    property real pressScale: (root.pressedKind === "task" && root.pressedTileIdx === tile.index) ? 0.92 : 1.0
                    Behavior on pressScale { SpringAnimation { spring: 20.0; damping: 0.65; mass: 1.0 } }

                    property bool clickBouncing: false
                    property real bounceOffset: 0

                    function triggerClickBounce() {
                        tile.clickBouncing = true;
                        stopBounceTimer.restart();
                    }

                    width: root.slotPitch
                    height: dockRow.height

                    Accessible.role: Accessible.Button
                    Accessible.name: tile.appTitle + (tile.isRunning ? " (running)" : "")

                    Timer {
                        id: stopBounceTimer
                        interval: 1200
                        repeat: false
                        onTriggered: tile.clickBouncing = false
                    }

                    SequentialAnimation on bounceOffset {
                        running: Boolean(model.IsStartup) || tile.clickBouncing
                        loops: Animation.Infinite
                        onRunningChanged: {
                            if (!running) tile.bounceOffset = 0;
                        }
                        NumberAnimation { to: -6; duration: 150; easing.type: Easing.OutQuad }
                        NumberAnimation { to: 0; duration: 160; easing.type: Easing.InQuad }
                        NumberAnimation { to: -3; duration: 110; easing.type: Easing.OutQuad }
                        NumberAnimation { to: 0; duration: 110; easing.type: Easing.InQuad }
                    }

                    function publishGeo() {
                        if (tile.index < 0 || iconSlot.width <= 0) return;
                        const p = iconSlot.mapToGlobal(Qt.point(0, 0));
                        const idx = tasksModel.makeModelIndex(tile.index);
                        tasksModel.requestPublishDelegateGeometry(
                            idx,
                            Qt.rect(Math.round(p.x), Math.round(p.y), Math.round(iconSlot.width), Math.round(iconSlot.height)),
                            tile
                        );
                    }

                    onXChanged: Qt.callLater(tile.publishGeo)
                    Component.onCompleted: Qt.callLater(tile.publishGeo)

                    Item {
                        id: iconSlot
                        width: root.baseIconSize
                        height: root.baseIconSize
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.verticalCenterOffset: -2 + tile.liftOffset + tile.bounceOffset
                        transformOrigin: Item.Center
                        scale: tile.pressScale * tile.hoverScale

                        Kirigami.Icon {
                            anchors.fill: parent
                            source: model.decoration
                            smooth: true
                        }
                    }

                    // Internal 4x4px luminous running indicator dot
                    Rectangle {
                        visible: tile.isRunning
                        width: 4
                        height: 4
                        radius: 2
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 4
                        color: tile.isActive ? root.pal.dotActive : root.pal.dotRunning
                        opacity: tile.isMin ? 0.50 : 0.96
                    }
                }
            }
        }

        // Subtle 1px internal divider before Downloads & Trash utility tiles
        Item {
            id: dividerSlot
            x: root.dividerStartX
            y: 0
            width: root.dividerSlotWidth
            height: parent.height

            Rectangle {
                anchors.centerIn: parent
                width: 1
                height: 34
                color: root.pal.sep
            }
        }

        // Built-in Downloads Quick Tile
        Item {
            id: downloadsTile
            x: root.downloadsStartX
            y: 0
            width: root.slotPitch
            height: parent.height
            Accessible.role: Accessible.Button
            Accessible.name: "Downloads folder"

            readonly property bool isHovered: root.pointerActive && root.hoveredKind === "downloads"
            property real hoverFactor: isHovered ? 1.0 : 0.0
            Behavior on hoverFactor { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            property real pressScale: (root.pressedKind === "downloads") ? 0.92 : 1.0
            Behavior on pressScale { SpringAnimation { spring: 20.0; damping: 0.65; mass: 1.0 } }
            property real bounceOffset: 0

            SequentialAnimation on bounceOffset {
                id: downloadsClickBounce
                running: false
                NumberAnimation { to: -5; duration: 130; easing.type: Easing.OutQuad }
                NumberAnimation { to: 0; duration: 150; easing.type: Easing.InQuad }
            }

            Item {
                id: downloadsSlot
                width: root.baseIconSize
                height: root.baseIconSize
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: -2 + (-3.0 * downloadsTile.hoverFactor) + downloadsTile.bounceOffset
                transformOrigin: Item.Center
                scale: downloadsTile.pressScale * (1.0 + downloadsTile.hoverFactor * 0.08)

                Image {
                    anchors.fill: parent
                    anchors.margins: 4
                    source: Qt.resolvedUrl(root.lightSurface ? "downloads-light.svg" : "downloads-deep.svg")
                    sourceSize: Qt.size(Math.max(48, Math.round(width * 2)), Math.max(48, Math.round(height * 2)))
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                    mipmap: true
                }
            }
        }

        // Built-in Trash Quick Tile (8000ms timer poll)
        Item {
            id: trashTile
            x: root.trashStartX
            y: 0
            width: root.slotPitch
            height: parent.height
            Accessible.role: Accessible.Button
            Accessible.name: "Trash" + (root.trashCount > 0 ? " (" + root.trashCount + " items)" : " (empty)")

            readonly property bool isHovered: root.pointerActive && root.hoveredKind === "trash"
            property real hoverFactor: isHovered ? 1.0 : 0.0
            Behavior on hoverFactor { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            property real pressScale: (root.pressedKind === "trash") ? 0.92 : 1.0
            Behavior on pressScale { SpringAnimation { spring: 20.0; damping: 0.65; mass: 1.0 } }
            property real bounceOffset: 0

            SequentialAnimation on bounceOffset {
                id: trashClickBounce
                running: false
                NumberAnimation { to: -5; duration: 130; easing.type: Easing.OutQuad }
                NumberAnimation { to: 0; duration: 150; easing.type: Easing.InQuad }
            }

            Item {
                id: trashSlot
                width: root.baseIconSize
                height: root.baseIconSize
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: -2 + (-3.0 * trashTile.hoverFactor) + trashTile.bounceOffset
                transformOrigin: Item.Center
                scale: trashTile.pressScale * (1.0 + trashTile.hoverFactor * 0.08)

                Image {
                    anchors.fill: parent
                    anchors.margins: 4
                    source: Qt.resolvedUrl(
                        root.trashCount > 0
                            ? (root.lightSurface ? "trash-full-light.svg" : "trash-full-deep.svg")
                            : (root.lightSurface ? "trash-light.svg" : "trash-deep.svg")
                    )
                    sourceSize: Qt.size(Math.max(48, Math.round(width * 2)), Math.max(48, Math.round(height * 2)))
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                    mipmap: true
                }

                Rectangle {
                    visible: root.trashCount > 0
                    anchors.top: parent.top
                    anchors.right: parent.right
                    anchors.topMargin: 1
                    anchors.rightMargin: 1
                    width: Math.max(16, Math.ceil(trashBadgeTxt.implicitWidth) + 8)
                    height: 16
                    radius: 8
                    color: root.pal.accent

                    Text {
                        id: trashBadgeTxt
                        anchors.centerIn: parent
                        text: root.trashCount > 99 ? "99+" : String(root.trashCount)
                        color: root.pal.onAccent
                        font.family: "Inter"
                        font.pixelSize: 9
                        font.weight: Font.DemiBold
                        font.features: ({ "tnum": 1 })
                    }
                }
            }
        }
    }
}
