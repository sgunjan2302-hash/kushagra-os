import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PC3
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: pillRow.implicitWidth + 4
    Layout.preferredWidth: pillRow.implicitWidth + 8
    Layout.maximumWidth: pillRow.implicitWidth + 12

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source);
        }
    }

    function runDetached(cmd) {
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 &");
    }

    RowLayout {
        id: pillRow
        anchors.verticalCenter: parent.verticalCenter
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: 6

        MouseArea {
            id: aiPill
            Layout.preferredHeight: 24
            Layout.preferredWidth: aiInner.implicitWidth + 14
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.runDetached("/usr/bin/k-ai-drawer")

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: aiPill.containsMouse ? Qt.rgba(1, 1, 1, 0.16) : Qt.rgba(1, 1, 1, 0.08)
                border.width: 1
                border.color: Qt.rgba(1, 1, 1, 0.14)
            }

            RowLayout {
                id: aiInner
                anchors.centerIn: parent
                spacing: 5
                Text {
                    text: "✦"
                    color: "#B7C8FF"
                    font.pixelSize: 11
                }
                Text {
                    text: "K-AI"
                    color: "#F7F9FF"
                    font.family: "Inter"
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                }
            }

            PC3.ToolTip.visible: aiPill.containsMouse
            PC3.ToolTip.text: "Open K-AI Assistant (Meta+Space)"
        }

        MouseArea {
            id: ctrlPill
            Layout.preferredHeight: 24
            Layout.preferredWidth: ctrlText.implicitWidth + 14
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.runDetached("/usr/bin/kushagra-control-center")

            Rectangle {
                anchors.fill: parent
                radius: 8
                color: ctrlPill.containsMouse ? Qt.rgba(1, 1, 1, 0.16) : Qt.rgba(1, 1, 1, 0.08)
                border.width: 1
                border.color: Qt.rgba(1, 1, 1, 0.14)
            }

            Text {
                id: ctrlText
                anchors.centerIn: parent
                text: "Control"
                color: "#F7F9FF"
                font.family: "Inter"
                font.pixelSize: 11
                font.weight: Font.Medium
            }

            PC3.ToolTip.visible: ctrlPill.containsMouse
            PC3.ToolTip.text: "Open Kushagra Control Center"
        }
    }
}
