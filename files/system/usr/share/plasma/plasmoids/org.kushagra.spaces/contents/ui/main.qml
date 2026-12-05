import QtQuick
import QtQuick.Layouts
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
    Layout.fillHeight: false
    Layout.alignment: Qt.AlignVCenter
    Layout.minimumWidth: spacesRow.implicitWidth + 8
    Layout.preferredWidth: spacesRow.implicitWidth + 10
    Layout.maximumWidth: spacesRow.implicitWidth + 16
    Layout.minimumHeight: 28
    Layout.preferredHeight: 28

    readonly property color fgColor: Kirigami.Theme.textColor
    readonly property bool lightSurface: fgColor.r <= 0.5
    property int cmdSeq: 0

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

    TaskManager.VirtualDesktopInfo {
        id: virtualDesktopInfo
    }

    RowLayout {
        id: spacesRow
        anchors.centerIn: parent
        spacing: 4

        Text {
            text: "SPACES"
            color: root.fgColor
            opacity: 0.62
            font.family: "sans-serif"
            font.pixelSize: 10
            font.weight: Font.Bold
            font.letterSpacing: 0.9
            Layout.leftMargin: 4
            Layout.rightMargin: 2
        }

        Repeater {
            model: Math.min(8, Math.max(1, virtualDesktopInfo.numberOfDesktops))
            delegate: MouseArea {
                required property int index
                readonly property bool isCurrent: index < virtualDesktopInfo.desktopIds.length
                    && virtualDesktopInfo.desktopIds[index] === virtualDesktopInfo.currentDesktop

                Layout.preferredWidth: 24
                Layout.preferredHeight: 24
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                Accessible.role: Accessible.Button
                Accessible.name: "Switch to Space " + (index + 1)
                onClicked: root.runDetached(
                    "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.KWin /KWin org.kde.KWin.setCurrentDesktop int32:" + (index + 1)
                )

                PlasmaCore.ToolTipArea {
                    anchors.fill: parent
                    z: -1
                    mainText: "Space " + (index + 1)
                    subText: "Switch virtual desktop (Ctrl+Alt+" + (index + 1) + ")"
                }

                Rectangle {
                    anchors.fill: parent
                    radius: 8
                    color: isCurrent
                        ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.20) : Qt.rgba(1, 1, 1, 0.24))
                        : (containsMouse
                            ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.12) : Qt.rgba(1, 1, 1, 0.12))
                            : "transparent")
                    border.width: isCurrent ? 1 : 0
                    border.color: root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.25) : Qt.rgba(1, 1, 1, 0.26)
                }

                Text {
                    anchors.centerIn: parent
                    text: String(index + 1)
                    color: root.fgColor
                    opacity: isCurrent ? 1.0 : 0.76
                    font.family: "sans-serif"
                    font.pixelSize: 11
                    font.weight: isCurrent ? Font.Bold : Font.Medium
                }
            }
        }

        MouseArea {
            id: addSpaceBtn
            visible: virtualDesktopInfo.numberOfDesktops < 8
            Layout.preferredWidth: 24
            Layout.preferredHeight: 24
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "Add virtual desktop space"
            onClicked: root.runDetached(
                "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.KWin /VirtualDesktopManager org.kde.KWin.VirtualDesktopManager.createDesktop uint32:" + virtualDesktopInfo.numberOfDesktops + " string:\"Space " + (virtualDesktopInfo.numberOfDesktops + 1) + "\""
            )

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                z: -1
                mainText: "Add Space"
                subText: "Create a new virtual desktop"
            }

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: addSpaceBtn.containsMouse
                    ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.14) : Qt.rgba(1, 1, 1, 0.14))
                    : (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.06) : Qt.rgba(1, 1, 1, 0.06))
            }

            Text {
                anchors.centerIn: parent
                text: "+"
                color: root.fgColor
                opacity: 0.84
                font.family: "sans-serif"
                font.pixelSize: 13
                font.weight: Font.Bold
            }
        }
    }
}
