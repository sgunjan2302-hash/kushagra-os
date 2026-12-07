import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.layershell as LayerShell
import org.kde.plasma.private.kicker as Kicker
import org.kde.plasma.plasma5support as P5Support
import "ThemeTokens.js" as Tokens

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    // Matches dock slotPitch (54px for 46px icon) and 0px bottom dead gap
    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: 54
    Layout.preferredWidth: 54
    Layout.maximumWidth: 56

    SystemPalette {
        id: sysPal
        colorGroup: SystemPalette.Active
    }

    readonly property bool lightSurface: (sysPal.window.hslLightness >= 0.5)
    readonly property var pal: Tokens.palette(lightSurface)
    readonly property color fgColor: pal.ink

    property real clickBounce: 0
    property string searchQuery: ""
    property var categories: []
    property int selectedCatIdx: 0
    property var filteredApps: []
    property int cmdSeq: 0

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source);
        }
    }

    function shellQuote(s) {
        return "'" + String(s || "").replace(/'/g, "'\\''") + "'";
    }

    function runDetached(cmd) {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
    }

    function triggerKRunner(queryText) {
        const q = String(queryText || "").trim();
        launchpadPopup.visible = false;
        if (q.length > 0) {
            const quoted = root.shellQuote(q);
            root.runDetached(
                "sh -c '/usr/bin/dbus-send --session --type=method_call --dest=org.kde.krunner /App org.kde.krunner.App.query string:"
                + quoted + " >/dev/null 2>&1 || exec /usr/bin/krunner " + quoted + "'"
            );
        } else {
            root.runDetached(
                "sh -c '/usr/bin/dbus-send --session --type=method_call --dest=org.kde.krunner /App org.kde.krunner.App.display >/dev/null 2>&1 || exec /usr/bin/krunner'"
            );
        }
    }

    function submitKaiPrompt(promptText) {
        const q = String(promptText || "").trim();
        if (q.length === 0) return;
        kaiPromptInput.text = "";
        launchpadPopup.visible = false;
        root.runDetached("/usr/bin/k-ai-drawer --prompt " + root.shellQuote(q));
    }

    function rebuildCategories() {
        const cats = [];
        const total = rootModel.count || 0;
        for (let i = 0; i < total; i++) {
            const sub = rootModel.modelForRow(i);
            if (!sub || (sub.count || 0) === 0) continue;
            const idx = rootModel.index(i, 0);
            const rawName = String(rootModel.data(idx, Qt.DisplayRole) || "").trim();
            if (!rawName) continue;
            const label = (i === 0 || rawName === "All Applications") ? "All" : rawName;
            cats.push({ rootRow: i, label: label });
        }
        root.categories = cats;
        if (root.selectedCatIdx >= cats.length) {
            root.selectedCatIdx = 0;
        }
        root.rebuildFilter();
    }

    function rebuildFilter() {
        if (root.categories.length === 0) {
            root.filteredApps = [];
            return;
        }
        const q = String(root.searchQuery || "").trim().toLowerCase();
        const catIdx = (q.length > 0) ? 0 : Math.max(0, Math.min(root.selectedCatIdx, root.categories.length - 1));
        const catRow = root.categories[catIdx].rootRow;
        const sub = rootModel.modelForRow(catRow);
        if (!sub) {
            root.filteredApps = [];
            return;
        }
        const out = [];
        const total = sub.count || 0;
        for (let i = 0; i < total; i++) {
            const idx = sub.index(i, 0);
            const name = String(sub.data(idx, Qt.DisplayRole) || "").trim();
            if (!name) continue;
            if (q.length > 0 && name.toLowerCase().indexOf(q) === -1) continue;
            const iconVal = sub.data(idx, Qt.DecorationRole);
            out.push({ catRow: catRow, row: i, name: name, icon: iconVal || "application-x-executable" });
        }
        root.filteredApps = out;
        if (typeof appGrid !== "undefined" && appGrid) {
            appGrid.contentY = 0;
            appGrid.positionViewAtBeginning();
        }
    }

    function launchEntry(entry) {
        if (!entry) return;
        const sub = rootModel.modelForRow(entry.catRow);
        if (!sub) return;
        launchpadPopup.visible = false;
        sub.trigger(entry.row, "", null);
    }

    function toggleLaunchpad() {
        clickBounceAnim.restart();
        if (!launchpadPopup.visible) {
            root.searchQuery = "";
            root.selectedCatIdx = 0;
            searchInput.text = "";
            kaiPromptInput.text = "";
            root.rebuildCategories();
            launchpadPopup.visible = true;
            launchpadPopup.requestActivate();
            Qt.callLater(function() {
                if (typeof appGrid !== "undefined" && appGrid) {
                    appGrid.contentY = 0;
                    appGrid.positionViewAtBeginning();
                }
                searchInput.forceActiveFocus();
            });
        } else {
            launchpadPopup.visible = false;
        }
    }

    Plasmoid.onActivated: root.toggleLaunchpad()

    Kicker.RootModel {
        id: rootModel
        autoPopulate: true
        flat: false
        sorted: true
        showSeparators: false
        showAllApps: true
        showAllAppsCategorized: false
        showTopLevelItems: true
        showRecentApps: false
        showRecentDocs: false
        showPowerSession: false
        appletInterface: root
        onCountChanged: Qt.callLater(root.rebuildCategories)
        onModelReset: Qt.callLater(root.rebuildCategories)
        onRowsInserted: Qt.callLater(root.rebuildCategories)
        onRowsRemoved: Qt.callLater(root.rebuildCategories)
        Component.onCompleted: Qt.callLater(root.rebuildCategories)
    }

    SequentialAnimation on clickBounce {
        id: clickBounceAnim
        running: false
        NumberAnimation { to: -5; duration: 130; easing.type: Easing.OutQuad }
        NumberAnimation { to: 0; duration: 150; easing.type: Easing.InQuad }
    }

    // Unified Spatial Launcher & Command HUD (LayerShell overlay)
    Window {
        id: launchpadPopup
        color: root.pal.transparent
        visible: false
        flags: Qt.FramelessWindowHint
        LayerShell.Window.layer: LayerShell.Window.LayerTop
        LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
        LayerShell.Window.exclusionZone: -1
        LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityOnDemand
        LayerShell.Window.activateOnShow: true
        LayerShell.Window.wantsToBeOnActiveScreen: true

        property bool openAnim: false
        onVisibleChanged: {
            if (visible) {
                openAnim = true;
                launchpadPopup.requestActivate();
                Qt.callLater(function() {
                    if (typeof appGrid !== "undefined" && appGrid) {
                        appGrid.contentY = 0;
                        appGrid.positionViewAtBeginning();
                    }
                    searchInput.forceActiveFocus();
                });
            } else {
                openAnim = false;
            }
        }

        Item {
            id: overlayRoot
            anchors.fill: parent
            focus: true
            Keys.onEscapePressed: launchpadPopup.visible = false

            // Full-screen translucent backdrop (click outside to dismiss)
            Rectangle {
                anchors.fill: parent
                color: root.pal.backdrop
                opacity: launchpadPopup.openAnim ? 1.0 : 0.0
                Behavior on opacity { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }

                MouseArea {
                    anchors.fill: parent
                    Accessible.role: Accessible.Button
                    Accessible.name: "Dismiss Spatial Launcher"
                    onClicked: launchpadPopup.visible = false
                }
            }

            // Centered frosted Spatial Launcher sheet (max 2 levels of Rectangle nesting)
            Rectangle {
                id: cardShell
                width: Math.min(888, Math.max(640, parent.width - 96))
                height: Math.min(640, Math.max(480, parent.height - 130))
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -16
                radius: Tokens.RADII.card
                color: root.pal.popupBg
                border.width: 1
                border.color: root.pal.popupBorder
                scale: launchpadPopup.openAnim ? 1.0 : 0.96
                opacity: launchpadPopup.openAnim ? 1.0 : 0.0
                Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: 145; easing.type: Easing.OutCubic } }

                TapHandler {}

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 22
                    spacing: 12

                    // Header Row: Brand + App Search + KRunner Trigger + Geometric Close Button
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        Kirigami.Icon {
                            Layout.preferredWidth: 26
                            Layout.preferredHeight: 26
                            source: "kushagra-launchpad"
                            isMask: false
                        }

                        Text {
                            text: "Spatial Launcher"
                            color: root.pal.ink
                            font.family: "Inter"
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                        }

                        Text {
                            text: root.filteredApps.length + " apps"
                            color: root.pal.inkMuted
                            font.family: "Inter"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            font.features: ({ "tnum": 1 })
                        }

                        Item { Layout.fillWidth: true }

                        QQC2.TextField {
                            id: searchInput
                            Layout.preferredWidth: 290
                            Layout.preferredHeight: 34
                            leftPadding: 34
                            rightPadding: searchInput.text.length > 0 ? 34 : 14
                            verticalAlignment: TextInput.AlignVCenter
                            placeholderText: "Search apps or run command..."
                            Accessible.name: "Search applications and commands"
                            color: root.pal.ink
                            placeholderTextColor: root.pal.inkMuted
                            font.family: "Inter"
                            font.pixelSize: 13
                            background: Rectangle {
                                radius: Tokens.RADII.pill
                                color: root.pal.fieldBg
                                border.width: 1
                                border.color: searchInput.activeFocus ? root.pal.accent : root.pal.fieldBorder
                            }
                            onTextChanged: {
                                root.searchQuery = text;
                                root.rebuildFilter();
                            }
                            Keys.onEscapePressed: launchpadPopup.visible = false
                            Keys.onReturnPressed: {
                                if (root.filteredApps.length > 0) {
                                    root.launchEntry(root.filteredApps[0]);
                                } else if (root.searchQuery.trim().length > 0) {
                                    root.triggerKRunner(root.searchQuery);
                                }
                            }

                            Kirigami.Icon {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left
                                anchors.leftMargin: 11
                                width: 14
                                height: 14
                                source: "search"
                                isMask: true
                                color: root.pal.inkMuted
                            }

                            MouseArea {
                                id: clearSearchBtn
                                visible: searchInput.text.length > 0
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.right: parent.right
                                anchors.rightMargin: 8
                                width: 20
                                height: 20
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                Accessible.role: Accessible.Button
                                Accessible.name: "Clear search"
                                onClicked: {
                                    searchInput.text = "";
                                    searchInput.forceActiveFocus();
                                }

                                Rectangle {
                                    anchors.fill: parent
                                    radius: Tokens.RADII.pill
                                    color: clearSearchBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                                }

                                Kirigami.Icon {
                                    anchors.centerIn: parent
                                    width: 11
                                    height: 11
                                    source: "edit-clear"
                                    isMask: true
                                    color: root.pal.inkMuted
                                }
                            }
                        }

                        // KRunner Quick Command Trigger
                        MouseArea {
                            id: krunnerBtn
                            Layout.preferredHeight: 32
                            Layout.preferredWidth: Math.ceil(krRow.implicitWidth) + 18
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            Accessible.role: Accessible.Button
                            Accessible.name: root.searchQuery.trim().length > 0
                                ? ("Run \"" + root.searchQuery.trim() + "\" in KRunner")
                                : "Open KRunner Command Launcher"
                            onClicked: root.triggerKRunner(root.searchQuery)

                            Rectangle {
                                anchors.fill: parent
                                radius: Tokens.RADII.sm
                                color: krunnerBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                                border.width: 1
                                border.color: root.pal.pillBorder
                            }

                            RowLayout {
                                id: krRow
                                anchors.centerIn: parent
                                spacing: 5

                                Kirigami.Icon {
                                    Layout.preferredWidth: 14
                                    Layout.preferredHeight: 14
                                    source: "system-run"
                                    isMask: true
                                    color: root.pal.ink
                                }

                                Text {
                                    text: "KRunner"
                                    color: root.pal.ink
                                    font.family: "Inter"
                                    font.pixelSize: 11
                                    font.weight: Font.Medium
                                }
                            }
                        }

                        // Clean Kushagra Geometric Close Squircle (no macOS red circle trope)
                        MouseArea {
                            id: closeLaunchBtn
                            Layout.preferredWidth: 30
                            Layout.preferredHeight: 30
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            Accessible.role: Accessible.Button
                            Accessible.name: "Close Spatial Launcher"
                            onClicked: launchpadPopup.visible = false

                            Rectangle {
                                anchors.fill: parent
                                radius: Tokens.RADII.sm
                                color: closeLaunchBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                                border.width: 1
                                border.color: closeLaunchBtn.containsMouse ? root.pal.accentSoft : root.pal.pillBorder
                            }

                            Kirigami.Icon {
                                anchors.centerIn: parent
                                width: 13
                                height: 13
                                source: "window-close"
                                isMask: true
                                color: root.pal.ink
                            }
                        }
                    }

                    // Category Filter Pills
                    Flickable {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 30
                        visible: root.searchQuery.length === 0 && root.categories.length > 1
                        contentWidth: catRow.implicitWidth
                        contentHeight: 30
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds

                        Row {
                            id: catRow
                            height: 30
                            spacing: 8

                            Repeater {
                                model: root.categories
                                delegate: MouseArea {
                                    id: catBtn
                                    required property int index
                                    required property var modelData
                                    readonly property bool isSel: root.selectedCatIdx === index
                                    width: Math.ceil(catLbl.implicitWidth) + 24
                                    height: 28
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Category " + modelData.label
                                    onClicked: {
                                        root.selectedCatIdx = index;
                                        root.rebuildFilter();
                                    }

                                    Rectangle {
                                        anchors.fill: parent
                                        radius: Tokens.RADII.pill
                                        color: catBtn.isSel
                                            ? root.pal.accent
                                            : (catBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg)
                                    }

                                    Text {
                                        id: catLbl
                                        anchors.centerIn: parent
                                        text: modelData.label
                                        color: catBtn.isSel ? root.pal.onAccent : root.pal.ink
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        font.weight: catBtn.isSel ? Font.DemiBold : Font.Medium
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 1
                        color: root.pal.sep
                    }

                    // Centered G2 Application Grid + Empty / KRunner / AI Fallback
                    Item {
                        id: gridWrap
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        GridView {
                            id: appGrid
                            anchors.fill: parent
                            clip: true
                            cellWidth: Math.max(124, Math.floor((gridWrap.width - 14) / 6))
                            cellHeight: 112
                            model: root.filteredApps
                            visible: root.filteredApps.length > 0

                            QQC2.ScrollBar.vertical: QQC2.ScrollBar { policy: QQC2.ScrollBar.AsNeeded }

                            delegate: MouseArea {
                                id: cellBtn
                                required property var modelData
                                width: appGrid.cellWidth
                                height: appGrid.cellHeight
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                Accessible.role: Accessible.Button
                                Accessible.name: "Launch " + modelData.name
                                onClicked: root.launchEntry(modelData)

                                Rectangle {
                                    anchors.fill: parent
                                    anchors.margins: 5
                                    radius: Tokens.RADII.lg
                                    color: cellBtn.containsMouse ? root.pal.cardHover : root.pal.transparent
                                    border.width: cellBtn.containsMouse ? 1 : 0
                                    border.color: cellBtn.containsMouse ? root.pal.cardBorder : root.pal.transparent
                                    Behavior on color { ColorAnimation { duration: 100 } }
                                }

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 10
                                    spacing: 7

                                    Kirigami.Icon {
                                        Layout.alignment: Qt.AlignHCenter
                                        Layout.preferredWidth: 52
                                        Layout.preferredHeight: 52
                                        source: modelData.icon
                                        isMask: false
                                        smooth: true
                                        scale: cellBtn.containsMouse ? 1.08 : 1.0
                                        Behavior on scale { SpringAnimation { spring: 18.0; damping: 0.72; mass: 1.0 } }
                                    }

                                    Text {
                                        Layout.fillWidth: true
                                        horizontalAlignment: Text.AlignHCenter
                                        text: modelData.name
                                        color: root.pal.ink
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        font.weight: Font.Medium
                                        lineHeight: 1.15
                                        elide: Text.ElideRight
                                        maximumLineCount: 2
                                        wrapMode: Text.WordWrap
                                    }
                                }
                            }
                        }

                        ColumnLayout {
                            anchors.centerIn: parent
                            spacing: 10
                            visible: root.filteredApps.length === 0

                            Text {
                                Layout.alignment: Qt.AlignHCenter
                                text: root.categories.length === 0 ? "Loading applications..." : "No matching applications"
                                color: root.pal.inkMuted
                                font.family: "Inter"
                                font.pixelSize: 14
                                font.weight: Font.Medium
                            }

                            RowLayout {
                                Layout.alignment: Qt.AlignHCenter
                                visible: root.searchQuery.trim().length > 0
                                spacing: 8

                                MouseArea {
                                    id: emptyKrunnerBtn
                                    Layout.preferredHeight: 32
                                    Layout.preferredWidth: Math.ceil(ekLbl.implicitWidth) + 22
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Run in KRunner"
                                    onClicked: root.triggerKRunner(root.searchQuery)

                                    Rectangle {
                                        anchors.fill: parent
                                        radius: Tokens.RADII.sm
                                        color: emptyKrunnerBtn.containsMouse ? root.pal.accentHover : root.pal.accent
                                    }
                                    Text {
                                        id: ekLbl
                                        anchors.centerIn: parent
                                        text: "Run in KRunner"
                                        color: root.pal.onAccent
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        font.weight: Font.Medium
                                    }
                                }

                                MouseArea {
                                    id: emptyKaiBtn
                                    Layout.preferredHeight: 32
                                    Layout.preferredWidth: Math.ceil(ekaiLbl.implicitWidth) + 22
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Ask AI साथी about search query"
                                    onClicked: root.submitKaiPrompt(root.searchQuery)

                                    Rectangle {
                                        anchors.fill: parent
                                        radius: Tokens.RADII.sm
                                        color: emptyKaiBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                                        border.width: 1
                                        border.color: root.pal.pillBorder
                                    }
                                    Text {
                                        id: ekaiLbl
                                        anchors.centerIn: parent
                                        text: "Ask AI साथी"
                                        color: root.pal.ink
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        font.weight: Font.Medium
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 1
                        color: root.pal.sep
                    }

                    // Embedded AI साथी Quick Prompt Bar (0 MB idle — launches /usr/bin/k-ai-drawer --prompt ONLY on submit)
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        Kirigami.Icon {
                            Layout.preferredWidth: 24
                            Layout.preferredHeight: 24
                            source: "k-ai-assistant"
                            isMask: false
                        }

                        ColumnLayout {
                            Layout.rightMargin: 4
                            spacing: 1
                            Text {
                                text: "AI साथी"
                                color: root.pal.ink
                                font.family: "Inter"
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                            }
                            Text {
                                text: "0 MB idle"
                                color: root.pal.inkMuted
                                font.family: "Inter"
                                font.pixelSize: 10
                                font.features: ({ "tnum": 1 })
                            }
                        }

                        QQC2.TextField {
                            id: kaiPromptInput
                            Layout.fillWidth: true
                            Layout.preferredHeight: 34
                            leftPadding: 14
                            rightPadding: kaiPromptInput.text.length > 0 ? 32 : 14
                            verticalAlignment: TextInput.AlignVCenter
                            placeholderText: "Ask AI साथी or type a /command (loads only on submit)..."
                            Accessible.name: "AI साथी quick prompt"
                            color: root.pal.ink
                            placeholderTextColor: root.pal.inkMuted
                            font.family: "Inter"
                            font.pixelSize: 13
                            background: Rectangle {
                                radius: Tokens.RADII.pill
                                color: root.pal.fieldBg
                                border.width: 1
                                border.color: kaiPromptInput.activeFocus ? root.pal.saffron : root.pal.fieldBorder
                            }
                            Keys.onEscapePressed: launchpadPopup.visible = false
                            Keys.onReturnPressed: root.submitKaiPrompt(kaiPromptInput.text)

                            MouseArea {
                                id: clearKaiBtn
                                visible: kaiPromptInput.text.length > 0
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.right: parent.right
                                anchors.rightMargin: 8
                                width: 20
                                height: 20
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                Accessible.role: Accessible.Button
                                Accessible.name: "Clear AI साथी prompt"
                                onClicked: {
                                    kaiPromptInput.text = "";
                                    kaiPromptInput.forceActiveFocus();
                                }

                                Rectangle {
                                    anchors.fill: parent
                                    radius: Tokens.RADII.pill
                                    color: clearKaiBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg
                                }

                                Kirigami.Icon {
                                    anchors.centerIn: parent
                                    width: 11
                                    height: 11
                                    source: "edit-clear"
                                    isMask: true
                                    color: root.pal.inkMuted
                                }
                            }
                        }

                        MouseArea {
                            id: kaiSendBtn
                            readonly property bool hasPrompt: kaiPromptInput.text.trim().length > 0
                            Layout.preferredHeight: 34
                            Layout.preferredWidth: Math.ceil(kaiSendLbl.implicitWidth) + 26
                            enabled: hasPrompt
                            hoverEnabled: true
                            cursorShape: hasPrompt ? Qt.PointingHandCursor : Qt.ArrowCursor
                            Accessible.role: Accessible.Button
                            Accessible.name: "Submit prompt to AI साथी"
                            onClicked: root.submitKaiPrompt(kaiPromptInput.text)

                            Rectangle {
                                anchors.fill: parent
                                radius: Tokens.RADII.pill
                                color: kaiSendBtn.hasPrompt
                                    ? (kaiSendBtn.containsMouse ? root.pal.accentHover : root.pal.accent)
                                    : root.pal.pillBg
                                border.width: kaiSendBtn.hasPrompt ? 0 : 1
                                border.color: root.pal.pillBorder
                            }

                            Text {
                                id: kaiSendLbl
                                anchors.centerIn: parent
                                text: "Ask AI"
                                color: kaiSendBtn.hasPrompt ? root.pal.onAccent : root.pal.inkMuted
                                font.family: "Inter"
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                            }
                        }
                    }
                }
            }
        }
    }

    // Floating Hover Tooltip
    PlasmaCore.Dialog {
        id: hoverLabel
        type: PlasmaCore.Dialog.Tooltip
        outputOnly: true
        location: PlasmaCore.Types.BottomEdge
        visualParent: hit
        backgroundHints: PlasmaCore.Dialog.NoBackground
        visible: hit.containsMouse && !launchpadPopup.visible

        mainItem: Item {
            implicitWidth: pillBox.width + 12
            implicitHeight: 38

            Rectangle {
                id: pillBox
                width: Math.max(44, Math.ceil(pillLbl.implicitWidth) + 22)
                height: 27
                radius: Tokens.RADII.sm
                anchors.horizontalCenter: parent.horizontalCenter
                y: 2
                color: root.pal.tooltipBg
                border.width: 1
                border.color: root.pal.tooltipBorder

                Text {
                    id: pillLbl
                    anchors.centerIn: parent
                    text: "Spatial Launcher"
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

    // Fitts's Law 0px Dead Gap Dock Trigger (46px target, <=1.08x vertical lift, spreadX=0)
    MouseArea {
        id: hit
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Accessible.role: Accessible.Button
        Accessible.name: "Spatial Launcher"
        onClicked: root.toggleLaunchpad()

        Kirigami.Icon {
            width: 46
            height: 46
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -2 + (hit.containsMouse ? -3 : 0) + root.clickBounce
            transformOrigin: Item.Center
            source: "kushagra-launchpad"
            smooth: true
            scale: hit.pressed ? 0.92 : (hit.containsMouse ? 1.08 : 1.0)
            Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        }
    }
}
