import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../ui"

QQC2.ApplicationWindow {
    id: win
    visible: true
    width: 1020
    height: 660
    minimumWidth: 760
    minimumHeight: 500
    title: thisPcBackend.isThisPc ? "This PC" : (thisPcBackend.breadcrumbs.length > 0 ? thisPcBackend.breadcrumbs[thisPcBackend.breadcrumbs.length - 1].label + " - This PC" : "This PC")

    readonly property bool isDark: palette.window.hslLightness < 0.5
    readonly property color windowBg: isDark ? KushagraTokens.deepMicaWindowBg : KushagraTokens.lightMicaWindowBg
    readonly property color paneBg: isDark ? KushagraTokens.deepViewBg : KushagraTokens.lightViewBg
    readonly property color cardBg: isDark ? Qt.rgba(1, 1, 1, 0.045) : Qt.rgba(0.06, 0.09, 0.16, 0.035)
    readonly property color accentColor: isDark ? KushagraTokens.deepAccent : KushagraTokens.lightAccent
    readonly property color bronzeAccent: isDark ? KushagraTokens.deepBronze : KushagraTokens.lightBronze
    readonly property color cardHoverBg: Qt.rgba(accentColor.r, accentColor.g, accentColor.b, isDark ? 0.16 : 0.10)
    readonly property color cardBorder: isDark ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(0.06, 0.09, 0.16, 0.09)
    readonly property color inkPrimary: isDark ? KushagraTokens.deepMicaText : KushagraTokens.lightMicaText
    readonly property color inkMuted: isDark ? KushagraTokens.deepSecondaryText : KushagraTokens.lightSecondaryText

    property bool listViewMode: false
    property bool editingPath: false
    property string selectedPath: ""
    property bool selectedIsDir: false
    property string selectedName: ""
    property string renameTargetPath: ""

    color: windowBg

    Shortcut {
        sequence: "Alt+Left"
        onActivated: thisPcBackend.goBack()
    }
    Shortcut {
        sequence: "Alt+Right"
        onActivated: thisPcBackend.goForward()
    }
    Shortcut {
        sequence: "Alt+Up"
        onActivated: thisPcBackend.goUp()
    }
    Shortcut {
        sequence: "Ctrl+L"
        onActivated: {
            win.editingPath = true;
            pathField.text = thisPcBackend.currentPath;
            pathField.forceActiveFocus();
            pathField.selectAll();
        }
    }
    Shortcut {
        sequence: "Ctrl+H"
        onActivated: thisPcBackend.toggleHidden()
    }
    Shortcut {
        sequence: "F5"
        onActivated: thisPcBackend.refresh()
    }

    QQC2.Dialog {
        id: newFolderDlg
        title: "New Folder"
        modal: true
        anchors.centerIn: parent
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        onAccepted: {
            thisPcBackend.createFolder(newFolderField.text);
            newFolderField.text = "";
        }
        QQC2.TextField {
            id: newFolderField
            width: 300
            placeholderText: "New folder name"
            Accessible.name: "New folder name"
            onAccepted: newFolderDlg.accept()
        }
    }

    QQC2.Dialog {
        id: renameDlg
        title: "Rename"
        modal: true
        anchors.centerIn: parent
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        onAccepted: thisPcBackend.renameEntry(win.renameTargetPath, renameField.text)
        QQC2.TextField {
            id: renameField
            width: 300
            placeholderText: "New name"
            Accessible.name: "Rename item"
            onAccepted: renameDlg.accept()
        }
    }

    QQC2.Dialog {
        id: propsDlg
        title: "Properties"
        modal: true
        anchors.centerIn: parent
        standardButtons: QQC2.Dialog.Close
        ColumnLayout {
            spacing: 6
            width: 340
            Text { text: "Name: " + (thisPcBackend.propertiesInfo.name || ""); color: win.inkPrimary; font.family: "Inter"; font.pixelSize: 13; font.weight: Font.DemiBold; elide: Text.ElideRight; Layout.fillWidth: true }
            Text { text: "Type: " + (thisPcBackend.propertiesInfo.kind || ""); color: win.inkMuted; font.family: "Inter"; font.pixelSize: 12; Layout.fillWidth: true }
            Text { text: "Location: " + (thisPcBackend.propertiesInfo.path || ""); color: win.inkMuted; font.family: "Inter"; font.pixelSize: 12; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true }
            Text { text: "Size: " + (thisPcBackend.propertiesInfo.size || ""); color: win.inkMuted; font.family: "Inter"; font.pixelSize: 12; Layout.fillWidth: true }
            Text { text: "Modified: " + (thisPcBackend.propertiesInfo.modified || ""); color: win.inkMuted; font.family: "Inter"; font.pixelSize: 12; Layout.fillWidth: true }
            Text { text: "Permissions: " + (thisPcBackend.propertiesInfo.mode || ""); color: win.inkMuted; font.family: "Inter"; font.pixelSize: 12; Layout.fillWidth: true }
        }
    }

    QQC2.Menu {
        id: itemCtxMenu
        QQC2.MenuItem { text: "Open"; onTriggered: thisPcBackend.openEntry(win.selectedPath, win.selectedIsDir, "") }
        QQC2.MenuItem { text: "Open in Dolphin"; visible: win.selectedIsDir; onTriggered: thisPcBackend.openInDolphin(win.selectedPath) }
        QQC2.MenuItem { text: "Open Terminal Here"; visible: win.selectedIsDir; onTriggered: thisPcBackend.openTerminalHere(win.selectedPath) }
        QQC2.MenuSeparator {}
        QQC2.MenuItem { text: "Cut"; onTriggered: thisPcBackend.stageClipboard(win.selectedPath, true) }
        QQC2.MenuItem { text: "Copy"; onTriggered: thisPcBackend.stageClipboard(win.selectedPath, false) }
        QQC2.MenuItem { text: "Rename..."; onTriggered: { win.renameTargetPath = win.selectedPath; renameField.text = win.selectedName; renameDlg.open(); renameField.forceActiveFocus(); } }
        QQC2.MenuItem { text: "Move to Trash"; onTriggered: thisPcBackend.trashEntry(win.selectedPath) }
        QQC2.MenuSeparator {}
        QQC2.MenuItem { text: "Properties"; onTriggered: { thisPcBackend.inspectProperties(win.selectedPath); propsDlg.open(); } }
    }

    QQC2.Menu {
        id: bgCtxMenu
        QQC2.MenuItem { text: "Paste"; enabled: thisPcBackend.hasClipboard; onTriggered: thisPcBackend.pasteHere() }
        QQC2.MenuItem { text: "New Folder..."; enabled: !thisPcBackend.isThisPc; onTriggered: { newFolderField.text = ""; newFolderDlg.open(); newFolderField.forceActiveFocus(); } }
        QQC2.MenuSeparator {}
        QQC2.MenuItem { text: "Refresh"; onTriggered: thisPcBackend.refresh() }
        QQC2.MenuItem { text: "Open Terminal Here"; onTriggered: thisPcBackend.openTerminalHere(thisPcBackend.currentPath) }
        QQC2.MenuItem { text: "Open in Dolphin"; onTriggered: thisPcBackend.openInDolphin(thisPcBackend.currentPath) }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // Top Windows-style Explorer Toolbar & Breadcrumb Path Bar
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 52

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 12
                spacing: 6

                Repeater {
                    model: [
                        { icon: "go-previous", en: thisPcBackend.canGoBack, lbl: "Back", fn: function() { thisPcBackend.goBack(); } },
                        { icon: "go-next",     en: thisPcBackend.canGoForward, lbl: "Forward", fn: function() { thisPcBackend.goForward(); } },
                        { icon: "go-up",       en: thisPcBackend.canGoUp, lbl: "Up", fn: function() { thisPcBackend.goUp(); } }
                    ]
                    delegate: MouseArea {
                        id: navBtn
                        required property var modelData
                        Layout.preferredWidth: 30
                        Layout.preferredHeight: 30
                        enabled: modelData.en
                        hoverEnabled: true
                        cursorShape: modelData.en ? Qt.PointingHandCursor : Qt.ArrowCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.lbl
                        onClicked: modelData.fn()

                        Rectangle {
                            anchors.fill: parent
                            radius: 8
                            color: navBtn.containsMouse && navBtn.enabled ? win.cardHoverBg : "transparent"
                        }
                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 16
                            height: 16
                            source: modelData.icon
                            isMask: true
                            color: win.inkPrimary
                            opacity: modelData.en ? 0.92 : 0.30
                        }
                    }
                }

                // Breadcrumb / Editable Address Bar
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 34
                    radius: 9
                    color: win.cardBg
                    border.width: 1
                    border.color: win.editingPath ? win.accentColor : win.cardBorder

                    TapHandler {
                        onTapped: {
                            if (!win.editingPath) {
                                win.editingPath = true;
                                pathField.text = thisPcBackend.currentPath;
                                pathField.forceActiveFocus();
                                pathField.selectAll();
                            }
                        }
                    }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 4
                        visible: !win.editingPath

                        Kirigami.Icon {
                            Layout.preferredWidth: 16
                            Layout.preferredHeight: 16
                            source: thisPcBackend.isThisPc ? "computer" : "drive-harddisk"
                            isMask: false
                        }

                        Repeater {
                            model: thisPcBackend.breadcrumbs
                            delegate: Row {
                                required property int index
                                required property var modelData
                                spacing: 4
                                Text {
                                    visible: index > 0
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: ">"
                                    color: win.inkMuted
                                    font.family: "Inter"
                                    font.pixelSize: 11
                                }
                                MouseArea {
                                    id: crumbBtn
                                    width: Math.ceil(crumbTxt.implicitWidth) + 12
                                    height: 24
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Navigate to " + modelData.label
                                    onClicked: thisPcBackend.navigateTo(modelData.path)
                                    Rectangle {
                                        anchors.fill: parent
                                        radius: 6
                                        color: crumbBtn.containsMouse ? win.cardHoverBg : "transparent"
                                    }
                                    Text {
                                        id: crumbTxt
                                        anchors.centerIn: parent
                                        text: modelData.label
                                        color: win.inkPrimary
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        font.weight: index === thisPcBackend.breadcrumbs.length - 1 ? Font.DemiBold : Font.Normal
                                    }
                                }
                            }
                        }

                        Item { Layout.fillWidth: true }
                    }

                    QQC2.TextField {
                        id: pathField
                        anchors.fill: parent
                        visible: win.editingPath
                        placeholderText: "Enter path or C: / D: ..."
                        Accessible.name: "Address bar path"
                        color: win.inkPrimary
                        font.family: "Inter"
                        font.pixelSize: 12
                        background: Item {}
                        onAccepted: {
                            win.editingPath = false;
                            thisPcBackend.navigateTo(text);
                        }
                        Keys.onEscapePressed: win.editingPath = false
                        onActiveFocusChanged: if (!activeFocus) win.editingPath = false
                    }
                }

                // Filter Box
                QQC2.TextField {
                    id: filterBox
                    Layout.preferredWidth: 200
                    Layout.preferredHeight: 34
                    leftPadding: 30
                    placeholderText: thisPcBackend.isThisPc ? "Search This PC..." : "Filter folder..."
                    Accessible.name: "Filter items"
                    color: win.inkPrimary
                    font.family: "Inter"
                    font.pixelSize: 12
                    background: Rectangle {
                        radius: 9
                        color: win.cardBg
                        border.width: 1
                        border.color: filterBox.activeFocus ? win.accentColor : win.cardBorder
                    }
                    onTextChanged: thisPcBackend.setSearchQuery(text)
                    Kirigami.Icon {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 9
                        width: 14
                        height: 14
                        source: "search"
                        isMask: true
                        color: win.inkMuted
                    }
                }

                // Quick Toolbar Buttons
                MouseArea {
                    id: newFldBtn
                    visible: !thisPcBackend.isThisPc
                    Layout.preferredWidth: 32
                    Layout.preferredHeight: 32
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: "Create new folder"
                    onClicked: {
                        newFolderField.text = "";
                        newFolderDlg.open();
                        newFolderField.forceActiveFocus();
                    }
                    Rectangle { anchors.fill: parent; radius: 8; color: newFldBtn.containsMouse ? win.cardHoverBg : win.cardBg; border.width: 1; border.color: win.cardBorder }
                    Kirigami.Icon { anchors.centerIn: parent; width: 16; height: 16; source: "folder-new"; isMask: true; color: win.inkPrimary }
                }

                MouseArea {
                    id: viewBtn
                    visible: !thisPcBackend.isThisPc
                    Layout.preferredWidth: 32
                    Layout.preferredHeight: 32
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: win.listViewMode ? "Switch to grid view" : "Switch to list view"
                    onClicked: win.listViewMode = !win.listViewMode
                    Rectangle { anchors.fill: parent; radius: 8; color: viewBtn.containsMouse ? win.cardHoverBg : win.cardBg; border.width: 1; border.color: win.cardBorder }
                    Kirigami.Icon { anchors.centerIn: parent; width: 16; height: 16; source: win.listViewMode ? "view-grid" : "view-list-details"; isMask: true; color: win.inkPrimary }
                }

                MouseArea {
                    id: hiddenBtn
                    visible: !thisPcBackend.isThisPc
                    Layout.preferredWidth: 32
                    Layout.preferredHeight: 32
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: "Toggle hidden files"
                    onClicked: thisPcBackend.toggleHidden()
                    Rectangle {
                        anchors.fill: parent; radius: 8
                        color: thisPcBackend.showHidden ? win.accentColor : (hiddenBtn.containsMouse ? win.cardHoverBg : win.cardBg)
                        border.width: 1; border.color: win.cardBorder
                    }
                    Kirigami.Icon { anchors.centerIn: parent; width: 16; height: 16; source: "view-hidden"; isMask: true; color: thisPcBackend.showHidden ? "#FFFFFF" : win.inkPrimary }
                }

                MouseArea {
                    id: dolphinBtn
                    Layout.preferredWidth: Math.ceil(dLbl.implicitWidth) + 22
                    Layout.preferredHeight: 32
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: "Open current location in Dolphin"
                    onClicked: thisPcBackend.openInDolphin(thisPcBackend.currentPath)
                    Rectangle { anchors.fill: parent; radius: 8; color: dolphinBtn.containsMouse ? win.cardHoverBg : win.cardBg; border.width: 1; border.color: win.cardBorder }
                    Text { id: dLbl; anchors.centerIn: parent; text: "Open in Dolphin"; color: win.inkPrimary; font.family: "Inter"; font.pixelSize: 12; font.weight: Font.Medium }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: win.cardBorder }

        // Main Split Content: Left Sidebar + Right Explorer Surface
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // Left Windows-style Navigation Sidebar
            QQC2.ScrollView {
                Layout.preferredWidth: 214
                Layout.fillHeight: true
                clip: true

                ColumnLayout {
                    width: 202
                    anchors.left: parent.left
                    anchors.leftMargin: 8
                    spacing: 4

                    Item { Layout.preferredHeight: 6 }

                    // This PC Root Entry
                    MouseArea {
                        id: navThisPc
                        Layout.fillWidth: true
                        Layout.preferredHeight: 34
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "This PC"
                        onClicked: thisPcBackend.navigateThisPc()
                        Rectangle {
                            anchors.fill: parent; radius: 8
                            color: thisPcBackend.isThisPc ? win.accentColor : (navThisPc.containsMouse ? win.cardHoverBg : "transparent")
                        }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 8
                            Kirigami.Icon { Layout.preferredWidth: 18; Layout.preferredHeight: 18; source: "computer"; isMask: false }
                            Text { Layout.fillWidth: true; text: "This PC"; color: thisPcBackend.isThisPc ? "#FFFFFF" : win.inkPrimary; font.family: "Inter"; font.pixelSize: 12; font.weight: Font.DemiBold }
                        }
                    }

                    Text {
                        Layout.leftMargin: 10; Layout.topMargin: 8
                        text: "QUICK ACCESS"
                        color: win.inkMuted; font.family: "Inter"; font.pixelSize: 10; font.weight: Font.DemiBold
                    }

                    Repeater {
                        model: thisPcBackend.folders
                        delegate: MouseArea {
                            id: sbFld
                            required property var modelData
                            readonly property bool isSel: !thisPcBackend.isThisPc && thisPcBackend.currentPath === modelData.targetUrl
                            Layout.fillWidth: true
                            Layout.preferredHeight: 30
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            Accessible.role: Accessible.Button
                            Accessible.name: "Open " + modelData.name
                            onClicked: thisPcBackend.openEntry(modelData.targetUrl, !modelData.isTrash, modelData.targetUrl)
                            Rectangle {
                                anchors.fill: parent; radius: 8
                                color: sbFld.isSel ? win.accentColor : (sbFld.containsMouse ? win.cardHoverBg : "transparent")
                            }
                            RowLayout {
                                anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 8
                                Kirigami.Icon { Layout.preferredWidth: 16; Layout.preferredHeight: 16; source: modelData.icon }
                                Text { Layout.fillWidth: true; text: modelData.name; color: sbFld.isSel ? "#FFFFFF" : win.inkPrimary; font.family: "Inter"; font.pixelSize: 12; elide: Text.ElideRight }
                            }
                        }
                    }

                    Text {
                        Layout.leftMargin: 10; Layout.topMargin: 10
                        text: "DRIVES"
                        color: win.inkMuted; font.family: "Inter"; font.pixelSize: 10; font.weight: Font.DemiBold
                    }

                    Repeater {
                        model: thisPcBackend.allDrives
                        delegate: MouseArea {
                            id: sbDrv
                            required property var modelData
                            readonly property bool isSel: !thisPcBackend.isThisPc && modelData.openTarget && thisPcBackend.currentPath === modelData.openTarget
                            Layout.fillWidth: true
                            Layout.preferredHeight: 32
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            Accessible.role: Accessible.Button
                            Accessible.name: "Drive " + modelData.displayName
                            onClicked: thisPcBackend.openDrive(modelData.devPath, modelData.openTarget)
                            Rectangle {
                                anchors.fill: parent; radius: 8
                                color: sbDrv.isSel ? win.accentColor : (sbDrv.containsMouse ? win.cardHoverBg : "transparent")
                            }
                            RowLayout {
                                anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 8
                                Kirigami.Icon { Layout.preferredWidth: 16; Layout.preferredHeight: 16; source: modelData.icon }
                                Text { Layout.fillWidth: true; text: modelData.displayName; color: sbDrv.isSel ? "#FFFFFF" : win.inkPrimary; font.family: "Inter"; font.pixelSize: 12; elide: Text.ElideRight }
                            }
                        }
                    }

                    MouseArea {
                        id: sbRoot
                        readonly property bool isSel: !thisPcBackend.isThisPc && thisPcBackend.currentPath === "/"
                        Layout.fillWidth: true
                        Layout.preferredHeight: 30
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "Open system root"
                        onClicked: thisPcBackend.navigateTo("/")
                        Rectangle { anchors.fill: parent; radius: 8; color: sbRoot.isSel ? win.accentColor : (sbRoot.containsMouse ? win.cardHoverBg : "transparent") }
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 8
                            Kirigami.Icon { Layout.preferredWidth: 16; Layout.preferredHeight: 16; source: "folder-root" }
                            Text { Layout.fillWidth: true; text: "System Root (/)"; color: sbRoot.isSel ? "#FFFFFF" : win.inkMuted; font.family: "Inter"; font.pixelSize: 11 }
                        }
                    }

                    Item { Layout.preferredHeight: 12 }
                }
            }

            Rectangle { Layout.fillHeight: true; width: 1; color: win.cardBorder }

            // Right Main Explorer Pane (Item wrapper avoids 3-level nested Rectangles)
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                Rectangle {
                    anchors.fill: parent
                    z: -1
                    color: win.paneBg
                }

                // Right-click background menu
                MouseArea {
                    anchors.fill: parent
                    z: 0
                    acceptedButtons: Qt.RightButton
                    Accessible.role: Accessible.Pane
                    Accessible.name: "Explorer workspace"
                    onClicked: function(mouse) {
                        if (mouse.button === Qt.RightButton && !thisPcBackend.isThisPc) {
                            bgCtxMenu.popup();
                        }
                    }
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: KushagraTokens.space4
                    spacing: KushagraTokens.space3

                    // Status notice banner when mounting/renaming/errors occur
                    Rectangle {
                        visible: thisPcBackend.statusMessage.length > 0
                        Layout.fillWidth: true
                        height: 32
                        radius: KushagraTokens.radiusSm
                        color: thisPcBackend.statusLevel === "error"
                            ? Qt.rgba(0.94, 0.27, 0.27, 0.16)
                            : Qt.rgba(win.accentColor.r, win.accentColor.g, win.accentColor.b, 0.12)
                        border.width: 1
                        border.color: thisPcBackend.statusLevel === "error" ? "#EF4444" : win.accentColor
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left; anchors.leftMargin: KushagraTokens.space3
                            anchors.right: parent.right; anchors.rightMargin: KushagraTokens.space3
                            text: thisPcBackend.statusMessage
                            color: win.inkPrimary; font.family: "Inter"; font.pixelSize: 12; elide: Text.ElideRight
                        }
                    }

                    // VIEW 1: This PC Dashboard (Folders + C:/D: Drives with progress bars)
                    QQC2.ScrollView {
                        visible: thisPcBackend.isThisPc
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true

                        ColumnLayout {
                            width: Math.max(460, parent.width - 14)
                            spacing: 18

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 10

                                Text {
                                    text: "Folders (" + thisPcBackend.folders.length + ")"
                                    color: win.inkMuted; font.family: "Inter"; font.pixelSize: 12; font.weight: Font.DemiBold
                                }

                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: Math.max(2, Math.floor(parent.width / 190))
                                    rowSpacing: 10
                                    columnSpacing: 10

                                    Repeater {
                                        model: thisPcBackend.folders
                                        delegate: MouseArea {
                                            id: fCard
                                            required property var modelData
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 60
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            Accessible.role: Accessible.Button
                                            Accessible.name: "Open " + modelData.name
                                            onClicked: thisPcBackend.openEntry(modelData.targetUrl, !modelData.isTrash, modelData.targetUrl)

                                            Rectangle {
                                                anchors.fill: parent; radius: 11
                                                color: fCard.containsMouse ? win.cardHoverBg : win.cardBg
                                                border.width: 1
                                                border.color: fCard.containsMouse ? win.accentColor : win.cardBorder
                                            }
                                            RowLayout {
                                                anchors.fill: parent; anchors.leftMargin: 12; anchors.rightMargin: 12; spacing: 10
                                                Kirigami.Icon { Layout.preferredWidth: 32; Layout.preferredHeight: 32; source: modelData.icon }
                                                Column {
                                                    Layout.fillWidth: true; spacing: 1
                                                    Text { width: parent.width; text: modelData.name; color: win.inkPrimary; font.family: "Inter"; font.pixelSize: 13; font.weight: Font.Medium; elide: Text.ElideRight }
                                                    Text { width: parent.width; text: modelData.subtitle; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; font.features: ({ "tnum": 1 }); elide: Text.ElideRight }
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 10

                                RowLayout {
                                    Layout.fillWidth: true
                                    Text {
                                        Layout.fillWidth: true
                                        text: "Devices and drives (" + thisPcBackend.drives.length + ")"
                                        color: win.inkMuted; font.family: "Inter"; font.pixelSize: 12; font.weight: Font.DemiBold
                                    }
                                    MouseArea {
                                        id: usageBtn
                                        Layout.preferredWidth: Math.ceil(uTxt.implicitWidth) + 20
                                        Layout.preferredHeight: 26
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        Accessible.role: Accessible.Button
                                        Accessible.name: "Analyze storage usage"
                                        onClicked: thisPcBackend.launchTool("filelight")
                                        Rectangle { anchors.fill: parent; radius: 7; color: usageBtn.containsMouse ? win.cardHoverBg : win.cardBg; border.width: 1; border.color: win.cardBorder }
                                        Text { id: uTxt; anchors.centerIn: parent; text: "Disk Usage"; color: win.inkPrimary; font.family: "Inter"; font.pixelSize: 11 }
                                    }
                                    MouseArea {
                                        id: pmBtn
                                        Layout.preferredWidth: Math.ceil(pmTxt.implicitWidth) + 20
                                        Layout.preferredHeight: 26
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        Accessible.role: Accessible.Button
                                        Accessible.name: "Manage disk partitions"
                                        onClicked: thisPcBackend.launchTool("partitionmanager")
                                        Rectangle { anchors.fill: parent; radius: 7; color: pmBtn.containsMouse ? win.cardHoverBg : win.cardBg; border.width: 1; border.color: win.cardBorder }
                                        Text { id: pmTxt; anchors.centerIn: parent; text: "Partitions"; color: win.inkPrimary; font.family: "Inter"; font.pixelSize: 11 }
                                    }
                                }

                                Text {
                                    visible: thisPcBackend.drives.length === 0
                                    text: "No drives detected matching your filter."
                                    color: win.inkMuted; font.family: "Inter"; font.pixelSize: 13
                                }

                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: Math.max(1, Math.floor(parent.width / 260))
                                    rowSpacing: 12
                                    columnSpacing: 12
                                    visible: thisPcBackend.drives.length > 0

                                    Repeater {
                                        model: thisPcBackend.drives
                                        delegate: MouseArea {
                                            id: dCard
                                            required property var modelData
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 92
                                            hoverEnabled: true
                                            cursorShape: Qt.PointingHandCursor
                                            Accessible.role: Accessible.Button
                                            Accessible.name: "Open " + modelData.displayName
                                            onClicked: thisPcBackend.openDrive(modelData.devPath, modelData.openTarget)

                                            Rectangle {
                                                anchors.fill: parent; radius: 13
                                                color: dCard.containsMouse ? win.cardHoverBg : win.cardBg
                                                border.width: 1
                                                border.color: dCard.containsMouse ? win.accentColor : win.cardBorder
                                            }
                                            RowLayout {
                                                anchors.fill: parent; anchors.margins: 13; spacing: 12
                                                Kirigami.Icon { Layout.preferredWidth: 44; Layout.preferredHeight: 44; source: modelData.icon }
                                                ColumnLayout {
                                                    Layout.fillWidth: true; spacing: 5
                                                    RowLayout {
                                                        Layout.fillWidth: true; spacing: 6
                                                        Text { Layout.fillWidth: true; text: modelData.displayName; color: win.inkPrimary; font.family: "Inter"; font.pixelSize: 13; font.weight: Font.DemiBold; elide: Text.ElideRight }
                                                        Rectangle {
                                                            width: Math.ceil(fstTxt.implicitWidth) + 10; height: 18; radius: 5
                                                            color: win.isDark ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(0.06, 0.09, 0.16, 0.07)
                                                            Text { id: fstTxt; anchors.centerIn: parent; text: modelData.fstype; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 10; font.weight: Font.Medium }
                                                        }
                                                        MouseArea {
                                                            id: ejBtn
                                                            visible: modelData.removable && modelData.devPath.length > 0 && modelData.mounted
                                                            Layout.preferredWidth: 46; Layout.preferredHeight: 20
                                                            hoverEnabled: true
                                                            cursorShape: Qt.PointingHandCursor
                                                            Accessible.role: Accessible.Button
                                                            Accessible.name: "Eject " + modelData.displayName
                                                            onClicked: function(mouse) { mouse.accepted = true; thisPcBackend.ejectDrive(modelData.devPath); }
                                                            Rectangle { anchors.fill: parent; radius: 5; color: ejBtn.containsMouse ? "#EF4444" : win.cardBg }
                                                            Text { anchors.centerIn: parent; text: "Eject"; color: ejBtn.containsMouse ? "#FFFFFF" : win.inkPrimary; font.family: "Inter"; font.pixelSize: 10 }
                                                        }
                                                    }
                                                    Rectangle {
                                                        Layout.fillWidth: true; height: 8; radius: 4
                                                        color: win.isDark ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(0.06, 0.09, 0.16, 0.12)
                                                        Rectangle {
                                                            width: Math.max(modelData.usedRatio > 0 ? 6 : 0, parent.width * modelData.usedRatio)
                                                            height: parent.height; radius: 4
                                                            color: modelData.usedRatio >= 0.90 ? "#EF4444" : (modelData.usedRatio >= 0.80 ? win.bronzeAccent : win.accentColor)
                                                            Behavior on width {
                                                                enabled: !KushagraMotion.reducedMotion
                                                                SpringAnimation {
                                                                    spring: KushagraMotion.criticallyDampedSpring
                                                                    damping: KushagraMotion.criticallyDampedDamping
                                                                    epsilon: KushagraMotion.pixelEpsilon
                                                                }
                                                            }
                                                        }
                                                    }
                                                    Text { Layout.fillWidth: true; text: modelData.capacityText + "  •  " + modelData.subtitle; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; font.features: ({ "tnum": 1 }); elide: Text.ElideRight }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // VIEW 2: Inside a Drive or Folder (Async QQmlIncubator Loader)
                    Loader {
                        id: dirViewLoader
                        visible: !thisPcBackend.isThisPc
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        asynchronous: true
                        property bool everActivated: false
                        active: everActivated || !thisPcBackend.isThisPc
                        onActiveChanged: if (active) everActivated = true

                        sourceComponent: Component {
                            Item {
                                anchors.fill: parent

                                Text {
                                    anchors.centerIn: parent
                                    visible: thisPcBackend.entries.length === 0
                                    text: "This folder is empty."
                                    color: win.inkMuted; font.family: "Inter"; font.pixelSize: 13
                                }

                                GridView {
                                    id: fileGrid
                                    anchors.fill: parent
                                    visible: !win.listViewMode && thisPcBackend.entries.length > 0
                                    clip: true
                                    cellWidth: Math.max(106, Math.floor(width / Math.max(3, Math.floor(width / 116))))
                                    cellHeight: 108
                                    model: thisPcBackend.entries
                                    QQC2.ScrollBar.vertical: QQC2.ScrollBar { policy: QQC2.ScrollBar.AsNeeded }

                                    delegate: MouseArea {
                                        id: gTile
                                        required property var modelData
                                        readonly property bool isSel: win.selectedPath === modelData.path
                                        width: fileGrid.cellWidth
                                        height: fileGrid.cellHeight
                                        hoverEnabled: true
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                                        cursorShape: Qt.PointingHandCursor
                                        Accessible.role: Accessible.Button
                                        Accessible.name: (modelData.isDir ? "Folder " : "File ") + modelData.name
                                        onClicked: function(mouse) {
                                            win.selectedPath = modelData.path;
                                            win.selectedIsDir = modelData.isDir;
                                            win.selectedName = modelData.name;
                                            if (mouse.button === Qt.RightButton) itemCtxMenu.popup();
                                        }
                                        onDoubleClicked: function(mouse) {
                                            if (mouse.button === Qt.LeftButton) thisPcBackend.openEntry(modelData.path, modelData.isDir, "");
                                        }

                                        Rectangle {
                                            anchors.fill: parent; anchors.margins: 4; radius: 11
                                            color: gTile.isSel ? Qt.rgba(win.accentColor.r, win.accentColor.g, win.accentColor.b, 0.20) : (gTile.containsMouse ? win.cardHoverBg : "transparent")
                                            border.width: gTile.isSel ? 1 : 0
                                            border.color: win.accentColor
                                        }
                                        ColumnLayout {
                                            anchors.fill: parent; anchors.margins: 8; spacing: 6
                                            Item {
                                                Layout.alignment: Qt.AlignHCenter
                                                Layout.preferredWidth: 50; Layout.preferredHeight: 50
                                                Image {
                                                    anchors.fill: parent
                                                    visible: modelData.thumbUrl.length > 0
                                                    source: modelData.thumbUrl
                                                    fillMode: Image.PreserveAspectCrop
                                                    asynchronous: true
                                                    sourceSize.width: 96; sourceSize.height: 96
                                                }
                                                Kirigami.Icon {
                                                    anchors.fill: parent
                                                    visible: modelData.thumbUrl.length === 0
                                                    source: modelData.icon
                                                }
                                            }
                                            Text {
                                                Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                                                text: modelData.name
                                                color: win.inkPrimary; font.family: "Inter"; font.pixelSize: 11
                                                elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.WordWrap
                                            }
                                        }
                                    }
                                }

                                ListView {
                                    id: fileList
                                    anchors.fill: parent
                                    visible: win.listViewMode && thisPcBackend.entries.length > 0
                                    clip: true
                                    spacing: 2
                                    model: thisPcBackend.entries
                                    QQC2.ScrollBar.vertical: QQC2.ScrollBar { policy: QQC2.ScrollBar.AsNeeded }

                                    header: RowLayout {
                                        width: fileList.width - 8; height: 28
                                        Text { Layout.fillWidth: true; text: "Name"; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; font.weight: Font.DemiBold; leftPadding: 34 }
                                        Text { Layout.preferredWidth: 140; text: "Date modified"; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; font.weight: Font.DemiBold }
                                        Text { Layout.preferredWidth: 150; text: "Type"; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; font.weight: Font.DemiBold }
                                        Text { Layout.preferredWidth: 80; text: "Size"; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; font.weight: Font.DemiBold; horizontalAlignment: Text.AlignRight; rightPadding: 8 }
                                    }

                                    delegate: MouseArea {
                                        id: lRow
                                        required property var modelData
                                        readonly property bool isSel: win.selectedPath === modelData.path
                                        width: fileList.width - 6; height: 34
                                        hoverEnabled: true
                                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                                        cursorShape: Qt.PointingHandCursor
                                        Accessible.role: Accessible.Button
                                        Accessible.name: modelData.name
                                        onClicked: function(mouse) {
                                            win.selectedPath = modelData.path;
                                            win.selectedIsDir = modelData.isDir;
                                            win.selectedName = modelData.name;
                                            if (mouse.button === Qt.RightButton) itemCtxMenu.popup();
                                        }
                                        onDoubleClicked: function(mouse) {
                                            if (mouse.button === Qt.LeftButton) thisPcBackend.openEntry(modelData.path, modelData.isDir, "");
                                        }

                                        Rectangle {
                                            anchors.fill: parent; radius: 7
                                            color: lRow.isSel ? Qt.rgba(win.accentColor.r, win.accentColor.g, win.accentColor.b, 0.20) : (lRow.containsMouse ? win.cardHoverBg : "transparent")
                                        }
                                        RowLayout {
                                            anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8; spacing: 8
                                            Item {
                                                Layout.preferredWidth: 22; Layout.preferredHeight: 22
                                                Kirigami.Icon {
                                                    width: 32; height: 32
                                                    anchors.centerIn: parent
                                                    scale: 22.0 / 32.0
                                                    smooth: true
                                                    source: modelData.icon
                                                }
                                            }
                                            Text { Layout.fillWidth: true; text: modelData.name; color: win.inkPrimary; font.family: "Inter"; font.pixelSize: 12; elide: Text.ElideRight }
                                            Text { Layout.preferredWidth: 140; text: modelData.modifiedText; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; font.features: ({ "tnum": 1 }); elide: Text.ElideRight }
                                            Text { Layout.preferredWidth: 150; text: modelData.typeLabel; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; elide: Text.ElideRight }
                                            Text { Layout.preferredWidth: 80; text: modelData.sizeText; color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; font.features: ({ "tnum": 1 }); horizontalAlignment: Text.AlignRight }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        Rectangle { Layout.fillWidth: true; height: 1; color: win.cardBorder }

        // Bottom Explorer Status Bar
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 28

            Text {
                anchors.verticalCenter: parent.verticalCenter
                anchors.left: parent.left; anchors.leftMargin: 14
                anchors.right: parent.right; anchors.rightMargin: 14
                text: thisPcBackend.summaryFooter
                color: win.inkMuted; font.family: "Inter"; font.pixelSize: 11; elide: Text.ElideRight
            }
        }
    }
}
